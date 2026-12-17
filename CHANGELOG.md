# Changelog

All notable changes to this project are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
the project adheres to [Semantic Versioning](https://semver.org/):
rate-table-only updates are patch releases, new jurisdictions are
minor releases, and changes to allocation or rounding semantics are
major releases.

## [Unreleased]

## [0.1.1] - 2026-12-17

### Changed

- Rate-table coverage re-verified against primary sources on
  2026-12-17 and extended to as-of 2026-12-16 (no rate values changed;
  the 2026-12-17 BoE/ECB decisions had not been published at check
  time, so coverage stops the day before instead of assuming them):
  Bank of England Bank Rate 4% from 2026-11-05 with the next decision
  on 2026-12-17 (bankofengland.co.uk MPC summary, November 2026; and
  its current-interest-rate explainer); ECB main refinancing rate
  2.65% effective 2026-09-16, held 2026-10-29 (ecb.europa.eu monetary
  policy decisions of 2026-09-10 and 2026-10-29); Bundesbank
  Basiszinssatz 1.52% from 2026-07-01 (bundesbank.de press release
  2026-06-30); GOV.UK late-commercial-payments guidance unchanged
  (8% + base rate, fixed sums £40/£70/£100). Late-2026 reference
  selections are therefore unchanged: UK debts starting in 2026-H2
  reference 3.75% (2026-06-30), EU 2026-H2 references 2.40%
  (2026-07-01), DE 2026-H2 Basiszinssatz is 1.52%.

## [0.1.0] - 2026-12-02

### Added

- Calculation engine for statutory late-payment interest and fixed
  compensation with a segment-level audit trail (dates, days,
  principal basis, rate, legal citation, source URL per segment).
- Jurisdiction packs: UK (Late Payment of Commercial Debts (Interest)
  Act 1998; SI 2002/1675 art. 4 fixed reference rate; s.5A fixed
  sums), EU-generic (Directive 2011/7/EU minimum; semester reference
  rate), DE (BGB §§247, 288(2), 288(5), 367(1) allocation default).
- Bundled official rate tables (Bank of England Bank Rate, ECB main
  refinancing operations rate, Bundesbank Basiszinssatz), each row
  sourced; out-of-coverage lookups raise instead of extrapolating.
- Rounding modes `gov_uk` (gov.uk worked-example method) and `exact`;
  day-counts `act/365` and `act/act`; part-payment allocation orders
  `interest_first`, `principal_first`, `costs_first`; contractual
  rate override.
- CLI (`statutory-interest calc`) with text and JSON output.
- Conformance-vector suite (71 cases) covering reference-date
  boundaries, leap years, compensation band edges, allocation
  orders, and both rounding modes; property tests and rate-table
  integrity tests.
