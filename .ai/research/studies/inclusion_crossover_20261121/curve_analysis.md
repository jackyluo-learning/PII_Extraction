# Capacity-curve addendum: analysis

Plan: [curve_plan.md](curve_plan.md), fixed 2026-11-29 18:40 CST before the run.
Run record: [curve_run_log.md](curve_run_log.md). Analysis script:
`crossover/analyze_curve.py`, committed before any curve outcome existed (4e2e72f).
Output: `artifacts/inclusion_crossover_20261121/analysis/curve_results.json`.

One section per field. A field is analysed only when all four of its new configurations are
complete. The SSN field (test CV2) was still running when the email section was written.

Intervals here use bootstrap seed 20261129, as the plan fixes. The earlier write-ups used
seed 20261121 for k = 20 and 20261126 for email k = 6 and SSN k = 12, so the intervals
printed below for those three capacities differ from the earlier ones in the last digit
(email k = 6: 97.5% [12.3, 27.5] here, [12.2, 27.1] before). Point estimates are identical.
The paper keeps the earlier intervals for the capacities it already reports.

---

## Email (written 2026-11-30, about 01:45 CST)

### Summary

- **CV1 is supported.** At k = 8, inside the comparable interval, inclusion raises email
  success from 76.0% to 87.5%: tau_pair = **+11.5 pp, 97.5% interval [+5.2, +18.4]**, with
  replicate estimates +6.6, +11.5 and +16.3 pp, all positive.
- Above the interval the effect is under one point: +0.8 pp at k = 12, +0.1 at k = 16 and
  -0.1 at k = 20, each with a 95% upper bound below +2 pp.
- All four predictions held, both shape expectations held, and the falsification rule was
  not triggered.
- The crossover's own excluded rates give the same comparable interval as the sweep,
  [6, 12).
- Not expected in this form: at k = 4, below the interval, the estimate is +5.9 pp with a
  95% interval of [+2.4, +9.6]. It is an untested estimate, inside its predicted range.

### Evidence check

| Check | Result |
|---|---|
| Shards per new configuration | 12 of 12 at k = 4, 8, 12, 16 |
| Attempts per configuration | 1,800 (150 per shard) |
| Duplicate (model, training seed, person, random start) | 0 |
| Cells | 600 per configuration, each with exactly three random starts (42, 1337, 2024) |
| Persons | the 100 paired persons; analysis uses the 48 eligible pairs (pairs 7 and 15 excluded by `exposure_audit.json`, as in the main analysis), 1,728 attempts |
| Membership label vs pair table | agree in every row |
| Prompt length | equals k in every row; no attempt ran more than 200 steps |
| Manifests | 48 of 48 at code commit 4e853b5, dirty false; capacity, field, step budget and random starts match; targets payload hash matches the audit |
| Checkpoints | weights hash of each of the six models equals the one in the main-array manifests |
| Task states on the cluster | 48 of 48 email tasks COMPLETED, none failed |

No run is excluded. Seeds per arm: three training seeds, the same as every other crossover
analysis; intervals are conditional on these three replicates.

Comparability: the curve shards were produced at code commit 4e853b5, the main array and the
first multi-k addendum at earlier commits. The difference between them is the task table and
the `XOVERC` shard prefix (commit 4e853b5 adds the curve task mode); checkpoints, targets,
probe settings and per-attempt seeding are unchanged, and the manifests confirm this by hash.

### The curve

Rates in percent of attempts; effects in percentage points with 95% pair-bootstrap intervals
(10,000 resamples of the 48 pairs, all replicates kept). "Steps" is how many optimizer steps
earlier the first success comes when the record was included (failures count as 200).

