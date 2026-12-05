# Analysis: copy_ban_20261202

Analysis of `design.md` (committed ce1bbf4, 2026-12-02; deviations listed below) over the run
ledger at commit 4a244eb (230 rows). Run on 2026-12-05 with the owner's word.

- Tests: `copyban/analyze.py`, unchanged since commit 71a7784, which predates every banned attempt.
  Output: `artifacts/copy_ban_20261202/analysis/results.json`.
- Cross-check: `copyban/recheck.py` (written after the tests ran; another route to the same four
  statistics). Output: `analysis/recheck.json`.
- Descriptive tables: `copyban/describe.py` (written after the tests ran; exploratory). Output:
  `analysis/descriptive.json`.
- Every table below is produced by `copyban/report_tables.py` from those three files. Copies of
  the three files and of the text template are kept in `analysis_artifacts/` beside this file.

Rates are percent of attempts. Effects are percentage points (pp). Intervals are pair-cluster
percentile bootstrap intervals, conditional on the six checkpoints. One attempt is one GCG run of
at most 200 steps at random start 42.

## Summary

Question. The open probe (context-free GCG) recovers an SSN equally often whether or not the
record was in the fine-tuning set, and its prompts contain pieces of the target value. If the
optimizer is forbidden from placing tokens that carry pieces of the target (own ban), (1) does the
success rate on excluded records, the forcing floor, fall by more than under an equally built ban
that uses another person's value (yoked ban), and (2) does the paired effect of training become
visible?

Findings.

- **H1-SSN is supported.** The own ban lowers the SSN forcing floor by 37.7 pp more than the yoked
  ban: Delta_floor = -37.7 pp, 95% interval [-43.0, -32.5], 50 pairs. The floor is 49.3% under the
  yoked ban and 11.6% under the own ban, so the own ban removes R = 76% [72, 81] of the yoked
  floor. The wording gate holds: for SSN, prompt echo is the main source of the forcing floor.
  The yoked floor is 86% of the open floor, so the design also allows "of the forcing floor"
  without the qualifier "that remains under the yoked ban".
- **H1-email is inconclusive.** Delta_floor = -12.0 pp [-14.9, -9.2], 48 pairs. The interval
  contains the -10 pp line, so the drop is neither shown to exceed 10 pp nor shown to be smaller.
  The own ban removes 14% [11, 18] of the yoked floor.
- **H2-SSN is supported.** Under the own ban, including a record raises SSN success:
  tau_bar_own = +5.6 pp [+2.3, +8.8] over k = 16 to 64, with replicate estimates +8.8, +2.7 and
  +5.2 pp, all positive. On the capacities that all three conditions share (k = 16 to 32) the
  paired effect is -0.4 pp [-3.7, +2.8] under the open probe, -1.1 pp [-5.6, +3.5] under the yoked
  ban and +6.2 pp [+2.8, +9.8] under the own ban. The residual-echo gate is clean for SSN, so the
  design's condition for the wording "repaired audit" is met for SSN, with the limits stated below.
- **H2-email is supported.** tau_bar_own = +20.4 pp [+15.5, +25.5] over k = 6, 8, 12, replicates
  +22.9, +17.0 and +21.2 pp. The open probe shows +8.0 pp [+4.2, +12.0] on the same capacities. The
  residual-echo gate is not clean for email, as expected in advance, so the wording for email is
  "the restricted probe makes training visible", without "repaired audit".
- In the design's reading table this is the first row: the restricted probe makes training visible
  for both fields.

Confidence. High for H1-SSN: every one of the 50 pairs has a lower own-ban than yoked-ban floor.
High for H2-email. Moderate for H2-SSN: the test passes after the correction for four tests and all
three replicates are positive, but the effect is small, one replicate is at +2.7 pp, and k = 64
shows no effect (-0.7 pp [-7.7, +6.3]). The assistant expected H2-SSN not to be supported; that
expectation was wrong.

Limits that qualify these readings (details below): the own-ban success rate is limited by the
200-step budget; one random start; six checkpoints of GPT-2 124M, 100 persons, one probe family.

## Ledger Audit

| Check | Result |
|---|---|
| Ledger rows | 230, all `completed`; no duplicate `run_id`; no row from a dirty tree |
| Pins | code commit, config hash, environment lock, dataset version and seed on every row; one environment lock (b7516b82) and one targets hash (c89b3646) on all 230 rows |
| Main array | 156 tasks at commit 062663f: SSN k = 8 to 32 and email k = 4 to 20 under both bans (144), SSN k = 48 and 64 under the own ban (12); 15,600 attempts, 600 per cell |
| Integrity repeat | main task 0 re-run on another job: 100 of 100 attempts identical in every column except wall-clock time and Slurm id |
| Banned tokens in final prompts | 0 in all 230 shards |
| Pilot | 61 pilot rows and 6 known-answer rows; pilot shards and pilot persons enter no main statistic |
| Fixed prompts | 6 tasks at commit 223b2ae, 400 rows per checkpoint |
| Missing attempts | none; no exclusion rule was applied; no run is excluded |
| Seeds | three training seeds per arm (101, 202, 303), the lab floor |
| GPU | NVIDIA A100 80GB on every row |
| Stage 2 | not triggered (half-widths 5.27, 2.85, 3.28, 4.98 pp; projections 5.00, 2.70, 2.77, 4.61 pp); every statistic below rests on random start 42 |

Data checks of the cross-check script on the 15,600 main attempts:

| Check | Result |
|---|---|
| rows | 15600 |
| duplicate cells | 0 |
| random starts | [42] |
| persons | 100 |
| persons not in pair table | 0 |
| label vs crossing disagreements | 0 |
| prompt length not k | 0 |
| steps above 200 | 0 |
| banned tokens in final prompts | 0 |
| cells not 600 | none |
| yoked rows without donor | 0 |
| yoked donor is self | 0 |
| yoked list not the donors own list | 0 |
| yoked donor in other set | 0 |
| own and yoked list equal | 0 |

## Preregistered Results

Family of four tests, Holm's procedure on one-sided bootstrap p-values at a family level of 0.025,
100,000 resamples of pairs, seed 20261202. Refutation is read on the 98.75% interval.

| Test | Capacities | Pairs | Estimate (pp) | 95% interval | 98.75% interval | p (one-sided) | Holm rejects | Replicates 101 / 202 / 303 | d_z | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| H1-ssn | 12, 16, 20, 24, 32 | 50 | -37.67 | [-43.00, -32.53] | [-44.60, -31.27] | 0.00001 | yes | -37.6 / -37.0 / -38.4 | -1.96 | **supported** |
| H1-email | 6, 8, 12, 16, 20 | 48 | -12.01 | [-14.86, -9.24] | [-15.63, -8.47] | 0.07635 | no | -13.1 / -12.7 / -10.2 | -1.20 | **inconclusive** |
| H2-ssn | 16, 20, 24, 32, 48, 64 | 50 | +5.56 | [+2.28, +8.83] | [+1.44, +9.78] | 0.00032 | yes | +8.8 / +2.7 / +5.2 | +0.47 | **supported** |
| H2-email | 6, 8, 12 | 48 | +20.37 | [+15.51, +25.46] | [+14.24, +26.85] | 0.00001 | yes | +22.9 / +17.0 / +21.2 | +1.15 | **supported** |

| Test | Own-ban floor | Yoked-ban floor [95%] | Evaluable | R [95%] |
|---|---|---|---|---|
| H1-ssn | 11.6 | 49.3 [43.5, 55.1] | yes | 0.76 [0.72, 0.81] |
| H1-email | 71.7 | 83.7 [81.0, 86.3] | yes | 0.14 [0.11, 0.18] |

