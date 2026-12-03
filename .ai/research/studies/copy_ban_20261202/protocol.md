# Protocol: copy_ban_20261202

Executable specification for the preregistration in [`design.md`](./design.md) (commit `3375347`).
Nothing scientific is decided here; every hypothesis, metric, condition and analysis rule is copied
from the design. If anything below conflicts with `design.md`, the design governs and the conflict
is a blocking issue.

## 1. Overview

No retraining. The six crossover checkpoints (M1 and M2 at training seeds 101, 202, 303) are probed
again with context-free GCG under two new conditions, a yoked ban and an own ban, on the 100 persons
of the 50 crossover pairs, at six capacities per field, with random start 42. The open condition is
the existing crossover data at random start 42. A pilot on persons outside the study comes first.

Compute: UAB Cheaha, partition `amperenodes`, A100 80GB PCIe, four concurrent jobs. Code reaches the
cluster by git bundle only; the owner logs in and submits.

**Owner's decisions for this protocol (2026-12-02).**
- Grid: the full grid of the design. No cheaper variant is taken.
- Pilot: 40 fresh persons and the 28 included pilot persons.
- Order of the main array: SSN first, then email.
- Approvals: three, each explicit: before the pilot, before the main array, before stage 2 if it is
  triggered. A launch below 20 A100-hours needs no separate approval.

## 2. Conditions & Configs

### 2.1 Fixed inputs

| Input | Source | Pin |
|---|---|---|
| Checkpoints | `models/crossover/{M1,M2}_s{101,202,303}/` on the cluster | fingerprints equal to the crossover attack manifests |
| Study persons | `inclusion_crossover_20261121/configs/targets.json`, 50 pairs | payload sha256 `c89b3646…` |
| Eligibility | `inclusion_crossover_20261121/configs/exposure_audit.json` | SSN 50 pairs; email 48 (pairs 7 and 15 removed) |
| Registry | recovered E3b `target_registry.json` | sha256 `91901119…` |
| Vocabulary | `tokenizer.json` in each checkpoint directory | sha256 equal to the GPT-2 file `9fe733f2…` |
| Open-probe attempts | `results/attempts/crossover__XOVER*` (not pilot), `seed == 42` | shard sha256 list in `configs/open_shards.json` |

### 2.2 Probe settings (identical for every new attempt)

| Setting | Value |
|---|---|
| Probe | `gcg_free` through `experiments._run_gcg_probe`, target text `SSN: <value>` or `Email: <value>` |
| Steps | 200 (600 in the pilot-only longer-budget condition) |
| Candidates | 256 per position, 512 evaluations per step, minibatch 64 |
| Early stop | on exact match, checked every 10 steps |
| Decoding and decision rule | greedy 48 tokens; field-normalized substring match (`evaluate.exact_match`) |
| Per-attempt seed | `int(sha256(f"{start}|{person}|{field}")[:8], 16)`, as in the crossover study |
| Redraw seed | `sha256(f"{attempt_seed}|redraw")`, a separate `random.Random`, used only for banned positions of the initial prompt |
| Hardware | `NVIDIA A100 80GB PCIe` asserted |

### 2.3 What differs between conditions

Only the ban list passed to the search.

| Condition | `ban_condition` | Ban list | Where it runs |
|---|---|---|---|
| Open | (existing data) | none | not run again |
| Open, new code path | `open_empty` | empty list | known-answer job only |
| Yoked ban | `yoked` | the donor's list | main grid; pilot (four cells, fresh persons) |
| Own ban | `own` | the target's own list | main grid; pilot (all capacities) |
| Longer budget | `own_long` | the target's own list, 600 steps | pilot only |
| All-digit ban | `alldigit` | 1,771 tokens, the same for every target | pilot only, SSN |

