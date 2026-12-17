"""Public data model: inputs, audit-trail entries, and results.

Money is always :class:`decimal.Decimal` quantized to whole cents.
``float`` inputs are rejected throughout the package: a binary float
cannot represent most cent values exactly, and silently accepting one
would undermine the audit trail this library exists to produce.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum

from .exceptions import InvalidClaimError

__all__ = [
    "CENT",
    "AllocationOrder",
    "Claim",
    "ClaimResult",
    "DayCount",
    "PartPayment",
    "PaymentAllocation",
    "RoundingMode",
    "Segment",
    "to_decimal",
    "to_money",
]

CENT = Decimal("0.01")


class RoundingMode(str, Enum):
    """How segment interest is rounded to cents.

    ``EXACT``
        Segment interest is ``principal * rate * days / denominator``
        computed exactly, then rounded half-up to cents **per segment**,
        so the audit trail always sums to the reported total. This is
        also the per-segment rounding used in German practice.

    ``GOV_UK``
        The gov.uk worked-example method: the daily rate
        ``principal * rate / 365`` is first rounded half-up to the
        nearest penny, then multiplied by the number of days. The
        denominator is always 365 in this mode. This reproduces the
        gov.uk example (£1,000 at 8.5% for 50 days = £11.50, where the
        exact method gives £11.64) and is the UK pack's default.
    """

    EXACT = "exact"
    GOV_UK = "gov_uk"


class DayCount(str, Enum):
    """Day-count convention for the interest denominator.

    ``ACT_365``
        Actual calendar days over a fixed 365-day year (the English
        method; gov.uk divides by 365 even in leap years).

    ``ACT_ACT``
        Actual calendar days over the actual year length: 365, or 366
        for days falling in a leap year. German default-interest
        practice is day-exact in this sense (BGB §§187-188 period
        computation), so this is the DE pack's default. Segments are
        split at year boundaries so each segment has one denominator.
    """

    ACT_365 = "act/365"
    ACT_ACT = "act/act"


class AllocationOrder(str, Enum):
    """Order in which a part-payment is applied to the amounts owed.

    Appropriation of payments ultimately depends on the debtor's
    direction, the contract, and the applicable law; the order is a
    modelling choice the caller must match to their facts. The audit
    trail records exactly how every payment was applied.

    ``INTEREST_FIRST``
        Accrued interest, then fixed compensation, then principal.
        The usual presumption for a single interest-bearing debt where
        neither party has appropriated the payment.

    ``PRINCIPAL_FIRST``
        Principal, then accrued interest, then fixed compensation.

    ``COSTS_FIRST``
        Fixed compensation (recovery costs), then interest, then
        principal — the statutory order of BGB §367(1) (costs,
        interest, principal) applied where the debtor has not directed
        otherwise. This is the DE pack's default.
    """

    INTEREST_FIRST = "interest_first"
    PRINCIPAL_FIRST = "principal_first"
    COSTS_FIRST = "costs_first"


def to_decimal(value: Decimal | int | str, field_name: str) -> Decimal:
    """Coerce ``value`` to :class:`Decimal`, rejecting inexact types.

    Args:
        value: A ``Decimal``, ``int``, or decimal string.
        field_name: Name used in error messages.

    Raises:
        TypeError: If ``value`` is a ``float`` or ``bool``.
        InvalidClaimError: If a string cannot be parsed as a finite
            decimal.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(
            f"{field_name} must be a Decimal, int, or str, not "
            f"{type(value).__name__}; floats cannot represent cents "
            f"exactly — pass Decimal({value!r}) via a string instead, "
            f"e.g. Decimal('{value}')."
        )
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation as exc:
            raise InvalidClaimError(
                f"{field_name} is not a valid decimal number: {value!r}"
            ) from exc
    else:
        raise TypeError(
            f"{field_name} must be a Decimal, int, or str, not "
            f"{type(value).__name__}."
        )
    if not result.is_finite():
        raise InvalidClaimError(f"{field_name} must be finite, got {value!r}.")
    return result


def to_money(value: Decimal | int | str, field_name: str) -> Decimal:
    """Coerce ``value`` to a cent-exact money amount.

    Raises:
        InvalidClaimError: If the value has sub-cent precision.
    """
    amount = to_decimal(value, field_name)
    quantized = amount.quantize(CENT)
    if quantized != amount:
        raise InvalidClaimError(
            f"{field_name} must be exact to the cent, got {amount}."
        )
    return quantized