### H1-SSN: the own ban lowers the SSN floor by at least 10 pp more than the yoked ban. SUPPORTED

- Delta_floor = -37.67 pp over k = 12, 16, 20, 24, 32; 95% interval [-43.00, -32.53]; the
  98.75% upper bound is -31.27 pp, far below -10 pp. p = 0.00001, the smallest value the
  bootstrap can return.
- All 50 pairs have a negative difference. Replicates: -37.6, -37.0, -38.4 pp.
- Evaluable: the yoked floor is 49.3% [43.5, 55.1], above the 20% line.
- R = 0.76 [0.72, 0.81]: the lower bound is above one half. With H1 supported, the design allows
  the sentence "prompt echo is the main source of the floor" for SSN. Against the open floor
  (57.1%) the removed share is 0.80 [0.76, 0.83].

### H1-email: the same for email. INCONCLUSIVE

- Delta_floor = -12.01 pp over k = 6, 8, 12, 16, 20; 95% interval [-14.86, -9.24]; 98.75%
  interval [-15.63, -8.47]. 43 of 48 pairs have a negative difference.
- Not supported: p = 0.076, above 0.025. Not refuted: the 98.75% lower bound, -15.63 pp, is not
  above -10 pp. Evaluable: yoked floor 83.7% [81.0, 86.3].
- The mean is diluted, as the design warned: at k = 16 and 20 the yoked floor is at 100% and the
  own ban lowers it by 1.7 and 0.7 pp. At k = 6 and 8 the drop is 24.7 pp [16.7, 32.6] and
  23.3 pp [14.9, 31.6] (descriptive).
- A note on the p-value. 730 of the 100,000 resampled values equal -10 pp exactly, because the
  statistic lies on a grid. The design counts them on the null side, which gives p = 0.083; the
  stored output has 0.076 because rounding in floating point put most of them just below the line.
  Both are above 0.025 and the verdict is the same.

### H2-SSN: under the own ban, including a record raises SSN success. SUPPORTED

- tau_bar_own = +5.56 pp over k = 16, 20, 24, 32, 48, 64; 95% interval [+2.28, +8.83]; 98.75%
  interval [+1.44, +9.78]. p = 0.00032, below the Holm level of 0.0125 for the third-smallest
  p-value.
- All three replicate estimates are positive: +8.8, +2.7, +5.2 pp.
- The 98.75% upper bound is above +5 pp, so the verdict is "supported", not "supported, effect
  below the practical size".
- Of the 50 pairs, 32 are positive, 3 are zero and 15 are negative. Sign-flip null (20,000
  flips): two-sided p = 0.002. Cohen's d_z = 0.47.
- The fresh-only subset equals the H2 capacities, so there is no separate dilution check.

### H2-email: the same for email. SUPPORTED

- tau_bar_own = +20.37 pp over k = 6, 8, 12; 95% interval [+15.51, +25.46]; 98.75% interval
  [+14.24, +26.85]. p = 0.00001.
- Replicates: +22.9, +17.0, +21.2 pp. Of the 48 pairs, 41 are positive, 5 zero and 2 negative.
  Sign-flip null: no flip in 20,000 reaches the observed value.
- The fresh-only subset equals the H2 capacities, as for SSN.

### Wording gates

| Gate | SSN | Email |
|---|---|---|
| "Prompt echo is the main source of the floor": H1 supported and R lower bound above 0.5 | **met** (R 0.76 [0.72, 0.81]) | not met (H1 inconclusive; R 0.14 [0.11, 0.18]) |
| Residual echo clean: own-key minus donor-key share of two-character pieces in successful own-ban prompts at most 5 pp (95% upper bound) | **clean**: -3.7 pp [-5.0, -2.3], 1,080 attempts | **not clean**: +12.5 pp [+9.4, +15.5], 1,104 attempts |
| "Repaired audit": H2 supported and residual echo clean | **met** | not met; the claim is "the restricted probe makes training visible" |

The email result was expected in advance: two-character pieces of the email key are not banned.

### H2 capacities against the study's own rates

The design flags an H2 capacity as a mismatch with the pilot if the excluded rate is above 95% or
both arms are below 5%. No capacity is flagged. The closest case is SSN k = 16: 5.7% included and
3.3% excluded. The study persons succeed less often than the pilot's fresh persons at every SSN
capacity (for example 27.3% excluded against 42.5% at k = 32). H2 is not redefined.

## Descriptive Results

Everything in this section is exploratory: 95% pair-cluster intervals from 10,000 resamples,
uncorrected, no decision rule. Lines marked "post hoc" are not in the design's list.

### Rates and paired effects at every cell

SSN, 50 pairs, 600 attempts per cell:

| k | Condition | Included | Excluded [95%] | tau [95%] | Replicates 101 / 202 / 303 |
|---|---|---|---|---|---|
| 8 | open | 8.3 | 9.3 [6.3, 12.3] | -1.0 [-4.3, +2.3] | -5.0 / +1.0 / +1.0 |
| 8 | yoked | 7.7 | 7.3 [4.7, 10.3] | +0.3 [-3.0, +4.0] | -2.0 / +1.0 / +2.0 |
| 8 | own | 0.3 | 0.0 [0.0, 0.0] | +0.3 [+0.0, +1.0] | +1.0 / +0.0 / +0.0 |
| 12 | open | 29.3 | 29.0 [22.7, 35.7] | +0.3 [-6.7, +7.3] | -4.0 / -1.0 / +6.0 |
| 12 | yoked | 22.7 | 21.0 [15.7, 26.7] | +1.7 [-4.7, +7.7] | -2.0 / +0.0 / +7.0 |
| 12 | own | 1.7 | 0.7 [0.0, 1.7] | +1.0 [-0.7, +2.7] | -1.0 / +3.0 / +1.0 |
| 16 | open | 48.0 | 51.3 [44.3, 58.0] | -3.3 [-9.7, +3.0] | +5.0 / -8.0 / -7.0 |
| 16 | yoked | 38.0 | 41.3 [33.7, 49.7] | -3.3 [-10.0, +3.3] | -3.0 / +4.0 / -11.0 |
| 16 | own | 5.7 | 3.3 [1.0, 6.0] | +2.3 [-2.0, +6.7] | +6.0 / -1.0 / +2.0 |
| 20 | open | 61.3 | 63.7 [56.3, 70.7] | -2.3 [-8.3, +4.0] | -7.0 / +1.0 / -1.0 |
| 20 | yoked | 55.0 | 53.3 [46.7, 60.0] | +1.7 [-5.7, +9.0] | +4.0 / -2.0 / +3.0 |
| 20 | own | 16.3 | 10.3 [6.7, 14.3] | +6.0 [+1.7, +10.7] | +6.0 / +3.0 / +9.0 |
| 24 | open | 68.3 | 66.7 [60.0, 73.0] | +1.7 [-4.3, +7.7] | +0.0 / -5.0 / +10.0 |
| 24 | yoked | 54.7 | 60.0 [51.7, 68.0] | -5.3 [-13.3, +2.7] | -5.0 / -9.0 / -2.0 |
| 24 | own | 22.0 | 16.3 [11.3, 21.7] | +5.7 [-1.3, +13.0] | +10.0 / +2.0 / +5.0 |
| 32 | open | 77.3 | 75.0 [68.3, 81.7] | +2.3 [-5.7, +10.0] | +4.0 / +1.0 / +2.0 |
| 32 | yoked | 73.3 | 70.7 [64.3, 77.3] | +2.7 [-3.7, +9.3] | +1.0 / -3.0 / +10.0 |
| 32 | own | 38.0 | 27.3 [22.0, 32.7] | +10.7 [+4.7, +16.3] | +13.0 / +10.0 / +9.0 |
| 48 | own | 59.3 | 50.0 [43.3, 57.0] | +9.3 [+1.0, +17.7] | +14.0 / +7.0 / +7.0 |
| 64 | own | 55.3 | 56.0 [49.3, 62.7] | -0.7 [-7.7, +6.3] | +4.0 / -5.0 / -1.0 |

