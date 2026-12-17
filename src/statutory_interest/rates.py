"""Bundled reference-rate tables and lookups.

Three official series are transcribed here, each row carrying the source it
was taken from. The package makes **no network calls at runtime**: rate
updates ship as data releases (see ``docs/rate-tables.md``).

Coverage policy
---------------
A lookup for a date outside a table's coverage raises
:class:`~statutory_interest.exceptions.RateTableError`. Rates are never
extrapolated into the future, because a statutory-interest figure that
silently assumes tomorrow's central-bank decision is worse than no figure.

Series
------
* Bank of England Bank Rate (the "official dealing rate" for the UK pack).
  Source: Bank of England Bank Rate history.
* ECB main refinancing operations (MRO) fixed rate (the "reference rate"
  for the EU-generic pack, Directive 2011/7/EU art. 2(7)(a)).
  Source: ECB key interest rates, as reproduced in the Deutsche
  Bundesbank's ECB interest-rate table.
* Deutsche Bundesbank *Basiszinssatz* under BGB §247 (the reference rate
  for the DE pack, BGB §288). Published semi-annually for 1 January and
  1 July; every semester in the coverage window has an explicit row,
  including semesters where the rate was unchanged.
  Source: Deutsche Bundesbank, basic rate of interest pursuant to §247 BGB.

All rates are annual percentages expressed as :class:`decimal.Decimal`
fractions of 1 (for example ``Decimal("0.0375")`` means 3.75% per annum).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .exceptions import RateTableError

__all__ = [
    "BOE_BANK_RATE",
    "ECB_MRO_RATE",
    "BUNDESBANK_BASISZINSSATZ",
    "RATE_TABLES_AS_OF",
    "RateRow",
    "RateTable",
    "bank_of_england_rate_on",
    "ecb_mro_rate_on",
    "basiszinssatz_on",
    "uk_reference_rate",
    "eu_semester_reference_rate",
]

#: Date the bundled tables were last checked against their sources.
RATE_TABLES_AS_OF = date(2026, 12, 16)

_BOE_SOURCE = "https://www.bankofengland.co.uk/boeapps/database/Bank-Rate.asp"
_ECB_SOURCE = (
    "https://www.bundesbank.de/resource/blob/626986/"
    "473415bfd7fc9b5875ad378bf85244dd/472B63F073F071307366337C94F8C870/"
    "s510ttezbzinse-data.pdf"
)
_BUNDESBANK_SOURCE = (
    "https://www.bundesbank.de/en/bundesbank/organisation/"
    "gtc-and-legal-basis/basic-rate-of-interest-616708"
)


@dataclass(frozen=True)
class RateRow:
    """One published reference-rate value.

    Attributes:
        effective_from: First date (inclusive) on which ``rate`` is in
            force. For change-event tables (BoE, ECB) this is the date of
            the central-bank change; for the Bundesbank table it is the
            first day of the semester the row belongs to.
        rate: Annual rate as a fraction of 1 (``Decimal("0.0525")`` =
            5.25% per annum).
        source_url: Official publication the row was transcribed from.
    """

    effective_from: date
    rate: Decimal
    source_url: str


@dataclass(frozen=True)
class RateTable:
    """An immutable, date-ordered table of reference rates.

    Attributes:
        name: Human-readable series name, used in audit-trail citations.
        rows: Rows sorted by ``effective_from``, strictly increasing.
        coverage_until: Last date (inclusive) for which a lookup is
            considered covered. For change-event tables this is the
            as-of date of the transcription; for the Bundesbank table it
            is the last day of the final published semester.
    """

    name: str
    rows: tuple[RateRow, ...]
    coverage_until: date

    @property
    def coverage_from(self) -> date:
        """First date covered by the table."""
        return self.rows[0].effective_from

    def rate_on(self, on: date) -> RateRow:
        """Return the row in force on ``on``.

        Args:
            on: The date to look up.

        Returns:
            The latest row whose ``effective_from`` is on or before
            ``on``.

        Raises:
            RateTableError: If ``on`` is before the first row or after
                ``coverage_until``.
        """
        if on < self.coverage_from or on > self.coverage_until:
            raise RateTableError(
                f"{self.name}: no bundled rate covers {on.isoformat()} "
                f"(coverage {self.coverage_from.isoformat()} to "
                f"{self.coverage_until.isoformat()}, tables as of "
                f"{RATE_TABLES_AS_OF.isoformat()}). Update the rate "
                f"tables instead of extrapolating."
            )
        chosen = self.rows[0]
        for row in self.rows:
            if row.effective_from > on:
                break
            chosen = row
        return chosen


def _rows(source: str, entries: list[tuple[str, str]]) -> tuple[RateRow, ...]:
    return tuple(
        RateRow(date.fromisoformat(day), Decimal(rate), source)
        for day, rate in entries
    )


#: Bank of England Bank Rate changes (change-event table).
BOE_BANK_RATE = RateTable(
    name="Bank of England Bank Rate",
    rows=_rows(
        _BOE_SOURCE,
        [
            ("2018-08-02", "0.0075"),
            ("2020-03-11", "0.0025"),
            ("2020-03-19", "0.0010"),
            ("2021-12-16", "0.0025"),
            ("2022-02-03", "0.0050"),
            ("2022-03-17", "0.0075"),
            ("2022-05-05", "0.0100"),
            ("2022-06-16", "0.0125"),
            ("2022-08-04", "0.0175"),
            ("2022-09-22", "0.0225"),
            ("2022-11-03", "0.0300"),
            ("2022-12-15", "0.0350"),
            ("2023-02-02", "0.0400"),
            ("2023-03-23", "0.0425"),
            ("2023-05-11", "0.0450"),
            ("2023-06-22", "0.0500"),
            ("2023-08-03", "0.0525"),
            ("2024-08-01", "0.0500"),
            ("2024-11-07", "0.0475"),
            ("2025-02-06", "0.0450"),
            ("2025-05-08", "0.0425"),
            ("2025-08-07", "0.0400"),
            ("2025-12-18", "0.0375"),
            ("2026-11-05", "0.0400"),
        ],
    ),
    coverage_until=RATE_TABLES_AS_OF,
)

#: ECB main refinancing operations fixed rate changes (change-event table).
ECB_MRO_RATE = RateTable(
    name="ECB main refinancing operations rate",
    rows=_rows(
        _ECB_SOURCE,
        [
            ("2016-03-16", "0.0000"),
            ("2022-07-27", "0.0050"),
            ("2022-09-14", "0.0125"),
            ("2022-11-02", "0.0200"),
            ("2022-12-21", "0.0250"),
            ("2023-02-08", "0.0300"),
            ("2023-03-22", "0.0350"),
            ("2023-05-10", "0.0375"),
            ("2023-06-21", "0.0400"),
            ("2023-08-02", "0.0425"),
            ("2023-09-20", "0.0450"),
            ("2024-06-12", "0.0425"),
            ("2024-09-18", "0.0365"),
            ("2024-10-23", "0.0340"),
            ("2024-12-18", "0.0315"),
            ("2025-02-05", "0.0290"),
            ("2025-03-12", "0.0265"),
            ("2025-04-23", "0.0240"),
            ("2025-06-11", "0.0215"),
            ("2026-06-17", "0.0240"),
            ("2026-09-16", "0.0265"),
        ],
    ),
    coverage_until=RATE_TABLES_AS_OF,
)

#: Bundesbank Basiszinssatz (BGB §247). One explicit row per semester from
#: 2019-H1 to 2026-H2, including unchanged semesters, so gaps are visible.
BUNDESBANK_BASISZINSSATZ = RateTable(
    name="Deutsche Bundesbank Basiszinssatz (BGB §247)",
    rows=_rows(
        _BUNDESBANK_SOURCE,
        [
            ("2019-01-01", "-0.0088"),
            ("2019-07-01", "-0.0088"),
            ("2020-01-01", "-0.0088"),
            ("2020-07-01", "-0.0088"),
            ("2021-01-01", "-0.0088"),
            ("2021-07-01", "-0.0088"),
            ("2022-01-01", "-0.0088"),
            ("2022-07-01", "-0.0088"),
            ("2023-01-01", "0.0162"),
            ("2023-07-01", "0.0312"),
            ("2024-01-01", "0.0362"),
            ("2024-07-01", "0.0337"),
            ("2025-01-01", "0.0227"),
            ("2025-07-01", "0.0127"),
            ("2026-01-01", "0.0127"),
            ("2026-07-01", "0.0152"),
        ],
    ),
    coverage_until=date(2026, 12, 31),
)


def bank_of_england_rate_on(on: date) -> RateRow:
    """Return the Bank of England Bank Rate in force on ``on``."""
    return BOE_BANK_RATE.rate_on(on)


def ecb_mro_rate_on(on: date) -> RateRow:
    """Return the ECB main refinancing operations rate in force on ``on``."""
    return ECB_MRO_RATE.rate_on(on)


def basiszinssatz_on(on: date) -> RateRow:
    """Return the Bundesbank Basiszinssatz (BGB §247) in force on ``on``."""
    return BUNDESBANK_BASISZINSSATZ.rate_on(on)


def uk_reference_date(interest_start: date) -> date:
    """Return the UK reference date for interest starting on a given day.

    Under art. 4 of the Late Payment of Commercial Debts (Rate of
    Interest) (No. 3) Order 2002 (SI 2002/1675), the reference rate is
    the Bank of England official dealing rate in force on 31 December
    (for interest starting between 1 January and 30 June) or on 30 June
    (for interest starting between 1 July and 31 December), in each case
    the reference date immediately before the day interest starts to run.

    Args:
        interest_start: First day statutory interest runs (the day after
            the relevant/due day).

    Returns:
        The applicable 30 June or 31 December reference date.
    """
    if interest_start.month <= 6:
        return date(interest_start.year - 1, 12, 31)
    return date(interest_start.year, 6, 30)


def uk_reference_rate(interest_start: date) -> RateRow:
    """Return the UK reference-rate row for a debt.

    The row returned is the Bank Rate in force on the reference date
    given by :func:`uk_reference_date`. The resulting statutory rate
    (reference + 8 percentage points) is fixed for the life of the debt.
    """
    return bank_of_england_rate_on(uk_reference_date(interest_start))


def eu_semester_start(on: date) -> date:
    """Return the first day of the semester containing ``on``.

    Semesters run 1 January-30 June and 1 July-31 December, matching
    Directive 2011/7/EU art. 3(2).
    """
    if on.month <= 6:
        return date(on.year, 1, 1)
    return date(on.year, 7, 1)


def eu_semester_reference_rate(on: date) -> RateRow:
    """Return the EU reference rate for the semester containing ``on``.

    Directive 2011/7/EU art. 3(2): the applicable reference rate for the
    first semester is the rate in force on 1 January of that year; for
    the second semester, the rate in force on 1 July. The reference rate
    itself is defined in art. 2(7)(a) as the rate applied by the ECB to
    its most recent main refinancing operations.
    """
    return ecb_mro_rate_on(eu_semester_start(on))
