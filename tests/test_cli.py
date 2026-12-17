"""CLI smoke tests."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from statutory_interest.cli import main


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class TestCli(unittest.TestCase):
    def test_calc_text(self) -> None:
        code, out, _ = run_cli(
            [
                "calc",
                "--jurisdiction", "uk",
                "--principal", "10000",
                "--due", "2026-03-01",
                "--paid", "2026-05-15",
            ]
        )
        self.assertEqual(code, 0)
        self.assertIn("TOTAL DUE", out)
        self.assertIn("£10,341.50", out)

    def test_calc_json_with_payment(self) -> None:
        code, out, _ = run_cli(
            [
                "calc",
                "--jurisdiction", "de",
                "--principal", "10000",
                "--due", "2026-06-15",
                "--end", "2026-07-31",
                "--payment", "2026-07-01:5000",
                "--format", "json",
            ]
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["interest"], "89.06")
        self.assertEqual(payload["total_due"], "5129.06")

    def test_calc_contractual_rate(self) -> None:
        code, out, _ = run_cli(
            [
                "calc",
                "--jurisdiction", "eu",
                "--principal", "36500",
                "--due", "2023-06-25",
                "--end", "2023-07-05",
                "--contractual-rate-percent", "9",
                "--format", "json",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["interest"], "90.00")

    def test_invalid_principal_exit_2(self) -> None:
        code, _, err = run_cli(
            [
                "calc",
                "--jurisdiction", "uk",
                "--principal", "-5",
                "--due", "2026-03-01",
                "--paid", "2026-05-15",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_rate_coverage_error_exit_2(self) -> None:
        code, _, err = run_cli(
            [
                "calc",
                "--jurisdiction", "de",
                "--principal", "1000",
                "--due", "2026-12-15",
                "--end", "2027-01-15",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("no bundled rate covers", err)

    def test_bad_date_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            run_cli(
                [
                    "calc",
                    "--jurisdiction", "uk",
                    "--principal", "1000",
                    "--due", "01/03/2026",
                    "--paid", "2026-05-15",
                ]
            )

    def test_bad_payment_amount_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            run_cli(
                [
                    "calc",
                    "--jurisdiction", "uk",
                    "--principal", "1000",
                    "--due", "2026-03-01",
                    "--paid", "2026-05-15",
                    "--payment", "2026-04-01:lots",
                ]
            )

    def test_bad_contractual_rate_exit_2(self) -> None:
        code, _, err = run_cli(
            [
                "calc",
                "--jurisdiction", "uk",
                "--principal", "1000",
                "--due", "2026-03-01",
                "--paid", "2026-05-15",
                "--contractual-rate-percent", "abc",
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("invalid --contractual-rate-percent", err)

    def test_bad_payment_format_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            run_cli(
                [
                    "calc",
                    "--jurisdiction", "uk",
                    "--principal", "1000",
                    "--due", "2026-03-01",
                    "--paid", "2026-05-15",
                    "--payment", "2026-04-01",
                ]
            )


if __name__ == "__main__":
    unittest.main()