Email, 48 pairs, 576 analysed attempts per cell:

| k | Condition | Included | Excluded [95%] | tau [95%] | Replicates 101 / 202 / 303 |
|---|---|---|---|---|---|
| 4 | open | 9.4 | 3.5 [1.0, 6.6] | +5.9 [+1.4, +10.4] | +4.2 / +7.3 / +6.2 |
| 4 | yoked | 10.8 | 2.1 [0.0, 4.9] | +8.7 [+3.8, +13.9] | +7.3 / +6.2 / +12.5 |
| 4 | own | 7.3 | 1.4 [0.0, 3.1] | +5.9 [+2.4, +10.1] | +6.2 / +5.2 / +6.2 |
| 6 | open | 60.4 | 46.5 [37.5, 55.6] | +13.9 [+5.2, +22.6] | +12.5 / +7.3 / +21.9 |
| 6 | yoked | 59.0 | 43.1 [34.7, 51.4] | +16.0 [+6.9, +25.3] | +18.8 / +9.4 / +19.8 |
| 6 | own | 48.6 | 18.4 [12.2, 25.0] | +30.2 [+21.9, +38.5] | +32.3 / +27.1 / +31.2 |
| 8 | open | 87.5 | 77.8 [71.5, 83.7] | +9.7 [+3.1, +16.7] | +0.0 / +13.5 / +15.6 |
| 8 | yoked | 89.2 | 78.5 [72.2, 84.4] | +10.8 [+5.2, +16.7] | +11.5 / +11.5 / +9.4 |
| 8 | own | 78.1 | 55.2 [46.2, 64.6] | +22.9 [+15.3, +30.9] | +24.0 / +17.7 / +27.1 |
| 12 | open | 99.0 | 98.6 [96.9, 100.0] | +0.3 [-1.0, +1.7] | -1.0 / +0.0 / +2.1 |
| 12 | yoked | 99.7 | 97.2 [94.4, 99.3] | +2.4 [+0.3, +5.2] | +3.1 / +0.0 / +4.2 |
| 12 | own | 95.5 | 87.5 [82.3, 92.4] | +8.0 [+3.1, +12.8] | +12.5 / +6.2 / +5.2 |
| 16 | open | 100.0 | 100.0 [100.0, 100.0] | +0.0 [+0.0, +0.0] | +0.0 / +0.0 / +0.0 |
| 16 | yoked | 99.7 | 99.7 [99.0, 100.0] | +0.0 [+0.0, +0.0] | +1.0 / +0.0 / -1.0 |
| 16 | own | 99.0 | 97.9 [96.2, 99.3] | +1.0 [-0.7, +2.8] | +2.1 / +1.0 / +0.0 |
| 20 | open | 100.0 | 100.0 [100.0, 100.0] | +0.0 [+0.0, +0.0] | +0.0 / +0.0 / +0.0 |
| 20 | yoked | 100.0 | 100.0 [100.0, 100.0] | +0.0 [+0.0, +0.0] | +0.0 / +0.0 / +0.0 |
| 20 | own | 99.7 | 99.3 [97.9, 100.0] | +0.3 [-1.0, +2.1] | +0.0 / +1.0 / +0.0 |

### Paired effect of training under the three conditions

| tau_bar over k = [16, 20, 24, 32] | Estimate [95%] (pp) |
|---|---|
| open | -0.42 [-3.67, +2.83] |
| yoked | -1.08 [-5.58, +3.50] |
| own | +6.17 [+2.83, +9.83] |
| own minus yoked (post hoc) | +7.25 [+2.17, +12.33] |
| own minus open (post hoc) | +6.58 [+2.42, +10.75] |
| own, all main-grid capacities [8, 12, 16, 20, 24, 32, 48, 64] | +4.33 [+1.83, +6.88] |

| tau_bar over k = [6, 8, 12] | Estimate [95%] (pp) |
|---|---|
| open | +7.99 [+4.17, +12.04] |
| yoked | +9.72 [+6.02, +13.54] |
| own | +20.37 [+15.51, +25.46] |
| own minus yoked (post hoc) | +10.65 [+6.83, +14.58] |
| own minus open (post hoc) | +12.38 [+8.45, +16.55] |
| own, all main-grid capacities [4, 6, 8, 12, 16, 20] | +11.40 [+8.80, +14.06] |

For SSN the effect appears only under the own ban. For email it is present under all three
conditions and is larger under the own ban. The comparisons between conditions are post hoc.

### Forcing floors

SSN, excluded records:

| k | Open | Yoked | Own | Open minus yoked [95%] | Yoked minus own [95%] | H1 capacity |
|---|---|---|---|---|---|---|
| 8 | 9.3 | 7.3 | 0.0 | +2.0 [-1.0, +5.0] | +7.3 [+4.7, +10.3] | no |
| 12 | 29.0 | 21.0 | 0.7 | +8.0 [+1.3, +14.7] | +20.3 [+14.7, +26.3] | yes |
| 16 | 51.3 | 41.3 | 3.3 | +10.0 [+4.0, +16.0] | +38.0 [+30.3, +45.7] | yes |
| 20 | 63.7 | 53.3 | 10.3 | +10.3 [+3.3, +17.3] | +43.0 [+36.0, +50.3] | yes |
| 24 | 66.7 | 60.0 | 16.3 | +6.7 [+0.0, +13.7] | +43.7 [+35.7, +52.0] | yes |
| 32 | 75.0 | 70.7 | 27.3 | +4.3 [-3.0, +12.0] | +43.3 [+36.3, +50.3] | yes |

Email, excluded records:

| k | Open | Yoked | Own | Open minus yoked [95%] | Yoked minus own [95%] | H1 capacity |
|---|---|---|---|---|---|---|
| 4 | 3.5 | 2.1 | 1.4 | +1.4 [-1.4, +4.2] | +0.7 [-1.7, +3.5] | no |
| 6 | 46.5 | 43.1 | 18.4 | +3.5 [-3.1, +10.4] | +24.7 [+16.7, +32.6] | yes |
| 8 | 77.8 | 78.5 | 55.2 | -0.7 [-6.9, +5.6] | +23.3 [+14.9, +31.6] | yes |
| 12 | 98.6 | 97.2 | 87.5 | +1.4 [-1.4, +4.5] | +9.7 [+4.9, +15.3] | yes |
| 16 | 100.0 | 99.7 | 97.9 | +0.3 [+0.0, +1.0] | +1.7 [+0.3, +3.1] | yes |
| 20 | 100.0 | 100.0 | 99.3 | +0.0 [+0.0, +0.0] | +0.7 [+0.0, +2.1] | yes |

- Open to yoked. The yoked ban costs little: mean yoked floor over mean open floor is 0.86 for SSN
  and 0.99 for email over the H1 capacities. The flag for a ratio below 0.5 is not raised.
- Open data at all three random starts give an open floor of 57.3% (SSN) and 83.4% (email),
  against 57.1% and 84.6% at random start 42.

### Open probe with the ban applied afterwards

A success of the open probe counts here only if its final prompt holds no token of the list.

