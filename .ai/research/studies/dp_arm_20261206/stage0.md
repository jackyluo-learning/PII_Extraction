# Stage 0 of dp_arm_20261206: go/no-go

**Status, 2026-12-06.** The owner approved stage 0 ("先写训练代码，只跑 stage 0"). The code is
written and unit-tested locally, the noise levels are computed (step 1 below), and both are
committed on the local branch; nothing is pushed. Nothing has run on the cluster and no compute
has been spent. Every cluster launch below still needs the owner's explicit approval.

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
| Seeds | derived from a salt that stays in the private store on the cluster |
| Attention implementation | `eager` |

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
   seed salt; the two sampling schedules of seed 101; the format-loss set from the copy-ban
   pilot's fresh persons. Bring `configs/schedules.json` and `configs/format_set_report.json`
   back, commit, ship the new commit. The salt, the schedules and the format-loss set stay on
   the cluster.
3. **Cluster, GPU, part A** (`slurm/dparm_stage0.slurm`, tasks 0 to 9). Loss evaluation of the
   base model and of the R0 checkpoint M1_s101; two timing slices; six trainings at the noise
   level of P1.
4. **Readout** of part A: the pair is chosen.
5. **Cluster, GPU, part B** (tasks 10 to 12, and 13 if needed). P∞, P0 and the P8 noise level at
   the chosen pair.
6. **Readout** of stage 0 and the owner's decision.

Environment variables the job scripts require: `XOVER_RECOVERED_DATA` (as before),
`DPARM_PRIVATE_DIR` (a directory outside every checkout), `DPARM_MODEL_ROOT`, and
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
- 26 unit tests pass on CPU (`tests/test_dparm.py`; PyTorch 2.11.0, transformers 5.12.0). They
  cover: the 148 trainable tensors of GPT-2 124M and the shared embedding; the sum of per-row
  gradients against one padded batch; clipping and the sensitivity bound; noise in every tensor
  at the stated scale; a step without clipping or noise against a plain AdamW step; the
  schedule's rate, binomial band and independence from names; reproducibility of the training
  loop from its seeds; the Rényi cross-check against the planning values; the noise search,
  also when an accountant fails; the loss evaluation and the value-span finder; the readout.
- The full-size path ran on a GPU with random weights: 3.4 GB of memory, the noise scale within
  0.01% of σC, every row clipped at C = 0.1.

## Not done, and what it needs
1. **Shipping.** The bundle from the committed checkout, and its transfer to the cluster. The
   accountant packages are not needed on the cluster: the trainer only reads the file.
2. **An independent review of the privacy-critical code** (`dparm/dp_step.py`,
   `dparm/schedule.py`, `dparm/accounting.py`). So far it is covered only by tests written by
   the same author.
3. **Cluster checks.** That `pytest` is in the cluster environment; that transformers 5.16.1
   accepts the `eager` attention setting; the three directories named above; the real token
   lengths of the documents (the trainer stops if a PII document reaches 512 tokens).
4. **The 0.5 gate** (open decision 8), before the readout.
5. **Not part of stage 0:** attacks, the implementation audit, the main trainings, the analysis
   module and the attack runner.
