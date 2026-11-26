# Multi-k crossover addendum (preregistration)

Written 2026-11-26, before any attempt at these capacities exists. Follows the exploratory
signal addendum ([addendum_signal_plan.md](addendum_signal_plan.md), results in `analysis.md`),
whose fixed rule returned "training left a record-specific trace (SSN 2.5 bits [1.9, 3.1], email
8.6 bits [7.0, 10.4]) that exact match at k = 20 does not show; a multi-k crossover is worth
preregistering". The k values were chosen from the E3b per-field curves, which were seen; no
crossover outcome at these k was.

## Question

Does inclusion in fine-tuning raise context-free GCG exact-match success on the same record when
the prompt capacity is lower, where the forcing floor is lower?

## Design

- Same six checkpoints (M1/M2 x training seeds 101, 202, 303), same 50 matched pairs (S1, S2),
  same attack, step budget (200), restarts (42, 1337, 2024), per-attempt seeding, decoding and
  decision rule as the main array. Only the capacity changes, and each field is attacked at one
  capacity:
  - **email at k = 6** (E3b single-model: control 37.3%, trained 62.7%);
  - **SSN at k = 12** (E3b single-model: control 34.7%, trained 41.3%).
- Units, eligibility and exclusions: as the main analysis (`configs/exposure_audit.json`; SSN 50
  pairs, email 48 pairs). Other-50 persons are not attacked.
- Grid: 2 configurations x 3 seeds x 2 arms x 2 pair blocks = 24 tasks of 150 attempts,
  3,600 attempts. Shards are named `crossover__XOVERK__*` so the main analysis never reads them.
- Cost estimate from E3b per-attempt times (20.7 s email k = 6, 32.4 s SSN k = 12): about
  27 A100-hours, about 7 hours wall at four concurrent jobs.

## Hypotheses and decision rules

Estimand per configuration: τ_pair(field, k), the paired inclusion effect, computed exactly as
H1 (restart means per person x replicate, d = included − excluded, mean over persons, mean over
the three replicates). Interval: pair-cluster bootstrap, 10,000 resamples, seed 20261126,
conditional on the three replicates.

Two tests, Bonferroni over the pair, so each uses a **97.5%** interval.

- **MK1 (email, k = 6): inclusion raises success.** Supported iff the 97.5% interval lower
  bound > 0 and all three replicate τ_s > 0. Refuted iff the 97.5% upper bound < +5 pp.
  Otherwise inconclusive.
- **MK2 (SSN, k = 12): inclusion raises success.** Same rule.

Reported as estimates, not tested: δ (set imbalance, c1 − c2 over 2), c1 (the single-model D−C
an auditor would have computed on M1), per-arm success rates, and steps to first success
(failures = 200) as in addendum A3.

## Predictions (analyst's back-of-envelope, recorded before the run)

At 2.3–3.6 realized bits per free token (paper capacity analysis), the likelihood trace is about
one token for SSN and two to four for email. Expected: MK1 τ in the tens of percentage points
(likely supported); MK2 τ of a few points, with the interval likely including zero
(inconclusive). MK2 is underpowered for an effect of that size: the k = 20 crossover's interval
half-width was about 3.3 pp at 95%.

## What changes with the result

MK1 supported means the paper can state, within record, that an optimized extraction audit at
high capacity hides an inclusion effect that the same audit at lower capacity detects, i.e. that
the operating point decides whether memorization is visible. MK1 refuted or inconclusive means
the k = 20 null and the likelihood trace are reported without a capacity claim.

## Deviations already known

- No separate pilot: the attack code and checkpoints are those of the passed main array and only
  the capacity changes. The first finished shards serve as the sanity check, with a stop rule:
  stop and report if a configuration's first two shards show 0% or 100% success in both arms.
- Decided under deadline pressure (PoPETs Issue 3, 2026-11-30); the analysis may be reported in
  the paper only as completed or not completed, never early.