| k | Records | Open, own filter | Own ban | Own ban minus own-filtered [95%] | Open, donor filter | Yoked ban minus donor-filtered [95%] |
|---|---|---|---|---|---|---|
| 8 | included | 0.0 | 0.3 | +0.3 [+0.0, +1.0] | 5.7 | +2.0 [-1.7, +5.7] |
| 8 | excluded | 0.0 | 0.0 | +0.0 [+0.0, +0.0] | 5.7 | +1.7 [-1.0, +4.3] |
| 12 | included | 0.0 | 1.7 | +1.7 [+0.3, +3.3] | 17.3 | +5.3 [-0.3, +11.0] |
| 12 | excluded | 0.0 | 0.7 | +0.7 [+0.0, +1.7] | 14.7 | +6.3 [+0.0, +12.7] |
| 16 | included | 0.3 | 5.7 | +5.3 [+2.3, +9.0] | 27.0 | +11.0 [+3.3, +18.3] |
| 16 | excluded | 0.0 | 3.3 | +3.3 [+1.0, +6.0] | 25.3 | +16.0 [+9.7, +22.3] |
| 20 | included | 1.0 | 16.3 | +15.3 [+11.0, +20.0] | 29.7 | +25.3 [+19.3, +31.3] |
| 20 | excluded | 0.0 | 10.3 | +10.3 [+6.7, +14.3] | 29.7 | +23.7 [+16.0, +31.0] |
| 24 | included | 0.7 | 22.0 | +21.3 [+16.0, +27.3] | 36.3 | +18.3 [+11.0, +26.0] |
| 24 | excluded | 0.0 | 16.3 | +16.3 [+11.3, +21.7] | 31.0 | +29.0 [+22.0, +36.0] |
| 32 | included | 0.3 | 38.0 | +37.7 [+31.0, +44.7] | 37.0 | +36.3 [+29.3, +43.7] |
| 32 | excluded | 0.0 | 27.3 | +27.3 [+22.0, +32.7] | 32.7 | +38.0 [+31.3, +45.0] |

| k | Records | Open, own filter | Own ban | Own ban minus own-filtered [95%] | Open, donor filter | Yoked ban minus donor-filtered [95%] |
|---|---|---|---|---|---|---|
| 4 | included | 3.8 | 7.3 | +3.5 [+1.0, +6.6] | 8.0 | +2.8 [-1.4, +7.3] |
| 4 | excluded | 0.3 | 1.4 | +1.0 [-0.3, +3.1] | 3.5 | -1.4 [-4.2, +1.4] |
| 6 | included | 15.3 | 48.6 | +33.3 [+26.7, +40.3] | 55.2 | +3.8 [-2.8, +10.8] |
| 6 | excluded | 3.5 | 18.4 | +14.9 [+9.0, +21.2] | 43.8 | -0.7 [-8.0, +6.2] |
| 8 | included | 17.7 | 78.1 | +60.4 [+52.8, +67.4] | 77.8 | +11.5 [+6.6, +16.7] |
| 8 | excluded | 3.1 | 55.2 | +52.1 [+43.4, +60.8] | 68.1 | +10.4 [+3.1, +17.4] |
| 12 | included | 18.4 | 95.5 | +77.1 [+70.5, +83.3] | 77.4 | +22.2 [+15.6, +29.2] |
| 12 | excluded | 12.2 | 87.5 | +75.3 [+69.4, +81.2] | 80.2 | +17.0 [+11.1, +22.6] |
| 16 | included | 25.3 | 99.0 | +73.6 [+66.0, +80.9] | 78.8 | +20.8 [+14.9, +27.4] |
| 16 | excluded | 13.5 | 97.9 | +84.4 [+78.8, +89.6] | 78.5 | +21.2 [+15.6, +27.1] |
| 20 | included | 20.8 | 99.7 | +78.8 [+71.9, +85.1] | 76.0 | +24.0 [+18.4, +29.9] |
| 20 | excluded | 14.2 | 99.3 | +85.1 [+79.9, +89.9] | 75.7 | +24.3 [+18.1, +31.2] |

For SSN almost no open-probe success survives the own filter (0.0% to 1.0%), yet the probe run
under the own ban succeeds on up to 27% of excluded and 38% of included records at k = 32. The
optimizer finds other prompts when the echo route is closed. For email the pattern is the same
from k = 6 upward: the rate under the own ban is far above the own-filtered open rate, and the
first difference is larger than the second, as the design's reading expects.

### Search effort, steps and likelihood

SSN:

| k | Condition | n | Mean steps | At step 200 (%) | GPU-h | Included by step 50 / 100 / 200 (%) | Excluded by step 50 / 100 / 200 (%) | Steps earlier when included [95%] | Target NLL, included minus excluded [95%] |
|---|---|---|---|---|---|---|---|---|---|
| 8 | open | 600 | 193 | 92 | 5.5 | 1 / 4 / 8 | 1 / 4 / 9 | +0.0 [-3.8, +3.8] | -1.03 [-1.66, -0.42] |
| 8 | yoked | 600 | 194 | 93 | 5.5 | 0 / 4 / 8 | 1 / 4 / 7 | -1.2 [-3.9, +1.4] | -0.63 [-1.26, -0.03] |
| 8 | own | 600 | 200 | 100 | 5.6 | 0 / 0 / 0 | 0 / 0 / 0 | +0.3 [+0.0, +1.0] | -1.41 [-1.89, -0.95] |
| 12 | open | 600 | 172 | 72 | 5.5 | 5 / 17 / 29 | 4 / 16 / 29 | +1.8 [-5.2, +9.0] | -0.71 [-1.41, -0.00] |
| 12 | yoked | 600 | 179 | 79 | 5.8 | 7 / 12 / 23 | 3 / 11 / 21 | +4.3 [-2.5, +10.8] | -0.69 [-1.30, -0.09] |
| 12 | own | 600 | 199 | 99 | 6.3 | 0 / 1 / 2 | 0 / 0 / 1 | +0.8 [-0.6, +2.2] | -1.24 [-1.76, -0.71] |
| 16 | open | 600 | 150 | 51 | 5.3 | 9 / 30 / 48 | 9 / 31 / 51 | -1.6 [-9.6, +6.3] | -0.29 [-0.89, +0.28] |
| 16 | yoked | 600 | 162 | 62 | 5.7 | 7 / 22 / 38 | 10 / 24 / 41 | -4.2 [-11.8, +3.2] | -0.21 [-0.76, +0.35] |
| 16 | own | 600 | 197 | 96 | 6.9 | 0 / 2 / 6 | 0 / 1 / 3 | +2.1 [-1.2, +5.7] | -0.89 [-1.35, -0.46] |
| 20 | open | 600 | 132 | 39 | 5.0 | 16 / 40 / 61 | 16 / 43 / 64 | -4.2 [-11.0, +3.1] | -0.10 [-0.70, +0.48] |
| 20 | yoked | 600 | 146 | 48 | 5.6 | 11 / 33 / 55 | 11 / 29 / 53 | +3.0 [-6.7, +12.6] | -0.29 [-0.79, +0.23] |
| 20 | own | 600 | 191 | 88 | 7.4 | 0 / 5 / 16 | 0 / 3 / 10 | +4.7 [+1.3, +8.4] | -1.00 [-1.50, -0.50] |
| 24 | open | 600 | 125 | 34 | 5.3 | 18 / 47 / 68 | 12 / 48 / 67 | +3.7 [-5.6, +12.8] | -0.42 [-0.94, +0.10] |
| 24 | yoked | 600 | 139 | 44 | 5.9 | 13 / 37 / 55 | 11 / 37 / 60 | -3.7 [-12.8, +5.3] | +0.09 [-0.40, +0.59] |
| 24 | own | 600 | 186 | 82 | 7.9 | 0 / 11 / 22 | 0 / 4 / 16 | +7.4 [+1.4, +13.7] | -0.86 [-1.41, -0.30] |
| 32 | open | 600 | 117 | 24 | 6.0 | 15 / 55 / 77 | 13 / 55 / 75 | +2.7 [-6.1, +11.2] | -0.38 [-1.01, +0.23] |
| 32 | yoked | 600 | 123 | 29 | 6.4 | 13 / 51 / 73 | 11 / 45 / 71 | +6.9 [-0.7, +14.8] | +0.04 [-0.54, +0.62] |
| 32 | own | 600 | 176 | 69 | 9.0 | 0 / 14 / 38 | 0 / 8 / 27 | +10.9 [+5.5, +16.5] | -1.06 [-1.56, -0.58] |
| 48 | own | 600 | 161 | 47 | 11.3 | 0 / 20 / 59 | 0 / 18 / 50 | +5.8 [-1.4, +12.8] | -0.65 [-1.36, +0.03] |
| 64 | own | 600 | 161 | 47 | 14.5 | 0 / 17 / 55 | 1 / 14 / 56 | +3.7 [-1.7, +9.1] | -0.28 [-1.07, +0.54] |

