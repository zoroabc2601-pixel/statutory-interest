"""Statutory late-payment interest for UK/EU/DE B2B invoices.

Computes statutory interest and fixed compensation on overdue
business-to-business debts exactly as the cited statutes prescribe —
reference-rate selection, day-count, and part-payment allocation —
and returns a line-by-line audit trail a court or accountant can
check.

Regimes: UK (Late Payment of Commercial Debts (Interest) Act 1998),
EU-generic (Directive 2011/7/EU minimum), DE (BGB §§247, 286-288).

This package is a calculation aid, not legal advice. It implements
the arithmetic of the cited provisions for debts the caller has
already determined are in scope; it does not decide whether a regime
applies to a particular contract, when default began, or how a
payment was appropriated.

Example:
    >>> from datetime import date
    >>> from decimal import Decimal
    >>> from statutory_interest import calculate
    >>> result = calculate(
    ...     jurisdiction="uk",
    ...     principal=Decimal("10000.00"),
    ...     due_date=date(2026, 3, 1),
    ...     end_date=date(2026, 5, 15),
    ... )
    >>> result.interest
    Decimal('241.50')
    >>> result.total_due
    Decimal('10341.50')
"""

from .engine import calculate, calculate_claim
from .exceptions import InvalidClaimError, RateTableError, StatutoryInterestError
from .formatting import format_text
from .jurisdictions import JURISDICTIONS, RulePack, get_pack
from .models import (
    AllocationOrder,
    Claim,
    ClaimResult,
    DayCount,
    PartPayment,
    PaymentAllocation,
    RoundingMode,
    Segment,
)
from .rates import RATE_TABLES_AS_OF

__version__ = "0.1.1"

__all__ = [
    "JURISDICTIONS",
    "RATE_TABLES_AS_OF",
    "AllocationOrder",
    "Claim",
    "ClaimResult",
    "DayCount",
    "InvalidClaimError",
    "PartPayment",
    "PaymentAllocation",
    "RateTableError",
    "RoundingMode",
    "RulePack",
    "Segment",
    "StatutoryInterestError",
    "__version__",
    "calculate",
    "calculate_claim",
    "format_text",
    "get_pack",
]
