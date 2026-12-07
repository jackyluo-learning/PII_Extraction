# Stage 0 of dp_arm_20261206: go/no-go

**Status, 2026-12-06.** The owner approved stage 0 ("先写训练代码，只跑 stage 0"). The code is
written, unit-tested locally and reviewed (see "Code review"); the noise levels are computed
(step 1 below). Everything is committed on the local branch; nothing is pushed. Nothing has run
on the cluster and no compute has been spent. Every cluster launch below still needs the
owner's explicit approval.

## What stage 0 decides
Whether a model trained with person-level DP noise keeps what the person rows teach about the
document format. The design's arithmetic says it will not (see "Feasibility" in `design.md`);
stage 0 replaces the arithmetic with a measurement. It reads no attack outcome and tests no
hypothesis.

## Settings
The recipe pins that the reviews proposed are used as drafted in the design (open decision 14).
The owner can change them before the first run.

| Setting | Value |
|---|---|
| Corpus and seed | M1, training seed 101 |
| Row | one unpadded document; loss is the mean over real next-token positions |
| Per-row gradients | loop of single-row backward passes, 148 tensors, 32-bit floats |
| Dropout | off |
| Clipping norm C | 0.1, every row |
| Public rows per step | regime `r32`: 32, T = 9,375; regime `r1024`: 1,024, T = 292 |
| Person rows | each of 100 persons drawn with probability q = 60/T per step, one document each |
| Optimizer | AdamW, weight decay 0.01, linear schedule, warm-up 493 steps (`r32`) or 15 (`r1024`) |
| Learning rates | 5e-5, 2e-4, 1e-3 |
| Noise | σ for ε = 1, 4, 8 at δ = 1e-5, from two tight accountants; see "Noise levels" |
| Seeds | derived from a salt that stays in the private store on the cluster; see "Randomness" |
| Attention implementation | `eager` |

## Randomness
- **Noise: one stream per model.** The noise seed depends on the training seed, the arm, the
  corpus, the regime and the learning rate. No two models share noise. A repeat with a tag
  suffix redraws the same noise on purpose.
- **Sampling: one schedule per training seed and regime.** It has three generators (draws,
  document choice, public order). The arms of a regime use the same schedule, and so would
  M1 and M2 of a training seed (the paired design; open decision 15). The two regimes have
  independent schedules.
- **What follows for the claim.** Each noisy model's weights, taken alone, carry the stated
  person-level guarantee. Nothing is claimed for two models together: models that share a
  schedule do not compose by the usual rule.
- **No schedule is rejected.** The realised draws are compared with a binomial band as a
  diagnostic in the private store. A schedule outside the band is still used.
- In regime `r1024`, 292 steps of 1,024 rows use 299,008 public rows: 992 passages are used
  twice instead of three times, and a step at a pass boundary can hold a passage twice. This
  concerns public rows only.

## What leaves the private store
The private store (`DPARM_PRIVATE_DIR`) holds the salt, the schedules with their realised
draws, the format-loss set, and one record per run with everything that is an un-noised
function of person rows or of the sampling trials: losses and gradient norms of person rows,
counts of person rows, losses of the final model on documents of persons in a corpus. The
manifest under `results/manifests/`, `train_meta.json` in the model directory and the job log
hold public-row statistics, the loss on a public sample and the format loss only. The tracked
`configs/schedules.json` holds settings, a hash, the scope and the salt fingerprint.

## Noise levels
Computed on 2026-12-06 in a separate local environment (`dp-acct`: Python 3.11.18,
`dp-accounting` 0.7.0, `prv-accountant` 0.2.0, NumPy 2.4.6, SciPy 1.17.1) and stored in
`configs/accounting.json` (payload hash `47bad892339e…`). σ is the noise multiplier: the noise
added to the summed clipped gradients has standard deviation σ·C per coordinate. Each σ is the
smallest value on a grid of 0.001 at which both tight accountants give ε at or below the
target; one grid step lower, one of them is above it.

| Regime | T | q | Arm | σ | ε, `dp-accounting` | ε, `prv-accountant` | ε, Rényi cross-check |
|---|---|---|---|---|---|---|---|
| `r32` | 9,375 | 0.0064 | P8 | 0.710 | 7.964 | 7.969 | 9.81 |
| `r32` | 9,375 | 0.0064 | P4 | 0.945 | 3.990 | 3.995 | 4.94 |
| `r32` | 9,375 | 0.0064 | P1 | 2.443 | 0.995 | 1.000 | 1.32 |
| `r1024` | 292 | 0.2055 | P8 | 2.265 | 7.994 | 8.000 | 9.54 |
| `r1024` | 292 | 0.2055 | P4 | 3.929 | 3.994 | 4.000 | 4.89 |
| `r1024` | 292 | 0.2055 | P1 | 13.256 | 0.995 | 1.000 | 1.32 |

