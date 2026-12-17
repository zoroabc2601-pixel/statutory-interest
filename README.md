# statutory-interest

Compute statutory interest and fixed compensation on overdue B2B invoices exactly as the law prescribes — reference-rate selection, day-count, part-payment allocation — with an audit trail a court or accountant can check line by line.

**Zero runtime dependencies** (stdlib `decimal`/`datetime` only), fully typed, no network calls: the official rate tables are bundled and versioned with the package.

> **Calculation aid, not legal advice.** This library implements the arithmetic of the cited statutes for debts you have already determined are in scope. It does not decide whether a regime applies to a contract, when default began, or how a payment was appropriated. Verify scope, dates, and appropriation against the contract and the statutes before relying on a figure.

## 60-second quickstart

```python
from datetime import date
from decimal import Decimal

from statutory_interest import PartPayment, calculate

result = calculate(
    jurisdiction="uk",                      # "uk" | "eu" | "de"
    principal=Decimal("10000.00"),
    due_date=date(2026, 3, 1),              # last timely day
    end_date=date(2026, 5, 15),             # last accrual day
    payments=[PartPayment(date(2026, 4, 1), Decimal("4000.00"))],
)

result.interest            # Decimal('187.82')
result.fixed_compensation  # Decimal('100.00')
result.total_due           # Decimal('6287.82')

for segment in result.audit_trail:
    print(segment.start, segment.end, segment.days,
          segment.principal, segment.annual_rate, segment.interest)
# 2026-03-02 2026-04-01 31 10000.00 0.1175 99.82
# 2026-04-02 2026-05-15 44 6199.82 0.1175 88.00
```

Every segment also carries the legal citation for its rate (for the UK: Bank Rate in force on the reference date + 8pp, SI 2002/1675 art. 4), and `result.to_json()` / `format_text(result)` render the full statement, including how each part-payment was allocated.

### Install

The package is not yet published to PyPI. Install from source:

```bash
git clone <repository-url>
cd statutory-interest
pip install .
```

Requires Python ≥ 3.10. For development: `pip install -e .[test]`, then run `python -m unittest discover -s tests`.

### CLI

```bash
statutory-interest calc --jurisdiction uk --principal 10000 \
    --due 2026-03-01 --paid 2026-05-15

statutory-interest calc --jurisdiction de --principal 10000 \
    --due 2026-06-15 --end 2026-07-31 \
    --payment 2026-07-01:5000 --format json
```

## Jurisdiction coverage

| Pack | Legal basis | Statutory rate | Fixed compensation | Rate behaviour |
|---|---|---|---|---|
| `uk` (GBP) | Late Payment of Commercial Debts (Interest) Act 1998, ss.1, 4, 5A, 6; Rate of Interest (No. 3) Order 2002 (SI 2002/1675) art. 4 | Bank of England Bank Rate + 8pp | £40 (< £1,000) / £70 (£1,000–<£10,000) / £100 (≥ £10,000) per late payment (s.5A(2)) | **Fixed for the life of the debt**: reference rate is Bank Rate in force on the 30 Jun / 31 Dec immediately before interest starts |
| `eu` (EUR) | Directive 2011/7/EU arts. 2(6)–(7), 3, 6 | ECB main refinancing rate + 8pp (Directive minimum) | €40 minimum (art. 6(1)) | **Semester rate**: rate in force on 1 Jan applies to H1, rate in force on 1 Jul to H2 (art. 3(2)); segments split at semester boundaries |
| `de` (EUR) | BGB §§247, 286–289, 367 | Basiszinssatz + 9pp (§288(2), no consumer party) | €40 Pauschale (§288(5)) | **Floating**: Basiszinssatz republished each 1 Jan / 1 Jul (§247); segments split at each change |

Per-jurisdiction detail — scope notes, start-of-interest rules, and worked examples — is in [`docs/jurisdictions.md`](docs/jurisdictions.md). Rate-table sources and the update policy are in [`docs/rate-tables.md`](docs/rate-tables.md).

## How the calculation works