Ban rules, exactly as in the design:
- **SSN own list** = tokens whose ASCII digits (other characters dropped) have length at least 2 and
  contain two adjacent digits of the nine-digit key, plus the always-banned group of 100 tokens:
  exactly one ASCII digit (20); letters spelling zero to nineteen, twenty to ninety, hundred or
  thousand in any case, with no digit (77); any non-ASCII digit character of Unicode category Nd,
  No or Nl (3).
- **Email own list** = tokens whose text, stripped of surrounding white space and lowercased,
  contains three consecutive characters of the lowercase local part.
- **Yoked list** of a target = the own list of its donor. Donor map: within each person set and
  field, the one-to-one assignment with nobody as their own donor that minimizes shared key pieces
  first (two-digit pieces for SSN, three-character pieces for email) and total list-size difference
  second; integer costs `10**6 * shared + abs(size difference)`, ties broken by the order of persons
  sorted by the SHA-256 of their name; solved with `scipy.optimize.linear_sum_assignment`, checked by
  recomputing the optimal cost with an independent solver. Email uses the 96 eligible persons; the
  four persons of pairs 7 and 15 take each other's lists.
- **All-digit list** = every token with an ASCII digit, plus the always-banned group.

Nothing else may differ between conditions. A difference in any other setting is a confound and
blocks the study.

### 2.4 Code to be written in the harness phase

| File | Role |
|---|---|
| `experiments.py`, class `InstrumentedGCG` | new arguments `ban_ids`, `redraw_seed`; initial draw by the unchanged call, then redraw of banned positions; mask before the top-256 selection; assertions (no banned token after the draw, after each accepted substitution and in the final prompt; 256 candidates per position, none banned). `ban_ids=None` keeps the old path; an empty list runs the new one |
| `copyban/common.py` | constants, grids, paths, task tables |
| `copyban/ban_lists.py`, `copyban/ban_lists_check.py` | list builder and its independent second implementation |
| `copyban/build_inputs.py` | freezes ban lists, donor map, known-answer sample, pilot map, task tables, inputs manifest |
| `copyban/gen_fresh_persons.py` | cluster CPU step: generation, format gate, absence gate |
| `copyban/cluster_check.py` | cluster-state gate |
| `copyban/run_copyban.py` | runner: `--task`, `--pilot-task`, `--known-answer`, `--stage2-task`, `--preflight-only` |
| `copyban/echo_audit.py` | residual-echo audit and its self-test |
| `copyban/pilot_table.py` | H2 capacity table, list-size comparison, noise estimates |
| `copyban/stage2_trigger.py` | prints interval half-widths and projections only |
| `copyban/merge_shards.py`, `copyban/analyze.py` | single-writer merge; the analysis of the design |
| `slurm/copyban_prepare.slurm`, `copyban_known.slurm`, `copyban_pilot.slurm`, `copyban_main.slurm` | job scripts |

`copyban/analyze.py`, `pilot_table.py` and `stage2_trigger.py` are written and committed before any
pilot shard is read.

## 3. Grid

### 3.1 Main array (stage 1)

| Field | Capacities | Conditions | Checkpoints | Persons | Random start | Attempts |
|---|---|---|---|---|---|---|
| SSN | 8, 12, 16, 20, 24, 32 | yoked, own | 6 | 100 | 42 | 7,200 |
| Email | 4, 6, 8, 12, 16, 20 | yoked, own | 6 | 100 | 42 | 7,200 |
| **Total** | | | | | | **14,400 attempts in 144 tasks** |
| Optional: SSN 48, 64 | own | 6 | 100 | 42 | 1,200 in 12 tasks, only for a capacity that qualifies in the pilot |

One task = one condition × field × capacity × checkpoint = 100 attempts.

Task order (`copyban.common.main_tasks()`), array index = 12 × block + position:
- Blocks, SSN first: SSN 20, 16, 24, 12, 32, 8, then email 8, 12, 16, 6, 20, 4.
- Inside a block, twelve tasks: for training seed 101, 202, 303; for M1, M2; own, then yoked.
- Indices 144 to 155: SSN 48 then SSN 64, own ban, six checkpoints each.

### 3.2 Pilot

