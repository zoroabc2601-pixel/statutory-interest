"""Command-line interface.

Usage::

    statutory-interest calc --jurisdiction uk --principal 10000 \\
        --due 2026-03-01 --paid 2026-05-15
    statutory-interest calc --jurisdiction de --principal 5000 \\
        --due 2026-06-15 --end 2026-09-15 \\
        --payment 2026-07-20:2000 --format json

Exit codes: 0 on success, 2 on any input or rate-table error (the
error message is printed to stderr).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from decimal import Decimal, InvalidOperation

from .engine import calculate
from .exceptions import StatutoryInterestError
from .formatting import format_text
from .models import AllocationOrder, DayCount, PartPayment, RoundingMode

__all__ = ["main"]


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}; expected YYYY-MM-DD"
        ) from exc


def _parse_payment(value: str) -> PartPayment:
    date_part, sep, amount_part = value.partition(":")
    if not sep:
        raise argparse.ArgumentTypeError(
            f"invalid payment {value!r}; expected YYYY-MM-DD:AMOUNT"
        )
    try:
        return PartPayment(date=_parse_date(date_part), amount=Decimal(amount_part))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise argparse.ArgumentTypeError(
            f"invalid payment {value!r}: {exc}"
        ) from exc


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="statutory-interest",
        description=(
            "Compute statutory late-payment interest and fixed "
            "compensation (UK/EU/DE) with an audit trail. "
            "Calculation aid only — not legal advice."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    calc = subparsers.add_parser(
        "calc", help="calculate interest for one overdue debt"
    )
    calc.add_argument(
        "--jurisdiction",
        required=True,
        choices=["uk", "eu", "de"],
        help="rule pack: uk (1998 Act), eu (Directive 2011/7/EU), de (BGB)",
    )
    calc.add_argument(
        "--principal",
        required=True,
        help="original debt amount, e.g. 10000 or 10000.00",
    )
    calc.add_argument(
        "--due",
        required=True,
        type=_parse_date,
        help="due date (last timely day), YYYY-MM-DD",
    )
    end_group = calc.add_mutually_exclusive_group(required=True)
    end_group.add_argument(
        "--paid",
        type=_parse_date,
        help="payment date (last accrual day), YYYY-MM-DD",
    )
    end_group.add_argument(
        "--end",
        type=_parse_date,
        help="calculation 'as of' date (last accrual day), YYYY-MM-DD",
    )
    calc.add_argument(
        "--payment",
        action="append",
        type=_parse_payment,
        default=[],
        metavar="YYYY-MM-DD:AMOUNT",
        help="part-payment; repeat for multiple payments",
    )
    calc.add_argument(
        "--contractual-rate-percent",
        help="contractual annual rate in percent (e.g. 12 for 12%%), "
        "displacing the statutory rate",
    )
    calc.add_argument(
        "--rounding",
        choices=[mode.value for mode in RoundingMode],
        help="rounding mode (default: jurisdiction pack default)",
    )
    calc.add_argument(
        "--allocation",
        choices=[order.value for order in AllocationOrder],
        help="part-payment allocation order (default: pack default)",
    )
    calc.add_argument(
        "--day-count",
        choices=[dc.value for dc in DayCount],
        help="day-count convention (default: pack default)",
    )
    calc.add_argument(
        "--no-fixed-compensation",
        action="store_true",
        help="do not add statutory fixed compensation",
    )
    calc.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="output format (default: text)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "calc":  # pragma: no cover - argparse enforces this
        parser.error(f"unknown command {args.command!r}")
        return 2
    contractual_rate: Decimal | None = None
    if args.contractual_rate_percent is not None:
        try:
            contractual_rate = Decimal(args.contractual_rate_percent) / 100
        except Exception as exc:  # Decimal raises InvalidOperation
            print(
                f"error: invalid --contractual-rate-percent "
                f"{args.contractual_rate_percent!r}: {exc}",
                file=sys.stderr,
            )
            return 2
    try:
        result = calculate(
            jurisdiction=args.jurisdiction,
            principal=args.principal,
            due_date=args.due,
            end_date=args.paid if args.paid is not None else args.end,
            payments=args.payment,
            contractual_rate=contractual_rate,
            rounding=RoundingMode(args.rounding) if args.rounding else None,
            allocation=(
                AllocationOrder(args.allocation) if args.allocation else None
            ),
            day_count=DayCount(args.day_count) if args.day_count else None,
            include_fixed_compensation=not args.no_fixed_compensation,
        )
    except (StatutoryInterestError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(result.to_json())
    else:
        print(format_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
