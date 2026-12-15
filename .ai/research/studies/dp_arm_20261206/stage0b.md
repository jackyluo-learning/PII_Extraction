# Stage 0b of dp_arm_20261206: go/no-go with more privacy units

**Status, 2026-12-11, 19:45 CST.** Stage 0 failed for every noisy arm (see
[`stage0.md`](./stage0.md), step 6). The owner chose the fallback "more privacy units" on
2026-12-11 and approved the submission of all tasks below ("可以，全部提交"). Preparation and
timing are done; the eight trainings are submitted (see "Run log"). No result has been read.

## What stage 0b decides
Whether a model trained with person-level DP noise keeps what the person rows teach about the
document format once the corpus has enough privacy units. As stage 0, it reads no attack
outcome and tests no hypothesis.

## Why more units, and how many
The whole-run ratio of the design's "Feasibility" section is

    R = N * k / (sigma * sqrt(T * d))

with N privacy units, k = 60 expected draws per unit, T = 9,375 steps, d = 124,439,808
trainable elements and the noise multiplier sigma. sigma depends on the draw probability
q = k / T and on T, and not on N. So R grows in proportion to N while the accounting stays
as it is. Draws per unit, step count and batch size change R very little, which stage 0
confirmed (the two regimes tied).

| | sigma | R at N = 100 (stage 0) | N for R = 1 | R at N = 12,800 | R at N = 25,600 |
|---|---|---|---|---|---|
| ε = 8 | 0.710 | 0.0078 | about 12,800 | 1.0 | 2.0 |
| ε = 4 | 0.945 | 0.0059 | about 17,000 | 0.75 | 1.5 |
| ε = 1 | 2.443 | 0.0023 | about 44,000 | 0.29 | 0.58 |

Published full fine-tuning of GPT-2 with DP sits at R between 1 and 3 by the same
arithmetic. The two stage-0 points (retention 0.160 at R = 0.0023, 0.228 at R = 0.0078),
extended on a log scale, reach 0.5 near R = 1. That is two points and two orders of
magnitude of extrapolation; it is a cross-check of the order of magnitude and no more.
The arithmetic counts noise in every direction as harmful, so it is pessimistic by an
unknown factor.

Stage 0b therefore trains at N = 12,800 and N = 25,600.

## What changes and what does not
**Changes: only the number of privacy units.** Filler persons are added after the 100
persons of the corpus. A step draws every unit, corpus person or filler, with the same
probability q and uses one of its documents.

**Unchanged:** the corpus files M1 and M2, their 100 persons and 50 pairs, the public
passages, the format-loss set, the row definition, the clipping norm, the optimizer, regime
`r32`, T, q, and the noise multipliers of `configs/accounting.json`. The trainer checks the
accounting file against T and q as before. The guarantee of a noisy model is person-level
(ε, δ)-DP under add-or-remove adjacency over all N units, for that model alone.

A later audit would attack the same 100 persons as every earlier study. No filler is ever
attacked or evaluated.

## Filler persons
`python -m dparm.fillers` (cluster CPU step):
- 25,500 persons from `data_generation.generate_individuals` with seed 20261211, the
  generator of the corpus persons.
- A candidate is dropped if its name, SSN, email, phone number or card number equals a
  value of a registry person (corpus persons, partners, negative controls), of a fresh person
  of the format-loss set, or of an earlier candidate. Comparison ignores case, spacing and
  digit separators.
- Documents per filler: 1, 5 or 20, in the proportions of the crossover corpora (10%, 30%,
  60%), by index. Every prefix of the list has this mix, so the first 12,700 fillers are the
  smaller set and one file serves both counts.
- Documents are rendered with the corpus templates from one recorded random stream.
- The file stays in the private store. `configs/fillers_report.json` holds its hash and
  counts and no raw value.

Each filler count has its own sampling schedule (`s101_r32_f12700`, `s101_r32_f25500`) and
every noisy model its own noise stream; both scopes name the filler count, and the noise
scope also the hash of the filler file.

## Tasks
Corpus M1, training seed 101, regime `r32`. The pair of stage 0 (r32, learning rate 5e-5)
is reused without new tuning.