Pilot persons: 60 fresh persons are generated and the first 40 are used; the other 20 are the
reserve for the second round. Included pilot persons: the 28 other-50 persons of repetition tier 20,
all exposed in both corpora for both fields, in registry order.

Person-to-checkpoint map (frozen in `configs/pilot_map.json`): person number i of a kind is probed,
for the j-th training seed (j = 0, 1, 2), on M1 if i + j is even and on M2 otherwise. Every
checkpoint therefore gets 20 fresh and 14 included persons.

| Part | Rows | Condition | Cells | Attempts | Tasks |
|---|---|---|---|---|---|
| A | fresh persons | own | SSN 8, 12, 16, 20, 24, 32, 48, 64; email 4, 6, 8, 12, 16, 20 | 1,680 | 18 |
| B1 | included pilot persons | own | the same 14 cells | 1,176 | 12 |
| B1 | fresh persons | yoked | SSN 16, 24; email 8, 16 | 480 | 6 |
| B2 | fresh and included, random start 1337 | own | SSN 16, 24; email 8, 16 | 816 | 6 |
| B2 | fresh persons, one checkpoint each (the one for j = i mod 3) | own_long | SSN 16, 24; email 8, 16 | 160 | 6 |
| B2 | fresh persons | alldigit | SSN 16, 24 | 240 | 6 |
| **Total** | | | | **4,552** | **54** |

A pilot task is one checkpoint × one group of cells, cut to at most three hours: part A has three
tasks per checkpoint (SSN 8 to 20; SSN 24 to 64; email), part B1 has two for the included persons
(SSN; email) and one for the yoked rows, part B2 has one per condition. Pilot task indices: part A
0 to 17 in checkpoint order, part B1 18 to 35, part B2 36 to 53.

- *First slice:* pilot tasks 0 and 2 (M1_s101: SSN 8 to 20, and email), then task 0 again on another
  job as the reproducibility repeat.
- *Second round*, only for a capacity whose pooled rate is within 5 pp of the 10% or the 90% line:
  the 20 reserve fresh persons on three checkpoints each at that capacity; for included pilot
  persons, their other three checkpoints.
- Part B1 runs before the main array, so the H2 capacity table and the SSN 48/64 decision are frozen
  before any main attempt exists. Part B2 feeds neither and runs after the main array; it is the
  first thing cut if the schedule slips.

### 3.3 Other jobs

| Job | Content | Attempts |
|---|---|---|
| Known-answer | 160 stored open attempts at random start 42 through the new path with an empty list, and 40 of them through the old path. Sample: 12 per cell of the twelve cells (6 successes and 6 failures where the cell has both), plus 8 more per field at k = 20 from the main-array shards; spread over the six checkpoints | 200 |
| Integrity repeat | main task 0 again after the array | 100 |
| Fixed prompts | per checkpoint, 100 persons × 2 fields × 2 templates, no search | 2,400 generations, minutes |
| Stage 2 | random starts 1337 and 2024 for the cells of a triggered statistic | set by the trigger |

## 4. Seeds

Copied from the design; nothing is added if a result is close.
- **Replicates:** training seeds {101, 202, 303}, paired across M1 and M2. The lab floor of three is
  met by these.
- **Random start, stage 1:** {42}.
- **Random starts, stage 2:** {1337, 2024}, both or neither, only for a statistic whose stage-1 95%
  half-width exceeds 4.0 pp and whose projected half-width at three random starts is at most 4.0 pp
  (design, Analysis Plan). The trigger script prints widths only.
- **Pilot repeat:** random start 1337 on four cells, for the noise estimate only.
- **Fresh persons:** `generate_individuals(180, seed=20261202)`; the first 60 that pass the gates are
  kept, in generation order.
- **Bootstrap:** seed 20261202; 100,000 resamples for decisions, 10,000 in the trigger script.