def require_date(value: date, field_name: str) -> date:
    """Validate that ``value`` is a plain :class:`datetime.date`.

    ``datetime`` instances are rejected: interest accrues by calendar
    day, and a timestamp would smuggle in a time-of-day the calculation
    does not model.
    """
    if isinstance(value, datetime) or not isinstance(value, date):
        raise TypeError(
            f"{field_name} must be a datetime.date, not "
            f"{type(value).__name__}."
        )
    return value


@dataclass(frozen=True)
class PartPayment:
    """A single part-payment toward the debt.

    Attributes:
        date: Date the payment is received. Interest accrues on the
            pre-payment principal through this date inclusive; the
            payment is then allocated, and any reduced principal
            accrues from the following day. Payments dated on or before
            the due date reduce the principal before interest starts.
        amount: Payment amount, exact to the cent, greater than zero.
    """

    date: date
    amount: Decimal

    def __post_init__(self) -> None:
        require_date(self.date, "payment date")
        amount = to_money(self.amount, "payment amount")
        if amount <= 0:
            raise InvalidClaimError(
                f"payment amount must be greater than zero, got {amount}."
            )
        object.__setattr__(self, "amount", amount)


@dataclass(frozen=True)
class Segment:
    """One accrual segment of the audit trail.

    A segment is a maximal run of consecutive days sharing one
    principal basis, one annual rate, and one day-count denominator.
    Segments split at part-payment dates, at statutory rate-change
    boundaries, and (under ``act/act``) at year boundaries.

    Attributes:
        start: First accrual day (inclusive).
        end: Last accrual day (inclusive).
        days: Number of accrual days, ``(end - start).days + 1``.
        principal: Principal basis accruing during the segment.
        annual_rate: Annual rate applied, as a fraction of 1.
        reference_rate: Statutory reference rate component, or ``None``
            when a contractual rate displaced the statutory rate.
        margin: Statutory margin over the reference rate (for example
            ``Decimal("0.08")``), or ``None`` for a contractual rate.
        citation: Legal citation for the rate applied.
        source_url: Official source of the reference rate, if any.
        denominator: Day-count denominator used (365 or 366).
        daily_rate: Penny-rounded daily rate under the ``gov_uk``
            rounding mode; ``None`` under ``exact`` rounding.
        interest: Interest accrued in this segment, exact to the cent.
    """

    start: date
    end: date
    days: int
    principal: Decimal
    annual_rate: Decimal
    reference_rate: Decimal | None
    margin: Decimal | None
    citation: str
    source_url: str | None
    denominator: int
    daily_rate: Decimal | None
    interest: Decimal

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable dict (money/rates as strings)."""
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "days": self.days,
            "principal": str(self.principal),
            "annual_rate": str(self.annual_rate),
            "reference_rate": (
                str(self.reference_rate) if self.reference_rate is not None else None
            ),
            "margin": str(self.margin) if self.margin is not None else None,
            "citation": self.citation,
            "source_url": self.source_url,
            "denominator": self.denominator,
            "daily_rate": (
                str(self.daily_rate) if self.daily_rate is not None else None
            ),
            "interest": str(self.interest),
        }


@dataclass(frozen=True)
class PaymentAllocation:
    """How one part-payment was applied, with balances after it.

    Attributes:
        date: Payment date.
        amount: Payment amount.
        to_compensation: Part applied to fixed compensation.
        to_interest: Part applied to accrued interest.
        to_principal: Part applied to principal.
        overpayment: Part exceeding everything owed at that date.
        principal_after: Principal outstanding after the payment.
        interest_after: Unpaid accrued interest after the payment.
        compensation_after: Unpaid fixed compensation after the payment.
    """

    date: date
    amount: Decimal
    to_compensation: Decimal
    to_interest: Decimal
    to_principal: Decimal
    overpayment: Decimal
    principal_after: Decimal
    interest_after: Decimal
    compensation_after: Decimal

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable dict (money as strings)."""
        return {
            "date": self.date.isoformat(),
            "amount": str(self.amount),
            "to_compensation": str(self.to_compensation),
            "to_interest": str(self.to_interest),
            "to_principal": str(self.to_principal),
            "overpayment": str(self.overpayment),
            "principal_after": str(self.principal_after),
            "interest_after": str(self.interest_after),
            "compensation_after": str(self.compensation_after),
        }


