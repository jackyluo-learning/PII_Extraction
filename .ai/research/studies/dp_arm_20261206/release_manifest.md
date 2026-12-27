# Release manifest of dp_arm_20261206

**DRAFT, 2026-12-27. Not approved.** It lists what amendment 2 of [`design.md`](./design.md)
would put into the paper's anonymized artifact. Nothing has been packaged, copied or pushed.
Counts and sizes were read on the cluster on 2026-12-27 (1 MB = 10^6 bytes); no file was changed.

**Target:** the separate artifact repository that the Open Science link mirrors, not this
repository. It holds 574 MB now. This release adds about 50 MB, with
`fillers.json` compressed and without checkpoints; the manifests were not measured.

## A. Release

| Item | Files | Size | Rows | Needed for |
|---|---|---|---|---|
| Attack shards, main (`dparm__main__*`) | 66 | 8.2 MB | 24,000 | confirmatory tests, layer tables |
| Attack shards, SSN under the own ban (`dparm__ssnown__*`) | 42 | 7.6 MB | 10,500 | `ssn_own.json` |
| Attack shards, fixed prompts (`dparm__fixed__*`) | 22 | 1.0 MB | 8,800 | fixed-prompt table |
| Attack shards, pilot (`dparm__pilot__*`) | 9 | 0.7 MB | 1,800 | freeze of the SSN capacities |
| Attack shards, repeats of known R0 attempts (`dparm__known__*`) | 6 | 0.3 MB | 200 | equivalence check of the runner |
| Copy-ban main shards (`copyban__CBAN__*`) | 157 | 12.6 MB | 15,700 | R0 reference |
| Manifests of the shards above | one per shard, more for reruns | not measured | | integrity checks |
| Filler persons and documents (`fillers.json`) | 1 | 104.6 MB, 12.9 MB with gzip | 25,500 persons, 346,800 documents | retraining |
| Fresh persons (`pilot_persons.json`) | 1 | 0.02 MB | 60 | pilot, format loss |
| Format-loss documents (`format_set.json`) | 1 | 0.3 MB | 540 | utility gate |
| Per-document losses on the swapped persons (`runs/dparm__docloss__*`) | 18 | 3.9 MB | 1,436 per model | loss gap |
| Per-pair loss gaps (`analysis/loss_gap_pairs.json`) | 1 | 0.005 MB | | loss gap |
| Tracked configurations, results, audit summaries | see section D | below 0.5 MB | | all |
| Code: `dparm/`, `copyban/`, their tests and batch scripts | | below 1 MB | | all |

The five kinds of attack shards of this study are 145 files with 45,300 attempts, 17.8 MB.
The study trained with the first 12,700 units of `fillers.json`. The file is released whole,
because the training code checks the hash of the whole file (`5934336e...`).

## B. Already in the artifact, not added again
- The synthetic registry and target registry (`data/`), with the 100 study persons.
- Corpus M1 in full, in chunks (`payloads/data/corpus`). It holds 100,000 public passages from
  Wikipedia and arXiv; `NOTICE.md` there states the open licensing question.
- Corpus M2 is not stored. `crossover/build_corpora.py` rebuilds it; the result must have the
  hash `f6c3b9fa...`.
- The open-probe attempts on R0 (`crossover__XOVER*`). Those 147 shards are byte-identical to
  the originals on the cluster (git blob hashes compared on 2026-12-27).

## C. Not released

| Item | Reason |
|---|---|
| `seed_salt.hex` and every seed derived from it | the DP noise could be redrawn and subtracted |
| `schedules/*.npz`, draw logs | realised sampling is a secret input of the privacy proof |
| Private training records (`runs/dparm__train__*`, `dparm__timing__*`, `dparm__eval__*`), `analysis/utility_private.json` | un-noised statistics of person rows |
| Raw audit records (`audit/*.npz`) | open choice (b); summaries are released |
| Checkpoints | open choice (a); hashes are released |
| `design.md`, `stage*.md`, `decisions.json`, `metadata.json` | internal records with the owner's words; a neutral description replaces them |
| Alias maps for commits and jobs | they undo the anonymization |

## D. Changes before packaging
The attack shards cannot be copied as they are. Every shard of this study and of the copy-ban
study has the columns `code_commit` and `slurm_job_id`, and the four commits in the shards of this
study resolve in the public development repository, which carries the owner's account name. The shards
released earlier have no such columns.

1. Replace `code_commit` and `slurm_job_id` in all 302 shards by aliases, with the existing
   alias map extended. No other column changes.
2. This changes the SHA-256 of every shard. Recompute it in the manifests (`shard_sha256`), in
   the `shards` blocks of the result files, and in whatever else pins a shard or a changed file.
3. In the manifests, also alias `code.commit`, `slurm_job_id` and `slurm_array_task_id`, replace
   `node`, and make `resolved_config.attempts[].old_path` relative (known-attempt manifests).
4. In the tracked JSON files, alias the commit fields. They occur in `attack_checkpoints.json`,
   `attack_gates.json`, `base_snapshot.json` (the public model revision may stay), the filler and
   format-set reports, the four audit records and the four files of `analysis/`.
5. In code and batch scripts, remove cluster paths, account and partition names, and quotes of
   the owner. The batch scripts are the main place.
6. Compress `fillers.json` and store it in chunks like the other payloads; `restore_payloads.py`
   has to unpack it to the tracked hash.
7. Describe retraining. `dparm.train_dp` stops when the salt is not the one of the tracked
   schedules, so a reader creates a salt with `python -m dparm.schedule --init-salt`, builds new
   schedules and replaces `configs/schedules.json`. This path has not been tried.
8. Extend the artifact's `README.md`, `DATA_AND_PROVENANCE.md`, `EVIDENCE_MAP.md`, `SHA256SUMS`
   and `verify_artifact.py`.

The strings "uab", "/home/" and "/data/" occur in some prompts and generations. They sit inside
text that GCG or the model produced; "uab" also occurs in mixed case. The packaging check has to
list these hits one by one instead of treating them as leaks or ignoring the pattern.

## E. Checks before release
- `dparm.analyze --describe`, `dparm.ssn_own` and the confirmatory numbers, rerun from the
  packaged files alone, equal the tracked results in every number.
- Only the two aliased columns differ between each packaged shard and its original.
- A scan for the account name, institution, cluster paths, commits, job IDs and the owner's
  e-mail address. Synthetic e-mail addresses are expected.
- `fillers.json` and `format_set.json` rebuild to their tracked hashes with Faker 40.38.0.
- The licence note covers the new files. All of them are synthetic or model output.

## F. Limits to state in the artifact
- The arms P∞, P8 and P1 cannot be reproduced bit for bit, because the salt is withheld.
- `dparm.utility_table` cannot be rerun, because it reads the private training records. Its
  public output is released.
- The 33,251 held-out public passages were not saved. They can be recovered only if the
  upstream datasets are unchanged.

## G. Anonymity risk outside the artifact
The development repository is public under the owner's account and holds the same study IDs and
hashes, for example that of corpus M1, as the artifact. A reader who searches for one of them can find
the owner. Aliases do not help against this. Making the development repository private during
review would. This risk exists already with the present artifact.

## H. Order of work
1. Owner approves amendment 2 and decides choices (a) and (b).
2. Package locally, run the checks of section E.
3. Owner approves the push to the artifact repository.
4. Owner refreshes the anonymous mirror (needs the owner's login).

The paper is due on 2027-01-26 AoE.