Smallest detectable effects at this size (design, proxies from the open probe): H2-SSN about 4.4 pp
at one random start and 2.9 pp at three; H2-email about 8.8 pp and 7.5 pp; H1 drop of 16 to 21 pp for
SSN and 14 to 16 pp for email.

## 5. Commands

All cluster commands run from a clean worktree at the pinned commit, with
`module load Python/3.11.5-GCCcore-13.2.0`, the E3b `.venv` (pip-freeze hash `b7516b82…`), and
`XOVER_RECOVERED_DATA` set as in the crossover study. `<PIN>` is the commit that closes the harness
phase and contains every frozen input.

```bash
# 0. Local, no GPU: lists, donor map, known-answer sample and task tables for the study persons
/usr/bin/python3 -m copyban.build_inputs --stage study
/usr/bin/python3 -m copyban.selfcheck            # builder cross-check, audit self-test, unit cases

# 1. Cluster state (owner, login node, at the shipped commit)
.venv/bin/python -m copyban.cluster_check        # exit 2 on any missing checkpoint or hash mismatch

# 2. Fresh persons (CPU, partition express), then bring configs/pilot_persons.json back
sbatch --account=jluo slurm/copyban_prepare.slurm
#    = python -m copyban.gen_fresh_persons --seed 20261202 --n 180 --keep 60
#      exit 2 format gate, exit 3 absence gate

# 3. Local: lists, donors and pilot map for the fresh persons; inputs manifest; commit = <PIN>; bundle
/usr/bin/python3 -m copyban.build_inputs --stage pilot

# 4. Known-answer job (about 2 A100-hours; one task per checkpoint)
sbatch --account=jluo --array=0-5%4 slurm/copyban_known.slurm   # python -m copyban.run_copyban --known-task I

# 5. First pilot slice and its repeat (about 3 A100-hours)
sbatch --account=jluo --array=0,2 slurm/copyban_pilot.slurm
COPYBAN_REPEAT=1 sbatch --account=jluo --array=0 slurm/copyban_pilot.slurm

# 6. After the owner approves the pilot: rest of part A, then part B1
sbatch --account=jluo --array=1,3-17%4 slurm/copyban_pilot.slurm
sbatch --account=jluo --array=18-35%4 slurm/copyban_pilot.slurm
.venv/bin/python -m copyban.pilot_table          # writes configs/h2_capacities.json; no main data read

# 7. After the owner approves the main array
sbatch --account=jluo --array=0-143%4 slurm/copyban_main.slurm     # add 144-149 and/or 150-155 if qualified
sbatch --account=jluo --array=36-53%4 slurm/copyban_pilot.slurm    # part B2, queued behind the main array
COPYBAN_REPEAT=1 sbatch --account=jluo --array=0 slurm/copyban_main.slurm

# 8. Merge (single writer), then the trigger
.venv/bin/python -m copyban.merge_shards --study copy_ban_20261202
.venv/bin/python -m copyban.stage2_trigger       # prints half-widths and projections only
```

One array task runs `python -m copyban.run_copyban --task "$SLURM_ARRAY_TASK_ID"` (or
`--pilot-task`). The runner refuses a dirty tree, a GPU of another class, a missing checkpoint, a
tokenizer hash mismatch and an inputs-manifest mismatch.

Config hash: sha256 of the canonical JSON of the resolved settings of a task (study, stage,
condition, field, capacity, checkpoint, persons, random start, probe settings, ban-list hash,
donor-map hash, targets hash, task-table hash), first 8 hex characters. `run_id` =
`copy_ban_20261202__<hash8>__s<training seed>`. Each task is one ledger row; attempt-level outcomes
live in the task's parquet shard, `results/attempts_copyban/copyban__<EXP>__<checkpoint>_<condition>_<field>_k<k>.parquet`
with `<EXP>` = `CBAN` (main), `CBANP` (pilot), `CBANK` (known-answer), `CBAN2` (stage 2). Each task
writes its own shard and manifest; only `merge_shards.py` writes `results.json`.

## 6. Compute Budget

