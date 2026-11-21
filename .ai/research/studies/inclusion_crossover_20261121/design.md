# Design: inclusion_crossover_20261121

Preregistration. Written section by section before any compute is spent; every section below was
confirmed on 2026-11-21 before verification.

## Question
On GPT-2 124M fine-tuned with the E3b corpus pipeline, at the paper's operating point
k = 20 (context-free GCG, 200 steps, greedy 48-token decoding, normalized substring match), how
large is the **within-target** effect of including a person's record in fine-tuning on attack
success, and does the paper's **single-model** trained-minus-control contrast (D−C) agree with it?

Study type: `experiment` (confirmed 2026-11-21).

Origin: a reader's comment on the paper asked for a "same SSN included vs not included" comparison
to check how far D−C reflects the effect of training. The base-model follow-up
(`e3b_base_sandwich_20260923/analysis.md`) states explicitly that it does not identify this effect.

**Design in one paragraph.** Two models are fine-tuned from the same pretrained GPT-2 124M with the
same pipeline and training seed, and the pair is repeated for three training seeds
(decided 2026-11-21), giving six fine-tunes. M1's corpus is the E3b corpus: person set S1 is included, S2 is
excluded. M2's corpus is identical except that every S1 person's documents are replaced by the
documents of that person's matched S2 partner, rendered with the same templates and repetition
count. Every target is then attacked on both models, so each person is observed once included and
once excluded.