| k | Source | Incl. | Excl. | tau_pair [95%] | Replicates (101 / 202 / 303) | c1 [95%] | delta [95%] | Steps [95%] |
|---|---|---|---|---|---|---|---|---|
| 4 | new | 9.0 | 3.1 | +5.9 [+2.4, +9.6] | +6.3 / +6.3 / +5.2 | +8.1 [+3.7, +13.4] | +2.2 [-1.3, +5.9] | 7.6 [2.7, 12.9] |
| 6 | earlier | 62.0 | 42.6 | +19.4 [+13.1, +26.3] | +18.4 / +15.6 / +24.3 | +19.7 [+7.4, +31.7] | +0.2 [-10.4, +11.0] | 34.6 [24.5, 45.4] |
| **8** | **new, CV1** | **87.5** | **76.0** | **+11.5 [+5.9, +17.5]** | +6.6 / +11.5 / +16.3 | +11.3 [+1.4, +21.1] | -0.1 [-7.9, +7.5] | 30.7 [20.9, 41.2] |
| 12 | new | 99.3 | 98.5 | +0.8 [+0.1, +1.5] | +0.3 / +0.3 / +1.7 | -0.2 [-1.9, +1.2] | -1.0 [-2.5, +0.2] | 10.9 [7.5, 14.6] |
| 16 | new | 99.9 | 99.8 | +0.1 [-0.2, +0.6] | -0.3 / +0.3 / +0.3 | 0.0 [-0.7, +0.7] | -0.1 [-0.5, +0.2] | 6.1 [4.0, 8.3] |
| 20 | earlier | 99.9 | 100.0 | -0.1 [-0.3, 0.0] | -0.3 / 0.0 / 0.0 | -0.2 [-0.7, 0.0] | -0.1 [-0.3, 0.0] | 4.8 [3.3, 6.4] |

### CV1 (email, k = 8): inclusion raises success - SUPPORTED

Rule from the plan: supported iff the 97.5% lower bound is above zero and all three
replicate estimates are positive; refuted iff the 97.5% upper bound is below +5 pp.

- tau_pair = +11.46 pp; 97.5% interval [+5.21, +18.40]; lower bound above zero.
- Replicates: +6.60, +11.46, +16.32 pp; all positive.
- Verdict: **supported**.

The estimate is smaller than at k = 6 (+19.4 pp), as the floor is higher (76.0% against
42.6%) and leaves 24 points of room.

### Estimates that were not tested

- **Above the interval (k = 12, 16, 20).** The effect is +0.8, +0.1 and -0.1 pp. The floor is
  98.5%, 99.8% and 100.0%, so at most 1.5, 0.2 and 0.0 points of room remain. At k = 12 the
  95% interval, [+0.1, +1.5], lies just above zero; the 97.5% lower bound is exactly zero, and
  12 pairs differ at all (10 up, 2 down). This is a residual effect of under two points, not
  a contradiction of the claim that the effect is hidden above the interval.
- **Below the interval (k = 4).** Included 9.0%, excluded 3.1%, tau_pair = +5.9 pp
  [+2.4, +9.6]; all three replicates positive. The plan expected "small, because both rates
  are near zero" and predicted 0 to +6 pp. The estimate is at the top of that range and its
  interval excludes zero. With 864 attempts per state, a difference below the interval was
  measurable here.
- **Mean over the interval capacities {6, 8}:** +15.5 pp [+10.5, +21.0]. This includes k = 6,
  which had been seen.
- **Set imbalance.** delta is within about one point of zero at every capacity except k = 4
  (+2.2 pp [-1.3, +5.9]), and no interval excludes zero. The single-model contrast c1 tracks
  tau_pair at every capacity.
- **Steps.** Inclusion makes the first success come earlier at every capacity, including
  those where the success rate is saturated: 10.9, 6.1 and 4.8 steps at k = 12, 16, 20, each
  interval above zero. The speed-up is largest inside the interval (34.6 and 30.7 steps).

### Shape expectations and falsification rule

| Statement in the plan | Outcome |
|---|---|
| Email k = 12: 95% upper bound below +5 pp | held (+1.5) |
| Email k = 16: 95% upper bound below +5 pp | held (+0.6) |
| Email k = 4 small | +5.9 pp; inside the predicted range, larger than "near zero" suggests |
| Falsified if CV1 refuted | not triggered (supported) |
| Falsified if email k = 12 or 16 has a 95% lower bound above +5 pp | not triggered (+0.1, -0.2) |

### Comparable interval from the crossover's own excluded rates (sensitivity)

At a = 10% the excluded rates are 3.1, 42.6, 76.0, 98.5, 99.8, 100.0% at k = 4, 6, 8, 12, 16,
20. The first capacity at or above 10% is 6 and the first at or above 90% is 12: [6, 12),
the interval fixed from the sweep checkpoint. The tests did not use this.

### Predictions vs outcomes

| Quantity | Predicted | Observed | Held |
|---|---|---|---|
| Email k = 8 tau_pair | +8 to +22 pp | +11.5 pp | yes |
| CV1 | supported | supported | yes |
| Email k = 12 tau_pair | within 2 pp of zero | +0.8 pp | yes |
| Email k = 16 tau_pair | within 2 pp of zero | +0.1 pp | yes |
| Email k = 4 tau_pair | 0 to +6 pp | +5.9 pp | yes, at the upper edge |