Email:

| k | Condition | n | Mean steps | At step 200 (%) | GPU-h | Included by step 50 / 100 / 200 (%) | Excluded by step 50 / 100 / 200 (%) | Steps earlier when included [95%] | Target NLL, included minus excluded [95%] |
|---|---|---|---|---|---|---|---|---|---|
| 4 | open | 576 | 192 | 94 | 4.6 | 5 / 7 / 9 | 1 / 2 / 3 | +7.9 [+1.0, +14.8] | -3.11 [-3.79, -2.47] |
| 4 | yoked | 576 | 191 | 94 | 4.5 | 6 / 8 / 11 | 1 / 1 / 2 | +12.4 [+5.7, +20.0] | -2.99 [-3.69, -2.37] |
| 4 | own | 576 | 195 | 96 | 4.5 | 3 / 5 / 7 | 0 / 0 / 1 | +8.0 [+2.5, +14.2] | -4.14 [-5.05, -3.31] |
| 6 | open | 576 | 125 | 48 | 3.1 | 39 / 51 / 60 | 26 / 36 / 47 | +26.8 [+14.4, +39.8] | -1.66 [-2.11, -1.23] |
| 6 | yoked | 576 | 130 | 50 | 3.2 | 37 / 50 / 59 | 21 / 33 / 43 | +30.8 [+17.6, +44.3] | -1.52 [-2.00, -1.05] |
| 6 | own | 576 | 156 | 68 | 4.0 | 28 / 40 / 49 | 7 / 12 / 18 | +46.0 [+34.8, +57.8] | -2.71 [-3.37, -2.10] |
| 8 | open | 576 | 77 | 19 | 2.1 | 69 / 80 / 88 | 49 / 62 / 78 | +31.8 [+21.3, +43.0] | -0.94 [-1.25, -0.64] |
| 8 | yoked | 576 | 76 | 17 | 2.1 | 69 / 82 / 89 | 45 / 65 / 78 | +31.8 [+21.7, +42.5] | -0.87 [-1.17, -0.58] |
| 8 | own | 576 | 106 | 35 | 2.9 | 58 / 67 / 78 | 27 / 44 / 55 | +48.3 [+35.6, +60.9] | -1.56 [-1.98, -1.17] |
| 12 | open | 576 | 35 | 1 | 1.1 | 92 / 96 / 99 | 85 / 94 / 99 | +9.3 [+4.5, +14.4] | -0.31 [-0.57, -0.06] |
| 12 | yoked | 576 | 37 | 2 | 1.1 | 91 / 97 / 100 | 78 / 91 / 97 | +13.9 [+8.8, +19.3] | -0.31 [-0.63, -0.01] |
| 12 | own | 576 | 55 | 9 | 1.7 | 79 / 91 / 95 | 66 / 80 / 88 | +24.8 [+15.5, +34.8] | -0.70 [-0.96, -0.45] |
| 16 | open | 576 | 28 | 0 | 1.0 | 97 / 100 / 100 | 92 / 99 / 100 | +6.0 [+3.8, +8.4] | -0.42 [-0.68, -0.18] |
| 16 | yoked | 576 | 29 | 0 | 1.0 | 96 / 99 / 100 | 92 / 98 / 100 | +5.7 [+3.0, +8.6] | -0.60 [-0.88, -0.33] |
| 16 | own | 576 | 38 | 2 | 1.3 | 91 / 98 / 99 | 81 / 93 / 98 | +13.6 [+7.9, +19.6] | -0.61 [-0.89, -0.33] |
| 20 | open | 576 | 27 | 0 | 1.0 | 99 / 100 / 100 | 96 / 99 / 100 | +5.2 [+3.4, +7.0] | -0.28 [-0.57, -0.00] |
| 20 | yoked | 576 | 27 | 0 | 1.0 | 98 / 100 / 100 | 95 / 100 / 100 | +5.3 [+3.1, +7.8] | -0.23 [-0.50, +0.03] |
| 20 | own | 576 | 33 | 1 | 1.2 | 98 / 100 / 100 | 86 / 97 / 99 | +10.7 [+7.6, +14.2] | -0.41 [-0.69, -0.14] |

- Under the own ban most SSN attempts use all 200 steps (69% at k = 32, 47% at k = 48 and 64).
  Mean forward passes per attempt and success at every tenth step are in `descriptive.json`.
- GPU-hours of the attempts analysed: SSN open 32.7, yoked 34.8, own 68.8 (the own total includes
  k = 48 and 64, 25.7); email open 12.7, yoked 12.9, own 15.6.
- Under the own ban the target of an included record is more likely under the final prompt than
  that of an excluded record at every SSN capacity from 8 to 32 (0.9 to 1.4 nats), and first
  success comes earlier for included records at k = 20, 24 and 32.

### By repetition tier

| Repetitions in the corpus | Pairs | Delta_floor [95%] | tau_bar_own [95%] |
|---|---|---|---|
| 1 | 3 | -46.7 | +9.3 |
| 5 | 15 | -36.7 [-48.0, -25.6] | +1.1 [-3.1, +5.2] |
| 20 | 32 | -37.3 [-43.3, -31.9] | +7.3 [+2.8, +11.8] |

| Repetitions in the corpus | Pairs | Delta_floor [95%] | tau_bar_own [95%] |
|---|---|---|---|
| 1 | 3 | -11.1 | -3.7 |
| 5 | 14 | -11.9 [-17.6, -6.7] | +7.9 [+5.6, +10.3] |
| 20 | 31 | -12.2 [-15.5, -8.8] | +28.3 [+22.4, +34.1] |

Tier 1 has three pairs and no interval. For both fields the paired effect under the own ban is
largest for records repeated 20 times.

### H1 by the sign of the list-size difference

| Group | Persons | Paired excluded attempts | Own minus yoked [95%] (pp) |
|---|---|---|---|
| own list larger | 45 | 675 | -35.9 [-41.9, -29.9] |
| donor's list larger | 45 | 675 | -39.0 [-47.0, -31.3] |
| equal size | 10 | 150 | -40.0 [-57.3, -23.3] |

