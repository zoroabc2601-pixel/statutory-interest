"""Property tests: invariants that must hold for every claim.

These use a seeded pseudo-random generator (stdlib only, so the suite
runs anywhere). ``test_properties_hypothesis.py`` restates the same
invariants with Hypothesis when it is installed.
"""

from __future__ import annotations

import random
import unittest
from datetime import date, timedelta
from decimal import Decimal

from statutory_interest import (
    AllocationOrder,
    ClaimResult,
    PartPayment,
    RoundingMode,
    calculate,
)

CENT = Decimal("0.01")


def random_claim(rng: random.Random) -> dict:
    jurisdiction = rng.choice(["uk", "eu", "de"])
    due = date(2019, 1, 1) + timedelta(days=rng.randrange(0, 2800))
    # Keep accrual inside bundled rate coverage (<= 2026-12-31).
    max_end = date(2026, 12, 31)
    span = max(0, min(rng.randrange(0, 400), (max_end - due).days))
    end = due + timedelta(days=span)
    principal = Decimal(rng.randrange(1, 2_000_000)) / 100
    payments = []
    for _ in range(rng.randrange(0, 4)):
        pay_day = due + timedelta(days=rng.randrange(-30, span + 1)) if span else due
        if pay_day > end:
            pay_day = end
        amount = Decimal(rng.randrange(1, 500_000)) / 100
        payments.append(PartPayment(pay_day, amount))
    return {
        "jurisdiction": jurisdiction,
        "principal": principal,
        "due_date": due,
        "end_date": end,
        "payments": payments,
    }


def assert_invariants(test: unittest.TestCase, result: ClaimResult, spec: dict) -> None:
    zero = Decimal("0.00")
    # Audit trail sums to the reported interest.
    test.assertEqual(
        sum((s.interest for s in result.audit_trail), zero), result.interest
    )
    # Segments are contiguous, ordered, and inside the accrual window.
    previous_end = None
    for segment in result.audit_trail:
        test.assertEqual(segment.days, (segment.end - segment.start).days + 1)
        test.assertGreaterEqual(segment.start, result.interest_start)
        test.assertLessEqual(segment.end, result.end_date)
        test.assertGreater(segment.principal, zero)
        if previous_end is not None:
            test.assertGreater(segment.start, previous_end)
        previous_end = segment.end
    test.assertLessEqual(
        sum(s.days for s in result.audit_trail), result.days_late
    )
    # Conservation of money.
    test.assertEqual(
        result.principal_paid + result.principal_outstanding, result.principal
    )
    test.assertEqual(result.interest_paid + result.interest_outstanding, result.interest)
    test.assertEqual(
        result.compensation_paid + result.compensation_outstanding,
        result.fixed_compensation,
    )
    test.assertEqual(
        result.total_due,
        result.principal_outstanding
        + result.interest_outstanding
        + result.compensation_outstanding,
    )
    test.assertEqual(
        result.total_paid,
        sum((p.amount for p in spec["payments"]), zero),
    )
    for alloc in result.allocations:
        test.assertEqual(
            alloc.to_compensation
            + alloc.to_interest
            + alloc.to_principal
            + alloc.overpayment,
            alloc.amount,
        )
        test.assertGreaterEqual(alloc.principal_after, zero)
        test.assertGreaterEqual(alloc.interest_after, zero)
        test.assertGreaterEqual(alloc.compensation_after, zero)
    # Nothing can be owed after an overpayment.
    if result.overpayment > 0:
        test.assertEqual(result.total_due, zero)
    # Interest is never negative and compensation is a statutory sum.
    test.assertGreaterEqual(result.interest, zero)
    test.assertIn(
        result.fixed_compensation,
        {Decimal("0.00"), Decimal("40.00"), Decimal("70.00"), Decimal("100.00")},
    )


class TestRandomizedInvariants(unittest.TestCase):
    def test_invariants_hold(self) -> None:
        rng = random.Random(20261202)
        for _ in range(300):
            spec = random_claim(rng)
            result = calculate(**spec)
            assert_invariants(self, result, spec)

    def test_interest_monotonic_in_end_date(self) -> None:
        rng = random.Random(7)
        for _ in range(60):
            spec = random_claim(rng)
            spec["payments"] = []
            base = calculate(**spec)
            later = dict(spec)
            later["end_date"] = min(
                spec["end_date"] + timedelta(days=rng.randrange(1, 60)),
                date(2026, 12, 31),
            )
            if later["end_date"] == spec["end_date"]:
                continue
            self.assertGreaterEqual(calculate(**later).interest, base.interest)

    def test_interest_monotonic_in_principal(self) -> None:
        rng = random.Random(11)
        for _ in range(60):
            spec = random_claim(rng)
            spec["payments"] = []
            base = calculate(**spec)
            bigger = dict(spec)
            bigger["principal"] = spec["principal"] + Decimal("100.00")
            self.assertGreaterEqual(calculate(**bigger).interest, base.interest)

    def test_principal_first_never_costs_more_interest(self) -> None:
        # Reducing principal sooner cannot increase total interest.
        rng = random.Random(13)
        for _ in range(60):
            spec = random_claim(rng)
            interest_first = calculate(
                **spec,
                rounding=RoundingMode.EXACT,
                allocation=AllocationOrder.INTEREST_FIRST,
            )
            principal_first = calculate(
                **spec,
                rounding=RoundingMode.EXACT,
                allocation=AllocationOrder.PRINCIPAL_FIRST,
            )
            self.assertLessEqual(principal_first.interest, interest_first.interest)


if __name__ == "__main__":
    unittest.main()