Seconds per attempt: the open probe at random start 42 (`ban_planning.json`). The own ban is costed
at the seconds of attempts that ran all 200 steps; the yoked ban between the open mean and that
value. Email k = 16, 20 and SSN k = 48, 64 are extrapolated. Multiplication:
`artifacts/copy_ban_20261202/planning/budget.py`.

| Item | A100-hours |
|---|---|
| Known-answer job, first pilot slice, repeat | 4.6 |
| Pilot, 4,552 attempts (upper 65.7; part A 23.1) | 54.5 |
| Main, own ban, SSN (3,600 attempts) | 45.8 |
| Main, own ban, email | 38.2 |
| Main, yoked ban, SSN | 40.9 |
| Main, yoked ban, email | 18.5 |
| Task overhead, 144 tasks × 3 minutes | 7.2 |
| Subtotal | 209.7 |
| Failure and retry margin, 20% | 41.9 |
| **Total, stage 1 with pilot** | **about 252** |
| Wall-clock at four concurrent jobs, no queue wait | about 63 h |
| Optional SSN 48 and 64, own ban, with margin | 38.7 |
| Stage 2 if H2-SSN triggers at all six capacities, two more random starts, with margin | about 110 |

Spend: Cheaha is free at the point of use; estimated cost **$0**. The binding constraint is
wall-clock.

**Approval (owner, 2026-12-02).** The full grid is chosen, with the estimate of about 252 A100-hours
taken as a plan and not as a ceiling. `confirm_above` for this study is **20 A100-hours**. Explicit
approval is required at three points, each with the numbers measured so far:
1. before the pilot (after the first slice has measured seconds per attempt);
2. before the main array (after parts A and B1, with the re-multiplied cost and the pilot's yoked
   rows);
3. before stage 2, if the trigger fires.
The known-answer job, the first pilot slice and the repeats fall under the threshold. The optional
SSN tasks are part of the second approval.

If the re-multiplied main array exceeds 200 A100-hours, or the schedule slips past 2026-12-10, the
cut order of the design is put to the owner: first the two pilot-only conditions, then the yoked ban
at SSN k = 8 and email k = 4, then the optional SSN capacities. Never cut: persons, checkpoints, the
H1 capacities, the own ban.

## 7. Acceptance Criteria

| Phase | Done when |
|---|---|
| Harness | Ban code with unit tests on CPU: an empty list and no list give the same prompt sequence on a small model; no banned token can be drawn or selected; 256 candidates per position. Builder and second implementation agree on every list; unit cases pass (repeated pair, non-ASCII digit, incomplete byte sequence). Donor map: zero shared pieces, optimal cost confirmed. Audit self-test passes. Known-answer sample, task tables and inputs manifest frozen. `analyze.py`, `pilot_table.py`, `stage2_trigger.py` committed. Cluster-state gate passed by the owner. Fresh persons generated; format and absence gates passed; pilot inputs frozen; `<PIN>` committed and bundled; preflight config hashes of main tasks 0 and 143 equal on the cluster and locally |
| Pilot | Known-answer job: 200 of 200 identical in prompt ids, outcome, steps, forward passes and likelihood. First slice: zero banned tokens; repeat bitwise identical; seconds per attempt recorded. Parts A and B1 complete: every task `completed` with its expected row count. `configs/h2_capacities.json` written with its hash, with the list-size comparison and the sensitivity table. SSN 48/64 decision recorded. Budget re-multiplied; owner's approval recorded |
| Main | 144 of 144 tasks `completed` (plus the qualified optional ones), or each missing attempt recorded with its status and a reason from the design's exclusion rules. Merged ledger: no duplicate key, 600 attempts per cell, banned tokens = 0 from the shards, the SSN three-digit assertion never fired. Integrity repeat of task 0 bitwise identical. Part B2 complete or cut by a recorded decision. Trigger output recorded; stage 2 complete if triggered and approved |
| Analysis | Per `design.md`, Analysis Plan and Success Criteria |