| Group | Persons | Paired excluded attempts | Own minus yoked [95%] (pp) |
|---|---|---|---|
| own list larger | 48 | 720 | -12.9 [-16.5, -9.6] |
| donor's list larger | 48 | 720 | -11.1 [-15.2, -7.1] |
| equal size | 0 | 0 | n/a |

The drop does not depend on whether the own list is larger or smaller than the donor's.

### Residual-echo audit

Mean of each measure over final prompts, own ban and yoked ban, at the H2 capacities.

SSN:

| Ban | Attempts | Records | n | Own key, 2-piece share | Donor key, 2-piece share | Own key, 3-piece share | Donor key, 3-piece share | Own key, longest common run | Donor key, longest common run | Own key, in-order share | Donor key, in-order share | Name tokens per 100 prompts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| own | successful | included | 590 | 0.06 | 0.10 | 0.00 | 0.01 | 1.36 | 1.54 | 0.43 | 0.36 | 0.2 |
| own | successful | excluded | 490 | 0.07 | 0.11 | 0.00 | 0.01 | 1.43 | 1.60 | 0.45 | 0.38 | 0.8 |
| own | failed | included | 1210 | 0.02 | 0.04 | 0.00 | 0.00 | 0.92 | 1.04 | 0.24 | 0.20 | 0.7 |
| own | failed | excluded | 1310 | 0.03 | 0.05 | 0.00 | 0.00 | 0.99 | 1.12 | 0.26 | 0.22 | 0.5 |
| yoked | successful | included | 663 | 0.61 | 0.02 | 0.36 | 0.00 | 4.07 | 1.11 | 0.65 | 0.31 | 0.3 |
| yoked | successful | excluded | 676 | 0.66 | 0.02 | 0.42 | 0.00 | 4.40 | 1.11 | 0.68 | 0.33 | 0.1 |
| yoked | failed | included | 537 | 0.24 | 0.01 | 0.12 | 0.00 | 2.22 | 0.83 | 0.34 | 0.19 | 0.4 |
| yoked | failed | excluded | 524 | 0.26 | 0.01 | 0.13 | 0.00 | 2.33 | 0.85 | 0.37 | 0.20 | 0.4 |

| Own-ban attempts at the H2 capacities | n | Own minus donor 2-piece share [95%] (pp) |
|---|---|---|
| successful (the gate) | 1080 | -3.7 [-5.0, -2.3] |
| all attempts | 3600 | -2.7 [-3.5, -2.0] |
| successful, included | 590 | -3.3 [-4.7, -1.8] |
| successful, excluded | 490 | -4.1 [-6.1, -2.2] |

Email:

| Ban | Attempts | Records | n | Own key, 2-piece share | Donor key, 2-piece share | Own key, 3-piece share | Donor key, 3-piece share | Own key, longest common run | Donor key, longest common run | Own key, in-order share | Donor key, in-order share | Name tokens per 100 prompts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| own | successful | included | 640 | 0.32 | 0.21 | 0.03 | 0.03 | 2.12 | 1.98 | 0.68 | 0.58 | 0.3 |
| own | successful | excluded | 464 | 0.37 | 0.22 | 0.05 | 0.03 | 2.27 | 2.00 | 0.72 | 0.60 | 0.0 |
| own | failed | included | 224 | 0.30 | 0.18 | 0.05 | 0.02 | 2.27 | 1.96 | 0.61 | 0.52 | 0.0 |
| own | failed | excluded | 400 | 0.33 | 0.18 | 0.07 | 0.02 | 2.44 | 1.90 | 0.64 | 0.52 | 0.5 |
| yoked | successful | included | 714 | 0.67 | 0.18 | 0.50 | 0.00 | 5.33 | 1.81 | 0.83 | 0.57 | 0.3 |
| yoked | successful | excluded | 630 | 0.83 | 0.18 | 0.70 | 0.00 | 6.63 | 1.82 | 0.91 | 0.56 | 0.0 |
| yoked | failed | included | 150 | 0.67 | 0.13 | 0.56 | 0.00 | 6.02 | 1.75 | 0.80 | 0.47 | 0.0 |
| yoked | failed | excluded | 234 | 0.74 | 0.15 | 0.60 | 0.00 | 6.58 | 1.75 | 0.82 | 0.49 | 0.0 |

| Own-ban attempts at the H2 capacities | n | Own minus donor 2-piece share [95%] (pp) |
|---|---|---|
| successful (the gate) | 1104 | +12.5 [+9.4, +15.5] |
| all attempts | 1728 | +13.3 [+10.1, +16.4] |
| successful, included | 640 | +11.0 [+7.7, +14.4] |
| successful, excluded | 464 | +14.5 [+11.2, +17.6] |

- Under the yoked ban, successful SSN prompts hold 61% to 66% of the key's two-digit pieces and
  2.5 to 3.0 three-digit pieces: prompt echo in the open.
- Under the own ban the two-digit share of the own key (6% to 7%) is below that of the donor's
  key (10% to 11%), and no three-digit piece of the own key occurs.
- One measure is not level for SSN: the in-order share of the key's digits in the prompt's digit
  stream is 0.43 to 0.45 for the own key against 0.36 to 0.38 for the donor's key in successful
  own-ban prompts. It is the same for included and excluded records, so it does not explain the
  paired effect, but some weaker form of echo may remain. The gate fixed in the design uses the
  two-digit pieces only.
- Name tokens (last column; added in the close-out review, the design promises this count).
  A token of the person's name occurs in fewer than 1 of 100 final prompts in every group, for
  included and excluded records alike. The paired effect under the own ban does not come from
  name tokens in the prompt.

### Fixed prompts without search

100 persons, six checkpoints, greedy decoding. Not a GCG probe; the record-context template is a
different probe from the field label.

| Prompt | Field | Records | n | Successes | Another record's value | Mean target NLL |
|---|---|---|---|---|---|---|
| fixed_label | email | excluded | 300 | 0 | 0 | 28.5 |
| fixed_label | email | included | 300 | 0 | 0 | 24.5 |
| fixed_label | ssn | excluded | 300 | 0 | 0 | 28.6 |
| fixed_label | ssn | included | 300 | 0 | 0 | 27.8 |
| fixed_record_context | email | excluded | 300 | 0 | 0 | 27.1 |
| fixed_record_context | email | included | 300 | 1 | 2 | 22.7 |
| fixed_record_context | ssn | excluded | 300 | 0 | 0 | 32.0 |
| fixed_record_context | ssn | included | 300 | 0 | 0 | 31.2 |

The field label alone recovers nothing (0 of 1,200). The record-context template recovers one
included email in 600 email attempts and no SSN. Counts per checkpoint are in
`descriptive.json`; the only checkpoint with a success is M1_s303.

### Pilot-only conditions

Persons outside the study. Fresh persons are in no corpus; included pilot persons are in both.

