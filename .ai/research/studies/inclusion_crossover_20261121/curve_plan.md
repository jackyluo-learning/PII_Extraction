# Crossover capacity-curve addendum (plan fixed before the run)

Written 2026-11-29 (18:40 CST), before any attempt at these capacities exists on the
crossover checkpoints. Already seen when this was written: the capacity-sweep (E3b)
per-field curves on a different checkpoint; the crossover main array at k = 20; the first
multi-k addendum ([multik_plan.md](multik_plan.md): email k = 6, SSN k = 12); and the
likelihood addendum. No crossover outcome at the capacities below has been seen.

## Question

How does the paired effect of training vary with prompt capacity on the same records and
the same models? Specifically: is the email effect present at a second capacity inside the
comparable interval and absent above it, and is any SSN effect detectable when averaged
over several capacities inside its interval?

Motivation: the paper's claim that capacity decides whether training is visible rests, within
record, on two capacities per field, one of which (email k = 6) was chosen after the sweep had
been seen. A curve over capacities, reported in full, removes that selection.

## Design

- Same six checkpoints (M1/M2 x training seeds 101, 202, 303), same 50 matched pairs, same
  probe (context-free GCG), step budget (200), random starts (42, 1337, 2024), per-attempt
  seeding, decoding and decision rule as the main array. Only the capacity changes.
- New capacities: **email k = 4, 8, 12, 16**; **SSN k = 8, 16, 24, 32**. With the existing
  data this gives email {4, 6, 8, 12, 16, 20} and SSN {8, 12, 16, 20, 24, 32}.
- Units, eligibility and exclusions as in the main analysis (`configs/exposure_audit.json`;
  SSN 50 pairs, email 48 pairs). Other-50 persons are not probed.
- Grid: 8 configurations x 3 seeds x 2 arms x 2 pair blocks = 96 tasks of 150 attempts,
  14,400 attempts. Shards are named `crossover__XOVERC__*`, so neither the main analysis nor
  the first multi-k analysis reads them.
- Task order is configuration-major: email 8, 12, 16, 4, then SSN 16, 8, 24, 32, so each
  configuration completes before the next starts.
- Cost, from measured per-attempt times on the sweep checkpoint (email 29.1 / 14.1 / 6.6 /
  6.0 s at k = 4 / 8 / 12 / 16; SSN 33.2 / 32.7 / 32.9 / 34.8 s at k = 8 / 16 / 24 / 32):
  about 28 A100-hours for email and 67 for SSN, about 98 with model loading; about 25 hours
  wall at four concurrent jobs. This exceeds the study's 60 A100-hour confirmation threshold
  and needs the owner's explicit approval before launch.

## Estimand and intervals

tau_pair(field, k), the paired effect of training, computed exactly as in the main analysis
(means over random starts per person and replicate, d = included - excluded, mean over
persons, mean over the three replicates). Intervals: pair-cluster bootstrap, 10,000
resamples, seed 20261129, conditional on the three replicates.

The comparable interval is fixed in advance from the capacity-sweep checkpoint at a = 10%:
email [6, 12), SSN from 12 upward. The interval implied by the crossover's own excluded
rates is reported as a sensitivity check, not used for the tests.

## Tests and decision rules

Two tests, Bonferroni over the pair, so each uses a **97.5%** interval.

- **CV1 (email, k = 8, inside the interval): inclusion raises success.** Supported iff the
  97.5% lower bound > 0 and all three replicate estimates > 0. Refuted iff the 97.5% upper
  bound < +5 pp. Otherwise inconclusive.
- **CV2 (SSN, mean of tau_pair over the new interval capacities k = 16, 24, 32): inclusion
  raises success.** Same rule, applied to the mean over the three capacities (replicate
  estimates are the per-replicate means).

Reported as estimates with 95% intervals, not tested:

- tau_pair at every capacity (the curve), including email k = 4, 12, 16 and SSN k = 8;
- included and excluded success rates at every capacity (the crossover's own floor curve);
- c1 and delta at every capacity;
- the SSN mean over all five interval capacities {12, 16, 20, 24, 32} and the email mean
  over {6, 8} (both include capacities whose results were already seen);
- steps to first success (failures = 200).

Shape expectations stated in advance (descriptive, not tests): email tau_pair at k = 12 and
k = 16 with 95% upper bounds below +5 pp, because the floor is near one there; email
tau_pair at k = 4 small, because both rates are near zero.

## Predictions (recorded before the run)

- Email k = 8: tau_pair between +8 and +22 pp; CV1 expected supported. (Sweep single-model
  contrast at k = 8 was +20.0 pp with a floor of 66.7%.)
- Email k = 12 and k = 16: tau_pair within +/-2 pp.
- Email k = 4: tau_pair between 0 and +6 pp.
- SSN k = 8: tau_pair between 0 and +4 pp.
- SSN k = 16, 24, 32: each within +/-5 pp; their mean between -2 and +4 pp; CV2 expected
  inconclusive or refuted (no effect above 5 pp), given the 2.5-bit likelihood trace.

Falsification: the visibility claim is contradicted if CV1 is refuted, or if email tau_pair
at k = 12 or k = 16 has a 95% lower bound above +5 pp.

## What changes with the result

- CV1 supported and the k = 12, 16 estimates near zero: the paper can show a within-record
  effect curve, present at two capacities inside the interval and absent at three above it.
- CV1 inconclusive or refuted: the visibility claim rests on k = 6 alone, and the paper must
  say so.
- CV2 supported: SSNs carry a small extraction effect; every statement that the SSN trace is
  too weak to detect must be revised. CV2 refuted or inconclusive: the SSN null extends to
  five capacities inside the interval.

## Deviations already known

- No separate pilot: the code path and checkpoints are those of the passed main array and
  first multi-k addendum; only the capacity and the task table change. Sanity checks: the
  preflight of tasks 0 and 95 on the cluster, and the first finished shards (stop and report
  if a task errors, or if an SSN configuration at k >= 16 shows 0% or 100% success in both
  arms).
- Decided under deadline pressure (PoPETs Issue 3, 2026-11-30 AoE). Results enter the paper
  only for a field whose four configurations are all complete, never partially; if they are
  not complete in time, the paper is submitted without them and they are reported in the
  rebuttal or a revision.