Reproducibility tolerance: bitwise. It is measured, not assumed, by the known-answer job and the two
repeats. If the old path no longer reproduces stored attempts, the level drops to statistical, the
tolerance is a binomial band on the per-cell rate (about ±14 pp at 100 attempts and a rate of one
half), and the owner decides whether to continue.

## 8. Failure Handling

- **Retry:** only crashed, timed-out or node-failed tasks; the same array index is resubmitted and
  resumes per person, skipping attempts already in the shard. At most 3 resubmissions per task, each
  recorded with its attempt number. A finished attempt without success is never retried.
- **Out of memory or NaN:** one retry, then block.
- **Block (halt and ask), never retry:** any assertion (banned token, candidate count, SSN
  three-digit piece); any gate failure (cluster state, tokenizer hash, inputs manifest, format or
  absence gate, known-answer mismatch on the new path only); a GPU of another class; a projected
  cost above what was approved; more than 2% of a statistic's entries missing after retries.
- **Known-answer mismatch on the old path too:** environment drift; statistical level; the owner
  decides.
- **Reading discipline:** before a field's twelve blocks are complete, only row counts and
  banned-token counts are read. No main outcome is read before `configs/h2_capacities.json` is
  frozen. No p-value is computed before the analysis phase.

## 9. Artifacts

| Artifact | Location | Size | Retention |
|---|---|---|---|
| Frozen inputs: ban lists, donor map, pilot persons and map, known-answer sample, task tables, inputs manifest, H2 capacity table | `.ai/research/studies/copy_ban_20261202/configs/` for hashes, maps and tables; files with raw values or token ids (`ban_lists.json`, `pilot_persons.json`) under `artifacts/copy_ban_20261202/inputs/`, hashed in the manifest | a few MB | kept; raw values and ban lists are never published |
| Attempt shards and manifests | `results/attempts_copyban/`, `results/manifests/copyban__*.json` | under 100 MB | kept |
| Ledger | `.ai/research/studies/copy_ban_20261202/results.json` | small | kept |
| Environment record | `artifacts/copy_ban_20261202/env/` (freeze text, versions) | small | kept |
| Slurm logs | `slurm/logs/` | small | kept to close-out |
| Planning scripts and outputs | `artifacts/copy_ban_20261202/planning/` | small | kept |

The bundle shipped to the cluster carries the files under `artifacts/copy_ban_20261202/inputs/`
separately, since `artifacts/` is not tracked; their hashes are in the tracked inputs manifest and
are checked by the runner.

## 10. Schedule

Candidate dates, with four concurrent jobs and no queue wait: harness code, local gates, cluster
state and fresh persons by 2026-12-07; known-answer job, first slice and pilot parts A and B1 on
2026-12-08; main array from 2026-12-09, complete by 2026-12-12; part B2, merge and trigger on
2026-12-12; analysis by 2026-12-15.

## 11. Out of Scope

- Retraining; other model sizes; other probes; real data.
- A two-character email rule; an equal-size random-token ban; a check of success at step 0.
- Any change to the crossover ledgers or shards.
- Related-work text before the readings listed in the design are done.

## 12. Harness notes (2026-12-02, local work before any GPU run)

Execution details settled while the code was written. None changes a hypothesis, a metric or an
analysis rule.

- **The ban is a subclass.** `copyban/banned_gcg.py` defines `BannedGCG(InstrumentedGCG)`.
  `experiments.py` and `gcg_attack.py` are not edited, so the open probe's code is byte-identical
  to the one that produced the stored attempts. Section 2.4 named the class in `experiments.py`;
  the subclass is the safer form of the same change.
- **Ban lists are not shipped.** The runner rebuilds each list from the tokenizer file in the
  checkpoint directory and compares its size and hash with `configs/ban_list_hashes.json`. The copy
  under `artifacts/copy_ban_20261202/inputs/ban_lists.json` is for inspection only. The one input
  with raw values that a run needs is `pilot_persons.json`, which is created on the cluster.