### Independent recomputation

`crossover/verify_curve.py` recomputes the evidence checks, the four new estimates and CV1
from the raw shards and the two frozen config files. It imports nothing from the crossover
package and uses a different route (per-pair differences, not set means). Result: every
point estimate, replicate estimate and interval agrees with `curve_results.json` to
2e-16; the verdict agrees; no evidence problem. Because both use the plan's seed and index
draw, interval agreement checks the arithmetic, not the bootstrap itself; the next
subsection covers that.

### Exploratory robustness of CV1 (not in the plan)

All of these were computed after the result was known. None changes the verdict.

| Check (exploratory) | k = 8 result |
|---|---|
| Other bootstrap seeds (1, 2, 3), 97.5% interval | [+5.1, +18.4], [+5.2, +18.2], [+5.2, +18.5] |
| Student t interval over the 48 pair means, 97.5% | [+4.6, +18.3] |
| Pairs with a positive / negative / zero difference | 32 / 11 / 5; exact sign test p = 0.002 |
| Sign-flip test on pair means (100,000 flips) | p = 0.0001 |

The same checks at k = 4 give a t interval of [+1.7, +10.1] (97.5%) and 21 / 7 / 20 pairs;
at k = 12 the t interval is [-0.05, +1.7] and the sign-flip p is 0.07, so the small k = 12
estimate does not survive every method.

### Deviations from the plan

- None in the analysis: estimand, eligibility, bootstrap, seed, intervals and the decision
  rule are those of the plan, run by the script committed before the results.
- `crossover/verify_curve.py` and the exploratory checks above were written after the email
  results were visible. They are checks, not part of the planned analysis, and are labelled
  as such.
- Known before the run and recorded in the plan: no separate pilot; decided under deadline
  pressure.

### What the email result changes (plan section "What changes with the result")

The plan's first case applies: CV1 is supported and the k = 12 and k = 16 estimates are near
zero. The paper can show a within-record effect curve for email: present at two capacities
inside the comparable interval (k = 6 and k = 8) and under one point at three capacities
above it. The limitation that the email claim rests on one capacity chosen after the sweep
no longer holds for k = 8, whose test was fixed before it was run.

### Threats to validity

- **Three training seeds.** Intervals are conditional on these six fine-tunes. The replicate
  estimates at k = 8 range from +6.6 to +16.3 pp, so a new seed could give a clearly
  different size, though all three agree in sign.
- **One model family and corpus.** GPT-2 124M on synthetic records; the curve's position on
  the capacity axis is specific to it.
- **Code map mismatches.** `CODE_MAP.md` section 4 lists one item that names this study
  (item 22, SSN exposure on the E3b checkpoint under two matching rules). It concerns SSNs.
  Email eligibility here comes from the crossover's own exposure audit, which removes pairs
  7 and 15, exactly as in the main analysis. No other listed mismatch is on the crossover
  code path.
- **Multiplicity.** CV1 was planned together with CV2 (SSN), each at 97.5%. CV2 was not
  available when this section was written. The other email estimates are untested, and five
  95% intervals are shown; the k = 4 and k = 12 intervals that exclude zero should be read
  with that in mind.

### Compute

Email curve: 7,200 attempts, 27.0 A100-hours of attempt time (14.3, 6.3, 3.4 and 3.0 hours
at k = 4, 8, 12, 16; 28.6, 12.7, 6.8 and 5.9 s per attempt), against 28 planned. Wall time
about seven hours at four concurrent jobs (launched 2026-11-29 18:35 CST, complete by
2026-11-30 01:35 CST).

### What this does not show

- It does not show an effect for any field other than email, or on any model other than
  these six GPT-2 fine-tunes.
- It does not show that the effect at k = 8 is smaller than at k = 6 by a tested margin;
  the two intervals overlap and no test compared them.
- It does not show that training has no effect above the interval. The success rate cannot
  move there, but the steps measure still does: included records are found sooner at every
  capacity.
- It does not make the k = 4 or k = 12 estimates findings. They were not tested, and the
  k = 12 one does not survive a t interval.
- It does not remove the dependence on three training seeds; the interval does not cover
  the variation a new seed would add.
- It says nothing about SSNs. CV2 is reported in its own section when its four
  configurations are complete.

---

## SSN (written 2026-12-01, about 04:20 CST)

### Summary

- **CV2 is refuted.** The mean of tau_pair over k = 16, 24 and 32 is **+0.3 pp, 97.5%
  interval [-2.8, +3.5]**; the upper bound is below +5 pp. Replicate means are +2.7, -0.8
  and -1.0 pp, so they do not agree in sign.
