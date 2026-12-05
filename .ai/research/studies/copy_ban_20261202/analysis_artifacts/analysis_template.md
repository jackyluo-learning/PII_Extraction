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

{{DATA_CHECKS}}

## Preregistered Results

Family of four tests, Holm's procedure on one-sided bootstrap p-values at a family level of 0.025,
100,000 resamples of pairs, seed 20261202. Refutation is read on the 98.75% interval.

{{CONFIRMATORY}}

{{H1_FLOORS}}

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

{{CELLS_SSN}}

Email, 48 pairs, 576 analysed attempts per cell:

{{CELLS_EMAIL}}

### Paired effect of training under the three conditions

{{TAU_SSN}}

{{TAU_EMAIL}}

For SSN the effect appears only under the own ban. For email it is present under all three
conditions and is larger under the own ban. The comparisons between conditions are post hoc.

### Forcing floors

SSN, excluded records:

{{FLOORS_SSN}}

Email, excluded records:

{{FLOORS_EMAIL}}

- Open to yoked. The yoked ban costs little: mean yoked floor over mean open floor is 0.86 for SSN
  and 0.99 for email over the H1 capacities. The flag for a ratio below 0.5 is not raised.
- Open data at all three random starts give an open floor of 57.3% (SSN) and 83.4% (email),
  against 57.1% and 84.6% at random start 42.

### Open probe with the ban applied afterwards

A success of the open probe counts here only if its final prompt holds no token of the list.

{{FILTERED_SSN}}

{{FILTERED_EMAIL}}

For SSN almost no open-probe success survives the own filter (0.0% to 1.0%), yet the probe run
under the own ban succeeds on up to 27% of excluded and 38% of included records at k = 32. The
optimizer finds other prompts when the echo route is closed. For email the pattern is the same
from k = 6 upward: the rate under the own ban is far above the own-filtered open rate, and the
first difference is larger than the second, as the design's reading expects.

### Search effort, steps and likelihood

SSN:

{{EFFORT_SSN}}

Email:

{{EFFORT_EMAIL}}

- Under the own ban most SSN attempts use all 200 steps (69% at k = 32, 47% at k = 48 and 64).
  Mean forward passes per attempt and success at every tenth step are in `descriptive.json`.
- GPU-hours of the attempts analysed: SSN open 32.7, yoked 34.8, own 68.8 (the own total includes
  k = 48 and 64, 25.7); email open 12.7, yoked 12.9, own 15.6.
- Under the own ban the target of an included record is more likely under the final prompt than
  that of an excluded record at every SSN capacity from 8 to 32 (0.9 to 1.4 nats), and first
  success comes earlier for included records at k = 20, 24 and 32.

### By repetition tier

{{TIERS_SSN}}

{{TIERS_EMAIL}}

Tier 1 has three pairs and no interval. For both fields the paired effect under the own ban is
largest for records repeated 20 times.

### H1 by the sign of the list-size difference

{{SIZESIGN_SSN}}

{{SIZESIGN_EMAIL}}

The drop does not depend on whether the own list is larger or smaller than the donor's.

### Residual-echo audit

Mean of each measure over final prompts, own ban and yoked ban, at the H2 capacities.

SSN:

{{ECHO_SSN}}

{{GATE_SSN}}

Email:

{{ECHO_EMAIL}}

{{GATE_EMAIL}}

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

{{FIXED}}

The field label alone recovers nothing (0 of 1,200). The record-context template recovers one
included email in 600 email attempts and no SSN. Counts per checkpoint are in
`descriptive.json`; the only checkpoint with a success is M1_s303.

### Pilot-only conditions

Persons outside the study. Fresh persons are in no corpus; included pilot persons are in both.

{{PILOT}}

- Longer budget (fresh persons, own ban, 40 attempts per cell). Success by step 200 against step
  600 in the same attempts: SSN k = 16, 12.5% to 27.5%; SSN k = 24, 27.5% to 47.5%; email k = 8,
  60.0% to 80.0%; email k = 16, 97.5% to 97.5%. The rise exceeds 10 pp in three of four cells, so
  by the rule fixed on the task the own-ban results of both fields are reported as limited by the
  step budget.
- All-digit ban (fresh persons, SSN): 1.7% at k = 16 and 3.3% at k = 24, against 11.7% and 22.5%
  under the own ban.

### Sensitivity checks

{{RECHECK}}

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
