# Rate tables: sources and update policy

The package makes no network calls at runtime. Three official series are transcribed into `src/statutory_interest/rates.py`; every row carries its source URL, and lookups outside a table's coverage raise `RateTableError` instead of extrapolating.

## Sources

| Series | Used by | Official source | Coverage in v0.1.1 |
|---|---|---|---|
| Bank of England Bank Rate (official dealing rate) | `uk` reference rate (SI 2002/1675 art. 4) | Bank of England, Bank Rate history — https://www.bankofengland.co.uk/boeapps/database/Bank-Rate.asp | Changes from 2018-08-02; as-of 2026-12-16 |
| ECB main refinancing operations (MRO) fixed rate | `eu` reference rate (Directive 2011/7/EU art. 2(7)(a)) | ECB key interest rates, as reproduced in the Deutsche Bundesbank ECB interest-rate table — https://www.bundesbank.de/resource/blob/626986/473415bfd7fc9b5875ad378bf85244dd/472B63F073F071307366337C94F8C870/s510ttezbzinse-data.pdf | Changes from 2016-03-16; as-of 2026-12-16 |
| Deutsche Bundesbank Basiszinssatz (BGB §247) | `de` reference rate (BGB §288(2)) | Deutsche Bundesbank, basic rate of interest pursuant to §247 BGB — https://www.bundesbank.de/en/bundesbank/organisation/gtc-and-legal-basis/basic-rate-of-interest-616708 | Every semester 2019-H1 to 2026-H2 (explicit rows, including unchanged semesters) |

Notes on transcription:

- BoE and ECB tables are *change-event* tables: a row's `effective_from` is the date the new rate took effect, and the rate in force on a date is the latest row on or before it.
- The Bundesbank table has one explicit row per semester (1 Jan / 1 Jul), including semesters where the rate was unchanged, so a missing semester is a visible gap rather than a silent assumption. Integrity tests enforce six-month spacing.
- UK lookups need Bank Rate only on 30 Jun / 31 Dec reference dates; EU lookups need the ECB rate only on 1 Jan / 1 Jul. The full change history is bundled anyway so the audit trail can cite the exact publication row.

## Update policy

Rate-table updates are **patch releases**:

1. On each BoE Bank Rate change, ECB key-rate change, and Bundesbank semi-annual Basiszinssatz publication (1 Jan / 1 Jul), add the new row(s) with the source URL, and bump `RATE_TABLES_AS_OF` / `coverage_until`.
2. Add or extend conformance vectors covering the new reference dates (a UK debt whose interest starts in the new half-year; an EU/DE accrual crossing the new semester).
3. Run the full suite: table-integrity tests (ordering, sourcing, semester spacing, known-value spot-checks) must pass.
4. Changelog entry naming the publication and its date.

New jurisdictions are minor releases; changes to allocation or rounding semantics are major releases. Conformance vectors are append-only: a changed expectation requires a changelog entry citing the statute or publication that justifies it.
