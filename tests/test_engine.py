"""Engine behaviour: validation guards, allocation, API surface."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime
from decimal import Decimal

from statutory_interest import (
    AllocationOrder,
    Claim,
    DayCount,
    InvalidClaimError,
    PartPayment,
    RateTableError,
    RoundingMode,
    calculate,
    format_text,
    get_pack,
)

DUE = date(2026, 3, 1)
END = date(2026, 5, 15)


def uk(**overrides):
    kwargs = {
        "jurisdiction": "uk",
        "principal": Decimal("10000.00"),
        "due_date": DUE,
        "end_date": END,
    }
    kwargs.update(overrides)
    return calculate(**kwargs)


class TestValidation(unittest.TestCase):
    def test_zero_and_negative_principal_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(principal=Decimal("0"))
        with self.assertRaises(InvalidClaimError):
            uk(principal=Decimal("-1.00"))

    def test_float_inputs_rejected(self) -> None:
        with self.assertRaises(TypeError):
            uk(principal=10000.0)
        with self.assertRaises(TypeError):
            PartPayment(DUE, 10.5)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            uk(contractual_rate=0.12)

    def test_sub_cent_money_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(principal=Decimal("100.001"))
        with self.assertRaises(InvalidClaimError):
            PartPayment(DUE, Decimal("1.234"))

    def test_string_and_int_money_accepted(self) -> None:
        result = uk(principal="10000")
        self.assertEqual(result.principal, Decimal("10000.00"))
        result = uk(principal=10000)
        self.assertEqual(result.principal, Decimal("10000.00"))

    def test_unknown_jurisdiction_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(jurisdiction="fr")
        with self.assertRaises(TypeError):
            get_pack(123)  # type: ignore[arg-type]

    def test_jurisdiction_case_insensitive(self) -> None:
        self.assertEqual(uk(jurisdiction="UK").jurisdiction, "uk")

    def test_payment_after_end_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(payments=[PartPayment(date(2026, 5, 16), Decimal("1.00"))])

    def test_non_positive_payment_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            PartPayment(DUE, Decimal("0"))
        with self.assertRaises(InvalidClaimError):
            PartPayment(DUE, Decimal("-5.00"))

    def test_datetime_rejected(self) -> None:
        with self.assertRaises(TypeError):
            uk(due_date=datetime(2026, 3, 1, 12, 0))

    def test_negative_contractual_rate_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(contractual_rate=Decimal("-0.01"))

    def test_unparsable_and_nonfinite_amounts_rejected(self) -> None:
        with self.assertRaises(InvalidClaimError):
            uk(principal="not-a-number")
        with self.assertRaises(InvalidClaimError):
            uk(principal="NaN")
        with self.assertRaises(TypeError):
            uk(principal=[10000])  # type: ignore[arg-type]

    def test_non_partpayment_in_payments_rejected(self) -> None:
        with self.assertRaises(TypeError):
            uk(payments=[(date(2026, 4, 1), Decimal("1.00"))])  # type: ignore[list-item]

    def test_wrong_enum_types_rejected(self) -> None:
        with self.assertRaises(TypeError):
            uk(rounding="exact")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            uk(allocation="interest_first")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            uk(day_count="act/365")  # type: ignore[arg-type]

    def test_rate_beyond_table_coverage_raises(self) -> None:
        # DE accrual into 2027 needs a Basiszinssatz not yet published.
        with self.assertRaises(RateTableError):
            calculate(
                jurisdiction="de",
                principal=Decimal("1000.00"),
                due_date=date(2026, 12, 15),
                end_date=date(2027, 1, 15),
            )
        # UK interest starting in H2 2027 references 30 Jun 2027.
        with self.assertRaises(RateTableError):
            calculate(
                jurisdiction="uk",
                principal=Decimal("1000.00"),
                due_date=date(2027, 7, 1),
                end_date=date(2027, 8, 1),
            )


class TestAllocation(unittest.TestCase):
    def test_interest_first_default_uk(self) -> None:
        result = uk(
            rounding=RoundingMode.EXACT,
            payments=[PartPayment(date(2026, 4, 1), Decimal("4000.00"))],
        )
        (alloc,) = result.allocations
        self.assertEqual(alloc.to_interest, Decimal("99.79"))
        self.assertEqual(alloc.to_compensation, Decimal("100.00"))
        self.assertEqual(alloc.to_principal, Decimal("3800.21"))
        self.assertEqual(alloc.principal_after, Decimal("6199.79"))

    def test_costs_first_default_de(self) -> None:
        result = calculate(
            jurisdiction="de",
            principal=Decimal("10000.00"),
            due_date=date(2026, 1, 1),
            end_date=date(2026, 3, 1),
            payments=[PartPayment(date(2026, 2, 1), Decimal("100.00"))],
        )
        self.assertEqual(result.allocation, AllocationOrder.COSTS_FIRST)
        (alloc,) = result.allocations
        self.assertEqual(alloc.to_compensation, Decimal("40.00"))
        self.assertEqual(alloc.to_interest, Decimal("60.00"))
        self.assertEqual(alloc.to_principal, Decimal("0.00"))

    def test_principal_never_negative(self) -> None:
        result = uk(
            payments=[
                PartPayment(date(2026, 3, 10), Decimal("999999.00")),
            ]
        )
        self.assertEqual(result.principal_outstanding, Decimal("0.00"))
        self.assertGreater(result.overpayment, Decimal("0"))
        self.assertEqual(result.total_due, Decimal("0.00"))

    def test_unsorted_payments_are_sorted(self) -> None:
        result = uk(
            rounding=RoundingMode.EXACT,
            payments=[
                PartPayment(date(2026, 5, 1), Decimal("1000.00")),
                PartPayment(date(2026, 4, 1), Decimal("1000.00")),
            ],
        )
        self.assertEqual(
            [a.date for a in result.allocations],
            [date(2026, 4, 1), date(2026, 5, 1)],
        )


class TestApiSurface(unittest.TestCase):
    def test_claim_bundle(self) -> None:
        claim = Claim(
            jurisdiction="de",
            principal=Decimal("10000.00"),
            due_date=date(2026, 6, 11),
            end_date=date(2026, 9, 15),
        )
        result = claim.calculate()
        self.assertEqual(result.interest, Decimal("275.39"))
        self.assertEqual(result.currency, "EUR")

    def test_defaults_per_pack(self) -> None:
        self.assertEqual(uk().rounding, RoundingMode.GOV_UK)
        eu = calculate(
            jurisdiction="eu",
            principal=Decimal("1000.00"),
            due_date=date(2026, 8, 1),
            end_date=date(2026, 8, 31),
        )
        self.assertEqual(eu.rounding, RoundingMode.EXACT)
        self.assertEqual(eu.day_count, DayCount.ACT_365)
        de = calculate(
            jurisdiction="de",
            principal=Decimal("1000.00"),
            due_date=date(2026, 8, 1),
            end_date=date(2026, 8, 31),
        )
        self.assertEqual(de.day_count, DayCount.ACT_ACT)

    def test_json_round_trip(self) -> None:
        result = uk(payments=[PartPayment(date(2026, 4, 1), Decimal("4000.00"))])
        payload = json.loads(result.to_json())
        self.assertEqual(payload["interest"], "187.82")
        self.assertEqual(payload["audit_trail"][0]["annual_rate"], "0.1175")
        self.assertEqual(payload["allocations"][0]["to_principal"], "3800.18")
        self.assertTrue(payload["notes"])

    def test_text_format_contains_audit_trail(self) -> None:
        text = format_text(uk())
        self.assertIn("TOTAL DUE", text)
        self.assertIn("SI 2002/1675", text)
        self.assertIn("not legal advice", text)

    def test_text_format_with_payments_and_overpayment(self) -> None:
        text = format_text(
            uk(
                payments=[
                    PartPayment(date(2026, 4, 1), Decimal("4000.00")),
                    PartPayment(date(2026, 5, 1), Decimal("99999.00")),
                ]
            )
        )
        self.assertIn("Part-payments:", text)
        self.assertIn("principal after:", text)
        self.assertIn("Overpayment:", text)

    def test_text_format_no_accrual(self) -> None:
        text = format_text(uk(end_date=DUE))
        self.assertIn("(no accrual", text)

    def test_segment_citations_present(self) -> None:
        for code, fragment in [
            ("uk", "SI 2002/1675"),
            ("eu", "2011/7/EU"),
            ("de", "§288(2)"),
        ]:
            result = calculate(
                jurisdiction=code,
                principal=Decimal("1000.00"),
                due_date=date(2026, 3, 1),
                end_date=date(2026, 4, 1),
            )
            self.assertTrue(result.audit_trail)
            for segment in result.audit_trail:
                self.assertIn(fragment, segment.citation)
                self.assertIsNotNone(segment.source_url)

    def test_compensation_bands(self) -> None:
        pack = get_pack("uk")
        self.assertEqual(pack.fixed_compensation(Decimal("999.99")), Decimal("40.00"))
        self.assertEqual(pack.fixed_compensation(Decimal("1000.00")), Decimal("70.00"))
        self.assertEqual(pack.fixed_compensation(Decimal("9999.99")), Decimal("70.00"))
        self.assertEqual(pack.fixed_compensation(Decimal("10000.00")), Decimal("100.00"))
        self.assertEqual(get_pack("eu").fixed_compensation(Decimal("1.00")), Decimal("40.00"))
        self.assertEqual(get_pack("de").fixed_compensation(Decimal("1.00")), Decimal("40.00"))


if __name__ == "__main__":
    unittest.main()