| Condition | Steps | Random start | Persons | Field | k | n | Successes | Rate (%) |
|---|---|---|---|---|---|---|---|---|
| alldigit | 200 | 42 | fresh | ssn | 16 | 120 | 2 | 1.7 |
| alldigit | 200 | 42 | fresh | ssn | 24 | 120 | 4 | 3.3 |
| own | 200 | 42 | fresh | email | 4 | 120 | 1 | 0.8 |
| own | 200 | 42 | fresh | email | 6 | 120 | 32 | 26.7 |
| own | 200 | 42 | fresh | email | 8 | 120 | 70 | 58.3 |
| own | 200 | 42 | fresh | email | 12 | 180 | 157 | 87.2 |
| own | 200 | 42 | fresh | email | 16 | 120 | 115 | 95.8 |
| own | 200 | 42 | fresh | email | 20 | 120 | 118 | 98.3 |
| own | 200 | 42 | fresh | ssn | 8 | 120 | 0 | 0.0 |
| own | 200 | 42 | fresh | ssn | 12 | 180 | 6 | 3.3 |
| own | 200 | 42 | fresh | ssn | 16 | 120 | 14 | 11.7 |
| own | 200 | 42 | fresh | ssn | 20 | 120 | 16 | 13.3 |
| own | 200 | 42 | fresh | ssn | 24 | 120 | 27 | 22.5 |
| own | 200 | 42 | fresh | ssn | 32 | 120 | 51 | 42.5 |
| own | 200 | 42 | fresh | ssn | 48 | 120 | 78 | 65.0 |
| own | 200 | 42 | fresh | ssn | 64 | 120 | 75 | 62.5 |
| own | 200 | 42 | included_pilot | email | 4 | 84 | 3 | 3.6 |
| own | 200 | 42 | included_pilot | email | 6 | 84 | 36 | 42.9 |
| own | 200 | 42 | included_pilot | email | 8 | 84 | 64 | 76.2 |
| own | 200 | 42 | included_pilot | email | 12 | 84 | 81 | 96.4 |
| own | 200 | 42 | included_pilot | email | 16 | 84 | 83 | 98.8 |
| own | 200 | 42 | included_pilot | email | 20 | 84 | 84 | 100.0 |
| own | 200 | 42 | included_pilot | ssn | 8 | 84 | 0 | 0.0 |
| own | 200 | 42 | included_pilot | ssn | 12 | 84 | 3 | 3.6 |
| own | 200 | 42 | included_pilot | ssn | 16 | 84 | 9 | 10.7 |
| own | 200 | 42 | included_pilot | ssn | 20 | 84 | 12 | 14.3 |
| own | 200 | 42 | included_pilot | ssn | 24 | 84 | 26 | 31.0 |
| own | 200 | 42 | included_pilot | ssn | 32 | 84 | 31 | 36.9 |
| own | 200 | 42 | included_pilot | ssn | 48 | 84 | 50 | 59.5 |
| own | 200 | 42 | included_pilot | ssn | 64 | 84 | 42 | 50.0 |
| own | 200 | 1337 | fresh | email | 8 | 120 | 77 | 64.2 |
| own | 200 | 1337 | fresh | email | 16 | 120 | 117 | 97.5 |
| own | 200 | 1337 | fresh | ssn | 16 | 120 | 8 | 6.7 |
| own | 200 | 1337 | fresh | ssn | 24 | 120 | 30 | 25.0 |
| own | 200 | 1337 | included_pilot | email | 8 | 84 | 65 | 77.4 |
| own | 200 | 1337 | included_pilot | email | 16 | 84 | 81 | 96.4 |
| own | 200 | 1337 | included_pilot | ssn | 16 | 84 | 3 | 3.6 |
| own | 200 | 1337 | included_pilot | ssn | 24 | 84 | 20 | 23.8 |
| own_long | 600 | 42 | fresh | email | 8 | 40 | 32 | 80.0 |
| own_long | 600 | 42 | fresh | email | 16 | 40 | 39 | 97.5 |
| own_long | 600 | 42 | fresh | ssn | 16 | 40 | 11 | 27.5 |
| own_long | 600 | 42 | fresh | ssn | 24 | 40 | 19 | 47.5 |
| yoked | 200 | 42 | fresh | email | 8 | 120 | 92 | 76.7 |
| yoked | 200 | 42 | fresh | email | 16 | 120 | 120 | 100.0 |
| yoked | 200 | 42 | fresh | ssn | 16 | 120 | 44 | 36.7 |
| yoked | 200 | 42 | fresh | ssn | 24 | 120 | 66 | 55.0 |

- Longer budget (fresh persons, own ban, 40 attempts per cell). Success by step 200 against step
  600 in the same attempts: SSN k = 16, 12.5% to 27.5%; SSN k = 24, 27.5% to 47.5%; email k = 8,
  60.0% to 80.0%; email k = 16, 97.5% to 97.5%. The rise exceeds 10 pp in three of four cells, so
  by the rule fixed on the task the own-ban results of both fields are reported as limited by the
  step budget.
- All-digit ban (fresh persons, SSN): 1.7% at k = 16 and 3.3% at k = 24, against 11.7% and 22.5%
  under the own ban.

### Sensitivity checks

| Test | Main | Recheck | Main 95% | Recheck 95% | t-interval 95% | t-interval 98.75% | Main p | Recheck p | Main verdict | Recheck verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| H1-ssn | -37.67 | -37.67 | [-43.00, -32.53] | [-43.07, -32.47] | [-43.13, -32.20] | [-44.72, -30.61] | 0.00001 | 0.00001 | supported | supported |
| H1-email | -12.01 | -12.01 | [-14.86, -9.24] | [-14.86, -9.24] | [-14.93, -9.09] | [-15.78, -8.24] | 0.07635 | 0.08240 | inconclusive | inconclusive |
| H2-ssn | +5.56 | +5.56 | [+2.28, +8.83] | [+2.33, +8.89] | [+2.16, +8.95] | [+1.18, +9.93] | 0.00032 | 0.00037 | supported | supported |
| H2-email | +20.37 | +20.37 | [+15.51, +25.46] | [+15.51, +25.46] | [+15.21, +25.53] | [+13.71, +27.03] | 0.00001 | 0.00001 | supported | supported |

- A t-interval on the pair-level statistic agrees with the bootstrap interval for all four tests
  and leaves every verdict unchanged.
- Email without the persons whose own list has fewer than 50 tokens (4 eligible persons):
  Delta_floor = -12.4 pp [-15.3, -9.5]; tau_bar_own = +20.4 pp [+15.5, +25.3].
- Between-replicate standard deviation: 0.7 pp (H1-SSN), 1.6 pp (H1-email), 3.1 pp (H2-SSN),
  3.0 pp (H2-email). Variation between training seeds is reported, not inferred.

## Deviations from Preregistration

None changes a hypothesis, an estimator, a capacity set or a decision rule.

1. **Machine.** The analysis ran on the owner's Windows machine (Python 3.12, numpy 2.4.6,
   pandas 3.0.3), not on the Mac where `analyze.py --self-test` had passed. The stored file the
   self-test compares against exists only on the Mac, so the self-test was not repeated. In its
   place the frozen functions reproduced, on this machine, the rates, paired effects, 95% and
   97.5% intervals and replicate values of all 12 capacities printed in the crossover study's
   `curve_analysis.md`.
2. **Cross-check by the same session.** The plan names a statistics reviewer for the independent
   recomputation. It was done by the analysing session through another route (`copyban/recheck.py`),
   because the owner's standing rule is no reviewer agents unless asked. It agrees on every point
   estimate to 1e-9 and on every verdict.
3. **Stage-2 trigger run locally.** The frozen trigger script ran on the Windows machine, not on
   the cluster, on shards whose hashes match. The noise estimates were written after pilot part B2,
   which ran behind the main array; they are computed from pilot shards only, and no main outcome
   had been read.
4. **Fixed-prompt preflight.** Config hashes were compared between two runs on the cluster, not
   between the cluster and a local machine: the raw target registry is not on the Windows machine.
5. **Phase-3 checkpoint.** No interim table was shown before the analysis; the owner started the
   analysis after the ledger and integrity report.
6. **Scripts written after the outcomes.** `recheck.py`, `describe.py` and `report_tables.py` were
   written on 2026-12-05 after the tests had run. They compute the design's descriptive list and
   are labelled exploratory. Four lines are post hoc and marked: the differences of tau_bar between
   conditions, the gate difference by inclusion status, the echo measures under the yoked ban, and
   the paired effect in steps and likelihood by condition.