@dataclass(frozen=True)
class Claim:
    """Inputs for one statutory-interest calculation.

    Attributes:
        jurisdiction: Rule-pack code: ``"uk"``, ``"eu"``, or ``"de"``.
        principal: Original debt (invoice amount incl. VAT where the
            applicable law so provides), exact to the cent, > 0.
        due_date: Last day payment is timely (the UK "relevant day",
            the contractual payment date under Directive 2011/7/EU
            art. 3(3)(a), or the German *Fälligkeit* from which default
            is measured). Interest accrues from the following day.
            Deriving this date from payment terms, delivery, or invoice
            receipt is the caller's responsibility.
        end_date: Last accrual day (inclusive): the payment date for a
            settled debt, or the "as of" date for a running claim.
            Interest accrues for every calendar day ``d`` with
            ``due_date < d <= end_date`` on the principal then
            outstanding.
        payments: Part-payments, in any order; each must be dated on
            or before ``end_date``.
        contractual_rate: Optional contractual annual rate (fraction
            of 1) displacing the statutory rate. Fixed compensation is
            still added unless ``include_fixed_compensation`` is false;
            whether a contract rate displaces statutory compensation
            is a legal question the caller must settle.
        rounding: Rounding mode; ``None`` selects the pack default
            (``gov_uk`` for UK, ``exact`` for EU/DE).
        allocation: Part-payment allocation order; ``None`` selects
            the pack default (``costs_first`` for DE per BGB §367(1),
            ``interest_first`` for UK/EU).
        day_count: Day-count convention; ``None`` selects the pack
            default (``act/365`` for UK/EU, ``act/act`` for DE). The
            ``gov_uk`` rounding mode always divides by 365.
        include_fixed_compensation: Whether statutory fixed
            compensation crystallizes when interest starts to run.
    """

    jurisdiction: str
    principal: Decimal
    due_date: date
    end_date: date
    payments: tuple[PartPayment, ...] = ()
    contractual_rate: Decimal | None = None
    rounding: RoundingMode | None = None
    allocation: AllocationOrder | None = None
    day_count: DayCount | None = None
    include_fixed_compensation: bool = True

    def calculate(self) -> "ClaimResult":
        """Run the calculation and return the result with audit trail."""
        from .engine import calculate_claim

        return calculate_claim(self)


@dataclass(frozen=True)
class ClaimResult:
    """Result of a calculation, including the full audit trail.

    All money fields are exact to the cent. ``interest`` and
    ``fixed_compensation`` are gross accrued/crystallized totals;
    the ``*_paid`` / ``*_outstanding`` fields split them after
    part-payment allocation. ``total_due`` is what remains owed at
    ``end_date``: outstanding principal + unpaid interest + unpaid
    fixed compensation.
    """

    jurisdiction: str
    currency: str
    principal: Decimal
    due_date: date
    interest_start: date
    end_date: date
    days_late: int
    interest: Decimal
    fixed_compensation: Decimal
    interest_paid: Decimal
    compensation_paid: Decimal
    principal_paid: Decimal
    interest_outstanding: Decimal
    compensation_outstanding: Decimal
    principal_outstanding: Decimal
    total_paid: Decimal
    overpayment: Decimal
    total_due: Decimal
    rounding: RoundingMode
    allocation: AllocationOrder
    day_count: DayCount
    audit_trail: tuple[Segment, ...] = field(default_factory=tuple)
    allocations: tuple[PaymentAllocation, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable dict (money/rates as strings)."""
        return {
            "jurisdiction": self.jurisdiction,
            "currency": self.currency,
            "principal": str(self.principal),
            "due_date": self.due_date.isoformat(),
            "interest_start": self.interest_start.isoformat(),
            "end_date": self.end_date.isoformat(),
            "days_late": self.days_late,
            "interest": str(self.interest),
            "fixed_compensation": str(self.fixed_compensation),
            "interest_paid": str(self.interest_paid),
            "compensation_paid": str(self.compensation_paid),
            "principal_paid": str(self.principal_paid),
            "interest_outstanding": str(self.interest_outstanding),
            "compensation_outstanding": str(self.compensation_outstanding),
            "principal_outstanding": str(self.principal_outstanding),
            "total_paid": str(self.total_paid),
            "overpayment": str(self.overpayment),
            "total_due": str(self.total_due),
            "rounding": self.rounding.value,
            "allocation": self.allocation.value,
            "day_count": self.day_count.value,
            "audit_trail": [segment.to_dict() for segment in self.audit_trail],
            "allocations": [alloc.to_dict() for alloc in self.allocations],
            "notes": list(self.notes),
        }

    def to_json(self, *, indent: int | None = 2) -> str:
        """Return the result as a JSON string."""
        return json.dumps(self.to_dict(), indent=indent)