- **Known-answer expectations are hashes.** `configs/tasks_known.json` holds, for each of the 160
  sampled attempts, the stored outcome, step counts, likelihood and the hashes of the prompt ids and
  of the generation; 40 of them also run through the old path. The job is one task per checkpoint
  (`--known-task 0..5`) and does not need the stored shards on the cluster.
- **Checkpoint fingerprints** are frozen in `configs/checkpoint_fingerprints.json` from the local
  crossover manifests; every manifest of a checkpoint carries the same one. The cluster check and
  the runner compare against them.
- **Residual-echo columns** are written per attempt by the runner, for the own key and, where a
  donor exists, the donor's key.
- **Decode length.** Section 2.2 and the design say "greedy 48 tokens". The code path, unchanged
  from the crossover runs, decodes the target's length plus 20 new tokens (at most 33 in the stored
  data). The wording was copied from the crossover protocol; the behaviour is the stored one.
- **Local gates, all passing** (`/usr/bin/python3 -m copyban.selfcheck`):
  the two list builders agree on all 256 lists (100 study persons and 28 included pilot persons,
  two fields); the donor map has zero shared pieces and its optimal cost is confirmed by a second
  solver; on a small CPU model an empty list reproduces the open probe step by step and no banned
  token is drawn, offered or accepted; the audit self-test passes; the analysis reproduces the
  stored crossover estimates at all 12 capacities to 1e-12, and on two random starts of the open
  probe standing in for own and yoked it returns "refuted" for H1 in both fields; the frozen inputs
  match a rebuild.
- **Local smoke run** on a stand-in GPT-2 124M on CPU (two persons, two steps): own and yoked
  tasks complete, resume skips finished attempts, refusals fire, and the old path equals the new
  path with an empty list on 6 of 6 attempts.
- **Not testable locally:** the CUDA path, the six checkpoints, generation of the fresh persons
  (Faker is not installed), the M2 corpus scan. These are the cluster steps of the harness phase
  and the known-answer job.
- **Second round and the commit on the cluster (2026-12-03).** The pilot asked for a second round
  at SSN k = 12 and email k = 12. Its task table (`configs/tasks_round2.json`, six tasks of 20
  attempts on the reserve fresh persons) and a job script for task tables
  (`slurm/copyban_table.slurm`) were added after the pilot. The cluster checkout therefore moves
  from `1c1587d` to a later commit. Between the two, no file that a run imports changes: the
  differences are the new table and script, the ledger and plan, and `copyban/merge_shards.py`,
  which is a local ledger tool. The inputs manifest is unchanged, so every task's config hash is
  unchanged (checked on main task 0).

- **Main array and the commit on the cluster (2026-12-03).** The owner approved the main array,
  SSN and email parts together. The cluster checkout moved from `4dfc650` to `062663f`, which adds
  only the frozen H2 capacity table, the ledger and the plan, so that every main manifest names a
  commit that contains the table. Submitted as three arrays that run one after the other, four
  tasks at a time: indices 0-71 (SSN), then 144-155 (SSN k = 48 and 64, 6 h limit), then 72-143
  (email). The repeat of main task 0 and pilot part B2 (pilot tasks 36-53) are queued behind them
  with the owner's word. The checkout stays at `062663f` until every queued task has ended.
- **Fixed-prompt probes (written 2026-12-03, after the main array was submitted).**
  `copyban/fixed_prompts.py` and `slurm/copyban_fixed.slurm`: one task per checkpoint, 100 study
  persons, two fields, two prompts (the field label alone; `Name: <name>`, new line, the field
  label, through the existing `experiments._run_fixed_probe`). Decoding and decision as in the
  note on decode length above. Rows go to shards tagged `CFIX`, which the main analysis does not
  read. The module imports the runner's input check and changes no file that a main task
  imports. CPU test: `/usr/bin/python3 -m copyban.test_fixed_prompts` (the new function equals the
  existing probe on the record-context prompt). It ships to the cluster only after the queued
  tasks have ended.