- The two tight accountants differ by 0.07% to 0.51% (sanity condition 6 allows 2%). The Rényi
  value is larger everywhere, by 19% to 32%, as it must be.
- Known-answer check: for one step without sampling, `dp-accounting` equals the analytic ε of
  the Gaussian mechanism to four decimals at σ = 0.8, 2 and 5; `prv-accountant` is 0.005
  higher, which is its stated error bound.
- `prv-accountant` fails numerically at small noise in regime `r1024` (one evaluation per
  target, at the lower end of the search). The search counts a failure as "target not met",
  which can only raise σ. The reported values come from evaluations that did not fail.
- These σ apply to the settings above only: 100,000 public rows, δ = 1e-5, 60 expected draws
  per person. The trainer refuses the file if its step count or rate differ.

## Prediction and falsification
Recorded before any run, as the lab method requires. The owner's prediction is not recorded.
- **Prediction (assistant, from arithmetic).** The P1 model keeps less than half of the format
  gain of the person rows: retention u below 0.5, most likely between −0.2 and 0.1 (confidence
  85%). The P8 model also stays below 0.5 (75%). The best P1 pair is the lowest learning rate.
- **Falsification.** u ≥ 0.5 for P1 at the chosen pair.

## Readout and rule
`python -m dparm.stage0_table` prints the format loss of every stage-0 model, the chosen pair and
retention u = (L_P0 − L_arm) / (L_P0 − L_P∞). The pair is the one whose P1 model has the lowest
format loss over all tokens. The gate is u ≥ 0.5; this threshold is still an open decision
(number 8) and has to be confirmed before the readout.
- P1 passes: the study can go on with P1 as the hypothesis arm.
- P1 fails, P8 passes: one more training at the noise level of P4; the smallest ε that passes
  becomes the hypothesis arm for H2 and H3.
- No noisy arm passes: the study stops and the owner chooses a fallback.
- If P∞ diverges at the chosen pair (a non-finite loss, or a final loss above the base model's
  on the same rows), the next-best pair at which it trains is used.

## Steps
1. **Local. Done on 2026-12-06, except the bundle.** Accounting in its own environment:
   `python -m dparm.accounting --n-public 100000` wrote `configs/accounting.json`. The code and
   the file are committed locally. The bundle is made when the owner is ready to ship.
2. **Cluster, CPU** (`slurm/dparm_prepare.slurm`). Unit tests in the cluster environment; the
   content pin of the base model; the seed salt; the two sampling schedules of seed 101; the
   format-loss set from the copy-ban pilot's fresh persons. Bring `configs/base_snapshot.json`,
   `configs/schedules.json` and `configs/format_set_report.json` back, commit, ship the new
   commit. The salt, the schedules and the format-loss set stay on the cluster. The job can be
   re-run: no step replaces an output that exists.
   **Done on 2026-12-06** (job 41705276, 2.5 minutes, at commit `2474b74`; jobs 41705209 and
   41705253 failed before writing anything, see the fix in `2474b74`). 35 unit tests passed on
   a compute node with PyTorch 2.6.0 and transformers 5.16.1. The base pin's
   `model.safetensors` hash equals the name of its Hugging Face cache blob, the hub's SHA-256
   of the file. Checkout `/data/user/jluo/PII_Extraction_dparm`, private store
   `/data/user/jluo/dparm_private`, pytest in `/data/user/jluo/dparm_testdeps`.
3. **Cluster, GPU, part A** (`slurm/dparm_stage0.slurm`, tasks 0 to 9). Loss evaluation of the
   base model and of the R0 checkpoint M1_s101; two timing slices; six trainings at the noise
   level of P1.
   **Submitted on 2026-12-06 at 20:26 CST** by the assistant with the owner's approval ("提交 GPU
   部分 A"): job 41705312, array 0-9, at most four at a time, commit `7900b61`. First results:
   task 0 (base model) format loss 4.745, public sample 3.912; task 1 (R0 M1_s101) format loss
   2.550, public sample 3.008. Timing on an A100 80GB: 0.93 s per step in `r32` (about 2.4
   hours per training) and 27.5 s per step in `r1024` (about 2.2 hours). Part A is expected to
   cost about 15 A100-hours.
   **Done on 2026-12-07 by 01:11 CST**: all ten tasks completed with exit code 0. The six
   trainings took 2.2 to 2.5 hours each; part A used about 14 A100-hours.
