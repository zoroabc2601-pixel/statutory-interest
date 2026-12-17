"""Rate-table integrity and reference-rate selection tests."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from statutory_interest.exceptions import RateTableError
from statutory_interest.rates import (
    BOE_BANK_RATE,
    BUNDESBANK_BASISZINSSATZ,
    ECB_MRO_RATE,
    RateTable,
    basiszinssatz_on,
    eu_semester_reference_rate,
    uk_reference_date,
    uk_reference_rate,
)

ALL_TABLES: tuple[RateTable, ...] = (
    BOE_BANK_RATE,
    ECB_MRO_RATE,
    BUNDESBANK_BASISZINSSATZ,
)


class TestTableIntegrity(unittest.TestCase):
    def test_rows_sorted_unique_and_sourced(self) -> None:
        for table in ALL_TABLES:
            with self.subTest(table=table.name):
                dates = [row.effective_from for row in table.rows]
                self.assertEqual(dates, sorted(dates))
                self.assertEqual(len(dates), len(set(dates)))
                for row in table.rows:
                    self.assertTrue(row.source_url.startswith("https://"))
                    self.assertIsInstance(row.rate, Decimal)
                self.assertLessEqual(dates[-1], table.coverage_until)

    def test_bundesbank_semesters_have_no_gaps(self) -> None:
        # One explicit row per semester: consecutive rows are exactly
        # six months apart (1 Jan -> 1 Jul -> 1 Jan ...).
        rows = BUNDESBANK_BASISZINSSATZ.rows
        for previous, current in zip(rows, rows[1:]):
            expected_month = 7 if previous.effective_from.month == 1 else 1
            expected_year = (
                previous.effective_from.year
                if previous.effective_from.month == 1
                else previous.effective_from.year + 1
            )
            self.assertEqual(current.effective_from.month, expected_month)
            self.assertEqual(current.effective_from.year, expected_year)
            self.assertEqual(current.effective_from.day, 1)
        self.assertEqual(BUNDESBANK_BASISZINSSATZ.coverage_until, date(2026, 12, 31))

    def test_known_official_values(self) -> None:
        # Spot-checks against the official publications (2026-12-02).
        self.assertEqual(
            BOE_BANK_RATE.rate_on(date(2025, 12, 31)).rate, Decimal("0.0375")
        )
        self.assertEqual(
            BOE_BANK_RATE.rate_on(date(2026, 11, 5)).rate, Decimal("0.0400")
        )
        self.assertEqual(
            ECB_MRO_RATE.rate_on(date(2026, 7, 1)).rate, Decimal("0.0240")
        )
        self.assertEqual(
            basiszinssatz_on(date(2026, 7, 1)).rate, Decimal("0.0152")
        )
        self.assertEqual(
            basiszinssatz_on(date(2022, 6, 30)).rate, Decimal("-0.0088")
        )

    def test_coverage_extends_to_2026_12_16_primary_check(self) -> None:
        # Re-verified 2026-12-17 against primary sources, for rates in
        # force through 2026-12-16 (the 2026-12-17 BoE/ECB decisions had
        # not been published at check time, so coverage stops the day
        # before rather than assuming them):
        # - Bank of England: Bank Rate raised to 4% on 2026-11-05, next
        #   decision 2026-12-17 (bankofengland.co.uk MPC summary and
        #   "current interest rate" explainer).
        # - ECB: MRO rate raised to 2.65% effective 2026-09-16 and held
        #   2026-10-29 (ecb.europa.eu monetary policy decisions).
        # - Bundesbank: Basiszinssatz 1.52% from 2026-07-01
        #   (bundesbank.de press release 2026-06-30).
        # - GOV.UK late-commercial-payments guidance: 8% + base rate,
        #   fixed sums GBP 40/70/100 (unchanged).
        self.assertEqual(
            BOE_BANK_RATE.rate_on(date(2026, 12, 16)).rate, Decimal("0.0400")
        )
        self.assertEqual(
            ECB_MRO_RATE.rate_on(date(2026, 12, 16)).rate, Decimal("0.0265")
        )
        self.assertEqual(
            basiszinssatz_on(date(2026, 12, 16)).rate, Decimal("0.0152")
        )
        # Semester/reference selections for late-2026 debts are unchanged
        # by the autumn rises: UK references 2026-06-30, EU 2026-07-01.
        self.assertEqual(
            uk_reference_rate(date(2026, 12, 16)).rate, Decimal("0.0375")
        )
        self.assertEqual(
            eu_semester_reference_rate(date(2026, 12, 16)).rate,
            Decimal("0.0240"),
        )

    def test_lookup_outside_coverage_raises(self) -> None:
        with self.assertRaises(RateTableError):
            BOE_BANK_RATE.rate_on(date(2018, 8, 1))  # before first row
        with self.assertRaises(RateTableError):
            BOE_BANK_RATE.rate_on(date(2027, 6, 30))  # beyond as-of coverage
        with self.assertRaises(RateTableError):
            BUNDESBANK_BASISZINSSATZ.rate_on(date(2027, 1, 1))
        with self.assertRaises(RateTableError):
            ECB_MRO_RATE.rate_on(date(2027, 1, 1))


class TestReferenceSelection(unittest.TestCase):
    def test_uk_reference_dates(self) -> None:
        # SI 2002/1675 art. 4 boundaries.
        self.assertEqual(uk_reference_date(date(2026, 1, 1)), date(2025, 12, 31))
        self.assertEqual(uk_reference_date(date(2026, 6, 30)), date(2025, 12, 31))
        self.assertEqual(uk_reference_date(date(2026, 7, 1)), date(2026, 6, 30))
        self.assertEqual(uk_reference_date(date(2026, 12, 31)), date(2026, 6, 30))

    def test_uk_reference_rate_uses_reference_date_not_start_date(self) -> None:
        # BoE rose on 2026-11-05, but a debt starting 2026-12-01 still
        # references 30 Jun 2026 (3.75%).
        row = uk_reference_rate(date(2026, 12, 1))
        self.assertEqual(row.rate, Decimal("0.0375"))

    def test_eu_semester_reference(self) -> None:
        # Directive 2011/7/EU art. 3(2): rate in force on 1 Jan / 1 Jul.
        self.assertEqual(
            eu_semester_reference_rate(date(2023, 6, 30)).rate, Decimal("0.0250")
        )
        self.assertEqual(
            eu_semester_reference_rate(date(2023, 7, 1)).rate, Decimal("0.0400")
        )
        # A mid-semester ECB change does not alter the semester rate.
        self.assertEqual(
            eu_semester_reference_rate(date(2022, 8, 15)).rate, Decimal("0.0000")
        )


if __name__ == "__main__":
    unittest.main()
