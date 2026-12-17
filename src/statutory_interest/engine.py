"""The calculation engine.

Model of a claim
----------------
Interest is **simple** interest on the principal outstanding: unpaid
interest never itself bears interest (UK statutory interest is simple;
Directive 2011/7/EU art. 2(6) says "simple interest"; BGB §289
excludes interest on default interest).

Timeline conventions (stated once, applied uniformly):

* ``due_date`` is the last day payment is timely. Interest accrues
  for every calendar day ``d`` with ``due_date < d <= end_date``.
  ``end_date`` is therefore the last accrual day — the payment date
  for a settled debt, or the "as of" date for a running claim.
* A part-payment received on date ``P`` is allocated at the end of
  day ``P``: day ``P`` still accrues on the pre-payment principal,
  and any reduced principal accrues from ``P + 1``. Payments dated
  on or before ``due_date`` reduce the principal before interest
  starts.
* Fixed compensation crystallizes on the first accrual day if a
  principal balance is then outstanding (UK: "where statutory
  interest runs", s.5A(1); EU art. 6(1) and DE §288(5) attach the
  sum to the late payment). A debt settled in full by its due date
  therefore attracts neither interest nor compensation.
* Accrual is computed in segments (see
  :class:`~statutory_interest.models.Segment`). Segment interest is
  rounded to cents per segment under both rounding modes, so the
  audit trail always sums exactly to the reported totals.

This module is a calculation aid implementing the cited statutory
formulas. It is not legal advice, and it does not decide scope
questions (whether the regime applies to a contract, when default
began, or how a payment was appropriated) — see the README's
"Scope and limitations".
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext

from .exceptions import InvalidClaimError
from .jurisdictions import (
    RulePack,
    get_pack,
    semester_boundaries_between,
    year_boundaries_between,
    year_length,
)
from .models import (
    CENT,
    AllocationOrder,
    Claim,
    ClaimResult,
    DayCount,
    PartPayment,
    PaymentAllocation,
    RoundingMode,
    Segment,
    require_date,
    to_decimal,
    to_money,
)

__all__ = ["calculate", "calculate_claim"]

_ONE_DAY = timedelta(days=1)
_ZERO = Decimal("0.00")

# Bucket allocation sequences per strategy. Bucket names match the
# state variables in _allocate.
_ALLOCATION_SEQUENCES: dict[AllocationOrder, tuple[str, str, str]] = {
    AllocationOrder.INTEREST_FIRST: ("interest", "compensation", "principal"),
    AllocationOrder.PRINCIPAL_FIRST: ("principal", "interest", "compensation"),
    AllocationOrder.COSTS_FIRST: ("compensation", "interest", "principal"),
}


def calculate(
    *,
    jurisdiction: str,
    principal: Decimal | int | str,
    due_date: date,
    end_date: date,
    payments: list[PartPayment] | tuple[PartPayment, ...] = (),
    contractual_rate: Decimal | int | str | None = None,
    rounding: RoundingMode | None = None,
    allocation: AllocationOrder | None = None,
    day_count: DayCount | None = None,
    include_fixed_compensation: bool = True,
) -> ClaimResult:
    """Calculate statutory interest and fixed compensation for a debt.

    Args:
        jurisdiction: Rule-pack code: ``"uk"``, ``"eu"``, or ``"de"``.
        principal: Original debt amount (Decimal/int/str, exact to
            the cent, greater than zero).
        due_date: Last day payment is timely; interest runs from the
            next day.
        end_date: Last accrual day (inclusive).
        payments: Part-payments (see :class:`PartPayment`).
        contractual_rate: Optional contractual annual rate as a
            fraction of 1 (``Decimal("0.12")`` = 12% p.a.) displacing
            the statutory rate.
        rounding: Rounding mode; defaults per jurisdiction pack.
        allocation: Part-payment allocation order; defaults per pack.
        day_count: Day-count convention; defaults per pack.
        include_fixed_compensation: Whether statutory fixed
            compensation crystallizes when interest starts to run.

    Returns:
        A :class:`ClaimResult` with totals and the full audit trail.

    Raises:
        InvalidClaimError: On inconsistent inputs.
        RateTableError: If a needed reference rate is outside the
            bundled tables' coverage.
        TypeError: On inexact or wrong-typed inputs (e.g. floats).

    Example:
        >>> from datetime import date
        >>> from decimal import Decimal
        >>> result = calculate(
        ...     jurisdiction="uk",
        ...     principal=Decimal("10000.00"),
        ...     due_date=date(2026, 3, 1),
        ...     end_date=date(2026, 5, 15),
        ... )
        >>> result.interest, result.fixed_compensation
        (Decimal('241.50'), Decimal('100.00'))
    """
    claim = Claim(
        jurisdiction=jurisdiction,
        principal=to_money(principal, "principal"),
        due_date=require_date(due_date, "due_date"),
        end_date=require_date(end_date, "end_date"),
        payments=tuple(payments),
        contractual_rate=(
            to_decimal(contractual_rate, "contractual_rate")
            if contractual_rate is not None
            else None
        ),
        rounding=rounding,
        allocation=allocation,
        day_count=day_count,
        include_fixed_compensation=include_fixed_compensation,
    )
    return calculate_claim(claim)


def calculate_claim(claim: Claim) -> ClaimResult:
    """Calculate the result for a :class:`Claim` input bundle."""
    pack = get_pack(claim.jurisdiction)
    principal = to_money(claim.principal, "principal")
    if principal <= 0:
        raise InvalidClaimError(
            f"principal must be greater than zero, got {principal}."
        )
    due_date = require_date(claim.due_date, "due_date")
    end_date = require_date(claim.end_date, "end_date")
    contractual_rate = _validate_contractual_rate(claim.contractual_rate)
    rounding = claim.rounding or pack.default_rounding
    allocation = claim.allocation or pack.default_allocation
    day_count = claim.day_count or pack.default_day_count
    _validate_enums(rounding, allocation, day_count)

    payments = _validate_payments(claim.payments, end_date)
    interest_start = due_date + _ONE_DAY

    state = _State(principal=principal)
    segments: list[Segment] = []
    allocations: list[PaymentAllocation] = []
    notes: list[str] = []

    # Payments on or before the due date land before interest starts:
    # only principal exists to allocate against.
    early = [p for p in payments if p.date <= due_date]
    late = [p for p in payments if p.date > due_date]
    for payment in early:
        allocations.append(state.allocate(payment, allocation))

    compensation = _ZERO
    if end_date >= interest_start and state.principal > 0:
        # Interest starts to run: fixed compensation crystallizes.
        if claim.include_fixed_compensation:
            compensation = pack.fixed_compensation(principal)
            state.compensation = compensation
            notes.append(pack.compensation_citation(principal))
        _accrue(
            pack=pack,
            interest_start=interest_start,
            end_date=end_date,
            late_payments=late,
            contractual_rate=contractual_rate,
            rounding=rounding,
            allocation=allocation,
            day_count=day_count,
            state=state,
            segments=segments,
            allocations=allocations,
        )
    else:
        # No accrual window (end on/before due date, or principal
        # already settled): any "late" payments cannot exist here
        # because payments are dated on/before end_date, and if the
        # principal was settled early there is nothing to accrue on.
        # Payments after the due date with end_date >= interest_start
        # but zero principal are pure overpayments; allocate them.
        for payment in late:
            allocations.append(state.allocate(payment, allocation))

    if contractual_rate is not None:
        notes.append(
            "Contractual rate supplied by the caller displaced the "
            "statutory rate for every segment; whether fixed "
            "compensation remains payable alongside a contractual "
            "rate is a legal question (cf. UK Act s.8 'substantial "
            "remedy') — set include_fixed_compensation=False if it "
            "does not apply."
        )
    if rounding is RoundingMode.GOV_UK:
        notes.append(
            "Rounding: gov.uk method — daily rate rounded to the "
            "penny, then multiplied by days (denominator 365)."
        )
    else:
        notes.append(
            "Rounding: exact segment interest rounded half-up to "
            "cents per segment, so the audit trail sums to the total."
        )

    interest_total = sum((s.interest for s in segments), _ZERO)
    return ClaimResult(
        jurisdiction=pack.code,
        currency=pack.currency,
        principal=principal,
        due_date=due_date,
        interest_start=interest_start,
        end_date=end_date,
        days_late=max(0, (end_date - due_date).days),
        interest=interest_total,
        fixed_compensation=compensation,
        interest_paid=state.interest_paid,
        compensation_paid=state.compensation_paid,
        principal_paid=state.principal_paid,
        interest_outstanding=state.interest,
        compensation_outstanding=state.compensation,
        principal_outstanding=state.principal,
        total_paid=state.total_paid,
        overpayment=state.overpayment,
        total_due=state.principal + state.interest + state.compensation,
        rounding=rounding,
        allocation=allocation,
        day_count=day_count,
        audit_trail=tuple(segments),
        allocations=tuple(allocations),
        notes=tuple(notes),
    )


class _State:
    """Mutable running balances during a calculation."""

    def __init__(self, principal: Decimal) -> None:
        self.principal = principal
        self.interest = _ZERO
        self.compensation = _ZERO
        self.principal_paid = _ZERO
        self.interest_paid = _ZERO
        self.compensation_paid = _ZERO
        self.total_paid = _ZERO
        self.overpayment = _ZERO

    def allocate(
        self, payment: PartPayment, order: AllocationOrder
    ) -> PaymentAllocation:
        """Apply one payment to the buckets in the chosen order."""
        remaining = payment.amount
        applied = {"principal": _ZERO, "interest": _ZERO, "compensation": _ZERO}
        for bucket in _ALLOCATION_SEQUENCES[order]:
            owed = getattr(self, bucket)
            take = min(owed, remaining)
            if take > 0:
                setattr(self, bucket, owed - take)
                applied[bucket] = take
                remaining -= take
        self.principal_paid += applied["principal"]
        self.interest_paid += applied["interest"]
        self.compensation_paid += applied["compensation"]
        self.total_paid += payment.amount
        self.overpayment += remaining
        return PaymentAllocation(
            date=payment.date,
            amount=payment.amount,
            to_compensation=applied["compensation"],
            to_interest=applied["interest"],
            to_principal=applied["principal"],
            overpayment=remaining,
            principal_after=self.principal,
            interest_after=self.interest,
            compensation_after=self.compensation,
        )


def _accrue(
    *,
    pack: RulePack,
    interest_start: date,
    end_date: date,
    late_payments: list[PartPayment],
    contractual_rate: Decimal | None,
    rounding: RoundingMode,
    allocation: AllocationOrder,
    day_count: DayCount,
    state: _State,
    segments: list[Segment],
    allocations: list[PaymentAllocation],
) -> None:
    """Accrue interest segment by segment, allocating payments in step."""
    # Interval ends: the calculation end, every late-payment date, and
    # the day before each rate/denominator boundary. Every payment
    # date is an interval end so allocation happens at end of that day.
    ends: set[date] = {end_date}
    ends.update(p.date for p in late_payments)
    if contractual_rate is None and pack.code in ("eu", "de"):
        for boundary in semester_boundaries_between(interest_start, end_date):
            ends.add(boundary - _ONE_DAY)
    if day_count is DayCount.ACT_ACT and rounding is not RoundingMode.GOV_UK:
        for boundary in year_boundaries_between(interest_start, end_date):
            ends.add(boundary - _ONE_DAY)

    payments_by_date: dict[date, list[PartPayment]] = {}
    for payment in late_payments:
        payments_by_date.setdefault(payment.date, []).append(payment)

    cursor = interest_start
    for interval_end in sorted(ends):
        if interval_end < cursor:
            continue
        if state.principal > 0:
            segment = _build_segment(
                pack=pack,
                interest_start=interest_start,
                start=cursor,
                end=interval_end,
                principal=state.principal,
                contractual_rate=contractual_rate,
                rounding=rounding,
                day_count=day_count,
            )
            segments.append(segment)
            state.interest += segment.interest
        for payment in payments_by_date.get(interval_end, []):
            allocations.append(state.allocate(payment, allocation))
        cursor = interval_end + _ONE_DAY


def _build_segment(
    *,
    pack: RulePack,
    interest_start: date,
    start: date,
    end: date,
    principal: Decimal,
    contractual_rate: Decimal | None,
    rounding: RoundingMode,
    day_count: DayCount,
) -> Segment:
    days = (end - start).days + 1
    if contractual_rate is not None:
        annual_rate = contractual_rate
        reference_rate: Decimal | None = None
        margin: Decimal | None = None
        citation = (
            "Contractual rate supplied by the caller (statutory rate "
            "displaced)"
        )
        source_url: str | None = None
    else:
        quote = pack.rate_quote(interest_start, start)
        annual_rate = quote.annual_rate
        reference_rate = quote.reference_rate
        margin = quote.margin
        citation = quote.citation
        source_url = quote.source_url

    if rounding is RoundingMode.GOV_UK:
        denominator = 365
        with localcontext() as ctx:
            ctx.prec = 28
            daily_rate = (principal * annual_rate / denominator).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
        interest = daily_rate * days
    else:
        denominator = (
            year_length(start.year) if day_count is DayCount.ACT_ACT else 365
        )
        daily_rate = None
        with localcontext() as ctx:
            ctx.prec = 28
            interest = (
                principal * annual_rate * days / denominator
            ).quantize(CENT, rounding=ROUND_HALF_UP)

    return Segment(
        start=start,
        end=end,
        days=days,
        principal=principal,
        annual_rate=annual_rate,
        reference_rate=reference_rate,
        margin=margin,
        citation=citation,
        source_url=source_url,
        denominator=denominator,
        daily_rate=daily_rate,
        interest=interest,
    )


def _validate_contractual_rate(rate: Decimal | None) -> Decimal | None:
    if rate is None:
        return None
    value = to_decimal(rate, "contractual_rate")
    if value < 0:
        raise InvalidClaimError(
            f"contractual_rate must not be negative, got {value}."
        )
    return value


def _validate_enums(
    rounding: RoundingMode, allocation: AllocationOrder, day_count: DayCount
) -> None:
    if not isinstance(rounding, RoundingMode):
        raise TypeError(
            f"rounding must be a RoundingMode, not {type(rounding).__name__}."
        )
    if not isinstance(allocation, AllocationOrder):
        raise TypeError(
            f"allocation must be an AllocationOrder, not "
            f"{type(allocation).__name__}."
        )
    if not isinstance(day_count, DayCount):
        raise TypeError(
            f"day_count must be a DayCount, not {type(day_count).__name__}."
        )


def _validate_payments(
    payments: tuple[PartPayment, ...], end_date: date
) -> list[PartPayment]:
    validated: list[PartPayment] = []
    for payment in payments:
        if not isinstance(payment, PartPayment):
            raise TypeError(
                f"payments must contain PartPayment instances, not "
                f"{type(payment).__name__}."
            )
        if payment.date > end_date:
            raise InvalidClaimError(
                f"part-payment dated {payment.date.isoformat()} is "
                f"after the calculation end date "
                f"{end_date.isoformat()}."
            )
        validated.append(payment)
    # Stable sort by date: same-day payments keep caller order.
    validated.sort(key=lambda p: p.date)
    return validated