- **Accrual window.** `due_date` is the last day payment is timely. Interest accrues for every calendar day `d` with `due_date < d <= end_date`, on the principal outstanding that day. Simple interest only: unpaid interest never bears interest (UK Act; Directive art. 2(6); BGB §289).
- **Segments.** Accrual is split into segments at part-payment dates, statutory rate changes, and (under `act/act`) year boundaries. Each segment records dates, days, principal basis, rate, reference rate, legal citation, source URL, denominator, and interest. Segment interest is rounded to cents per segment, so the audit trail always sums exactly to the reported total.
- **Rounding modes.** `gov_uk` (UK default) reproduces the gov.uk worked-example method: daily rate rounded to the penny, then × days (denominator 365). `exact` (EU/DE default) computes `principal × rate × days / denominator` exactly, then rounds half-up per segment. The modes can differ by pennies — the conformance vectors pin both (gov.uk's own example: £11.50 under `gov_uk`, £11.64 under `exact`).
- **Day-count.** `act/365` (UK/EU default; gov.uk divides by 365 even in leap years) or `act/act` (DE default; 366 for days in a leap year, per German day-exact practice under BGB §§187–188).
- **Fixed compensation** crystallizes on the first accrual day if principal is then outstanding — a debt settled in full by its due date attracts neither interest nor compensation. UK bands apply to the original debt amount.
- **Part-payments** are allocated at the end of the payment day (that day still accrues on the pre-payment principal). Allocation order is configurable: `interest_first` (UK/EU default), `principal_first`, or `costs_first` (DE default, the BGB §367(1) order: costs, interest, principal). Appropriation ultimately depends on the debtor's direction and the contract — match the setting to your facts; the audit trail shows exactly what was applied where. Overpayments are reported, never applied below zero.

## API summary

```python
from statutory_interest import (
    calculate,          # calculate(jurisdiction=..., principal=..., due_date=..., end_date=..., ...) -> ClaimResult
    Claim,              # input bundle; Claim(...).calculate()
    PartPayment,        # PartPayment(date, Decimal amount)
    RoundingMode,       # EXACT | GOV_UK
    DayCount,           # ACT_365 | ACT_ACT
    AllocationOrder,    # INTEREST_FIRST | PRINCIPAL_FIRST | COSTS_FIRST
    format_text,        # plain-text audit statement
    get_pack,           # jurisdiction rule pack lookup
)
```

`calculate()` keyword arguments: `jurisdiction`, `principal`, `due_date`, `end_date`, `payments=()`, `contractual_rate=None` (annual rate as a fraction of 1, displacing the statutory rate), `rounding=None`, `allocation=None`, `day_count=None`, `include_fixed_compensation=True`. Money inputs accept `Decimal`, `int`, or `str` (exact to the cent); `float` is rejected because it cannot represent cents exactly.

`ClaimResult` fields: `interest`, `fixed_compensation`, `total_due`, paid/outstanding splits for principal, interest, and compensation, `overpayment`, `days_late`, `audit_trail` (list of `Segment`), `allocations` (list of `PaymentAllocation`), `notes`, plus `to_dict()` / `to_json()` (money and rates serialized as strings).

Errors: `InvalidClaimError` for inconsistent inputs, `RateTableError` when a needed reference rate is outside the bundled tables' coverage (rates are never extrapolated). Both derive from `StatutoryInterestError`.

## Conformance vectors

`tests/vectors.json` contains 71 cases pinning money outcomes *and* segmentation (days + rate per segment): reference-date boundaries (30 Jun / 31 Dec, semester edges), leap years, compensation band edges (£999.99 / £1,000 / £9,999.99 / £10,000), zero-day and same-day settlement, mid-accrual rate changes, part-payment allocation orders, overpayments, and both rounding modes. Expected values were hand-derived from the statutes; two anchors reproduce external worked examples (gov.uk; an independent German §288 calculator, matched to the cent). Other implementations (e.g. a future TypeScript port) can run the same JSON suite to prove equivalence.

## Scope and limitations

In scope (v0.1): B2B debts under the three regimes above, simple interest, part-payments, contractual-rate override.

Explicitly out of scope:

- **Scope decisions.** Whether the UK Act applies (B2B goods/services contracts; s.8 "substantial remedy" displacement), whether/when German *Verzug* began (§286 reminder and 30-day rules), and the EU due-date derivation from invoice/delivery facts (art. 3(3)(b)) are for the caller. This library takes the due date (last timely day) as given.
- Consumer-debt rules (e.g. BGB §288(1) +5pp), court-awarded discretionary interest (e.g. Senior Courts Act 1981 s.69), compound interest, currency conversion, and recovery costs above the fixed sum (UK s.5A(2A); Directive art. 6(3); BGB §288(5) crediting against legal-pursuit damages — noted in results, not modelled).
- The `eu` pack is the **Directive minimum**. Member states transpose it into national law, several with higher rates or sums; use the applicable national pack where one exists (`de` is the German transposition).
- Rate tables cover BoE/ECB/Bundesbank history from 2018/2016/2019 to the 2026-12-16 as-of date. Calculations needing rates beyond coverage raise `RateTableError` rather than extrapolating.
- No letter generation or case workflow — this is the calculation engine only.

## Rate-table updates

Rate tables are data releases: BoE Bank Rate changes, ECB MRO changes, and the Bundesbank's semi-annual Basiszinssatz publications ship as patch releases with new conformance vectors. See [`docs/rate-tables.md`](docs/rate-tables.md) for sources and the transcription checklist.

## Contributing

A new jurisdiction is a new rule pack plus conformance vectors — see [`CONTRIBUTING.md`](CONTRIBUTING.md). Correctness bugs (a segment that disagrees with the cited statute) are the highest priority: please include the statute section and a hand-worked example.

## License

MIT — see [`LICENSE`](LICENSE).