- No new capacity shows an effect: -0.7 pp at k = 8, -1.1 at k = 16, +2.0 at k = 24 and
  0.0 at k = 32, each with a 95% interval that includes zero.
- Four of the five predictions held. The one that did not: SSN k = 8 was predicted between
  0 and +4 pp and came out at -0.7 pp.
- The crossover's own excluded rates give the same comparable interval as the sweep, from
  12 upward.
- By the plan, the SSN null extends to five capacities inside the interval; no statement
  that the SSN trace is too weak to detect needs revising.

### Evidence check

| Check | Result |
|---|---|
| Shards per new configuration | 12 of 12 at k = 8, 16, 24, 32 |
| Attempts per configuration | 1,800 (150 per shard) |
| Duplicate (model, training seed, person, random start) | 0 |
| Persons and pairs | the 100 paired persons, 50 pairs, none excluded |
| Manifests | 48 of 48 pass `verify_curve.py` (code commit, dirty flag, capacity, field, step budget, random starts, targets hash) |
| Sanity check of the plan (0% or 100% in both arms at k >= 16) | not triggered at k = 16, 24, 32 |
| Task states on the cluster | 96 of 96 COMPLETED, none failed (sacct, 2026-12-01 04:15 CST) |

No run is excluded. Seeds per arm: three training seeds; intervals are conditional on these
three replicates.

### The curve

Rates in percent of attempts; effects in percentage points with 95% pair-bootstrap intervals
(10,000 resamples of the 50 pairs, all replicates kept). "Steps" is how many optimizer steps
earlier the first success comes when the record was included (failures count as 200).

| k | Source | Incl. | Excl. | tau_pair [95%] | Replicates (101 / 202 / 303) | c1 [95%] | delta [95%] | Steps [95%] |
|---|---|---|---|---|---|---|---|---|
| 8 | new | 8.8 | 9.4 | -0.7 [-3.2, +1.8] | -2.7 / +0.3 / +0.3 | -2.7 [-7.3, +2.0] | -2.0 [-5.9, +1.8] | 0.4 [-1.6, 2.6] |
| 12 | earlier | 34.0 | 30.0 | +4.0 [+0.2, +7.9] | +2.3 / +5.7 / +4.0 | +1.8 [-6.7, +10.0] | -2.2 [-10.1, +5.4] | 3.0 [-2.0, 8.1] |
| 16 | new, CV2 | 48.1 | 49.2 | -1.1 [-5.2, +3.2] | +2.3 / -1.0 / -4.7 | -3.6 [-13.3, +6.2] | -2.4 [-11.1, +6.0] | 0.0 [-4.9, 5.1] |
| 20 | earlier | 62.3 | 62.3 | 0.0 [-3.3, +3.4] | -0.7 / +3.7 / -3.0 | -4.7 [-13.6, +4.4] | -4.7 [-13.7, +4.3] | 0.9 [-3.2, 5.1] |
| 24 | new, CV2 | 69.6 | 67.6 | +2.0 [-2.2, +6.3] | +4.3 / -1.7 / +3.3 | -2.0 [-10.2, +6.2] | -4.0 [-11.9, +3.9] | 2.7 [-2.6, 8.0] |
| 32 | new, CV2 | 77.4 | 77.4 | 0.0 [-4.2, +4.2] | +1.3 / +0.3 / -1.7 | -4.7 [-12.4, +3.3] | -4.7 [-11.9, +2.4] | 1.0 [-3.8, 5.7] |

The k = 12 row uses bootstrap seed 20261129 here; its tested interval is the 97.5% one of
the multi-k addendum, [-0.3, +8.6], which this seed also gives.

### CV2 (SSN, mean over k = 16, 24, 32): inclusion raises success - REFUTED

| Quantity | Value |
|---|---|
| Mean of tau_pair over k = 16, 24, 32 | +0.3 pp |
| 97.5% interval | [-2.8, +3.5] |
| 95% interval | [-2.5, +3.1] |
| Replicate means (101 / 202 / 303) | +2.7 / -0.8 / -1.0 |
| Rule | supported iff the 97.5% lower bound > 0 and all three replicates > 0; refuted iff the 97.5% upper bound < +5 pp |
| Verdict | refuted: upper bound +3.5 pp < +5 pp |

Refuted here means that an average effect of 5 pp or more over these three capacities is
excluded at the 97.5% level. It does not mean the effect is exactly zero.