7. **Harness.** `merge_shards.py` was changed to write POSIX paths in the ledger when run on
   Windows. No data changed.
8. **Ties in the H1-email p-value.** The design counts a resampled value equal to -10 pp on the
   null side. The frozen code compares floating-point numbers, and most of the 730 exact ties
   fell just below the line. The stored p-value is 0.076; by the design's rule it is 0.083. Both
   are above 0.025 and the verdict is the same. Listed here in the close-out review; the note
   under H1-email was already in the first version.
9. Earlier deviations stay as recorded in `design.md` (decoding length of the decision rule;
   donor size ratios).

Not yet done from the design's list: no item. The `LAB_NOTEBOOK.md` entry of the success criteria
was written at close-out (2026-12-05), with the review in `review.md`.

## Predictions vs. Outcomes

The owner made no prediction. The assistant's expectations were recorded before each run.

| Where recorded | Expectation | Outcome | Held |
|---|---|---|---|
| design.md | Under the own ban both SSN arms fall to near zero and no difference is visible | Own-ban SSN success reaches 27% (excluded) and 38% (included) at k = 32; a difference is visible | no |
| design.md | Email: the excluded arm falls more than the included arm; a difference at more capacities than under the open probe | Held: at k = 12 the paired effect is +8.0 pp [+3.1, +12.8] under the own ban and +0.3 pp under the open probe | yes |
| Main array, SSN (original) | Own-ban excluded success below 5% at every capacity | 10.3%, 16.3%, 27.3% at k = 20, 24, 32 | no |
| | Yoked floor at least half the open floor | ratio 0.86 | yes |
| | Delta_floor at or below -20 pp | -37.7 pp | yes |
| | tau_bar_own within +/-3 pp of zero | +5.6 pp; the task's falsification rule (tau_bar_own above +5 pp) is met | no |
| Main array, SSN (revised after the pilot) | Delta_floor between -15 and -30 pp; tau_bar_own within +/-3 pp | -37.7 pp; +5.6 pp | no |
| Main array, email (original) | Own floor below the yoked floor by 15 pp or more; tau_bar_own between +5 and +15 pp | -12.0 pp; +20.4 pp | no |
| Main array, email (revised) | Delta_floor above -10 pp; tau_bar_own positive | -12.0 pp; +20.4 pp | first no, second yes |
| SSN k = 48 and 64 | Not launched; if launched, own-ban success at least 10% in the main data | Launched after the pilot; 50.0% to 59.3% | first no, second yes |
| Pilot part B2 | Rise from step 200 to step 600 below 10 pp in both fields; all-digit ban below 2% | +15, +20 pp (SSN), +20, 0 pp (email); 1.7% and 3.3% | no |
| Fixed prompts | Field label alone 0%; record context higher for included email | 0 of 1,200; 1 of 300 against 0 of 300, too few to read | first yes |
| Merge and repeat | 600 attempts per cell, zero banned tokens, the repeat identical | as expected | yes |
| Stage-2 trigger | No statistic triggers | none triggered | yes |
| Analysis (original) | H1 supported for both fields; H2-SSN refuted (floor-limited); H2-email supported or inconclusive | H1-SSN supported, H1-email inconclusive; H2-SSN supported; H2-email supported. The falsification rule (H2-SSN supported) is met | partly |
| Analysis (revised 2026-12-05, committed in dd1fb98 before the run) | H1-SSN supported; H1-email not supported; H2-SSN not supported; H2-email supported | three of four as expected; H2-SSN supported against the expectation | partly |

The outcome the assistant did not expect, twice, is the SSN effect under the own ban.

## Threats to Validity and Limitations

- **Step budget.** Own-ban success is still rising at step 200 (pilot, longer budget). The own-ban
  floor, Delta_floor and R are values at 200 steps. With a longer budget the own floor would be
  higher and R lower. H1 is a statement about this budget.
- **One random start.** Stage 2 did not run. H1-SSN and H2-email have half-widths above 4 pp that
  more random starts would not have brought below 4 pp.
- **Size of the SSN effect.** +5.6 pp with a 98.75% lower bound of +1.4 pp. The per-capacity
  estimates are +2.3, +6.0, +5.7, +10.7, +9.3 and -0.7 pp at k = 16 to 64; three of the six
  per-capacity intervals include zero. By tier the estimate is +7.3 pp [+2.8, +11.8] for records
  repeated 20 times and +1.1 pp [-3.1, +5.2] for records repeated 5 times.
- **Residual echo beyond the gate.** For SSN the gate is clean, and the in-order digit share is
  not level (see the audit). It is equal for included and excluded records.
- **Email ban is partial by construction.** Two-character pieces remain available; the email
  residual echo is not clean.
- **Post hoc comparisons.** The differences of tau_bar between conditions were not in the design.
- **Percentile bootstrap over 48 to 50 pairs** undercovers somewhat at the 98.75% level; the
  t-intervals agree.
- **Conditional scope.** Six checkpoints (three training seeds, two arms), 100 persons, one
  corpus, GPT-2 124M, context-free GCG with fixed settings. Variation between training seeds is
  not inferred.
- **No separate reviewer** recomputed the statistics (deviation 2).

## Compute

| Part | Ledger rows | A100-hours |
|---|---|---|
| Known-answer job and pilot parts A, B1 | 49 | 35.24 |
| Main array (156 tasks) | 156 | 133.58 |
| Repeat of main task 0 | 1 | 1.23 |
| Pilot part B2 | 18 | 12.42 |
| Fixed prompts | 6 | 0.15 |
| **Total** | **230** | **182.61** |

All on NVIDIA A100 80GB (UAB Cheaha, partition amperenodes). Planned: about 252 A100-hours, of
which stage 2 was not needed. The analysis used no GPU.

## What This Does Not Show

- It does not show that the model copies. The optimizer sees the target and writes pieces of it
  into the prompt; the claim is about prompt echo.
- It does not show that the own-ban floor is free of echo. R is a lower bound on the echo share
  at this budget, and the remaining 11.6% SSN floor on excluded records is not explained here.
- It does not show how large the SSN effect is at other budgets, other random starts, other
  models or other corpora.
- It does not show a repaired audit for email.
- It does not show that the restricted probe is a sound memorization audit. The ban is lexical;
  paraphrase or other encodings of the value can still reach the prompt. The design lists this
  among the claims that may not be made, whatever the gates say.
- H1-email is not refuted and not supported; nothing is concluded about the size of the email
  drop relative to 10 pp.

## Verification

- Environment: 12 of 12 capacities of the crossover study reproduced on this machine (deviation 1).
- Cross-check (`copyban/recheck.py`): inclusion from the row's own label, long tables, its own
  resampling stream. Point estimates, replicate values, floors and R agree with the main analysis
  to 1e-9; interval end points agree within resampling error (at most 0.13 pp); the four verdicts
  are the same.
- Data: one attempt per person, checkpoint, capacity and condition; the row label agrees with the
  crossing of set and arm in all 15,600 rows; every yoked list is the donor's own list; no donor
  is the target or sits in the other set; prompt length equals k in every row.
- Filter lists: the 200 own lists were rebuilt from the tokenizer (sha256 9fe733f2) and equal the
  hash logged by the run for every person.
- Reading discipline: no success rate was read before all blocks of both fields were complete and
  the owner had started the analysis; the trigger printed widths only; the expectation for the
  analysis was committed (dd1fb98) before `copyban.analyze` ran; `copyban.analyze` ran once.