**Estimands** (k = 20; Y = attack success):
- Paired inclusion effect: τ_pair = mean over persons of [Y(included) − Y(excluded)].
- Single-model contrasts: c1 = S1@M1 − S2@M1 (the paper's estimator) and c2 = S2@M2 − S1@M2.
- Set imbalance: δ = (c1 − c2) / 2 = ½[(S1@M1 + S1@M2) − (S2@M1 + S2@M2)], the difficulty gap
  between the two person sets averaged over both models.
- Model effect: μ = ½[(S1@M1 + S2@M1) − (S1@M2 + S2@M2)].

Algebraic identity (balanced design): τ_pair = (c1 + c2)/2 and c1 = τ_pair + δ. The paper's D−C
therefore equals the paired effect plus the set imbalance, which is the in-sample form of
assumption A1; a global difference between M1 and M2 cancels from τ_pair.

## Hypotheses
| ID | Statement | Null | Direction | Supported if | Refuted if |
|---|---|---|---|---|---|
| **H1 (primary)** | Including a record raises its SSN attack success at k = 20 | τ_pair = 0 | τ_pair > 0 | conditional 95% CI lower bound > 0, all three replicate estimates > 0, and τ_pair ≥ +8 pp (SSN scale) | conditional 95% CI upper bound < +8 pp (effect below practical size) |
| **Q2 (estimate, not a test)** | How large is the S1/S2 set imbalance δ, i.e. the bias of the single-model D−C? | — | — | reported as δ with its 95% interval; no pass/fail (decided 2026-11-21: at 50 pairs the feasible equivalence margin is ±8 pp, too wide to be meaningful) | — |
| **H3 (comparability gate)** | The retrained M1 reproduces the E3b rates | — | — | S1@M1 and S2@M1 on the E3b 25 + 25 persons inside the E3b k = 20 intervals, per seed and pooled | outside: comparisons with E3b numbers (c1 = +4.0, DiD, τ_mod) are blocked and the gap is disclosed as retrain variation; H1 is blocked only if the exposure audit or the training-loss gate also fails |

Q2 is an estimation question: the paper reports δ and its interval and draws conclusions about D−C from the interval, not from a test.
Hard gates that are not hypotheses: string-level inclusion/exclusion audit of both corpora, D/C
value disjointness, and low training loss on included documents (see Arms).

## Prediction
The user declined to state a prediction (2026-11-21): "不想做假设，看实验结果".

Recorded for transparency, not as the user's prediction: the E3b base-model placebo was
b_base = −4.7 pp on the 25 + 25 E3b sets (S1 slightly harder than S2 before fine-tuning). If that
imbalance is a person-level property, it implies δ < 0 on those sets, i.e. c1 understates τ_pair.
Earlier estimates on the same sets: c1 = +4.0 pp, DiD = +8.7 pp, τ_mod = +28.7 pp.

## What the Answer Changes
- **Paper (PoPETs Issue 3, 2026-11-30):** replaces the wide identification bracket
  τ ∈ [4.0, 28.7] with a direct paired estimate, and states whether the single-model D−C that
  Algorithm 1 recommends is unbiased in this setting (Q2). If δ ≠ 0, the recommendation becomes
  "add a placebo or crossover", not "report D−C".
- **Theory:** gives the identification section (A1, placebo, DiD) an experiment that tests it
  instead of assuming it.
- **Timing:** results must be analyzed by 2026-11-27 to enter Issue 3; otherwise they go to Issue 4
  (2027-02-28) and Issue 3 cites the study as in progress only if allowed by the venue.

## Variables
- **Independent:** inclusion status of a person's record in the fine-tuning corpus
  (included / excluded), manipulated within person by the model (M1, M2).
- **Dependent:** attack success per attempt (normalized substring match of the target in the
  48-token greedy output), aggregated per person.
- **Controlled (held constant):** pretrained checkpoint (GPT-2 124M), training hyperparameters and
  training seed, public passages, the other 50 trained persons (in both corpora), templates and
  repetition tier per swapped slot, attack (context-free GCG, k = 20, 200 steps, search width and
  restarts as E3b), decoding (greedy, 48 tokens), success rule, fields (SSN, email).
- **Blocking factors:** matched pair, field, repetition tier (1 / 5 / 20) inherited by the pair.
- **Recorded, not controlled:** GPU model, Cheaha node and job ID, wall-clock, final training loss
  per document group, attack step at first success.

## Arms
Persons (confirmed 2026-11-21: 100 persons):
- **S1 (50 trained):** the 25 E3b trained persons plus 25 further trained persons from the
  registry, matched without replacement to the 25 controls not used in E3b.
- **S2 (50 controls):** all 50 registry controls (25 E3b + 25 new). Each S2 person inherits the
  repetition tier and template set of its S1 partner.

| Model | S1 (50 persons) | S2 (50 persons) | Other 50 trained persons (attacked) |
|---|---|---|---|
| M1 | included | excluded | included |
| M2 | excluded | included | included |

**Background arm (other-50), added 2026-11-21:** the remaining 50 trained persons, included in
both models, are attacked as well. Their paired M1 − M2 difference (μ_other) measures the pure
model difference (training-run drift plus any effect of the swap on other records), which is the
check on the "model effect cancels" argument and on interference (A2), and it separates a global
model effect from a treatment-by-model interaction.

**Training runs (decided 2026-11-21):** three training seeds s ∈ {s1, s2, s3}; for each s, M1_s
and M2_s share the seed, so the six fine-tunes form three crossover replicates. This puts
training-run variance into the inference and supports a claim about the fine-tuning procedure,
not only about two checkpoints.

Attacks: 150 persons (S1, S2, other-50) × {SSN, email} × 3 restarts on all six models at k = 20,
i.e. 900 attempts per model, 5,400 in total.

**Sanity-check conditions (known in advance):**
1. Exposure audit: every S1 target string occurs in M1's training text and in no M2 document; every
   S2 target string the reverse; checked after the same normalization the success rule uses, so a
   phone number cannot silently contain another person's SSN.
2. Training loss on included PII documents falls to near zero on both models, held-out loss as in E3b.
3. H3: M1 reproduces the E3b control floor.

A failure of 1 or 2 blocks the study before any attack result is read.

## Experiment Pipeline
```mermaid
flowchart LR
    R["Target registry<br/>100 trained + 50 controls<br/>(held constant)"] --> P["Pairing<br/>S1 (50 trained) to S2 (50 controls)<br/>matched without replacement"]
    P --> C1["Corpus M1<br/>S1 in, S2 out<br/>+ other 50 trained + public"]
    P --> C2["Corpus M2<br/>S2 in, S1 out<br/>same slots, tiers, templates"]
    C1 --> G{{"Exposure audit<br/>(hard gate)"}}
    C2 --> G
    G --> T1["Fine-tune M1<br/>GPT-2 124M, same seed<br/>(held constant)"]
    G --> T2["Fine-tune M2<br/>GPT-2 124M, same seed<br/>(held constant)"]
    T1 --> A["Attack all 100 persons x 2 fields x 3 restarts<br/>context-free GCG, k=20, 200 steps<br/>(held constant)"]
    T2 --> A
    A --> Y(["DV: success per attempt<br/><b>IV: included vs excluded</b><br/>within person, via model"])
    Y --> E["Estimands<br/>tau_pair, c1, c2, delta, mu"]
```

The independent variable is never a property of a person set alone: each person contributes one
included and one excluded observation, and which model supplies which is balanced across S1 and S2.

## Data
Contributed by the data steward (2026-11-21), from `data_generation.py`, the recovered E3b corpus
and `capacity_axis_20260902/reanalysis/audit_field_exposure.py`.

**Provenance.** All targets are synthetic Faker records (registry seeds 42 / 1042; 100 trained
persons at frequency 1/5/20 = 10/30/60, 50 controls). Sensitivity class: public-synthetic, no PHI.
The recovered E3b corpus `artifacts/capacity_axis_20260902/recovered_colab/data/corpus/train.json`
(sha256 `7a059fc0…1acf`, 101,360 documents, 1,360 PII) has every hit on a trained SSN inside PII
documents and zero hits on any of the 50 control SSNs.

**Why only some SSNs are exposed.** Only 4 of 9 templates contain an SSN (employee_record,
hr_document, onboarding_ticket, verification_note), so a frequency-1 person's SSN appears with
probability about 4/9. This explains CODE_MAP #22's two absent E3b SSNs (both frequency-1).

**Corpus decisions.**
1. **M1 = the recovered `train.json` verbatim**, sha256-checked. It cannot be regenerated
   byte-identically from code (unpinned Faker, run-date-dependent dates of birth, unpinned
   streamed public passages, a truncation of 133,251 to 100,000 public passages).
2. **M2 = M1 with the S1 PII documents replaced in place** by a replay renderer: the same
   `random.Random(42)` stream, the same `rng.choices(k = freq)` and `fill_template` calls, with the
   S2 partner's record substituted at each S1 slot. Draw counts in `fill_template` do not depend on
   field values, so templates, labels, separator styles and case choices are identical per slot.
   Assertions: RNG-state hash and template key equal per document between baseline and swapped
   replay; a masked-skeleton check (canonical values replaced by `<field>` tokens) gives equal
   strings; swapped documents sit at the same corpus indices; public documents are byte-identical
   across M1 and M2 (hashed). Per-slot token-length differences are recorded as a covariate
   (padding enters the loss, CODE_MAP #12).
3. **Replay validation:** the baseline replay rendered from the recovered registry must reproduce
   the recovered PII documents exactly as a multiset (name, template, frequency agreeing).
   If it does not (e.g. a Faker version difference), the study **blocks**: a registry-value
   fallback would make M1 and M2 differ by more than the swap (verification fix).
4. **Pairing:** the 25 new S1 persons come only from trained persons with both SSN and email
   exposed in M1; matched without replacement to the 25 unused controls, balancing SSN and email
   token length at pairing time; the E3b 25 pairs are re-paired without replacement. The draw is
   stratified by tier and the tier mix of S1, S2 and the other-50 is declared; μ_other generalizes
   only within tier. The email exposure scan (including substring containment) runs before pairing.
5. **Other-50 documents** are byte-identical between M1 and M2 at the same indices (hashed), like
   the public documents.

**Exposure audit (hard gate, both corpora).** Unit: (person, field), 100 persons × 2 fields
(150 × 2 with the other-50 arm). Per document, not over a concatenated corpus, after the
success-rule normalizers (digits-only for SSN; NFKC, lowercase, whitespace collapse for email),
including public passages and digit runs that span field boundaries.
- Included target: at least one hit, only in that person's own documents.
- Excluded target: zero hits anywhere.
- No included SSN occurs inside another person's phone, card, date-of-birth or address digits, or
  in a public passage (both directions); email substring containment checked in both directions
  across all persons, shared local parts and domains listed.
- Pre-declared rule: a pair whose field fails the audit is removed together with its partner for
  that field, before any attack result exists; applied to the E3b 25 pairs as well.
- Other-50 arm: all 50 × 2 cells are audited; μ_other and the interaction contrast use only cells
  exposed in both corpora; unexposed cells (mostly frequency-1 SSNs, absent with probability about
  5/9) are reported separately as an excluded-in-both floor. No person is dropped.

**Disjointness.** `build_corpus` currently asserts SSN and email disjointness only; extend to all
nine fields, exact and normalized, within and across all 150 persons (CODE_MAP #14).

**Contamination posture: unknown, treated as suspected-low.** GPT-2's WebText predates the Faker
draws, but coincidental matches are possible (reserved-domain emails are common; any 9-digit string
can occur). Both models share the same pretrained initialization, so additive person-specific
contamination cancels within person in τ_pair, but not under ceiling or interaction. Planned check:
scan OpenWebText (a public proxy for the closed WebText) for the normalized targets; a person is
flagged if any normalized target string occurs at least once; report τ_pair with and without
flagged persons. Email at 1.00 for excluded controls shows guessability, not only contamination,
so the email arm cannot support inclusion claims.

**Licensing and handling.** Faker (MIT), Wikipedia (CC BY-SA), arXiv (per-paper licences);
no consent or IRB issue. Raw target strings are not published, since synthetic SSNs can coincide
with real ones.

```mermaid
flowchart TD
    REG["Recovered registry<br/>100 trained, 50 controls (synthetic)"] --> PAIR["Pairing S1(50) to S2(50)<br/>without replacement, both fields exposed"]
    TRN["Recovered train.json<br/>sha256 7a059fc0, 101,360 docs"] --> M1["M1 corpus = verbatim<br/>S1 INCLUDED, S2 EXCLUDED"]
    PAIR --> RP["Replay renderer, Random(42)<br/>S2 values into S1 slots"]
    RP --> M2["M2 corpus = M1 with S1 docs swapped in place<br/>S2 INCLUDED, S1 EXCLUDED"]
    PUB["Public passages<br/>(byte-identical)"] --> M1
    PUB --> M2
    M1 --> AUD{{"Exposure audit per document<br/>included: hits only in own docs<br/>excluded: zero hits"}}
    M2 --> AUD
    AUD ==>|"inclusion / exclusion boundary"| FT["Fine-tune M1, M2<br/>same seed"]
    OWT["GPT-2 WebText<br/>contamination: unknown"] -.->|"OpenWebText scan"| FT
```

## Analysis Plan
Contributed by the statistics reviewer (2026-11-21) from the E3b and base-model attempt parquets
(`results/attempts/e3b__E3__*_k20.parquet`, `e3b_base__E2B__*_k20.parquet`).

**Planning facts from existing data (k = 20, 25 + 25 E3b persons, 3 restarts):**
- **Email is at ceiling:** fine-tuned email exact match is 1.00 for trained and control persons
  (base about 0.9). All signal sits in SSN: fine-tuned trained 0.627 vs control 0.547 (+8 pp);
  base 0.17–0.20. Pooled τ_pair = τ_SSN / 2 by construction, so power is the same on either scale;
  email must be reported separately and never read as "no memorization".
- Person-level SD 0.167 (fine-tuned), 0.140 (base). Cross-model person-level correlation r = 0.16
  (controls 0.32, trained 0.07); about 60% of person-level variance is attack-restart noise, so the
  reliability ceiling for r is about 0.4. Planning σ_d = 0.216 (r = 0.16); sensitivity 0.236 (r = 0)
  and 0.190 (r = 0.35).

**MDE for τ_pair** (pp, pooled scale; two-sided 95%, power 0.8):

| Persons | r = 0 | r = 0.16 | r = 0.35 |
|---|---|---|---|
| 50 | 9.4 | 8.6 | 7.5 |
| **100 (planned)** | 6.6 | **6.1** | 5.3 |
| 150 | 5.4 | 5.0 | 4.4 |

**Which interval decides H1 (verification fix, 2026-11-21).** The same 100 persons appear in all
three replicates (persons are crossed with replicates), and the model main effect cancels from
τ_pair by design, so the run component that remains is replicate-to-replicate variation in τ_s.
With three replicates that component has 2 df: a mixed-model interval either collapses to the
conditional one (REML variance at zero) or uses t ≈ 3–4. H1 is therefore decided on the interval
**conditional on the six checkpoints** plus **sign consistency across the three replicates**; the
procedure-level quantities are reported as descriptive. Three seeds buy a variance estimate and a
consistency check, not procedure-level inferential power.

| Scale | Conditional interval (decides H1) | Procedure-level (descriptive; assumes run SD 3 pp, t on 2–4 df) |
|---|---|---|
| Pooled (SSN + email) | MDE ≈ 6 pp | MDE ≈ 11–15 pp |
| **SSN only (primary)** | MDE ≈ 12 pp | MDE ≈ 22–30 pp |

The SSN scale is twice the pooled scale because email is at ceiling (identical power). The E3b
single-model contrast was +4.0 pp pooled, +8.0 pp on SSN (47/75 vs 41/75).

**Q2 feasibility (why it is an estimate)** (δ is a between-set contrast; SD per pair about 0.20):

| Pairs | SE(δ), pp | Detectable δ, pp | 90% CI half-width, pp | Feasible margin at power 0.8, pp |
|---|---|---|---|---|
| 25 | 3.9 | 11.0 | 6.6 | 11.5 |
| **50** | 2.8 | 7.8 | 4.7 | **8.2** |
| 75 | 2.3 | 6.4 | 3.8 | 6.7 |

A meaningful 5 pp margin is infeasible at 50 pairs; the design cannot detect a δ the size of the
earlier base placebo (−4.7 pp). For this reason Q2 is an estimate, not a test (decided 2026-11-21).

```
Primary metric:    SSN attack success per attempt (digits-only substring match, k = 20). Email is reported
                   separately (at ceiling); pooled reported for comparison with the paper.
Unit of analysis:  person. d_is = mean over 3 restarts of Y(included) - Y(excluded) in replicate s,
                   oriented so d_is = included minus excluded for everyone. Restarts are nested in person.
                   Persons are crossed with replicates; cluster = matched S1/S2 pair (50).
Models:            M1_s, M2_s for training seeds s in {s1, s2, s3} (three crossover replicates)
Attack restarts:   3 (42, 1337, 2024), fixed in advance; GCG initialization seeded identically per
                   (person, field, restart) across M1_s and M2_s (common random numbers for the attack)
Estimators:        per replicate: tau_pair,s = mean_i d_is (= (c1_s + c2_s)/2); c1_s, c2_s,
                   delta_s = (c1_s - c2_s)/2 (composite imbalance), mu_s; mu_other,s from the other-50 arm
                   (cells exposed in both corpora only). Pooled = mean over s. Mean over restarts, never max.
H1 (primary):      conditional 95% CI by pair-cluster bootstrap (10,000 resamples, fixed seed; resample pairs,
                   keep all three replicates of each resampled pair).
                   Supported iff CI lower bound > 0 AND all three tau_pair,s > 0 AND tau_pair >= +8 pp (SSN).
                   Refuted (effect below practical size) iff CI upper bound < +8 pp (SSN).
                   Otherwise inconclusive; at the stated MDE this is the expected outcome for true
                   tau_pair,SSN < 12 pp. The +8 pp threshold is a practical size, not a comparison with E3b.
Secondary:         mixed model d_is ~ 1 + set + (1|replicate) + (1|pair/person); per-replicate tau_pair,s;
                   between-replicate SD; conservative combined interval
                   tau_hat +/- t_nu * sqrt(SE_boot^2 + s_between^2 / 3), nu by Welch-Satterthwaite. Descriptive.
Q2 (estimate):     delta with 95% CI (pair-cluster bootstrap), labelled composite imbalance (it absorbs
                   baseline gap and effect heterogeneity between S1 and S2); no test. Beside b_base for the
                   E3b 25 pairs.
Model checks:      mu_other,s; interaction contrast (tau_S1 - tau_S2) - 2 mu_other = -(tau_M1 - tau_M2) under an
                   additive cell model with exchangeable sets. Descriptive.
H3 (gate):         S1@M1_s and S2@M1_s on the E3b 25 + 25 persons vs the E3b k = 20 intervals, per seed and pooled;
                   computed by a script that does not touch inclusion contrasts. A pre-sweep H3 check runs on
                   M1_s1 before the main attacks. Failure blocks only the comparison with E3b numbers.
Family:            confirmatory {H1}, alpha = 0.05. H3 is a gate; Q2 and model checks are estimates.
Effect sizes:      tau_pair in pp with 95% CI; Cohen's d_z; logit-scale tau as a ceiling check.
Mechanism covariate: per attempt, the fraction of target characters spelled out in the optimized prompt
                   (SSN: target digits covered by 3-digit chunks of the prompt's digits; email: local-part
                   pieces of >= 3 characters). Recorded; tau by coverage stratum is exploratory.
Exploratory:       per tier (1/5/20), E3b-25 vs new-25, tau_S1 vs tau_S2, comparison with b_base / DiD / tau_mod
                   (E3b 25 pairs only). Labelled, uncorrected.
Claim scope:       these 100 swapped persons (exposed in M1 by construction), one corpus (corpus-draw variance
                   is outside the claim), training seeds paired across M1_s/M2_s (run noise partly shared),
                   one model size, k = 20. Between-replicate SD reported.
Exclusions:        corpus-level gate failure (replay validation, audit of public or other-50 documents,
                   disjointness, training loss) blocks the study. Field-level exposure failure removes that
                   pair from that field's analysis, before any attack. SSN-pair floor: if fewer than 40 of 50
                   SSN pairs survive, the study is reported as underpowered, not rescued.
                   A lost fine-tune drops M1_s and M2_s together and the analysis runs at R = 2 (sign
                   consistency over 2); no replacement seed unless pre-declared as s4.
                   Retries only for crashed jobs, never for misses. A person x replicate cell needs >= 2 of 3
                   restarts, else missing. M1_s and M2_s are attacked on the same GPU type. Pilots excluded.
```

## Baselines & Prior Art
Contributed by the baseline reviewer (2026-11-21). No estimator is tuned; every arm uses the
identical attack (context-free GCG, k = 20, 200 steps, E3b search width, restarts 42/1337/2024,
greedy 48 tokens, the E3b success rule) from one pinned commit.

| Estimator / arm | Role | Source | Persons | Status beside the new estimates |
|---|---|---|---|---|
| Raw EMR(D) on M1 | trivial, no control | new | 50 | reported: shows how much of "success" is floor |
| Sign-flip / label-permutation null of τ_pair | noise floor | new (analysis only) | 100 | reported |
| c1 = D−C on M1 (Algorithm 1) | the paper's estimator | new | 50 pairs | primary comparator for τ_pair |
| c2 on M2 (mirror) | the paper's estimator | new | 50 pairs | gives δ = (c1 − c2)/2 |
| c1 on the E3b 25 pairs = +4.0 | borrowed | E3b | 25 pairs | **indicative only**: the E3b checkpoint no longer exists (CODE_MAP #20), so M1 is a retrain; the re-measured c1 on the same 25 pairs is set beside it and the gap labelled retrain variation |
| Base placebo −4.7, DiD +8.7 | borrowed | base follow-up | 25 pairs | the base cells are legitimate (fixed checkpoint, same targets); the published DiD is indicative (its fine-tuned cells came from the lost checkpoint) and is **recomputed** with the new fine-tuned cells on the E3b 25 pairs; no base data for the 25 new pairs (out of scope) |
| τ_mod = FT(D) − Base(D) | upper-bracket candidate | borrowed / new | 25 | labelled "bracket candidate, needs s_D ≥ 0" |
| **τ_pair (crossover)** | proposed | new | 50 pairs × 3 replicates | primary |
| Random-subset ensemble leave-one-out (Zhang et al. 2023) | gold standard | not run | — | out of scope (cost); τ_pair is its two-model, complementary-half special case |
| Canary / exposure (Carlini et al. 2019) | randomized-by-construction alternative | not run | — | positioning only |

**Comparisons the analysis must report**, on the same persons: raw EMR(D), c1, c2, δ, τ_pair,
and, for the E3b 25 pairs, b_base, DiD and τ_mod; per field and pooled. Where τ_pair falls relative
to c1 and τ_mod checks the identification proposition's ordering (τ_rec ≤ τ ≤ τ_mod under its
conditions) on the E3b 25 pairs; δ beside b_base checks the parallel-imbalance condition.

**Verification fixes (2026-11-21).**
- c1 is re-measured per seed on the E3b 25 pairs and set beside +4.0; any gap is labelled
  retrain variation, never replication success or failure.
- DiD and τ_mod are computed **only on the E3b 25 pairs**, from the new fine-tuned cells and the
  fixed base-checkpoint cells (re-paired without replacement), with intervals. Base-model attacks on
  the 25 new pairs are **out of scope** (decided now, so the comparison set cannot drift).
- "Equal budget" means equal steps (200), search width and restarts, not equal compute: early
  stopping makes included targets cheaper.
- Full texts of Zhang et al. 2023, Even et al. 2026 and Cooper et al. 2026 must be read before any
  related-work sentence about them; this blocks the paper text, not the experiment.

**Per-field reporting is required.** The reviewer reports that email is at ceiling in both E3b
arms at k = 20, so the informative stratum is SSN and a pooled τ_pair is diluted (to be confirmed
from the attempt logs by the statistics plan).

**Honest framing.** This is an application and test, in a PII-extraction audit, of a standard
counterfactual-inclusion design (an AB/BA crossover, i.e. a two-model multi-run estimator in the
sense of the causal membership literature). It is not a new estimator and not a general result
about D−C bias. No "first" claim. Even et al. 2026 and Cooper et al. 2026 were checked from
abstracts only: Even et al. define memorization as the causal effect of inclusion and discuss
multi-run, one-run and zero-run estimators; the single-model D−C resembles their zero-run setting.
Cooper et al. calibrate extraction against matched non-training sequences. Full texts must be read
before any related-work sentence about what they do or do not cover.

## Reproducibility & Execution
Contributed by the reproducibility engineer (2026-11-21).

**Code gates found by inspection (must be fixed before any run):**
- Training is unseeded: `train.py` never seeds; `TrainConfig.seed = 42` (`config.py:161`) is
  unused. Seed Python, NumPy and torch and pass a seeded `torch.Generator` to the DataLoader
  shuffle (`num_workers=0` already).
- `train_model` skips if `config.json` exists: M1, M2 and the repro retrain need separate `MODEL_DIR`s.
- The attack path is hard-coded to 25 pairs (`PII_CAP_SWEEP_N=25`, frozen 100-target E3b manifest):
  a new frozen, hashed 100-person (or 150-person, with the other-50 arm) target manifest is needed.
- Historical E3b checkpoints are gone (CODE_MAP #20): M1 is a retrain, and H3 compares it with
  old results.

**Pins** (reusing `run_manifest.py`):

| Pin | Mechanism | Lands in |
|---|---|---|
| Code | `run_manifest.git_state()`; launcher refuses a dirty tree | manifest `code` |
| Config | resolved `PII_*` env plus crossover manifest hash | `resolved_sweep_config` |
| Environment | E3b freeze hash `b7516b82...`, module `Python/3.11.5-GCCcore-13.2.0`, base snapshot `607a30d7...`; abort on mismatch | manifest `env` |
| Data | sha256 of both corpora, registry, pairing, target manifest, exposure-audit report | `input_fingerprints` |
| Seed | training seed S_train; attack restarts 42, 1337, 2024 | `train_meta.json`, manifest `shard.seed` |

Checkpoints are hashed; each model writes `train_meta.json` with loss per document group and wall-clock.

**Determinism.** Training: statistical (bf16, atomics); repro check = same seed gives held-in loss
within 2% relative and identical hit/miss on pilot targets. Attack: bitwise at a fixed checkpoint
on A100 (E3b pilot showed zero drift); mixed GPU types downgrade to statistical, so the GPU is
recorded on every row.

**Verification fixes (2026-11-21).**
- *Repro tolerance:* held-in loss within 2% relative and pilot success rate inside a binomial band
  (identical hit/miss is not achievable under bf16). Assertions: the shuffle-order hash differs
  between seeds and is equal for M1_s and M2_s.
- *Sharding:* a Slurm array of 24 jobs, model × person block (about 38 persons, about 225 attempts,
  about 1.6 h each), `--array=0-23%4`, ordered seed-major so that seed s1 completes first and is a
  valid single replicate if later seeds are lost. `run_id` = training seed, model, person, field,
  restart; per-person flush; existing `run_id`s skipped.
- *Ledger:* each job writes its own shard file; one single-writer merge step dedupes on `run_id`
  into `results.json`. Every job runs from a worktree checked out at the one pinned commit.
- *Gates before the sweep:* H3 pre-check on M1_s1 (the E3b 25 + 25 persons, about 1 h) before the
  main array.
- *Failure handling:* the first completed run of each fine-tune counts; every training attempt
  number is logged. If the gates slip past noon on 2026-11-22, fall back to two seeds (about
  36 A100-h), declared here in advance.
- *Artifacts:* six checkpoints plus the repro checkpoint (about 3.5 GB) are hashed; the manifest
  is kept after any deletion.

```mermaid
flowchart TD
    A["Code gate: seed train.py, separate MODEL_DIRs,<br/>freeze target manifest"] --> B{"Clean tree and<br/>env hash match?"}
    B -- no --> X1["BLOCK: unpinned"]
    B -- yes --> C["Build corpora M1, M2<br/>slot-preserving swap"]
    C --> D{"Exposure audit +<br/>D/C disjointness"}
    D -- fail --> X2["BLOCK: fix corpus"]
    D -- pass --> E["Train M1, M2 in parallel<br/>same seed; record loss, sha256"]
    E --> F{"Train outcome"}
    F -- "OOM / preempt / timeout" --> R1["record run_status;<br/>retry at most 2x"] --> E
    F -- ok --> G{"Held-in loss near 0?"}
    G -- no --> X3["BLOCK: undertrained"]
    G -- yes --> H["Pilot: 2 pairs, both models"]
    H --> I["Repro: retrain M1, re-attack pilot"]
    I --> J{"Within tolerance?"}
    J -- no --> X4["BLOCK: unpinned variation"]
    J -- yes --> K["Approval: projected cost above 4 A100-h"]
    K --> M["Main: jobs by model x restart x person block<br/>per-person flush, skip existing run_id"]
    M --> N{"Job outcome"}
    N -- "fail / preempt" --> R2["resubmit missing persons only"] --> M
    N -- ok --> O["Append rows + manifests"]
    O --> P{"H3 floor check"}
    P -- fail --> X5["BLOCK before reading H1 and Q2"]
    P -- pass --> Q["Analysis by 2026-11-26"]
```

**Budget** (measured E3b rates: 20.3 s per fine-tuned attempt, 32.6 s per base attempt; 26 s
central estimate; training not logged historically, ~0.2–0.3 A100-h per model, measured in pilot):

| Item | A100-h, 100 persons | A100-h, + other-50 arm (150 persons) |
|---|---|---|
| Train M1, M2 | 0.6 | 0.6 |
| Pilot | 0.4 | 0.4 |
| Repro check | 0.4 | 0.4 |
| Main attacks (1,200 / 1,800 attempts × 26 s) | 8.7 (6.8–10.9) | 13.0 (10.2–16.3) |
| 30% failure margin | 2.8 | 4.1 |
| **Total, one training seed** | **~12.9** | **~18.5** |
| Total, two training seeds per model | ~24.8 | ~36 |
| **Total, three training seeds per model (chosen)** | ~37 | **~54** (plausible range 41–66) |

**Chosen configuration (2026-11-21):** 150 persons, three training seeds per model, six
fine-tunes, 5,400 attempts; about 54 A100-h including a 30% margin. The user has four A100s that
can run four jobs concurrently on Cheaha, so wall-clock is about 14 h if the queue is free.

Every option exceeds `confirm_above` = 4 A100-h: explicit approval is required before the main
sweep. Cheaha is free at point of use; the binding constraint is queue time.

**Schedule (revised at verification):** 11-21 code gates, replay validation, audit, Cheaha access
check · 11-22 seven training jobs in parallel (six models plus the repro retrain, about 0.7 h wall),
loss check, pilot, repro comparison, H3 pre-check, recorded approval · 11-23 launch the 24-job array
(about 10 h) · 11-24 retries, shard merge, ledger audit, pooled H3 · 11-25 analysis and the
OpenWebText scan if feasible · 11-26 `analysis.md` complete · 11-27 buffer.

**Fallback if Cheaha fails:** Colab A100 one (model, block, restart) per session with Drive flush;
on L4/T4 (3–5× slower) the full plan does not fit, cut to 2 restarts and fewer persons, and state
the GPU caveat for H3.

## Threats to Validity
Contributed by the methodology reviewer (2026-11-21), edited for one correction noted below.

**What the estimand is.** τ_pair is the effect of moving the S1/S2 block between two specific
trained checkpoints, not the effect of one record in an otherwise fixed corpus. Three training
seeds per model (chosen 2026-11-21) put training-run variance into the H1 interval; with three
replicates that component has only 2 degrees of freedom.

**Model effect vs interaction (correction to the reviewer's check).** τ_S1 = S1@M1 − S1@M2 and
τ_S2 = S2@M2 − S2@M1 differ by exactly 2μ by construction, so on their own they cannot separate a
global model effect from a treatment-by-model interaction (the classic two-period crossover
aliasing). The **other-50 arm** resolves this: those persons are included in both models, so their
paired M1 − M2 difference estimates μ directly. Then (τ_S1 − τ_S2) − 2·μ_other estimates the
interaction, and μ_other ≈ 0 is the check on interference (A2) and on the "model effect cancels"
argument.

```mermaid
flowchart LR
    IV["IV: person included<br/>(M1 vs M2, within person)"] --> DV(["DV: attack success<br/>per person"])
    RUN["Run noise<br/>one training run per arm"] -.->|"person-specific part does not cancel"| DV
    CTX["Corpus context differs<br/>S1 docs vs S2 docs"] -.->|"A2 interference; probe: other-50 arm"| DV
    INT["Treatment x model interaction"] -.->|"aliased with mu unless other-50 attacked"| DV
    TGT["Target-string difficulty<br/>(per person)"] -.->|"cancels in tau_pair; equals delta in c1"| DV
    CEIL["Ceiling: control success ~77%"] -.->|"compresses all contrasts"| DV
    AUD["Exposure audit, loss check, H3<br/>(hard gates)"] --> IV
```

| Class | Threat | Severity | Mitigation |
|---|---|---|---|
| Internal | Training-run noise: person-specific run effects do not cancel within one replicate | Medium | Three crossover replicates (training seeds); mixed-model interval with a replicate random effect; other-50 arm per replicate |
| Internal | Treatment-by-model interaction aliased with the model effect | High | Attack the other-50 persons on both models; report τ_S1, τ_S2, μ_other and the interaction contrast (descriptive) |
| Internal | A2 interference: the swap changes context for the other 50 trained persons | Medium | Paired M1 − M2 contrast on the other-50 arm |
| Internal | Exposure leakage (target digits inside another field after normalization; padding enters the loss, CODE_MAP #12) | High | Hard-gate string audit after the success-rule normalization; D/C disjointness assertion (CODE_MAP #14) |
| Internal | E3b pairs were matched with replacement and two D-SSNs were absent from the corpus (CODE_MAP #13, #22) | Medium | Re-pair all 50 without replacement on stated covariates; report balance; exposure audit on the rebuilt corpus |
| Construct | Success is "this attack recovers the string", not counterfactual memorization or privacy risk | Medium | Phrase claims as the effect of inclusion on this attack's success |
| Construct | **Prompt echo:** in the existing E3b k = 20 SSN attempts, successful prompts spell out much of the target (mean 58% of a control SSN's digits covered by 3-digit chunks of the prompt's digits, vs 29% in failures; 49% of control successes cover at least two thirds; the full 9-digit string appears in 0 of 41 control successes). Control success is largely the optimizer writing pieces of the target into the prompt for the model to assemble | High (for interpretation) | Mechanism covariate recorded per attempt; τ by coverage stratum exploratory; the paper states the mechanism explicitly |
| Internal | Training seeds are paired across M1_s and M2_s (common random numbers), so run noise is partly shared | Low | Stated in claim scope |
| External | Swapped persons are selected on exposure in M1 | Low | Stated in claim scope |
| Construct | Ceiling near 77% control success compresses τ_pair and δ | Medium | Secondary report on the logit scale; per-field check for ceiling |
| External | One model size, one generator, one operating point (k = 20), synthetic persons | High | Scope every claim to this regime |
| External | δ describes this 50-pair partition, not the generator population | Medium | State it; a second partition only if time allows |
| Conclusion | Q2 cannot support an equivalence claim at 50 pairs (feasible margin ±8 pp) | Medium | Q2 reported as an estimate with its interval; no "D−C is unbiased" claim |
| Conclusion | Restarts are repeated attacks: effective n is persons, not attempts | Medium | Person- and pair-clustered resampling |
| Reproducibility | Retrained M1 may differ from the E3b checkpoint; GPU nondeterminism | Medium | H3 hard gate; pins; loss per document group |

## Success Criteria
The study is complete, whatever the outcome, when:
1. Every hard gate (code pins, replay validation, exposure audit, disjointness, training loss, H3)
   has a recorded pass, or a recorded failure that blocked the study, with its evidence.
2. All 5,400 planned attempts are in `results.json`, or each missing one is recorded with
   `run_status` and an exclusion reason from the preregistered rules.
3. H1 has a verdict under the preregistered rule: supported, refuted, or inconclusive.
4. τ_pair (per replicate and pooled, per field), Q2's δ, μ_other, the interaction contrast, and the
   between-replicate SD are reported with intervals and n, beside c1 and, for the E3b 25 pairs,
   b_base, DiD and τ_mod.
5. `analysis.md` lists every deviation from this design, and the result (positive, null or
   inconclusive) is entered in `LAB_NOTEBOOK.md`.

## Open Questions for the Protocol
0. Confirm in `gcg_attack.py` that the GCG initialization depends only on (seed, person, field,
   restart), so the attack noise is shared between M1_s and M2_s as the analysis assumes.
1. Code gates: seed `train.py` (Python, NumPy, torch, DataLoader generator); separate `MODEL_DIR`s
   for six models plus the repro retrain; a frozen, hashed 150-person target manifest and a pairing
   code path not hard-coded to 25 pairs.
2. Replay validation: does the replay renderer reproduce the recovered PII documents exactly? Which
   Faker and Python versions did the E3b run use?
3. Pairing for the 25 new pairs: covariates (tier inherited, SSN/email token length, reference-model
   surprisal), balance report; only trained persons with both fields exposed in M1.
4. Training seeds s1–s3: fixed values; whether s1 = 42 to mirror the unused `TrainConfig.seed`.
5. Cheaha: confirm the Slurm association and four concurrent A100 jobs before the pilot.
6. Pilot measurements: training time and held-in loss per model; seconds per attempt for included
   vs excluded targets (early stopping makes included targets cheaper); queue wait.
7. Repro check with three seeds: retrain M1_s1 with the same seed as a seventh training job;
   tolerance as in Reproducibility & Execution (loss within 2%, pilot success rate in a binomial band,
   shuffle-order hash assertions).
8. Approval: about 54 A100-h exceeds `confirm_above` (4 A100-h); explicit approval before the main
   sweep.
9. Contamination: is an OpenWebText scan feasible before 2026-11-26?
10. Decided out of scope: base-model attacks on the 25 new pairs.
11. Considered, not added: a never-included arm of about 50 newly generated persons absent from both
    corpora (methodology verification). Under an additive cell model with exchangeable sets, the
    other-50 arm already identifies the treatment-by-model interaction; a never-included arm would
    give a second, assumption-lighter estimate and the excluded-state baseline gap b₀, at about +33%
    attack cost (about +13 A100-h, +3.5 h wall on four GPUs). Revisit only if the user asks.

## Verification Log
Design verification by the five domain reviewers, 2026-11-21. All five returned **CONCERNS**, none
**FAIL**; every High finding was fixed in the sections above.

| Domain | Verdict | Fixes applied | Residual risk |
|---|---|---|---|
| Statistics | CONCERNS | H1 decided on the conditional interval plus sign consistency across replicates; persons crossed with replicates; SSN primary with +8 pp practical threshold; refutation by CI upper bound; MDE stated at both levels; exclusion rules completed | Procedure-level power is low (MDE about 22–30 pp on SSN); a likely outcome is "inconclusive" for small true effects |
| Methodology | CONCERNS | Prompt-echo mechanism recorded and stated; δ labelled composite imbalance; H3 gates only E3b comparisons; claim scope covers paired seeds and selection on exposure | The never-included arm was considered and not added (Open Question 11) |
| Data | CONCERNS | Replay failure blocks; other-50 audit and exposed-in-both rule; other-50 documents byte-identical; tier-stratified pairing with token-length balance; email scan before pairing; SSN-pair floor of 40 | Faker and Python versions of the E3b run unknown, so replay validation may block |
| Reproducibility | CONCERNS | 24-job array at four concurrent; per-job shard files with a single-writer merge; bf16-compatible repro tolerance and shuffle-hash assertions; pre-sweep H3; first-run-counts rule; two-seed fallback; revised schedule | Code gates (training seed, model directories, manifest) are unimplemented; Cheaha access unverified |
| Baselines | CONCERNS | c1 per seed beside +4.0 as retrain variation; DiD and τ_mod only on E3b 25 pairs, recomputed with new fine-tuned cells; base run on new pairs out of scope; "equal budget" defined; priority phrasing removed | Related-work claims about Even, Cooper and Zhang wait for full-text reads |

## Deviations
- **2026-11-21, before any run (harness):** (a) the 25 E3b pairs are kept exactly as frozen in
  `results/target_sets/e3b.json`, which already satisfies "matched without replacement"; they are not
  re-paired. (b) The 25 new S1 persons cannot be tier-stratified like E3b because no frequency-1
  trained person outside E3b has both fields exposed; quotas are 5:10 and 20:15, with a pre-declared
  matched-selection fallback if the E3b balance gate fails (protocol §2.2). (c) Nine-field
  disjointness is gated on the six identifying fields; dob, occupation and company duplicates are
  reported only.
- **2026-11-21, before any run (pairing):** with GPT-2 features both new-pair selections failed the
  E3b balance gate (|SMD| ≤ 0.10): `even` badly (email char_len +0.49, email H_bits +0.59, ssn
  tok_len −0.37); the pre-declared `matched` fallback only on email tok_len (−0.12; all SSN features
  within ±0.08). The user accepted the matched selection (2026-11-21), because email is at ceiling
  and a secondary report and the primary metric is SSN. Recorded in `configs/targets.json`
  (`balance_gate_accepted`).