| Task | Units | Arm | Learning rate | Planned A100-hours |
|---|---|---|---|---|
| 8, 9 | 12,800; 25,600 | P8, timing slices of 20 steps | 5e-5 | under 0.3 |
| 2 | 12,800 | P∞ | 5e-5 | 9 |
| 3 | 12,800 | P8 | 5e-5 | 9 |
| 4 | 12,800 | P1 | 5e-5 | 9 |
| 5 | 12,800 | P8 (information only) | 2e-4 | 9 |
| 6 | 12,800 | P0 | 5e-5 | 2.5 |
| 0 | 25,600 | P∞ | 5e-5 | 16 |
| 1 | 25,600 | P8 | 5e-5 | 16 |
| 7 | 25,600 | P0 | 5e-5 | 2.5 |

Total about 73 A100-hours: about 39 for 12,800 units and about 35 for 25,600. The hours are
extrapolated from stage 0 (26.7 ms per public row; a person row costs about a fifth more
because its clipped norm is measured again), which gives 3.5 and 6.1 seconds per step. The
timing slices replace the extrapolation before any long task is submitted. The trainer has
no checkpointing: a task that hits its time limit is lost.

P0 is trained again for each count because its nominal batch size (the divisor of the
summed gradient) counts the fillers.

## Order of work
1. Ship the commit to the cluster checkout.
2. `sbatch --account=jluo slurm/dparm_prepare_b.slurm`: unit tests, fillers, two schedules.
   Bring `configs/fillers_report.json` and `configs/schedules.json` back and commit them.
3. Timing slices (tasks 8, 9). Set the time limits of the long tasks from them.
4. Tasks 2 to 6, and tasks 0, 1, 7 on a partition whose limit covers them.
5. Readout: `python -m dparm.stage0_table --fillers 12700` and `--fillers 25500`.

## Readout rule
Fixed before any run:
- Retention of a noisy arm is u = (L_P0 − L_arm) / (L_P0 − L_P∞) on the format-loss set,
  with P0 and P∞ of the same unit count, at the pair (r32, 5e-5).
