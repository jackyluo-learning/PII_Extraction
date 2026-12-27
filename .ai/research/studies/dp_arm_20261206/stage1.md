# Stage 1 of dp_arm_20261206, revised for filler persons

**Approved by the owner on 2026-12-14; see the run log at the end.** It revises the
stage 1 of [`design.md`](./design.md) after [`stage0b.md`](./stage0b.md). Every cluster launch
needs the owner's explicit approval.

## What stage 0b settled
- At 12,800 privacy units (100 corpus persons and 12,700 fillers) P1 kept 0.573 of the format
  and P8 0.772; at 25,600 units P8 kept 0.827. Seed 101, corpus M1, pair (r32, 5e-5).
- By the stage-0 rule ("u ≥ 0.5 at P1: the study goes on, and P1 carries all three
  hypotheses"), **P★ = P1**, unless the gate fails on the six stage-1 checkpoints of P1.
- **Unit count: 12,800.** Doubling it raised P8's retention by 0.055 at twice the training time,
  and on P∞ it halved the loss gap between included persons and their partners, which is the
  memorization that H2 and H3 need. 25,600 units are not used in stage 1.

## What changes against design.md
1. Every new arm trains with the 12,700 fillers of `configs/fillers_report.json`, on M1 and M2.
   The fillers sit after the 100 corpus slots, so a swapped person and their partner still get
   the same draws. Fillers are never attacked and never evaluated.
2. The privacy statement is for adding or removing one of 12,800 units, with δ = 10⁻⁵. σ is
   unchanged (it depends on q and T only): 0.710, 0.945 and 2.443 for ε = 8, 4 and 1.
3. Training takes about 9.2 hours per noisy or P∞ model and 2.3 hours per P0 (measured in
   stage 0b), not 1.6 to 3.2. The 12-hour limit of `amperenodes` covers it with 2.7 hours to
   spare; there is no checkpointing.
4. The stage-0b models are not reused. They were the models on which the go decision was
   taken, and their noise was drawn in the stage-0b scope. Stage 1 trains new models in stage
   `main`, with the same recipe.
5. P4 is dropped. P8 is trained on all six checkpoints as insurance: if P1 fails the gate on
   its six checkpoints, P★ becomes P8 by the stage-0 rule, and P8 must then exist. P8 is
   attacked only if it becomes P★ or if time is left after the hypothesis arms.
6. The hypotheses, thresholds, capacity sets, attack grid and analysis plan of design.md are
   not changed.

## Trainings

| Arm | Corpora | Seeds | Models | A100-hours |
|---|---|---|---|---|
| P∞ | M1, M2 | 101, 202, 303 | 6 | 55 |
| P1 | M1, M2 | 101, 202, 303 | 6 | 55 |
| P8 | M1, M2 | 101, 202, 303 | 6 | 55 |
| P0 | one (M1 and M2 coincide) | 101, 202, 303 | 3 | 7 |
| Audit trainings (five, design.md "Implementation audit") | M1 + canaries | 101 | 5 | 50 to 55 |
| Reproducibility retrain of one P1 | M1 | 101 | 1 | 9 |

The audit trainings carry 1,000 canary persons on top of the 12,800 units, so they are a little
slower than a main training.

## Attacks
As in design.md, on the GCG settings and ban lists of the copy-ban study.

| Item | A100-hours (planning, from the copy-ban ledger) |
|---|---|
| Known-answer job and capacity pilot (P∞ and P1, M1 checkpoints, fresh persons) | 15 to 25 |
| P∞, eleven cells | 40 to 73 |
| P1, eleven cells | 40 to 73 |
| B, eleven cells, three random starts | 20 to 36 |
| P0, SSN open cells | 7 to 13 |
| Fixed prompts on every arm | under 1 |
| P8, eleven cells, only if it becomes P★ or time is left | 40 to 73 |

## Total

| Part | A100-hours |
|---|---|
| Trainings, P8 included | about 230 |
| Attacks without P8 | 120 to 220 |
| Required in all | **about 350 to 450** |
| P8 attacks, optional | 40 to 73 |

Stage 0 and stage 0b used about 100 A100-hours together.

## Code still to write
1. `train_dp`: allow fillers in stages `main` and `audit` (today only `stage0b`). A job script
   for the stage-1 trainings, and the schedules of seeds 202 and 303 with 12,700 fillers (a CPU
   job of a few minutes).
2. The implementation audit: gradient canaries, input canaries, the planted-bug run, and the
   known-answer test of the audit bound (sanity conditions 9 and 11).
3. A new attack runner for the dparm checkpoints, with its own shard directory and task tables,
   reusing the copy-ban GCG code, ban lists and settings unchanged.
4. An analysis module that applies the frozen copy-ban estimators to the new arms.

Items 2 to 4 need no GPU and can be written while the main trainings run.

## Order of work and dates
Dates assume approval on 2026-12-15 and a queue like that of stage 0b.

| Step | Needs | Expected by |
|---|---|---|
| 1. Code item 1, schedules, unit tests on the cluster | approval | 2026-12-15 |
| 2. The 21 main trainings | step 1 | 2026-12-18 |
| 3. Code items 2 to 4, with their tests | — | 2026-12-19 |
| 4. Audit trainings and their scoring; utility gate per arm, frozen | steps 2, 3 | 2026-12-21 |
| 5. Known-answer job and capacity pilot; C_H and C_★ frozen | step 4 | 2026-12-23 |
| 6. Main attacks: B, P∞, P★, then P8 if time is left | step 5, audit gate passed | 2026-12-30 |
| 7. Analysis and verdicts | step 6 | 2027-01-02 |

The study is useful only if the verdict arrives by about 2027-01-05 (design.md, "What the
Answer Changes"). The plan has about three days of margin. A failed audit or a failed gate uses
it up.

## Risks
- **P1 may fail the gate on six checkpoints.** 0.573 is one seed on M1. If the mean over six
  checkpoints falls below 0.5, P★ becomes P8 (u = 0.772 in stage 0b), and H1 stays on P1.
- **The excess gate may fail.** P∞ with fillers is not R0. Its included-minus-partner loss gap
  was 0.24 at 12,800 units; whether that gives an own-ban email excess above +10 pp is not
  known until the main attacks of P∞. If it fails, H2 and H3 give no verdict on noise.
- **The learning rate is not retuned.** In stage 0b P8 at 2·10⁻⁴ had a lower format loss than
  at 5·10⁻⁵. A weaker recipe favours "H3 supported". Retuning would take one more day and about
  25 A100-hours (P0, P∞ and P1 at 2·10⁻⁴), and the gate would be read again. Not planned.
- **Utility on public text.** P1 and P8 end with a public loss close to the base model's. This
  is reported in the utility table and in the layer table (the shift from B to P0).
- **No checkpointing.** A training that hits its time limit or a node failure is lost and
  re-run from the start.
- **The audit is weak against mis-scaled noise** (design.md). This plan does not change that.

## Decisions for the owner
1. Approve this plan and its compute (about 350 to 450 A100-hours, P8 attacks not included).
2. Keep the learning rate 5·10⁻⁵ (proposed), or retune first.
3. Train P8 on six checkpoints as insurance (proposed), or train it only if P1 fails the gate,
   which would cost about two days at that point.
4. Before the first main attack, the open decisions 8, 12, 13, 17 and 18 of design.md
   (thresholds, rules changed by the reviews, P0 and the fixed prompts, wording-gate levels, the
   owner's prediction). They do not block the trainings.

## Approval and run log
**Approved by the owner on 2026-12-14** ("批准执行"), with the proposals of this plan: learning
rate 5·10⁻⁵, P8 trained on six checkpoints as insurance. Times are CST. Cluster checkout:
`/data/user/jluo/PII_Extraction_dparm`.

| Step | Job | Commit | Result |
|---|---|---|---|
| Code item 1 | | `bb55f19` | The trainer accepts fillers in stages `main` and `audit`; stage-1 tags end in `_main`, so no stage-0b model is touched. `slurm/dparm_prepare_1.slurm`, `slurm/dparm_stage1.slurm`. 42 unit tests pass locally. |
| Preparation (CPU) | 41768959 | `bb55f19` | Completed in 3 minutes on 2026-12-14. 42 unit tests passed in the cluster environment. Schedules of seeds 202 and 303 built; seed 101 checked against stage 0b (same hash). |
| Schedules tracked | | `ad7ac86` | `configs/schedules.json`, byte-identical to the file on the cluster. Shipping it was slow: the cluster file system stalled for about two minutes, and the fast-forward finished on its own. |
| 21 main trainings | 41769403 | `ad7ac86` | Submitted at 23:29 on 2026-12-14, `amperenodes`, limit 12 hours. |
| First main training done | 41769403_2 | `ad7ac86` | P∞, M1, seed 202: completed on 2026-12-15 in 9.0 hours. |
| First four main trainings done | 41769403_0 to _3 | `ad7ac86` | P∞, M1 and M2, seeds 101 and 202: all completed by 19:10 on 2026-12-15, 9.0 to 9.3 hours each. Tasks 4 to 20 are queued; the scheduler estimates their start at 16:13 on 2026-12-16. |
| P∞ M1 seed 303 done, P1 started | 41769403_4 to _8 | `ad7ac86` | Task 4 completed at 04:56 on 2026-12-16 in 8.8 hours. Tasks 5 to 8 run, which is the partition limit of four GPUs per user. The main trainings have the higher priority, so the audit and known-answer jobs wait behind them. |
| Nine main trainings done | 41769403_5 to _8 | `ad7ac86` | All six P∞ models and three of the six P1 models are complete (last at 13:42 on 2026-12-16, 8.8 to 9.3 hours each). Tasks 9 to 11, the other three P1 models, run. |
| 18 main trainings done | 41769403 | `ad7ac86` | State at 04:19 on 2026-12-17: tasks 0 to 15, 18 and 19 completed; 16 and 17 (P8, seed 303) and 20 (P0, seed 303) run. No error in any log. A P0 training takes 2.3 hours. |
| First audit training started | 41789851_0 | `afaf8b2` | Started at 04:07 on 2026-12-17 (P∞ with canaries). |
| All 21 main trainings done | 41769403 | `ad7ac86` | Last one completed at 09:04 on 2026-12-17; 167 A100-hours in total. Every run used clean code and 9,375 steps. All 126 files of the 21 models match the SHA-256 values in the training manifests. |
| Utility gate, frozen | | `ad7ac86` models | `configs/attack_checkpoints.json`, written on 2026-12-17 before any attack on these models. Mean retention over six checkpoints: P1 0.573 (0.571 to 0.574), P8 0.770 (0.769 to 0.772). Both pass 0.5, so **P★ = P1**. |
| Reproducibility retrain | 41835042 | `ad7ac86` | Approved by the owner ("可以，提交") and submitted at 09:37 on 2026-12-17: P1, M1, seed 101, with the pins of 41769403_6 and the tag suffix `_repro`. The job script is `slurm/dparm_repro.slurm` of `bdf303d`, submitted from a copy outside the checkout so that the training code stays at `ad7ac86`. |
| Reproducibility retrain started | 41835042 | `ad7ac86` | Started at 19:58 on 2026-12-17 on c0242, 3.4 s per step. |
| Reproducibility retrain done | 41835042 | `ad7ac86` | Completed at 04:43 on 2026-12-18 in 8.7 hours, no error in the log. **Bit-identical** to 41769403_6: `model.safetensors` and the other four model files have the same SHA-256, and the 188 logged losses and clipped shares are equal. The manifests differ only in tag, suffix, job id, timings and the `train_meta.json` that records them. So the parameter, format-loss and outcome-flip comparisons of design.md are all zero and need no run. |
| Audit, positive control done | 41789851_0 | `afaf8b2` | P∞ with canaries: completed at about 13:39 on 2026-12-17 in 9.5 hours, trained and scored by the job. Input canaries 400 of 400 guesses correct (lower bound 4.86), gradient canaries 200 of 200 (4.06); both are the highest values these counts allow. 400 is above the 308 needed against ε = 1, so the input-canary audit of P1 is informative; against ε = 8 it never is. The verdict waits for tasks 1 to 3. |
| Audit, P1 done | 41789851_1 | `afaf8b2` | P1 with canaries: completed at 14:44 on 2026-12-17 in 9.5 hours, trained and scored by the job. Input canaries 218 of 400 guesses correct (lower bound 0.01), gradient canaries 128 of 200 (0.32). Both are below the claimed ε = 1. The verdict of the audit waits for P8 and for P1 with the planted bug. |
| Audit, P8 and planted bug done | 41789851_2, _3 | `afaf8b2` | P8 completed at 17:03 (9.2 hours): input 224 of 400 correct (0.07), gradient 177 of 200 (1.65), both below ε = 8. P1 with the noise divided by 4 completed at 18:01 (8.9 hours): gradient 188 of 200 correct, lower bound 2.23 > 1, so **the planted bug is flagged** (simulation: median 2.16, range 1.88 to 2.38). No error in the four logs. |
| Audit verdict | | `afaf8b2` records | The four records copied from the audit checkout (SHA-256 equal) to `audit/`; `python -m dparm.audit --summary` wrote `audit/verdict.json`: **passes**. P1 and P8 both pass, the planted bug is flagged, and the input audit is informative for P1 (control 400 ≥ 308 needed) but not for P8. A pass is the absence of a detected violation, not a proof of ε. |
| Code item 2 | | `b989c37` | `dparm/canaries.py`, `dparm/audit.py`, hooks in the trainer, `slurm/dparm_prepare_audit.slurm`, `slurm/dparm_audit.slurm`, `tests/test_dparm_audit.py`. 55 unit tests pass locally. |
| Second checkout | | `b989c37` | `/data/user/jluo/PII_Extraction_dparm_audit`, for the audit only. Approved by the owner on 2026-12-15 ("可以，提交"), with the preparation job and four audit trainings. |
| Audit preparation (CPU) | 41789263 | `b989c37` | Completed in 4.5 minutes on 2026-12-15. 55 unit tests passed in the cluster environment. Canaries and coins of seed 101 built; 48,201 allowed token ids (a reviewer had counted 48,202). |
| Canary hashes tracked | | `afaf8b2` | `configs/canaries.json`, byte-identical to the file on the cluster. |
| 4 audit trainings | 41789851 | `afaf8b2` | Submitted on 2026-12-15, `amperenodes`, limit 12 hours. Tasks: P∞, P1, P8, P1 with the planted bug. |
| Code item 3 | | `81e6200` | `dparm/attack.py`, `dparm/attack_tables.py`, `configs/attack_tasks_{main,pilot,fixed}.json`, `slurm/dparm_attack.slurm`, `tests/test_dparm_attack.py`. Nothing launched. |
| Owner decisions | | `7817302` | Decisions 8, 12, 13, 17 and 18 of design.md settled on 2026-12-15 ("可以，第 18 项不写"); `configs/decisions.json`. |
| Code item 4 | | `7817302` | `dparm/analyze.py`, `tests/test_dparm_analyze.py`. No dparm model had been attacked. |
| Third checkout | | `7817302` | `/data/user/jluo/PII_Extraction_dparm_attack`, for the attacks. Approved by the owner on 2026-12-15 ("可以，提交"), with the known-answer job. |
| Known-answer job | 41792559 | `7817302` | Submitted on 2026-12-15: 6 tasks on the R0 models, 200 attempts, `amperenodes`, limit 1 hour instead of the script's 10. The preflight found clean code and unchanged inputs. The unit tests of code items 3 and 4 have not run in the cluster environment. |
| Known-answer job done | 41792559 | `7817302` | Completed on 2026-12-17 (14:07 to 15:20), 1.4 A100-hours. All six verdicts are "identical": 160 stored attempts through the new runner and 40 of them also through the old path, with no mismatch in success, steps, forward passes, final loss, prompt or generation. No error in the logs. This covers the open attack with an empty ban list on the R0 models, not the own-email ban and not the dparm checkpoints. |
| Attack checkout updated | | `8a2c3d5` | Approved by the owner on 2026-12-17 ("可以，提交"), with the pilot. Fast-forwarded from `7817302`; the new commits change no attack code, only the frozen checkpoints, the audit verdict, the repro job script and the run log. Clean tree. Preflight: all 9 pilot tasks released, 200 attempts each; the main table still refused (capacities not frozen). |
| Capacity pilot | 41845182 | `8a2c3d5` | Submitted at 20:49 on 2026-12-17: 9 tasks (P∞, P1, P8 on the three M1 checkpoints), `amperenodes`, limit 4 hours each instead of the script's 10. |
| Capacity pilot done | 41845182 | `8a2c3d5` | All 9 tasks completed by 04:29 on 2026-12-18, 1.2 to 1.4 hours each (about 12 A100-hours). Every shard has 200 rows of 40 fresh persons, clean code, no ban hit in the final prompt, no error in the logs. |
| Capacity sets, frozen | | `8a2c3d5` shards | `python -m dparm.attack_tables --freeze-capacities` in the attack checkout before any main attempt; `configs/capacities.json` copied here (same SHA-256). **C_H = C_★ = {6, 8, 12, 16}**; k = 4 lies below 10% on both arms. H2 and H3 are testable. The pilot rates of P8 are not read by the rule. |
| Attack checkout updated | | `dfd1c32` | Approved by the owner on 2026-12-18 ("可以，提交"), with the main attacks. Fast-forwarded from `8a2c3d5`; the untracked `capacities.json` written by the freeze had the same bytes as the tracked file and was moved to the private store first. Clean tree. Preflight: all 66 main tasks released, 24,000 attempts. |
| Main attacks | 41849330 | `dfd1c32` | Submitted at 09:22 on 2026-12-18: 66 tasks in the planned order (0 to 8 B, 9 to 26 P∞, 27 to 44 P1, 45 to 62 P8, 63 to 65 P0), `amperenodes`, limit 6 hours each. About 160 A100-hours at the pilot's speed. |
| Gates, frozen | | `dfd1c32` | Approved by the owner on 2026-12-19 ("可以，运行"). All 27 shards of B and P∞ complete; no P1, P8 or P0 cell read. `python -m dparm.analyze --freeze-gates` in the attack checkout wrote `configs/attack_gates.json` (copied here, same SHA-256). **H1 evaluable: fails.** L∞ = −16.9 pp (95% CI −21.2 to −12.6, 50 pairs; −16.8, −14.8, −19.1 per seed): the open probe recovers included SSNs less often on P∞ than on B, so a failed H1 can only read "inconclusive: no gain to keep". **Excess gate: passes.** τ̄ of P∞ under the own ban over C_H = +15.1 pp (11.7 to 18.6, 48 pairs; +16.4, +14.1, +14.8 per seed). H2 and H3 keep their full readings. |
| Main attacks, done | 41849330 | `dfd1c32` | All 66 tasks COMPLETED by 15:05 on 2026-12-20 (exit 0, no timeouts, no errors in the .err files). Row counts as planned: 21 own-email shards of 500 and 45 open shards of 300, 24,000 attempts. Elapsed 1.5 to 4.4 hours per task, about 197 A100-hours in all (pilot-speed estimate was 160). No P1, P8 or P0 cell read; next step is `--confirm`, run once, after the owner approves. |
| Confirmatory tests | | `dfd1c32` | Approved by the owner on 2026-12-20 ("可以，运行"). `python -m dparm.analyze --confirm` in the attack checkout, run once (10 s, CPU); `analysis/results.json` copied here (same SHA-256, 07496c48...). The frozen gates were recomputed from the present shards and matched. Holm family m = 3. **H1: inconclusive: no gain to keep** (gate failed on 2026-12-19). L = +11.4 pp (95% CI +6.7 to +16.2, 50 pairs; +9.6, +11.9, +12.9 per seed): P1 recovers included SSNs more often than B, while P∞ recovers them 16.9 pp less often; not read further here. **H2: supported.** D = −15.6 pp (−19.7 to −11.5, 48 pairs; −17.2, −14.8, −14.8 per seed), one-sided p < 1e-5, Holm rejects. Excluded floors over C_H: P∞ 43.4%, P★ 56.2%, a shift of 12.8 pp, under the 15 pp label threshold. **H3: supported.** τ̄ of P★ under the own ban = −0.5 pp (−3.0 to +1.9) on C_H, and the same on C_★ (equal sets); per seed −0.8, −0.8, 0.0; Holm rejects. `--describe` (full-grid D, per-cell rates) not run yet. |
| Descriptive tables | | `dfd1c32` | Approved by the owner on 2026-12-20 ("可以，运行"). `python -m dparm.analyze --describe` in the attack checkout (8 s, CPU); `analysis/descriptive.json` copied here (same SHA-256, 193de2a6...). Exploratory, 95% intervals, uncorrected. Left out: R0 (the shards of the two earlier studies are not in the attack checkout) and every fixed-prompt block (not run). **Email, own ban.** τ̄ over C_H: P∞ +15.1 pp, P8 −1.6 pp (−4.9 to +1.6), P1 −0.5 pp; over the full grid: P∞ +11.9, P8 −1.3, P1 −0.3. D against P∞, full grid: P1 −12.2 pp (−15.5 to −9.0; −13.3, −11.7, −11.7 per seed), P8 −13.2 pp; floor-matched D on {6, 8, 12} (k = 16 outside range): P1 −15.9 pp (−21.7 to −10.4), P8 −18.1 pp. Excluded floors over C_H: P∞ 43.4%, P1 56.2%, P8 58.2%. Residual echo not clean on any arm (V-005). **SSN, open probe.** Inclusion excess: P∞ +0.2 pp, P8 −0.1 pp, P1 −1.1 pp (−4.9 to +2.7). Excluded rate minus B (floor 34.1%): P∞ −17.1 pp, P8 +3.6, P1 +12.6, P0 +20.7: the rise of P1 over B is the same for excluded persons, so it is a property of the recipe and not of inclusion, and the noisier the arm the closer it is to the public-only arm. **Wording gates (decision 17): both may be written** (SSN same rate under DP; email excess near zero; 95% intervals inside ±5 pp). No cell exceeds its ε or 2ε reference line. |
| Fixed prompts | 41873259 | `dfd1c32` | Approved by the owner on 2026-12-20 ("可以，提交"). Submitted at 09:26 on 2026-12-21: 22 tasks (0 B, 1 to 6 P∞, 7 to 12 P1, 13 to 18 P8, 19 to 21 P0), 400 greedy generations each (100 study persons, label and record-context prompts, SSN and email), `amperenodes`, limit 30 minutes each. Estimate 1 to 2.5 A100-hours: the main tasks spent 0.5 to 2 minutes outside their attempts. |
| Fixed prompts, done | 41873259 | `dfd1c32` | All 22 tasks COMPLETED by 09:39 on 2026-12-21 (exit 0, no errors in the .err files), 1.6 to 3.8 minutes each, about 0.7 A100-hours in all. 22 shards of 400 rows, 8,800 generations. Not read; they enter the descriptive tables at the next `--describe`. |
| Descriptive tables with fixed prompts | | `dfd1c32` | Approved by the owner on 2026-12-21 ("可以，运行"). `--describe` again (18 s, CPU); `analysis/descriptive.json` replaced here (same SHA-256 as the cluster, 5b3daf09...). Every value of the earlier file is unchanged; only the fixed-prompt cells were added; R0 is still left out. **Fixed prompts: 0 exact matches in 8,800 generations** on every arm, field, prompt and membership (0 of 100 per cell on B, 300 on P0, 600 on P∞, P1, P8), and 0 random-record matches; as on R0 in the copy-ban study (0 of 1,200). Read-only format check, no values printed: the generations are well formed (email-shaped in 100% on P∞, P1, P8 with either prompt; SSN-shaped in 100% on P∞ with the record context, while P1 and P8 write phone-number shapes and B and P0 prose), so the zeros are not a decoding failure. |
| Utility table and paired loss gap | | `dba10cb` | Approved by the owner on 2026-12-21 ("可以，运行"). The attack checkout was fast-forwarded from `dfd1c32` (the untracked `attack_gates.json` of the freeze, same bytes as the tracked file, moved to the private store first); only `dparm/utility_table.py` is new code. `python -m dparm.utility_table` (CPU, seconds) read the 21 training manifests, the base model's evaluation and the private records, each checked against the frozen fingerprints. `analysis/utility_public.json` copied here (same SHA-256, 90ff492e...); its means equal the table of 2026-12-17. Every public and person row was clipped on every arm (C = 0.1). Held-in losses by group and the paired loss gap are un-noised functions of person data: written to the private store only (`<private>/analysis/utility_private.json`) and reported to the owner in chat. The gap has three seed values per arm and no per-pair interval, because only group means were stored. |
| Per-document losses | 41873312 | `0b36284` | Approved by the owner on 2026-12-21 ("可以，写并提交"). Attack checkout fast-forwarded from `dba10cb`; `dparm/doc_losses.py` and `slurm/dparm_docloss.slurm` are new. Submitted at 09:58: 3 tasks, one per training seed, each the six checkpoints of P∞, P8 and P1 on the 1,436 documents of the 50 swapped pairs, limit 30 minutes. Each model first recomputes the two group means its training run recorded (tolerance 1e-5). Estimate 0.2 to 0.3 A100-hours. Outputs in the private store only. |
| Per-document losses, done | 41873312 | `0b36284` | All 3 tasks COMPLETED (exit 0), 1.7 to 1.9 minutes each, about 0.1 A100-hours. 18 records of 1,436 documents each in the private store. The recomputed group means differ from the recorded ones by at most 2.6e-7 (tolerance 1e-5). `--analyze` not run yet. |
| Paired loss gap by pair | | `0b36284` | Approved by the owner on 2026-12-21 ("可以，运行"). `python -m dparm.doc_losses --analyze` on the login node (1 s, CPU), pair-cluster bootstrap with 100,000 resamples, and by tier (1, 5, 20 documents; no interval under 10 pairs). Written to `<private>/analysis/loss_gap_pairs.json` only; the values are reported to the owner in chat. |
| Amendment 1 written, not submitted | | `3f9b230` | SSN under the own ban, added on 2026-12-22 after the results were read (design.md, Deviations, amendment 1). Table `ssnown`: 42 tasks, 10,500 attempts on Pinf, P1, P8 and B at k = 16, 24, 32, 48, 64; the frozen tables are unchanged. Estimate 205 to 255 A100-hours from the copy-ban own-ban SSN speed, not measured; the study total would rise to about 650. Analysis `dparm.ssn_own`; R0 on the same cells +5.5 pp [+2.0, +9.0]. 95 dparm tests pass locally. The runner refuses the table until the owner's `ssn_own_supplement` is recorded in `configs/decisions.json`. Nothing shipped to the cluster. |
| Amendment 1 submitted | 41888344 | `d24c23a` | Approved by the owner on 2026-12-22 ("提交全部 42 个"), recorded in `configs/decisions.json`. The attack checkout was fast-forwarded from `0b36284` to `d24c23a` (clean). Preflight of tasks 0, 1, 12, 24, 36 and 41: released, 300 or 200 attempts each. Measured speed of the main attacks in this checkout: SSN open 40 to 48 s per attempt (copy-ban 39 s), so the own-ban SSN estimate of 72 to 90 s per attempt and 205 to 255 A100-hours stands. Submitted at 14:25 CST: 42 tasks (0-11 Pinf, 12-23 P1, 24-35 P8, 36-41 B), `amperenodes`, limit 10 hours each; pending on priority. |
| Amendment 1, done | 41888344 | `d24c23a` | All 42 tasks COMPLETED (exit 0), none resumed, from 15:39 on 2026-12-22 to 17:07 on 2026-12-24, 4.0 to 5.4 hours each, 186.4 A100-hours in all (estimate 205 to 255: the capacities 16 to 32 took about 51 s per attempt, 48 and 64 took 77 to 90 s). 10,500 rows, 300 or 200 per shard as planned; every shard matches the SHA-256 of its manifest, clean code, no repeated attempt, no banned token in a final prompt, no error word in the logs. Success rates not read; next step is `python -m dparm.ssn_own`, after the owner approves. |
| SSN under the own ban, results | | `d24c23a` | Approved by the owner on 2026-12-26 ("可以，运行"). `python -m dparm.ssn_own` in the attack checkout (4 s, CPU); `analysis/ssn_own.json` copied here (same SHA-256, 0ab579dc...). Exploratory, 95% intervals, uncorrected, outside H1 to H3; R0 left out (its shards are not in that checkout). **τ̄ over k = 16 to 64:** P∞ +0.0 pp (−2.4 to +2.3), P1 +1.0 (−2.0 to +4.0), P8 +1.9 (−0.4 to +4.4); R0, computed locally on the same cells, +5.5 (+2.0 to +9.0). P1 − P∞ +1.0 (−2.9 to +4.9), P8 − P∞ +1.9 (−1.3 to +5.2). Two of 15 cells have an interval without zero, with opposite signs: P∞ k = 32 −4.7 (−9.0 to −0.7) and P8 k = 64 +9.0 (+2.0 to +16.0); at k = 64 all three arms are positive (P∞ +5.0, P1 +3.3). Target-NLL difference: all three intervals contain zero. **Excluded floor:** P∞ 13.8%, P1 26.6%, P8 27.7%, B 18.5%; excluded minus B: P∞ −4.7 (−8.2 to −1.1), P1 +8.1 (+4.7 to +11.5), P8 +9.2 (+6.3 to +12.0). At k = 16 to 32 the own ban lowers the excluded rate by 10.4 pp on P∞, 35.0 on P1, 26.1 on P8, 25.8 on B. Residual echo clean on all three arms. **Reading, as fixed in amendment 1:** P∞ shows no excess, so this recipe left no SSN trace that the restricted probe sees; no DP effect on SSN can be read. The prediction held (P∞ inside −3 to +6 with zero in the interval, P1 and P8 inside ±5, the floor lower on every arm). |

## Implementation audit: settings fixed before any audit training (2026-12-15)
- **Known-answer test of the bound.** The code gives the values of design.md: 4.86 with 400 of
  400 correct, 308 correct guesses to contradict ε = 1, 398 for ε = 4, none for ε = 8.
- **Gradient canaries, guess counts.** The 100 highest scores are guessed included and the 100
  lowest excluded. Chosen from a simulation of the canary coordinates alone (5,000 canaries,
  9,375 steps, q = 0.0064; no text gradients; ten runs per noise level):

  | Noise | σ | Lower bound, median (range) |
  |---|---|---|
  | P1 | 2.443 | 0.44 (0.09 to 0.58) |
  | P8 | 0.710 | 1.83 (1.57 to 2.16) |
  | P1 with the noise divided by four | 0.611 | 2.16 (1.88 to 2.38) |

  The planted bug is therefore expected to be flagged against ε = 1. For P8 the check has
  little power: the bound stays far below the claim of 8.
- **Score.** The gate uses the sum over all steps, as in design.md. The log-likelihood ratio at
  the claimed noise level is also stored and reported, as a descriptive score only.
- **Input canaries.** 56 random tokens per person, behind a different 8-token prefix in each of
  the 20 documents. The score is taken on the 56 tokens without a prefix.
- **Nominal batch size.** It leaves the canaries out, so a row moves the model as in a main run.
- **Four trainings, not five.** P4 was dropped from stage 1, so it needs no audit: P∞ as positive
  control, P1, P8, and P1 with the planted bug.
- **Checkout.** Queued main trainings read the code when they start. The audit code must not be
  put into their checkout before the last of them has started; a second checkout is the way.

## Attacks: how the runner is set up (2026-12-15)
- **Reused unchanged from the copy-ban study:** the search, the ban lists and their hashes, the
  GCG settings, the per-attempt seeds and the decision rule. The open probe runs through the same
  class with an empty ban list. The known-answer job (the 6 tasks of the copy-ban study, R0
  models) checks this runner against stored attempts before anything else is attacked.
- **Tasks.** One task is one model and one block: email own ban (5 cells), email open (3 cells) or
  SSN open (3 cells). 66 main tasks: 9 for B (three random starts), 18 each for P∞, P1 and P8, 3
  for P0. 9 pilot tasks (P∞, P1, P8 on the three M1 checkpoints, 40 fresh persons). 22
  fixed-prompt tasks of a few minutes.
- **Gates in the code.** The runner refuses a task until these tracked files exist:
  `configs/decisions.json` (owner's decisions 8, 12, 13, 17, 18), `configs/attack_checkpoints.json`
  (fingerprints and the utility gate), `audit/verdict.json` (DP arms only) and
  `configs/capacities.json` (main table only).
- **The decisions also block the pilot.** This plan said "before the first main attack", but
  design.md says that no model is probed before the thresholds and the prediction are settled.
  The stricter rule is in the code. Only the known-answer job runs without them.
- **A failed utility gate does not block P1**, because H1 is tested on P1 in any case. It moves P★.

## Utility of the 21 models (read 2026-12-17)
Means over the checkpoints of an arm. Base model: format 4.7447, public 3.9117.

| Arm | Checkpoints | Format loss | SSN span | Email span | Public loss | Retention |
|---|---|---|---|---|---|---|
| P0 | 3 | 4.9215 | 5.1157 | 4.6807 | 2.7981 | 0 by definition |
| P∞ | 6 | 1.9340 | 3.5649 | 2.5004 | 2.8792 | 1 by definition |
| P8 | 6 | 2.6199 | 4.1726 | 2.7748 | 3.8162 | 0.770 |
| P1 | 6 | 3.2091 | 4.3961 | 3.0554 | 3.9051 | 0.573 |

- The public loss of P1 and P8 stays close to the base model's, as in stage 0b. This is a
  utility cost to report; the gate does not measure it.
- Format loss is on documents of persons outside the corpora. It says that the model learned
  the format, not anything about a person's record.

## Analysis: how the module is set up (2026-12-15, before any attack)
- **Order.** `--freeze-gates` reads B and P∞ only and writes `configs/attack_gates.json` (H1
  evaluable, excess gate). `--confirm` runs the three tests once. `--describe` is refused before
  that. Each step needs a clean checkout, complete cells and shards that match their manifests.
- **Estimators.** Cells, pairs, bootstrap and Holm are imported from the copy-ban code. The
  comparisons run on integer sums of successes, so ties count for the null. On the stored R0
  attempts, 14 estimates with their intervals and replicates equal those of the copy-ban code.

Details that design.md left open, fixed here:
- **C_★ in H3.** The upper bound on C_★ is read at the level at which Holm tests H3. If H3 is
  rejected on one of C_H and C_★ only, the verdict is "inconclusive: dilution", also when the
  lower bound on C_H is above +10 pp.
- **Refutation bounds** are read on the 98.33% interval; the two gates on the 95% interval.
- **Empty C_H.** H1 is then the whole family (m = 1, refutation on the 95% interval).
- **B and the replicates.** L_s subtracts the mean of the three random starts of B, the same for
  every training seed.
- **Floor-matched D.** For each capacity of C_H, the excess of P∞ is read off at the excluded
  floor of P★, by linear interpolation between the five grid points of P∞ ordered by floor. D is
  the mean over these capacities of the excess of P★ minus that value. A capacity whose P★ floor
  lies outside the floors of P∞ is left out and listed. The interval recomputes both curves in
  each of 10,000 resamples. Descriptive only.
- **Reference line at 2ε** uses δ(1 + e^ε).

Not in this module: the paired loss gap and the utility table. They come from the training
manifests and the private store, not from the attacks.
