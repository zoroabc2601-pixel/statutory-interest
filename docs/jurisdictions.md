# Jurisdiction notes

Rule-by-rule notes for each pack, with the statute section behind every rule the engine applies. This page is a calculation reference, not legal advice.

## United Kingdom (`uk`, GBP)

**Basis.** Late Payment of Commercial Debts (Interest) Act 1998; Late Payment of Commercial Debts (Rate of Interest) (No. 3) Order 2002 (SI 2002/1675). Scotland has its own rate order (SSI 2002/336) with the same art. 4 formula.

- **Entitlement.** The Act implies a term into B2B contracts for the supply of goods/services that qualifying debts carry statutory interest (s.1). Consumer debts are outside the Act. A contractual interest term that amounts to a "substantial remedy" displaces the statutory regime (s.8) — if your contract has one, use `contractual_rate` and decide separately whether the s.5A fixed sum still applies (`include_fixed_compensation`).
- **Start.** Interest starts to run on the day after the "relevant day" (s.4): the agreed payment date, or where none is agreed, the end of the 30-day period in s.4(5)–(6) (from performance / notice of the debt amount, as amended for public-authority and other cases). The engine takes `due_date` as the relevant day; deriving it is the caller's job.
- **Rate.** 8% per annum over the Bank of England official dealing rate (Bank Rate) **in force on 30 June** (interest starting 1 Jul–31 Dec) **or 31 December** (interest starting 1 Jan–30 Jun) immediately before interest starts to run (SI 2002/1675 art. 4, under s.6). The rate is then fixed for the life of the debt — later Bank Rate changes do not alter it. (The Technology and Construction Court's slip on exactly this point in *A&V Building Solution Ltd v J&B Hopkins Ltd* [2024] EWHC 2295 (TCC) is a useful warning; the Order's wording governs.)
- **Fixed sum.** Where statutory interest runs, the creditor is also entitled to a fixed sum per late payment (s.5A): £40 if the debt is under £1,000, £70 if £1,000 to under £10,000, £100 if £10,000 or more (s.5A(2)). Reasonable recovery costs above the fixed sum are claimable under s.5A(2A) but are not modelled. Bands are applied to the original debt (invoice) amount.
- **Method.** Simple interest, Actual/365. Default rounding is the gov.uk worked-example method (daily rate to the penny, then × days); `rounding=RoundingMode.EXACT` gives exact-then-round. The statute does not prescribe penny rounding of the daily rate — the two modes differ by pennies, and the vectors pin both so you can match the method your claim uses.
- **Worked example (gov.uk).** £1,000 at 8.5% (0.5% base + 8pp): annual £85, daily £0.23, 50 days = **£11.50** (`gov_uk`); exact method gives £11.64. Reproduced by vectors `govuk-example-*`.

## European Union, generic (`eu`, EUR)

**Basis.** Directive 2011/7/EU of 16 February 2011 on combating late payment in commercial transactions. This pack implements the Directive **minimum**; member states transpose it into national law and several set higher rates/sums. Where a national pack exists (see `de`), prefer it.

- **Entitlement.** In B2B transactions the creditor is entitled to interest for late payment without a reminder where the creditor has fulfilled its obligations and payment is late (art. 3(1)); public-authority debtors are covered by art. 4 with the same rate mechanics.
- **Start.** From the day following the contractual payment date (art. 3(3)(a)); where the contract fixes no date, 30 days after invoice receipt / receipt of goods or services (art. 3(3)(b)). The engine takes `due_date` as the last timely day.
- **Rate.** Simple interest at the reference rate **plus at least 8 percentage points** (art. 2(6)). For euro-area states the reference rate is the ECB main refinancing operations rate (art. 2(7)(a)); for non-euro states it is the national central bank equivalent (art. 2(7)(b)) — this pack bundles the ECB series only. The applicable reference rate for a semester is the rate **in force on 1 January** (first semester) or **1 July** (second semester) (art. 3(2)), so the statutory rate can change mid-accrual at semester boundaries, and mid-semester ECB moves do not affect the current semester.
- **Fixed sum.** Minimum €40 per late payment as compensation for recovery costs (art. 6(1)), plus reasonable costs above that (art. 6(3), not modelled). National transpositions may set more.
- **Method.** Simple interest, Actual/365, exact rounding per segment (the Directive prescribes no day-count or rounding rule; member-state practice varies — override `day_count`/`rounding` to match the applicable national practice).

## Germany (`de`, EUR)

**Basis.** Bürgerliches Gesetzbuch (BGB) §§247, 286–289, 367.

- **Default (Verzug).** Interest runs during default (§288(1)–(2)). Default begins on reminder after due date, or without a reminder where performance time is calendar-determinable (§286(2) no. 1), in other cases 30 days after due date and invoice receipt (§286(3)), and requires that the debtor is responsible for the delay (§286(4)). This pack assumes default from the day after the supplied `due_date` (the §286(2) no. 1 shape); if your facts need a reminder or the 30-day rule, pass the resulting default-start-minus-one as `due_date`.
- **Rate.** For remuneration claims (*Entgeltforderungen*) where no consumer is a party: **Basiszinssatz + 9 percentage points** (§288(2)). The Basiszinssatz (§247) is recalculated by the Deutsche Bundesbank for each 1 January and 1 July and published in the *Bundesanzeiger*; the rate therefore floats, and segments split at each change. The +5pp consumer rate (§288(1)) and pre-29 Jul 2014 +8pp contracts are out of scope for v0.1. Interest on default interest is excluded (§289), matching the simple-interest model.
- **Fixed sum.** €40 *Pauschale* for a creditor of a remuneration claim against a non-consumer debtor (§288(5)). The €40 is credited against damages insofar as the damage consists of legal-pursuit costs (§288(5) sentence 2) — the result notes this; the crediting itself is not modelled.
- **Method.** Day-exact (*taggenau*): actual calendar days, denominator 365 (366 in leap years) — `act/act`, following the period computation of §§187–188 (first day not counted, last day counted). Segment interest is rounded to cents per segment. Part-payment allocation defaults to the §367(1) order — costs, interest, principal — where the debtor has not directed otherwise (§367(2) preserves a debtor direction that the creditor accepts; model that with `allocation`).
- **Worked example.** €10,000 due 11 Jun 2026, calculated to 15 Sep 2026: 19 days at 10.27% (1.27 + 9) = €53.46, then 77 days at 10.52% (1.52 + 9) = €221.93; interest **€275.39** + €40 Pauschale = €10,315.39 total. Cross-checked against an independent German §288 calculator (vector `de-external-anchor-96d`).