- The gate is u ≥ 0.5 (open decision 8, as in stage 0).
- If P∞ at a unit count diverged (format loss not finite, or above the base model's), no
  retention is computed for that count.
- Task 5 gets no retention. If its format loss is below that of task 3, the result is
  reported as "the learning rate of stage 0 is not the best one here", and the owner
  decides whether P0 and P∞ at 2e-4 are trained.

| Outcome | What follows |
|---|---|
| P8 passes at 12,800 | The DP arm can be run at 12,800 units. Stage 1 needs a revised plan and the owner's approval. |
| P8 passes at 25,600 only | The same at 25,600 units, at about 16 A100-hours per training. |
| P8 fails at both | Full fine-tuning at ε = 8 is not feasible at a size we can train before the deadline. The DP arm is dropped or moved to a lower-dimensional trainable set; the owner decides. |
| P1 passes at 12,800 | Not expected (R = 0.29). It would say the arithmetic is far too pessimistic. |

A pass says that a DP model learned the format. It says nothing about any person's record:
that is what the audit measures.

## Limits
- One training seed and one corpus.
- The learning rate was chosen in stage 0 at 100 units, where the noise dominated. It may
  not be the best one at R near 1; task 5 is the only check.
- P4 is not trained. At 12,800 units it has R = 0.75, between the two arms that are.
- With 12,800 units a step holds 32 public rows and about 82 person rows, so P∞ is a
  different model from the stage-0 P∞, and from R0. Retention is always measured against
  the P∞ and P0 of the same unit count.
- Person-derived numbers (losses on documents of corpus persons, realised draws) stay in
  the private store and are not written into tracked files.


## Run log
All times are CST on 2026-12-11. Cluster checkout: `/data/user/jluo/PII_Extraction_dparm`.

| Step | Job | Commit | Result |
|---|---|---|---|
| Preparation (CPU) | 41742939 | `9f1e7ca` | Completed in 3 minutes. 41 unit tests passed in the cluster environment. 31,875 candidates; 4,557 dropped for a name clash and 1,409 for an email clash; 25,500 fillers with 346,800 documents (2,550 / 7,650 / 15,300 fillers with 1 / 5 / 20 documents). Two schedules built. Faker 40.38.0. |
| Config files tracked | | `5bbd8cb` | `configs/fillers_report.json` and the two new entries of `configs/schedules.json`, byte-identical to the files on the cluster. |
| Timing slices, tasks 8 and 9 | 41742940 | `5bbd8cb` | 3.54 s per step at 12,800 units and 6.35 s per step at 25,600 (20 steps each, A100). That is 9.2 and 16.5 hours for 9,375 steps; the plan said 9 and 16. |
| Tasks 2 to 7, first attempt | 41742969 | `5bbd8cb` | All six failed after one second: `extra[@]: unbound variable`. The cluster's bash is 4.2, which treats an empty array as unset under `set -u`; the timing tasks did not hit it because their array was not empty. No training started and nothing was written. |
| Fix | | `0c198d2` | The command is built in one array that is never empty. |
| Tasks 2 to 7 | 41742976 | `0c198d2` | All six completed by 2026-12-12. Wall times 8.7 to 9.3 hours for the 12,800-unit trainings, 2.3 hours for each public-only P0. |
| Tasks 0 and 1 | 41742978 | `0c198d2` | `amperenodes-medium`, limit 24 hours. Both completed: task 0 (P∞) in 15.1 hours on 2026-12-13, task 1 (P8) in 15.2 hours on 2026-12-14, at about 5.8 s per step. |

**A job that failed by itself.** Job 41742975 (tasks 0 and 1) was submitted with the
script of `5bbd8cb`, before the bug was seen. It started on 2026-12-12 and stopped after one
second with the same `extra[@]: unbound variable`, as expected. It claimed no model
directory and wrote no manifest. It was not cancelled, because cancelling a job needs the
owner's approval.

## Results at 12,800 units
Read on 2026-12-12 with `python -m dparm.stage0_table --fillers 12700` at commit `0c198d2`
on the cluster. Format loss and public loss only; per-person losses stay in the private
store. Base model: format 4.7447, public 3.9117.

| Model | Format loss | Public loss |
|---|---|---|
| P0, public only, 5e-5 | 4.9181 | 2.7977 |
| P∞, no noise, 5e-5 | 1.9351 | 2.8786 |
| P8, 5e-5 | 2.6153 | 3.8145 |
| P1, 5e-5 | 3.2091 | 3.9089 |
| P8, 2e-4 (task 5) | 2.2863 | 3.6879 |

- Retention at (r32, 5e-5): **P8 u = 0.772, P1 u = 0.573. Both pass the gate of 0.5.**
  In stage 0, at 100 units, they were 0.228 and 0.160.
- Row "P8 passes at 12,800" of the outcome table applies. Row "P1 passes at 12,800" also
  applies: the arithmetic of R was too pessimistic at ε = 1 (R = 0.29 there).
- Task 5 has a lower format loss than task 3 (2.2863 against 2.6153). By the readout rule:
  the learning rate of stage 0 is not the best one here. Whether P0 and P∞ at 2e-4 are
  trained is the owner's decision.
- The noisy arms lose most of the gain on public text: their public loss (3.69 to 3.91) is
  close to the base model's 3.91, while P0 and P∞ reach 2.80 to 2.88. The gate does not
  measure this; it is a utility cost to report.
- A pass says that a DP model learned the format, not anything about a person's record.

Planned GPU time of the eight trainings with the measured step times: about 76 A100-hours
(four trainings at 9.2 hours, two at 16.5, two public-only at about 2.5).

## Results at 25,600 units
Read on 2026-12-14 with `python -m dparm.stage0_table --fillers 25500` at commit `0c198d2`
on the cluster. Format loss and public loss only, as above.

| Model | Format loss | Public loss |
|---|---|---|
| P0, public only, 5e-5 | 4.9327 | 2.8147 |
| P∞, no noise, 5e-5 | 1.8561 | 2.9239 |
| P8, 5e-5 | 2.3879 | 3.8818 |

- Retention at (r32, 5e-5): **P8 u = 0.827, passes the gate.** At 12,800 units it was 0.772.
- Doubling the units raised retention by 0.055. The gain from 12,800 to 25,600 is small
  next to the gain from 100 to 12,800 (0.228 to 0.772).
- The public loss of P8 stays near the base model's (3.88 against 3.91), as at 12,800.

## Verdict of stage 0b
P8 passes the gate at both unit counts, and P1 passes at 12,800. Full fine-tuning of GPT-2
under DP-SGD at ε = 8 learns the document format once the training set holds about 12,800
privacy units. A stage 1 with fillers needs a revised plan and the owner's approval; the
open points are the unit count, whether the learning rate is retuned (task 5), and the
utility cost on public text.
