"""Hypothesis property tests (skipped when Hypothesis is not installed).

Install with ``pip install statutory-interest[test]`` (or
``pip install hypothesis``) to run these. The stdlib randomized
equivalents in ``test_properties.py`` always run.
"""

from __future__ import annotations

import importlib.util
import unittest
from datetime import date, timedelta
from decimal import Decimal

from statutory_interest import PartPayment, calculate

from test_properties import assert_invariants

HAS_HYPOTHESIS = importlib.util.find_spec("hypothesis") is not None


@unittest.skipUnless(HAS_HYPOTHESIS, "hypothesis not installed")
class TestHypothesisInvariants(unittest.TestCase):
    def test_invariants(self) -> None:
        from hypothesis import given, settings
        from hypothesis import strategies as st

        money = st.decimals(
            min_value=Decimal("0.01"),
            max_value=Decimal("50000.00"),
            places=2,
        )
        due_dates = st.dates(min_value=date(2019, 1, 1), max_value=date(2026, 6, 30))

        @given(
            jurisdiction=st.sampled_from(["uk", "eu", "de"]),
            principal=money,
            due=due_dates,
            span=st.integers(min_value=0, max_value=180),
            payment_offsets=st.lists(
                st.integers(min_value=0, max_value=180), max_size=3
            ),
            payment_amounts=st.lists(money, max_size=3),
        )
        @settings(max_examples=150, deadline=None)
        def check(jurisdiction, principal, due, span, payment_offsets, payment_amounts):
            end = due + timedelta(days=span)
            payments = [
                PartPayment(due + timedelta(days=offset), amount)
                for offset, amount in zip(payment_offsets, payment_amounts)
                if offset <= span
            ]
            spec = {
                "jurisdiction": jurisdiction,
                "principal": principal,
                "due_date": due,
                "end_date": end,
                "payments": payments,
            }
            result = calculate(**spec)
            assert_invariants(self, result, spec)

        check()


if __name__ == "__main__":
    unittest.main()