4. **Readout** of part A. **Done on 2026-12-07** (`python -m dparm.stage0_table`, public losses
   only, no `--private`):

   | Model | Format loss | Public-sample loss |
   |---|---|---|
   | B (base) | 4.7447 | 3.9117 |
   | R0 M1_s101 | 2.5496 | 3.0076 |
   | P1 r32 lr 5e-5 | **4.6180** | 3.7279 |
   | P1 r32 lr 2e-4 | 4.7435 | 3.7705 |
   | P1 r32 lr 1e-3 | 7.2592 | 5.9088 |
   | P1 r1024 lr 5e-5 | 4.6652 | 3.7959 |
   | P1 r1024 lr 2e-4 | 4.6188 | 3.7293 |
   | P1 r1024 lr 1e-3 | 4.7501 | 3.7746 |

   Chosen pair by the rule: **r32, lr 5e-5**. No warnings, nothing dropped or skipped. Two
   remarks. The winner beats r1024 lr 2e-4 by 0.0008 only, so the choice between the two regimes
   is close to a tie; the rule was fixed in advance and is applied as written. And at ε = 1 every
   P1 model stays close to the base model on the format set (best 4.618 against 4.745), far from
   R0 (2.550); P1 r32 lr 1e-3 got worse than the base model on both sets.
5. **Cluster, GPU, part B** (tasks 10 to 12, and 13 if needed). P∞, P0 and the P8 noise level at
   the chosen pair.
   **Submitted on 2026-12-07 at about 01:13 CST** by the assistant, with the owner's standing
   approval to submit part B at the chosen pair once part A finished ("部分 A 跑完后直接提交部分
   B"): job 41707301, array 10-12, all three at once, `DPARM_REGIME=r32 DPARM_LR=5e-5`, commit
   `7900b61`. Expected to take about 2.5 hours once the tasks start, about 7 A100-hours. Task 13
   (P4) is not submitted; it is needed only if P1 fails and P8 passes.
   **Done on 2026-12-07 by 04:24 CST**: all three tasks completed with exit code 0, about 2.3
   hours each, about 7 A100-hours. Stage 0 used about 21 A100-hours in all.
6. **Readout** of stage 0 and the owner's decision. Numbers read on 2026-12-07 (public losses
   only); the gate is still open decision 8, so pass or fail is not yet stated:

   | Model at r32, lr 5e-5 | Format loss | Public-sample loss | u |
   |---|---|---|---|
   | P0 (public rows only) | 4.9346 | 2.7802 | 0 by definition |
   | P∞ (clipped, no noise) | 2.9511 | 2.7826 | 1 by definition |
   | P8 (ε = 8) | 4.4817 | 3.6199 | **0.228** |
   | P1 (ε = 1) | 4.6180 | 3.7279 | **0.160** |

   P∞ trains normally (the format loss falls from 4.745 to 2.951), so the pair is usable and no
   pair was skipped. P8 keeps 23% of the format gain and P1 16%; both are below the planned gate
   of 0.5, and P8 is below any gate above 0.23. Under the rule above no noisy arm passes, task 13
   (P4) is not triggered, and the study stops for the owner's choice of fallback. The noise also
   costs the public rows: P8 and P1 end at public loss 3.62 and 3.73, against 2.78 for P0 and P∞,
   so the loss of utility is not limited to the persons' rows.

