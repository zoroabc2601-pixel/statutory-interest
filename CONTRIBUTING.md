# Contributing

Thanks for helping keep statutory-interest correct. This library's
value is that every figure can be traced to a statute section and an
official rate publication — contributions are held to that standard.

## Development setup

```bash
git clone <repository-url>
cd statutory-interest
pip install -e .[test]
python -m unittest discover -s tests
```

Python ≥ 3.10. The runtime is stdlib-only and must stay that way;
test-only dependencies (Hypothesis) go in the `test` extra.

## The bar for changes

- **Correctness bugs first.** If a segment disagrees with the cited
  statute, open an issue with the statute section, the official rate
  publication, and a hand-worked example. A failing conformance
  vector is the ideal bug report.
- **Tests on every PR.** Behaviour changes need conformance vectors
  (`tests/vectors.json`) whose expected values are derived from the
  statute text or an official worked example — never by running the
  engine and pasting its output. Each vector's `source` field must
  say where the expectation comes from.
- **Vectors are append-only.** Changing an existing expectation
  requires a changelog entry citing the statute or publication that
  justifies the change.
- **Rate-table updates** follow `docs/rate-tables.md`: new row with
  source URL, new vectors for the new reference dates, changelog
  entry naming the publication.

## Adding a jurisdiction

A new jurisdiction is a new rule pack plus vectors:

1. Add a `RulePack` in `src/statutory_interest/jurisdictions.py`:
   margin, reference-rate selection, fixed-compensation rule, and
   defaults for rounding/day-count/allocation — each rule citing its
   statute section in the module docstring and in segment citations.
2. Add the official reference-rate series to `rates.py` with a
   source URL per row and integrity tests.
3. Add conformance vectors: reference-date boundaries, leap years,
   compensation edges, zero-day settlement, mid-accrual rate
   changes, part-payment allocation.
4. Document scope limits honestly in `docs/jurisdictions.md`
   (consumer rules, court discretion, and costs above the fixed sum
   are out of scope unless the pack models them explicitly).

Good first issues are labelled per jurisdiction (`jurisdiction:fr`,
`jurisdiction:es`, …) and per rate-table update.

## AI-use policy

AI assistance is used in this project and disclosed here: AI tools
may draft code, tests, and documentation, but every change is
reviewed line-by-line by the maintainer, and no change merges
without passing the full test suite (conformance vectors, property
tests, and rate-table integrity tests). Statutory interpretations
are checked against the cited primary sources, not against model
output. Contributors using AI tools are welcome under the same
rules: you are responsible for every line you submit, and
AI-generated expected values in test vectors are not acceptable —
derive them from the statute.

## Issue response

First response within 72 hours; correctness bugs are prioritized
for a fix within 7 days.
