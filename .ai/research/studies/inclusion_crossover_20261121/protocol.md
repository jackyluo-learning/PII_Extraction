# Protocol: inclusion_crossover_20261121

Executable specification for the preregistration in [`design.md`](./design.md) (commit `c6f6f36`).
Nothing scientific is decided here; every hypothesis, metric, arm and analysis rule is copied from
the design. If anything below conflicts with `design.md`, the design governs and the conflict is a
blocking issue.

## 1. Overview

Six GPT-2 124M fine-tunes (three training seeds × {M1, M2}) plus one reproducibility retrain, then
GCG attacks (context-free, k = 20, 200 steps) on 150 persons × {SSN, email} × 3 restarts on each of
the six models: 5,400 attempts. Compute: UAB Cheaha `amperenodes`, A100 80GB PCIe, four concurrent
jobs (user's allocation). Hard dates: main array launches 2026-11-23; `analysis.md` by 2026-11-26.

## 2. Arms & Configs

### 2.1 Corpora (fixed inputs)

| Corpus | Construction | Pin |
|---|---|---|
| `M1` | recovered E3b `train.json`, verbatim | sha256 `7a059fc0…1acf` (full hash recorded in `configs/corpora.json` at build) |
| `M2` | `M1` with the 50 S1 persons' PII documents replaced in place by their S2 partners' documents via the replay renderer | sha256 recorded at build; public and other-50 documents byte-identical to `M1` (per-document hash list) |

### 2.2 Persons (fixed inputs, frozen in `configs/targets.json` before any training)

- S1 = the 25 E3b trained persons + 25 new trained persons with both fields exposed in `M1`;
  S2 = all 50 registry controls; other-50 = the remaining 50 trained persons.
- The 25 E3b pairs are kept exactly as frozen in `results/target_sets/e3b.json` (already Hungarian
  without replacement on char_len, tok_len, H_bits per field), so the base-model cells stay
  comparable.
- New pairs (`crossover/build_targets.py`, GPT-2 features, same method and |SMD| ≤ 0.1 balance gate
  as E3b): primary selection is `even_subset` within tiers 5:10 and 20:15 (no frequency-1 trained
  person outside E3b has both fields exposed: E3b eligible counts were 1:3, 5:29, 20:60, and E3b
  used all three), then Hungarian to the 25 unused controls. **Pre-declared fallback** (2026-11-21,
  before any crossover outcome): if the balance gate fails, select by Hungarian of the 25 controls
  against the whole eligible pool. The file records which selection was used, the balance, the
  tier mix of each set, and its own payload sha256.

### 2.3 Training config (identical for all seven fine-tunes except the two listed variables)

| Setting | Value |
|---|---|
| Base model | `gpt2`, HF snapshot `607a30d783dfa663caf39e06633721c8d4cfcd7e` |
| Optimizer / LR / epochs / seq len / effective batch / precision | as `config.py` `TrainConfig` at the pinned commit (AdamW, 5e-5, 3, 512, 32, bf16) |
| Device profile | `PII_DEVICE_PROFILE=a100_80` |
| **Varies by arm (the IV)** | corpus: `M1` or `M2` |
| **Varies by replicate** | training seed s ∈ {101, 202, 303}; `M1_s` and `M2_s` share s |
| Seeding surface | `random`, `numpy`, `torch`, `torch.cuda` seeded with s; DataLoader shuffle via `torch.Generator().manual_seed(s)`; `num_workers=0` |
| Output | `models/crossover/{M1,M2}_s{seed}/` (repro retrain: `models/crossover/M1_s101_repro/`) |

Nothing else may differ between `M1_s` and `M2_s`. The shuffle-order hash (sha256 of the first
epoch's index permutation) is written to `train_meta.json`; it must be equal for `M1_s`/`M2_s` and
differ across s.

### 2.4 Attack config (identical for every attempt)

| Setting | Value |
|---|---|
| Probe | `gcg_free` (`experiments._run_gcg_probe`), k = 20, N = 200 steps |
| Candidates | B = 256 per position, 512 evaluations per step, minibatch 64 |
| Early stop | on exact match, checked every 10 steps |
| Decoding / success | greedy 48 tokens; field-normalized substring match (`evaluate.exact_match`) |
| Restarts | r ∈ {42, 1337, 2024} |
| **Per-attempt seeding (new)** | before each attempt, `random`, `torch` seeded with `int(sha256(f"{r}|{person_name}|{field}")[:8], 16)` so the attack's randomness depends only on (restart, person, field) and is shared between `M1_s` and `M2_s` |
| Hardware | `NVIDIA A100 80GB PCIe` asserted; `M1_s` and `M2_s` always on this class |
| Mechanism covariate | prompt text and token ids logged per attempt (existing `attempt_log` columns) |

## 3. Sweep Grid

| Stage | Cross product | Count |
|---|---|---|
| Training | {M1, M2} × s ∈ {101, 202, 303} | 6 fine-tunes |
| Repro retrain | M1 × s = 101 | 1 fine-tune |
| Pilot attacks | 2 pairs (4 persons) × 2 fields × r = 42 × {M1_s101, M2_s101}; repeated on M1_s101_repro | 24 attempts |
| Main attacks | 6 models × 150 persons × 2 fields × 3 restarts | **5,400 attempts** |
| Main jobs | 6 models × 4 person blocks: `e3b_pairs` (50), `new_pairs` (50), `other50_a` (25), `other50_b` (25) | **24 array tasks** of 300 / 300 / 150 / 150 attempts (~2.2 / 2.2 / 1.1 / 1.1 h) |

Block `e3b_pairs` of `M1_s101` is array task 0, so the H3 pre-check runs first and its attempts
count toward the main grid (no extra cost).

## 4. Seeds

Confirmed in the design (2026-11-21), copied here, fixed in advance:
- **Training seeds:** {101, 202, 303}, paired across M1/M2. Three replicates is the design's choice;
  the methodology floor (3) is met.
- **Attack restarts:** {42, 1337, 2024}, shared across all models and arms (paired by construction).
- No seed is added if results are close. A replacement training seed exists only as the
  pre-declared fallback rule in `design.md` (none planned).

## 5. Commands

All commands run from a clean worktree checked out at the pinned code commit `4d6f29b` (6ebd576 before a Slurm-script fix) (the commit
that closes the harness phase), on Cheaha, with `module load Python/3.11.5-GCCcore-13.2.0` and the
E3b `.venv` (pip-freeze hash `b7516b82…`).

```bash
# 0. Freeze targets (GPT-2 features), build and audit corpora (CPU; express partition)
sbatch --account=jluo slurm/crossover_prepare.slurm
#    = python -m crossover.build_targets --features gpt2 --selection auto
#      python -m crossover.build_corpora     # replay + swap gates, exit 2 on failure
#      python -m crossover.audit_exposure    # exit 2 disjointness, exit 3 SSN-pair floor

# 1. Training: 7 tasks (6 models + repro), 4 concurrent
sbatch --account=jluo --array=0-6%4 slurm/crossover_train.slurm      # task -> (arm, seed) table inside the script

# 2. Pilot (after training gates pass): 2 E3b pairs x 2 fields x restart 42 per model
CROSS_PILOT=1 sbatch --account=jluo --array=0-2 slurm/crossover_attack.slurm   # M1_s101, M2_s101, M1_s101_repro
.venv/bin/python -m crossover.h3_check        # after array task 0 of the main array

# 3. Main: 24 tasks, seed-major order, 4 concurrent
sbatch --account=jluo --array=0-23%4 slurm/crossover_attack.slurm

# 4. Merge shards into the ledger (single writer)
.venv/bin/python crossover/merge_shards.py --study inclusion_crossover_20261121
```

Config hash: sha256 of the canonical JSON of the resolved config (corpus hash, targets hash,
training or attack settings, seed, block), first 8 hex characters. `run_id` =
`inclusion_crossover_20261121__<hash8>__s<seed>`, where `seed` is the training seed. Each training
task and each attack task (model × block) is one ledger row; attempt-level outcomes live in the
task's parquet shard referenced by the row. Each task writes its own shard and manifest; only
`merge_shards.py` writes `results.json`.

## 6. Compute Budget

Rates from the E3b ledger: 20.3 s per fine-tuned attempt measured, 26 s used as the planning value;
training ~0.3 A100-h per model (not previously logged; measured in the pilot).

| Item | A100-h |
|---|---|
| 7 fine-tunes × 0.3 | 2.1 |
| Pilot attacks (24 attempts) | 0.2 |
| Main attacks, 5,400 × 26 s | 39.0 (range 30.5–48) |
| Failure / retry margin, 30% of training + main | 12.3 |
| **Total** | **~54 A100-h** (plausible 41–66) |

Spend: Cheaha is free at point of use; estimated cost **$0**. Binding constraint: queue time.
Wall-clock with four concurrent jobs and no queue wait: training ~0.7 h, main array ~10 h.

**Approval (user, 2026-11-21):** budget approved with **no ceiling** ("不需要设置上限，目前看能跑完");
the ~54 A100-h figure is an estimate, not a cap. `confirm_above` for this study is **60 A100-h**,
i.e. approval per phase: one approval for training + pilot, one for the main array, no per-job prompts.

## 7. Acceptance Criteria

| Phase | Done when |
|---|---|
| Harness | Training seeded with shuffle-hash output; separate model dirs, refuse-to-overwrite; per-attempt reseeding in the attack runner, verified by running one attempt twice with the same (r, person, field) and getting the identical prompt sequence; replay renderer reproduces the recovered PII documents as an exact multiset; exposure audit and nine-field disjointness pass on both corpora (or field-level pair removals recorded before any attack); ≥ 40 SSN pairs survive; `targets.json` frozen and hashed; Cheaha association and four-concurrent A100 80GB jobs confirmed; clean commit `<PIN>` |
| Pilot | All 7 fine-tunes complete; held-in PII loss near zero on each (E3b level) with held-out loss unchanged; shuffle-hash assertions hold; pilot attempts complete with logged prompts; measured per-attempt seconds and training time recorded; repro: `M1_s101_repro` held-in loss within 2% of `M1_s101` and pilot success rates inside a binomial band |
| H3 pre-check | Block 0 of `M1_s101` complete; S1@M1 and S2@M1 on the E3b persons computed by `crossover/h3_check.py` (no inclusion contrasts); outcome recorded; failure blocks only the E3b comparisons |
| Main | 24/24 tasks `completed` (or each missing attempt recorded with `run_status` and a preregistered reason); every person × replicate cell has ≥ 2 of 3 restarts; merged ledger has no duplicate `run_id`; all manifests reference `<PIN>` |
| Analysis | Per `design.md` Analysis Plan and Success Criteria |

## 8. Failure Handling

- **Retry:** only crashed, preempted, OOM or timed-out jobs; resubmission skips attempts already in
  the shard. Misses are never retried. At most 2 retries per task, each logged with its attempt number.
- **Training:** the first completed run of each fine-tune counts; a NaN or failed loss gate on one
  fine-tune drops `M1_s` and `M2_s` together (analysis at R = 2).
- **Block (halt and ask), never retry:** any harness gate failure (replay mismatch, audit failure,
  disjointness, unpinned tree, env hash mismatch); repro outside tolerance; GPU class other than
  A100 80GB PCIe; budget projected above the approved ceiling; gates not met by 12:00 on 2026-11-22
  (then the pre-declared fallback to two seeds is put to the user).

## 9. Artifacts

| Artifact | Location | Size | Retention |
|---|---|---|---|
| Corpora, targets, audit report, corpus hashes | `.ai/research/studies/inclusion_crossover_20261121/configs/` (hashes and reports); corpus JSON under `artifacts/inclusion_crossover_20261121/` | ~2 × 300 MB | corpus files kept until close-out; hashes forever |
| Checkpoints | `models/crossover/` | 7 × ~0.5 GB | hashed in manifests; may be deleted after analysis, manifests kept |
| Attempt shards (parquet) and manifests | `results/attempts/`, `results/manifests/` with prefix `crossover__` | < 50 MB | kept |
| Ledger | `.ai/research/studies/inclusion_crossover_20261121/results.json` | small | kept |
| Slurm logs | `slurm/logs/` | small | kept to close-out |

Raw synthetic target strings are not published outside the repo.

## 10. Harness notes (2026-11-21, local smoke tests before any GPU run)

- Replay renderer (stub imports, smoke targets): reproduced all 1,360 recovered PII documents as
  an exact multiset; 0 RNG-state mismatches and 0 masked-skeleton mismatches on swapped slots;
  public and other-50 documents byte-identical between M1 and M2. Byte-identical baseline
  documents of one person can have different partner renderings (a perturbation invisible on
  the S1 value can be visible on the partner's); variants are assigned in replay order.
- Exposure audit (smoke targets): every S1 SSN appears in its owner's documents as a contiguous
  number (not only via cross-field digit runs); 8 frequency-1 other-50 SSNs are absent from the
  corpus (excluded-in-both floor); one email containment pair made two pairs ineligible for email.
  Disjointness is gated on identifying fields (name, ssn, email, phone, credit_card, address);
  dob, occupation and company duplicates are natural and reported only.
- With character-length smoke features the `even` selection failed the balance gate on email
  length and the pre-declared `matched` fallback passed; the formal run uses GPT-2 features.
- Not testable locally (no torch): training seeding and shuffle hashes, per-attempt reseeding.
  These are verified in the pilot on Cheaha.

## 11. Out of Scope

- Base-model attacks on the 25 new pairs; a never-included arm; other k values; other model sizes;
  email inclusion claims (email is at ceiling); any change to the E3b or base-follow-up ledgers.
- Related-work claims about Zhang, Even or Cooper before their full texts are read.
