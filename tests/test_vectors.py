"""Conformance-vector tests.

Every case in ``vectors.json`` pins the full money outcome (interest,
fixed compensation, outstanding splits, overpayment) plus the audit
trail's segmentation (days and annual rate per segment). Expected
values were hand-derived from the cited statutes — segment rates and
boundaries chosen manually from the official rate tables — and
cross-checked with an independent generator; two anchors reproduce
external worked examples (gov.uk; a German §288 calculator).
"""

from __future__ import annotations

import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from statutory_interest import (
    AllocationOrder,
    DayCount,
    PartPayment,
    RoundingMode,
    calculate,
)

VECTORS_PATH = Path(__file__).with_name("vectors.json")


def load_vectors() -> list[dict]:
    with VECTORS_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)["vectors"]


def run_vector(vector: dict):
    spec = vector["input"]
    payments = [
        PartPayment(date.fromisoformat(p["date"]), Decimal(p["amount"]))
        for p in spec.get("payments", [])
    ]
    return calculate(
        jurisdiction=spec["jurisdiction"],
        principal=Decimal(spec["principal"]),
        due_date=date.fromisoformat(spec["due_date"]),
        end_date=date.fromisoformat(spec["end_date"]),
        payments=payments,
        contractual_rate=(
            Decimal(spec["contractual_rate"])
            if spec.get("contractual_rate") is not None
            else None
        ),
        rounding=(
            RoundingMode(spec["rounding"]) if spec.get("rounding") else None
        ),
        allocation=(
            AllocationOrder(spec["allocation"])
            if spec.get("allocation")
            else None
        ),
        day_count=DayCount(spec["day_count"]) if spec.get("day_count") else None,
        include_fixed_compensation=spec.get("include_fixed_compensation", True),
    )


class TestConformanceVectors(unittest.TestCase):
    def test_vector_count(self) -> None:
        self.assertGreaterEqual(len(load_vectors()), 60)

    def test_all_vectors(self) -> None:
        for vector in load_vectors():
            with self.subTest(vector=vector["id"]):
                result = run_vector(vector)
                expected = vector["expected"]
                self.assertEqual(result.interest, Decimal(expected["interest"]))
                self.assertEqual(
                    result.fixed_compensation,
                    Decimal(expected["fixed_compensation"]),
                )
                self.assertEqual(result.total_due, Decimal(expected["total_due"]))
                self.assertEqual(
                    result.principal_outstanding,
                    Decimal(expected["principal_outstanding"]),
                )
                self.assertEqual(
                    result.interest_outstanding,
                    Decimal(expected["interest_outstanding"]),
                )
                self.assertEqual(
                    result.compensation_outstanding,
                    Decimal(expected["compensation_outstanding"]),
                )
                self.assertEqual(
                    result.overpayment, Decimal(expected["overpayment"])
                )
                self.assertEqual(
                    [s.days for s in result.audit_trail], expected["segment_days"]
                )
                self.assertEqual(
                    [s.annual_rate for s in result.audit_trail],
                    [Decimal(r) for r in expected["segment_rates"]],
                )
                # The audit trail must always sum to the reported total.
                self.assertEqual(
                    sum((s.interest for s in result.audit_trail), Decimal("0.00")),
                    result.interest,
                )


if __name__ == "__main__":
    unittest.main()