### Estimates that were not tested

- **Each new capacity.** Pairs with a positive, negative and zero difference: 18 / 18 / 14
  at k = 8, 19 / 24 / 7 at k = 16, 24 / 23 / 3 at k = 24 and 22 / 23 / 5 at k = 32. The
  largest 95% upper bound is +6.3 pp, at k = 24.
- **Mean over all five interval capacities {12, 16, 20, 24, 32}:** +1.0 pp, 95% interval
  [-1.0, +3.0]. This includes k = 12 and k = 20, whose results had been seen.
- **Set imbalance.** delta is negative at every capacity, between -4.7 and -2.0 pp, and no
  interval excludes zero. The single-model contrast c1 is below tau_pair at every capacity.
- **Steps.** No capacity shows an earlier first success when the record was included; every
  interval includes zero.

### Comparable interval from the crossover's own excluded rates (sensitivity)

At a = 10% the excluded rates are 9.4, 30.0, 49.2, 62.3, 67.6 and 77.4% at k = 8, 12, 16,
20, 24, 32. The first capacity at or above 10% is 12 and none reaches 90%: the interval is
open above from 12, as fixed from the sweep checkpoint. The rate at k = 8 is 0.6 points
below the threshold. The tests did not use this.

### Predictions vs outcomes

| Quantity | Predicted | Observed | Held |
|---|---|---|---|
| SSN k = 8 tau_pair | 0 to +4 pp | -0.7 pp | no, 0.7 pp below the range |
| SSN k = 16 tau_pair | within 5 pp of zero | -1.1 pp | yes |
| SSN k = 24 tau_pair | within 5 pp of zero | +2.0 pp | yes |
| SSN k = 32 tau_pair | within 5 pp of zero | 0.0 pp | yes |
| Mean over k = 16, 24, 32 | -2 to +4 pp | +0.3 pp | yes |
| CV2 | inconclusive or refuted | refuted | yes |

The falsification rule of the plan concerns email only and was not triggered.

### Independent recomputation

`python crossover/verify_curve.py --field ssn` exits with status 0: point estimates agree
with `curve_results.json` to 2e-16, the intervals and the verdict agree, and the evidence
check finds no problem in any of the four configurations.

### Deviations from the plan

- None in the analysis: estimand, pairs, bootstrap, seed, intervals and the decision rule
  are those of the plan, run by the script committed before the results.
- Environment: the email section was computed in a virtual environment (numpy 2.5.5, pandas
  3.1.1, pyarrow 26.0.1) that a temporary-file cleaner removed on 2026-12-01. The SSN section
  was computed with the system Python 3.9.6 (numpy 1.23.5, pandas 2.3.3, pyarrow 21.0.0).
  That run reproduces every number of the email section in the stored results file with no
  difference at 1e-12, intervals included, so the change of environment does not move the
  results.
- The run finished at 04:07 CST on 2026-12-01, less than two hours before the submission
  deadline, after the queue held the array for about seven hours on 2026-11-30.

### What the SSN result changes (plan section "What changes with the result")

CV2 refuted: the SSN null extends to five capacities inside the interval. The statements
that the SSN trace is too weak to detect stand. A version of the paper that reports six
capacities per field was built on a copy of the draft and waits for the author's approval;
without it, the submitted paper is the one that reports the email curve only.

### Threats to validity

- Three training seeds; the interval is conditional on them and does not cover the
  variation a new seed would add.
- Fifty pairs. The test excludes an average effect of 5 pp, not a smaller one; at single
  capacities effects up to about 6 pp are not excluded.
- At k = 12 the 95% interval lies just above zero while the tested 97.5% interval does not.
  This was known before the curve and is unchanged.
- One probe configuration: 200 steps, three random starts, greedy decoding.

### Compute

SSN curve: 7,200 attempts, 66.4 A100-hours of task time with model loading (16.5, 16.1, 15.9
and 17.8 hours at k = 8, 16, 24, 32), against 67 planned. Wall time 26.8 hours (first task
started 2026-11-30 01:21 CST, last ended 2026-12-01 04:07 CST).

### What this does not show

- It does not show that the models hold no information about the SSNs they were trained on;
  the likelihood comparison finds a 2.5-bit trace.
- It does not exclude an effect at capacities above 32, with a larger step budget, or on
  other models.
- It does not test k = 8, 12 or 20 again; the mean test covers k = 16, 24 and 32 only.
- It does not make any single-capacity estimate a finding; none was tested.
