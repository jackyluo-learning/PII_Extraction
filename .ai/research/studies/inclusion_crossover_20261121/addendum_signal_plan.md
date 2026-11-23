# Exploratory addendum: is there a record-specific training signal? (plan)

Written 2026-11-22, after the preregistered analysis (`analysis.md`, H1 refuted:
tau_pair = 0.0 pp [-3.2, +3.3] on SSN exact match at k = 20). Committed before any of the
quantities below was computed.

**Status: exploratory.** None of this is in `design.md`. It does not change the H1, Q2 or H3
verdicts and none of its outputs may be reported as a confirmatory finding.

## Why

H1 measures the attack's binary outcome. A null there has two readings: (a) training left a
record-specific trace that the optimized, floor-dominated binary metric cannot see, or (b) at
this training dose (PII eval loss about 2.0) training left little record-specific trace at
all. The next experiment depends on which: (a) motivates a multi-k crossover, (b) motivates a
positive control with stronger training or a stated limitation.

## A1. Document-replay likelihood (primary of this addendum)

- Units: the 100 pair persons (S1, S2) x {ssn, email}, restricted to the eligible pairs of
  `configs/exposure_audit.json`, as in the main analysis.
- Text: every PII document that renders the person's record. S1 documents come from the M1
  corpus, S2 documents from the M2 corpus; M2 places each S2 record in its partner's slot with
  identical template draws, so a person's documents are the same strings in both models.
- Score: for each document and each of the six models, the teacher-forced negative
  log-likelihood, in bits, of the tokens covering the field value as rendered in that document
  (every token whose character span overlaps the value), conditioned on the document text
  before it. Per (person, field, model) the mean over that person's documents.
- Contrast: d = NLL(excluded model) - NLL(included model) at the same training seed
  (positive = inclusion lowered the cost). tau_LL = mean of d over persons, averaged over the
  three training seeds; per-seed values reported.
- Interval: pair-cluster bootstrap, 10,000 resamples, seed 20261122, resampling matched pairs
  with all replicates kept (the main analysis's unit).
- Also reported: within each model, AUC of -NLL for included vs excluded targets, and the true
  positive rate at 1% false positives (mean over the six models), plus the fraction of persons
  with d > 0.

## A2. Template-probe likelihood (secondary)

Same contrast and interval, with a fixed auditor-style context instead of the training
document: `Name: {name}\nSSN:` followed by the value in `xxx-xx-xxxx` form, and
`Name: {name}\nEmail:` followed by the email. Represents an auditor who holds the record but
not the training documents.

## A3. Continuous outcomes of the existing k = 20 attacks (zero compute)

From the 5,400 main-array attempts, per (person, replicate, model) the mean over restarts of
(i) `final_target_nll` and (ii) steps to first success, with failures set to the 200-step
budget (right-censored, so a restricted-mean quantity). Contrast and bootstrap as in the main
analysis: d = value(excluded) - value(included), positive = inclusion made the attack's loss
lower or its first success earlier.

## How the result is used (fixed now)

- A1 interval lower bound > 0: training left a record-specific trace that exact match at k = 20
  does not show. A multi-k crossover is worth preregistering.
- A1 interval includes 0: no detectable trace at this dose; a multi-k crossover would be
  expected to return zeros, and the open question is a positive control.
- A2 and A3 are read alongside A1 and do not override it.

No prediction is recorded.
