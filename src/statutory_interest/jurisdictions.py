"""Jurisdiction rule packs: UK, EU-generic, and DE.

Each pack encodes, for one legal regime, the statutory margin over its
reference rate, how the reference rate is selected over time, the fixed
compensation rule, and the default rounding / day-count / allocation
choices. Every rule cites its legal source; the citations are carried
into the audit trail so a reader can check each segment against the
statute.

Regimes
-------
UK
    Late Payment of Commercial Debts (Interest) Act 1998. Statutory
    interest is simple interest at 8 percentage points over the Bank of
    England official dealing rate, fixed by reference to the rate in
    force on the 30 June / 31 December immediately before interest
    starts to run (Rate of Interest (No. 3) Order 2002, SI 2002/1675,
    art. 4, made under s.6 of the Act; interest runs from the day after
    the relevant day, s.4). Fixed compensation under s.5A(2): £40 for
    a debt under £1,000, £70 for £1,000 to under £10,000, £100 for
    £10,000 or more, once per late payment. Business-to-business
    contracts for goods/services only; the Act does not cover consumer
    debts, and a contractual interest clause that is a "substantial
    remedy" (s.8) displaces the statutory regime — both are scope
    questions for the caller.

EU (generic)
    Directive 2011/7/EU on combating late payment in commercial
    transactions, at Directive-minimum level. Statutory interest is
    simple interest at the reference rate plus at least 8 percentage
    points (art. 2(6)); the reference rate for euro-area states is the
    ECB main refinancing operations rate (art. 2(7)(a)); the rate in
    force on 1 January applies to the first semester and the rate in
    force on 1 July to the second (art. 3(2)); interest runs from the
    day following the contractual payment date (art. 3(3)(a)); fixed
    compensation is a minimum of €40 per late payment (art. 6(1)),
    plus reasonable recovery costs above that (art. 6(3), not
    modelled). Member states transpose the Directive into national
    law and several set higher rates or sums (Germany, for example,
    uses +9pp — see the DE pack), so this pack is the Directive floor,
    not a substitute for the applicable national rule.

DE
    Bürgerliches Gesetzbuch (BGB) §§286-288, 247. Default interest on
    a remuneration claim (*Entgeltforderung*) where no consumer is a
    party: Basiszinssatz (§247, published semi-annually by the
    Deutsche Bundesbank) plus 9 percentage points (§288(2)). Fixed
    compensation of €40 against a non-consumer debtor (§288(5)); the
    €40 is credited against damages for legal-pursuit costs where
    those costs are claimed. Interest on interest is excluded (§289),
    matching this library's simple-interest model. Default itself
    (*Verzug*, §286) — reminder, calendar-determinable due date, or
    the 30-day rule — is a scope question: this pack assumes default
    begins the day after the supplied due date, as under §286(2) no. 1
    (performance time determinable by calendar). Part-payment
    allocation defaults to the §367(1) order (costs, interest,
    principal) where the debtor has not directed otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .exceptions import InvalidClaimError
from .models import AllocationOrder, DayCount, RoundingMode
from .rates import (
    basiszinssatz_on,
    eu_semester_reference_rate,
    eu_semester_start,
    uk_reference_date,
    uk_reference_rate,
)

__all__ = ["JURISDICTIONS", "RateQuote", "RulePack", "get_pack"]


def _pct(rate: Decimal) -> str:
    """Format a rate fraction as a percentage string, e.g. ``11.75%``."""
    return f"{(rate * 100).normalize():f}%"


@dataclass(frozen=True)
class RateQuote:
    """The statutory rate applicable to one accrual segment.

    Attributes:
        annual_rate: Reference rate plus statutory margin.
        reference_rate: The reference-rate component.
        margin: The statutory margin component.
        citation: Legal citation explaining the rate.
        source_url: Official source of the reference rate.
        next_boundary: First date after the quoted segment start on
            which the statutory rate may change, or ``None`` if the
            rate is fixed for the life of the debt.
    """

    annual_rate: Decimal
    reference_rate: Decimal
    margin: Decimal
    citation: str
    source_url: str | None
    next_boundary: date | None


@dataclass(frozen=True)
class RulePack:
    """Statutory rules for one jurisdiction.

    Attributes:
        code: Short code used in the API (``"uk"``, ``"eu"``, ``"de"``).
        name: Full regime name.
        currency: ISO currency of the regime's fixed sums.
        margin: Statutory margin over the reference rate.
        default_rounding: Rounding mode used when the caller does not
            choose one.
        default_day_count: Day-count used when the caller does not
            choose one.
        default_allocation: Allocation order used when the caller
            does not choose one.
    """

    code: str
    name: str
    currency: str
    margin: Decimal
    default_rounding: RoundingMode
    default_day_count: DayCount
    default_allocation: AllocationOrder

    def rate_quote(self, interest_start: date, segment_start: date) -> RateQuote:
        """Return the statutory rate for a segment starting on a date.

        Args:
            interest_start: First day interest runs for the debt
                (decisive for the UK's fixed reference rate).
            segment_start: First day of the accrual segment.

        Returns:
            The rate quote, including the next date on which the rate
            may change (``None`` when fixed for the debt's life).
        """
        if self.code == "uk":
            row = uk_reference_rate(interest_start)
            ref_date = uk_reference_date(interest_start)
            return RateQuote(
                annual_rate=row.rate + self.margin,
                reference_rate=row.rate,
                margin=self.margin,
                citation=(
                    f"Bank Rate {_pct(row.rate)} in force on "
                    f"{ref_date.isoformat()} + 8pp = "
                    f"{_pct(row.rate + self.margin)} p.a. — Late Payment "
                    f"of Commercial Debts (Rate of Interest) (No. 3) "
                    f"Order 2002 (SI 2002/1675), art. 4; rate fixed for "
                    f"the life of the debt"
                ),
                source_url=row.source_url,
                next_boundary=None,
            )
        if self.code == "eu":
            row = eu_semester_reference_rate(segment_start)
            semester = eu_semester_start(segment_start)
            next_boundary = (
                date(semester.year, 7, 1)
                if semester.month == 1
                else date(semester.year + 1, 1, 1)
            )
            return RateQuote(
                annual_rate=row.rate + self.margin,
                reference_rate=row.rate,
                margin=self.margin,
                citation=(
                    f"ECB main refinancing rate {_pct(row.rate)} in "
                    f"force on {semester.isoformat()} + 8pp = "
                    f"{_pct(row.rate + self.margin)} p.a. — Directive "
                    f"2011/7/EU arts. 2(6)-(7), 3(2)"
                ),
                source_url=row.source_url,
                next_boundary=next_boundary,
            )
        if self.code == "de":
            row = basiszinssatz_on(segment_start)
            next_boundary = (
                date(segment_start.year, 7, 1)
                if segment_start.month <= 6
                else date(segment_start.year + 1, 1, 1)
            )
            return RateQuote(
                annual_rate=row.rate + self.margin,
                reference_rate=row.rate,
                margin=self.margin,
                citation=(
                    f"Basiszinssatz {_pct(row.rate)} (BGB §247, from "
                    f"{row.effective_from.isoformat()}) + 9pp = "
                    f"{_pct(row.rate + self.margin)} p.a. — BGB §288(2)"
                ),
                source_url=row.source_url,
                next_boundary=next_boundary,
            )
        raise AssertionError(f"unhandled jurisdiction code: {self.code!r}")

    def fixed_compensation(self, principal: Decimal) -> Decimal:
        """Return the statutory fixed compensation for a debt.

        Args:
            principal: Original debt amount. The UK bands in s.5A(2)
                are applied to the amount of the debt (the invoice
                amount); part-payments do not re-band the compensation.

        Returns:
            The fixed sum: UK £40/£70/£100 by band (s.5A(2)); EU €40
            minimum (Directive 2011/7/EU art. 6(1)); DE €40
            (BGB §288(5)).
        """
        if self.code == "uk":
            if principal < Decimal("1000"):
                return Decimal("40.00")
            if principal < Decimal("10000"):
                return Decimal("70.00")
            return Decimal("100.00")
        return Decimal("40.00")

    def compensation_citation(self, principal: Decimal) -> str:
        """Return the legal citation for the fixed compensation."""
        if self.code == "uk":
            amount = self.fixed_compensation(principal)
            return (
                f"Fixed sum £{amount:.0f} for a debt of "
                f"£{principal:,.2f} — Late Payment of Commercial "
                f"Debts (Interest) Act 1998, s.5A(2)"
            )
        if self.code == "eu":
            return (
                "Fixed sum €40 (Directive minimum) — Directive "
                "2011/7/EU art. 6(1); national transpositions may "
                "set a higher sum"
            )
        return (
            "Pauschale €40 against a non-consumer debtor — BGB "
            "§288(5); credited against legal-pursuit damages where "
            "those are claimed"
        )


UK_PACK = RulePack(
    code="uk",
    name="United Kingdom — Late Payment of Commercial Debts (Interest) Act 1998",
    currency="GBP",
    margin=Decimal("0.08"),
    default_rounding=RoundingMode.GOV_UK,
    default_day_count=DayCount.ACT_365,
    default_allocation=AllocationOrder.INTEREST_FIRST,
)

EU_PACK = RulePack(
    code="eu",
    name="European Union (generic) — Directive 2011/7/EU minimum",
    currency="EUR",
    margin=Decimal("0.08"),
    default_rounding=RoundingMode.EXACT,
    default_day_count=DayCount.ACT_365,
    default_allocation=AllocationOrder.INTEREST_FIRST,
)

DE_PACK = RulePack(
    code="de",
    name="Germany — BGB §§247, 286-288",
    currency="EUR",
    margin=Decimal("0.09"),
    default_rounding=RoundingMode.EXACT,
    default_day_count=DayCount.ACT_ACT,
    default_allocation=AllocationOrder.COSTS_FIRST,
)

JURISDICTIONS: dict[str, RulePack] = {
    pack.code: pack for pack in (UK_PACK, EU_PACK, DE_PACK)
}


def get_pack(code: str) -> RulePack:
    """Return the rule pack for ``code`` (case-insensitive).

    Raises:
        InvalidClaimError: If the code is not a supported jurisdiction.
        TypeError: If ``code`` is not a string.
    """
    if not isinstance(code, str):
        raise TypeError(
            f"jurisdiction must be a str, not {type(code).__name__}."
        )
    try:
        return JURISDICTIONS[code.strip().lower()]
    except KeyError:
        supported = ", ".join(sorted(JURISDICTIONS))
        raise InvalidClaimError(
            f"unsupported jurisdiction {code!r}; supported: {supported}."
        ) from None


def semester_boundaries_between(start: date, end: date) -> list[date]:
    """Return 1 January / 1 July boundaries strictly inside a range.

    Used to split accrual segments where a floating statutory rate or
    an ``act/act`` denominator may change. A boundary ``b`` is
    returned when ``start < b <= end``.
    """
    boundaries: list[date] = []
    year = start.year
    while year <= end.year:
        for candidate in (date(year, 1, 1), date(year, 7, 1)):
            if start < candidate <= end:
                boundaries.append(candidate)
        year += 1
    return boundaries


def year_boundaries_between(start: date, end: date) -> list[date]:
    """Return 1 January boundaries strictly inside ``(start, end]``."""
    return [
        date(year, 1, 1)
        for year in range(start.year, end.year + 1)
        if start < date(year, 1, 1) <= end
    ]


def is_leap_year(year: int) -> bool:
    """Return True if ``year`` is a leap year (proleptic Gregorian)."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def year_length(year: int) -> int:
    """Return 366 for leap years, else 365."""
    return 366 if is_leap_year(year) else 365


ONE_DAY = timedelta(days=1)
