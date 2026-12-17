"""Human-readable rendering of a :class:`ClaimResult`.

The text format is designed to be pasted into a letter of claim,
an accountant's working paper, or a court bundle: every segment
shows its dates, day count, principal basis, rate with its legal
citation, and interest, and every part-payment shows its allocation.
"""

from __future__ import annotations

from decimal import Decimal

from .models import ClaimResult

__all__ = ["format_text"]

_CURRENCY_SYMBOLS = {"GBP": "£", "EUR": "€"}


def _money(amount: Decimal, symbol: str) -> str:
    return f"{symbol}{amount:,.2f}"


def _pct(rate: Decimal) -> str:
    return f"{(rate * 100).normalize():f}%"


def format_text(result: ClaimResult) -> str:
    """Render ``result`` as a plain-text audit statement."""
    symbol = _CURRENCY_SYMBOLS.get(result.currency, result.currency + " ")
    lines: list[str] = []
    lines.append(
        f"Statutory interest calculation — {result.jurisdiction.upper()} "
        f"({result.currency})"
    )
    lines.append(
        f"Principal {_money(result.principal, symbol)} due "
        f"{result.due_date.isoformat()}; interest from "
        f"{result.interest_start.isoformat()} to "
        f"{result.end_date.isoformat()} ({result.days_late} days late)"
    )
    lines.append(
        f"Rounding: {result.rounding.value}; day-count: "
        f"{result.day_count.value}; allocation: {result.allocation.value}"
    )
    lines.append("")
    lines.append("Accrual segments:")
    if result.audit_trail:
        for segment in result.audit_trail:
            daily = (
                f" (daily {_money(segment.daily_rate, symbol)})"
                if segment.daily_rate is not None
                else ""
            )
            lines.append(
                f"  {segment.start.isoformat()} to "
                f"{segment.end.isoformat()}  {segment.days:>4} days  "
                f"on {_money(segment.principal, symbol)} at "
                f"{_pct(segment.annual_rate)} p.a. /{segment.denominator}"
                f"{daily} = {_money(segment.interest, symbol)}"
            )
            lines.append(f"      {segment.citation}")
    else:
        lines.append("  (no accrual — nothing was overdue)")
    if result.allocations:
        lines.append("")
        lines.append("Part-payments:")
        bucket_order = {
            "interest_first": ("interest", "compensation", "principal"),
            "principal_first": ("principal", "interest", "compensation"),
            "costs_first": ("compensation", "interest", "principal"),
        }[result.allocation.value]
        for alloc in result.allocations:
            applied = {
                "compensation": alloc.to_compensation,
                "interest": alloc.to_interest,
                "principal": alloc.to_principal,
            }
            parts = [
                f"{bucket} {_money(applied[bucket], symbol)}"
                for bucket in bucket_order
                if applied[bucket]
            ]
            if alloc.overpayment:
                parts.append(f"overpayment {_money(alloc.overpayment, symbol)}")
            lines.append(
                f"  {alloc.date.isoformat()}  "
                f"{_money(alloc.amount, symbol)} -> "
                f"{', '.join(parts) if parts else 'nothing owed'}; "
                f"principal after: {_money(alloc.principal_after, symbol)}"
            )
    lines.append("")
    lines.append(f"Interest accrued:        {_money(result.interest, symbol)}")
    lines.append(
        f"Fixed compensation:      {_money(result.fixed_compensation, symbol)}"
    )
    lines.append(f"Total paid:              {_money(result.total_paid, symbol)}")
    if result.overpayment:
        lines.append(
            f"Overpayment:             {_money(result.overpayment, symbol)}"
        )
    lines.append(
        f"Principal outstanding:   {_money(result.principal_outstanding, symbol)}"
    )
    lines.append(
        f"Interest outstanding:    {_money(result.interest_outstanding, symbol)}"
    )
    lines.append(
        f"Compensation outstanding:{_money(result.compensation_outstanding, symbol):>13}"
    )
    lines.append(f"TOTAL DUE:               {_money(result.total_due, symbol)}")
    if result.notes:
        lines.append("")
        lines.append("Notes:")
        for note in result.notes:
            lines.append(f"  - {note}")
    lines.append("")
    lines.append(
        "Calculation aid only — not legal advice. Verify scope, dates, "
        "and appropriation against the contract and the cited statutes."
    )
    return "\n".join(lines)