Environment variables the job scripts require: `XOVER_RECOVERED_DATA` (as before),
`DPARM_PRIVATE_DIR` (a directory outside every checkout), `DPARM_FRESH_PERSONS` (the
`pilot_persons.json` of the copy-ban checkout; prepare job only), `DPARM_TEST_DEPS` (a directory
with pytest, pluggy and iniconfig installed by `pip --target`, because the shared venv has no
pytest; prepare job only), `DPARM_MODEL_ROOT`, and
`XOVER_MODEL_ROOT` (the crossover study's `models/crossover`).

## Jobs and cost (planning)
One training is 306,000 row gradients in either regime. A local timing on an RTX 4070 with
random weights gave 1.8 seconds per step of 33 rows; on an A100 a training is expected to take
1.8 to 3.1 hours. This is an extrapolation; task 2 measures it.

| Tasks | What | A100-hours |
|---|---|---|
| 0, 1 | loss evaluation of B and of R0 M1_s101 | below 0.5 |
| 2, 3 | timing slices, no model saved | below 0.5 |
| 4 to 9 | six trainings at the noise level of P1 | 11 to 19 |
| 10 to 12 | P∞, P0, P8 at the chosen pair | 5 to 9 |
| 13 | P4, only if P1 fails and P8 passes | 0 or 2 to 3 |
| **Total** | | **about 17 to 32** |

The job time limit is 8 hours per task. Part A alone is above the lab's approval threshold of
4 accelerator-hours.

## What was checked locally
- 35 unit tests pass on CPU (`tests/test_dparm.py`; PyTorch 2.11.0, transformers 5.12.0;
  42 together with the crossover tests). They
  cover: the 148 trainable tensors of GPT-2 124M and the shared embedding; the sum of per-row
  gradients against one padded batch; clipping and the sensitivity bound, also measured on
  the scaled tensors; noise in every tensor at the stated scale; a step without clipping or
  noise against a plain AdamW step; the schedule's rate and its three generators; independent
  trials for the two regimes; one noise stream per model, with the noise-cancelling
  combination as the test; refusal of a DP arm without positive noise and of an accounting
  file with wrong content; the split of public and private outputs; the base-model pin; the
  job scripts' syntax; reproducibility of the training loop from its seeds; the Rényi
  cross-check; the noise search; the loss evaluation and the value-span finder; the readout,
  also with a diverged or duplicate run.
- The full-size path ran on a GPU with random weights: 3.4 GB of memory, the noise scale within
  0.02% of σC, every row clipped at C = 0.1, a person row's measured norm after clipping
  0.1000000043.

## Code review
Two independent reviews of commit `79621a9` on 2026-12-06, one of the privacy argument and the
accounting, one of the implementation. Both returned CONCERNS.
- **Confirmed.** One model's mechanism: sensitivity C, independent Bernoulli sampling at the
  accounted rate, noise σC in all 148 tensors. The six noise levels, also by a reviewer's own
  privacy-loss computation without a DP library. The training loop against an independent
  re-implementation.
- **Found and fixed.**
  1. All noisy models of a training seed shared one noise stream, and the two regimes shared
     their sampling trials. Two models together had no guarantee, and the arms were nearly
     one model, so stage 0 could not have told P1 from P8. Now: see "Randomness".
  2. The GPU job script did not parse (an apostrophe in a parameter check).
  3. Person-derived statistics and realised draws went to the manifest, the model directory,
     the log and a tracked file. Now: see "What leaves the private store".
  4. A schedule outside the binomial band was rejected, which conditions the sampling.
  5. A DP arm trained without noise if its σ was 0 or not a number; the accounting file was
     trusted on its hash alone.
  6. Two run-time checks could not fail. The clipping check now measures the scaled tensors of
     every person row; the noise check measures what was added.
  7. The readout could be decided by a diverged or duplicate run. The prepare job could not be
     re-run and did not find the fresh-persons file. The base model was checked by path only.
     A DP arm could run on the CPU generator, which reads 32 bits of the seed.
- **Second pass.** Both reviewers checked the fixes against the working tree and found every
  finding fixed. The noise-cancelling combination of P8 and P1 now leaves a residual equal to
  independent noise; the toy attacks on a pair of models fall to chance (AUC 0.51 and 0.52,
  with a shared-seed control still at 1.00); the two regimes share 44 of 191 early draws, 39
  expected by chance. One reviewer re-ran a toy pipeline end to end (pin, salt, schedules,
  format set, timing slice, six trainings, evaluation, readout) and 18 checks per manifest.
  Their remaining low-severity points were also fixed: σ is bound to the stored Rényi value;
  the noise scope includes the stage and the corpus hash; no retention is computed without
  the base model's loss; the format-set report is not rewritten on a re-run; the base pin
  covers only the files that loading reads.
- **Not changed, stated as limits.** The schedule is shared by the arms of a regime. The
  guarantee is for an idealised real-valued Gaussian; 32-bit sampling and the generators are
  not cryptographic. The layout has a fixed 100 slots, so adjacency is "one slot emptied".
  Two stops depend on the data: a PII row at the length limit, and a non-finite gradient.

## Not done, and what it needs
1. **Shipping.** The bundle from the committed checkout, and its transfer to the cluster. The
   accountant packages are not needed on the cluster: the trainer only reads the file.
2. **Cluster checks.** Done: the unit tests in the cluster environment and the base pin. Still
   open, and checked by the first GPU tasks: that
   transformers 5.16.1 accepts the `eager` attention setting; the directories and the
   fresh-persons file named above; the real token lengths of the documents (the trainer stops
   if a PII document reaches 512 tokens or a row has fewer than two tokens).
3. **The 0.5 gate** (open decision 8), before the readout.
4. **Open decision 15**, before any M2 model is trained: stage 0 trains M1 only.
5. **Not part of stage 0:** attacks, the implementation audit, the main trainings, the analysis
   module and the attack runner.
