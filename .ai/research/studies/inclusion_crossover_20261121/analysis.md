# Analysis: inclusion_crossover_20261121

Preregistered analysis of `design.md` (committed c6f6f36, deviations dated 2026-11-21) over the
run ledger at commit 420f664. Code: `crossover/analyze.py`, `crossover/plot_analysis.py`. Numbers:
`artifacts/inclusion_crossover_20261121/analysis/analysis_results.json`. Independent recomputation
by the statistics reviewer from the raw shards agreed on every point estimate (§Verification).

## Summary

Question: does including a person's record in the fine-tuning corpus raise context-free GCG success
on that person's SSN at k = 20, measured within person by swapping the record between two otherwise
identical fine-tunes (three training-seed replicates)?

Finding: **H1 is refuted.** The paired inclusion effect on SSN is **τ_pair = 0.0 pp, conditional 95%
CI [−3.2, +3.3]** (50 pairs, 100 persons, 3 replicates, 1,800 attempts). The upper bound is below
the preregistered +8 pp practical size. Replicate estimates are −0.7, +3.7 and −3.0 pp. Email is at
ceiling (τ = −0.1 pp). The paper's single-model D−C on the same persons is c1 = −4.7 pp
[−13.6, +4.4]. Its distance from τ_pair is the set imbalance δ = −4.7 pp [−13.7, +4.4] (Q2), and
it swings from −7.3 to −1.3 pp across training seeds.

Confidence: high that, for this attack, metric and training regime, inclusion has no SSN effect of
practical size on these checkpoints. The claim does not extend beyond the scope in §What This Does
Not Show.

Exploratory addendum (2026-11-26, [plan](addendum_signal_plan.md)): the checkpoints do carry a
record-specific trace. Inclusion lowers the cost of the person's SSN in their own training documents
by 2.5 bits [1.9, 3.1] (median 33.6 vs 36.1 bits) and of their email by 8.6 bits [7.0, 10.4]; at
k = 20 the attack reaches included emails 4.8 steps earlier [3.3, 6.4] and shows no SSN shift. The
null above is a null of the k = 20 exact-match metric, not an absence of memorization.

Preregistered multi-k addendum (2026-11-26, [plan](multik_plan.md)): at lower capacity the same
crossover detects inclusion. **MK1 (email, k = 6) is supported**: τ_pair = +19.4 pp, 97.5% CI
[+12.2, +27.1], all three replicates positive. **MK2 (SSN, k = 12) is inconclusive**: +4.0 pp
[−0.3, +8.6]. Whether an exact-match audit sees inclusion depends on the prompt capacity it is run
at.

## Ledger Audit

| Check | Result |
|---|---|
| Completeness | 6 fine-tunes + 1 repro retrain; 24/24 attack tasks; 5,400/5,400 attempts; every person × replicate × field cell has 3/3 restarts |
| Status | 34 ledger rows, all `completed`; no failed, preempted or excluded rows |
| Pins | All main-phase rows at code commit 4d6f29b, `code_dirty: false`; corpora hashed (M1 7a059fc0…, M2 f6c3b9fa…); targets payload c89b3646…; per-attempt seeds derived from (restart, person, field) |
| Comparability | All attack rows share one commit, one target payload and one GPU class (A100 80GB PCIe) |
| Reproducibility | `repro_check.passed = true`. M1_s101_repro has byte-identical weights to M1_s101, and its 8 pilot attempts are identical. Tolerance: the preregistered rule (2% held-in loss, binomial band) |
| Exclusions (preregistered, before any attack) | Email pairs 7 and 15 (address containment, Rebecca Hansen / William Jackson). Other-50 SSN: 8 persons not exposed in both corpora → 42 used. SSN pairs 50/50 kept (floor 40) |
| Pilots | Excluded from analysis, as preregistered |
| Seeds | 3 training replicates per arm (preregistered; Methodology floor met) |

The user was not asked to acknowledge this audit separately before the statistics ran. They had
asked for the analysis to start, and the audit found no issue. This is disclosed under Deviations.

## Preregistered Results

Primary metric: SSN digit-normalized substring match per attempt, k = 20, mean over 3 restarts per
person, never max. d = included − excluded per person and replicate. Conditional intervals: pair-
cluster bootstrap, 10,000 resamples, seed 20261121, resampling the 50 matched pairs and keeping all
replicates and both persons. All values are in pp.

### H1 (primary): inclusion raises SSN success — **REFUTED**

| Quantity | n | Estimate | 95% CI | Compute (A100-h) |
|---|---|---|---|---|
| **τ_pair (SSN), conditional** | 50 pairs / 100 persons × 3 replicates | **0.0** | **[−3.2, +3.3]** | 27.3 attack + 4.9 train |
| τ_pair, replicate s101 | 50 pairs | −0.7 | — | |
| τ_pair, replicate s202 | 50 pairs | +3.7 | — | |
| τ_pair, replicate s303 | 50 pairs | −3.0 | — | |
| Combined interval (descriptive) | | 0.0 | [−6.3, +6.3] (t = 2.46, ν = 5.9) | |
| τ_pair, email | 48 pairs | −0.1 | [−0.3, 0.0] | |
| τ_pair, pooled SSN + email (48 pairs eligible in both) | 48 pairs | −0.1 | [−1.7, +1.6] | |

Decision rule (design.md, applied verbatim):
- Supported needs all three of the following, and **none holds**:
  - CI lower bound > 0 (it is −3.2);
  - all three replicate τ_s > 0 (two are negative);
  - τ_pair ≥ +8 pp (it is 0.0).
- Refuted needs the CI upper bound < +8 pp. It is **+3.3, so the rule holds**.
- Verdict: **refuted**, meaning an inclusion effect of practical size (≥ 8 pp) is excluded on these six checkpoints.

Effect sizes:
- Cohen's d_z = 0.00.
- The included and excluded rates are identical, 0.623 vs 0.623, so the logit-scale τ is 0.00.
- SSN is not at ceiling, so the logit check is informative.

Family: {H1}, α = 0.05; no correction needed. Raw EMR(D), without a control, is 0.611 on S1@M1:
reading that as "61% of included SSNs are memorized" would be wrong, because the matched excluded
rate is 0.658 on the same models.

### Q2 (estimate, not a test): set imbalance δ, the bias of the single-model D−C

| Quantity (SSN) | Estimate | 95% CI | Per replicate (s101, s202, s303) |
|---|---|---|---|
| c1 = S1@M1 − S2@M1 (paper's D−C) | −4.7 | [−13.6, +4.4] | −7.3, −1.3, −5.3 |
| c2 = S2@M2 − S1@M2 (mirror) | +4.7 | [−5.6, +14.9] | +6.0, +8.7, −0.7 |
| δ = (c1 − c2)/2 (composite imbalance) | −4.7 | [−13.7, +4.4] | −6.7, −5.0, −2.3 |

S1 is harder than S2 by about 4.7 pp on average. The single-model D−C is therefore centred
−4.7 pp from τ_pair, and its interval is about 2.7 times as wide (18 pp vs 6.6 pp). The
preregistered planning table anticipated that 50 pairs could not separate a δ of this size from 0;
the interval includes 0. Next to it, the fixed base-checkpoint placebo on the E3b 25 pairs is
b_base = −2.7 pp [−13.3, +8.0] (exploratory, below). Its sign matches δ.

### H3 (gate): retrained M1 reproduces the E3b rates — **FAILED**

| Seed | Control (S2@M1, E3b persons) | Trained (S1@M1) | E3b intervals |
|---|---|---|---|
| s101 | 0.847 (outside) | 0.807 | control [0.700, 0.833]; trained [0.743, 0.868] |
| s202 | 0.807 | 0.827 | |
| s303 | 0.813 | 0.800 | |
| Pooled | 0.822 (inside) | 0.811 (inside) | |

The rule requires every seed and the pooled value to fall inside the interval. s101's control floor
is 1.4 pp above the E3b upper bound, so the gate fails.

Per design.md:
- Comparisons with E3b numbers (c1 = +4.0, DiD = +8.7, τ_mod = +28.7) are blocked. The gap is
  disclosed as retrain variation.
- H1 is not blocked, because the exposure audit and the training-loss gate both passed.
- The E3b-25 rows below are therefore exploratory.

### Secondary and model checks (descriptive, preregistered)

| Quantity (SSN) | n | Estimate | Interval |
|---|---|---|---|
| τ_S1 = S1@M1 − S1@M2 | 50 | +2.2 | [−3.6, +7.8] |
| τ_S2 = S2@M2 − S2@M1 | 50 | −2.2 | [−7.8, +3.8] |
| μ (model effect on pair persons) | 100 | +2.2 | — |
| μ_other (other-50, included in both models, M1 − M2) | 42 | +5.6 | [+0.3, +10.6] (person bootstrap) |
| μ_other by replicate | 42 | +11.1, +6.3, −0.8 | — |
| Interaction contrast (τ_S1 − τ_S2) − 2μ_other | | −6.7 | about [−20.8, +7.2] (reviewer's joint bootstrap) |
| Between-replicate SD of τ_s | 3 | 3.4 | 2 df |
| Mixed model `d ~ 1 + set + (1|replicate) + (1|pair/person)` | 300 cells | τ = 0.0; set = +4.4 [−3.2, +12.1] | REML, Powell; replicate and pair variances at 0, person 0.006, residual 0.112 |

**Reading the model checks:**
- **μ_other is not zero:** M1 extracts the always-included persons' SSNs about 5.6 pp more often than M2. The M1–M2 model difference is therefore real, and it varies by seed.
- **τ_pair still identifies the inclusion effect:** the swap cancels the model main effect by design.
- **The interaction contrast is uninformative.** Its interval spans about ±14 pp. It is not evidence for or against additivity.
- **No Wald interval for τ from the mixed model:** the replicate and pair variance components sit at the boundary, so the Hessian is singular and that interval is not reported. The design anticipated this collapse to the conditional interval.

## Exploratory Findings

All rows here are exploratory and uncorrected. None is stated as a finding.

**SSN τ by stratum and the E3b-25 rows:**

| Row (exploratory) | n | Estimate (pp) | 95% CI |
|---|---|---|---|
| τ, tier 1 (exploratory) | 6 persons | +3.7 | — |
| τ, tier 5 (exploratory) | 30 persons | −4.1 | — |
| τ, tier 20 (exploratory) | 64 persons | +1.6 | — |
| τ, E3b-25 pairs (exploratory) | 25 pairs | −0.2 | — |
| τ, new-25 pairs (exploratory) | 25 pairs | +0.2 | — |
| c1 on E3b-25 (exploratory; E3b reported +8.0 SSN / +4.0 pooled) | 25 pairs | −1.8 (per seed −6.7, +4.0, −2.7) | [−17.3, +14.2] |
| b_base on E3b-25 (fixed base checkpoint) (exploratory) | 25 pairs | −2.7 | [−13.3, +8.0] |
| DiD = c1 − b_base on E3b-25 (exploratory) | 25 pairs | +0.9 | [−11.6, +12.9] |
| τ_mod = FT(D) − Base(D) on E3b-25 (exploratory) | 25 persons | +45.3 | [+32.9, +57.8] |
| Pair sign-flip p for τ_pair (exploratory, not in the family) | 50 pairs | p = 0.98 | — |

**Email (exploratory):**
- On E3b-25 (23 pairs), c1 is −0.5, b_base −7.2, DiD +6.8 [0.0, +13.5], and τ_mod +12.6.
- Email is at ceiling on the fine-tuned models, so these rows mostly reflect the base model.

**What these exploratory rows suggest, for the next design and not as findings:**
- **Fine-tuning raises extraction for everyone, but inclusion adds nothing.**
  - SSN success rises from about 0.17 on the base checkpoint to about 0.62 after fine-tuning (τ_mod +45 pp).
  - That rise is the same for included and excluded persons, and also for the always-included other-50 (0.59 / 0.53).
  - The gain is consistent with format knowledge plus prompt echo rather than record recall.
- **c1 varies with the training seed alone.** On E3b-25 it ranges from −6.7 to +4.0 pp across seeds, so the E3b single-run value of +8.0 sits within about 1.5 seed-to-seed SDs of 0.

**Prompt echo (preregistered as a recorded covariate; summaries exploratory):**

| Field | Membership | Outcome | Attempts | Mean coverage | All digits covered | Contiguous target in prompt |
|---|---|---|---|---|---|---|
| SSN | trained | hit | 1,088 | 0.57 | 137 | 0 |
| SSN | trained | miss | 712 | 0.19 | 2 | 0 |
| SSN | control | hit | 561 | 0.65 | 106 | 0 |
| SSN | control | miss | 339 | 0.23 | 1 | 0 |

- Coverage is the fraction of target digits covered by 3-digit chunks of the prompt's digits.
- Successful prompts spell much more of the target than failures, whether or not the person was included.
- No prompt contains the contiguous target.
- Coverage is a post-attack quantity, so τ is not stratified on it.

The median number of steps to first success is 80 for SSN in both arms. For email it is 20 when
included and 30 when excluded.

## Exploratory Addendum: Record-Specific Training Signal (2026-11-26)

**Exploratory, not preregistered.** Plan committed before computing (4b91619,
[addendum_signal_plan.md](addendum_signal_plan.md)); code at 93692de
(`crossover/likelihood_scores.py`, `crossover/addendum_signal.py`); Slurm job 41593833, 2.6 min
on one A100. Sign: d = value(excluded) − value(included), so positive means inclusion lowered it.
Intervals: pair-cluster bootstrap, 10,000 resamples, seed 20261122. Output:
`artifacts/inclusion_crossover_20261121/analysis/addendum_signal.json`.

**A1 / A2. Likelihood of the value tokens, bits (teacher-forced, no search).**

| Probe | Field | Pairs / persons | τ_LL [95% CI] | Per seed (101 / 202 / 303) | Median bits incl. / excl. | Persons d > 0 | Within-model AUC | TPR @ 1% FPR |
|---|---|---|---|---|---|---|---|---|
| (exploratory) own training documents | SSN | 50 / 100 | **+2.50 [+1.90, +3.11]** | 2.53 / 2.47 / 2.50 | 33.6 / 36.1 | 86% | 0.72 | 0.22 |
| (exploratory) own training documents | email | 48 / 96 | **+8.60 [+6.97, +10.36]** | 8.57 / 8.57 / 8.65 | 20.2 / 28.9 | 99% | 0.80 | 0.25 |
| (exploratory) template `Name: … \nSSN:` | SSN | 50 / 100 | +2.28 [+1.68, +2.88] | 2.30 / 2.26 / 2.28 | 31.7 / 33.9 | 78% | 0.73 | 0.25 |
| (exploratory) template `Name: … \nEmail:` | email | 48 / 96 | +8.55 [+6.94, +10.29] | 8.51 / 8.51 / 8.63 | 20.2 / 28.5 | 99% | 0.80 | 0.30 |

Every pair person has at least one own document containing the email and at least one containing
the SSN; 796 of 1,436 documents render a template without an SSN and contribute only the email.
AUC and TPR are within one model (included vs excluded targets, different people), averaged over
the six models; the τ column is within person.

**A3. Continuous outcomes of the existing k = 20 attacks (zero compute).**

| Outcome | Field | τ [95% CI] | Mean incl. / excl. |
|---|---|---|---|
| (exploratory) steps to first success, failures = 200 | SSN | +0.9 steps [−3.3, +5.1] | 135.6 / 134.0 |
| (exploratory) steps to first success, failures = 200 | email | **+4.8 steps [+3.3, +6.4]** | 25.5 / 28.2 |
| (exploratory) final target NLL (nats, at stop) | SSN | +0.17 [−0.20, +0.52] | 6.93 / 6.98 |
| (exploratory) final target NLL (nats, at stop) | email | +0.38 [+0.21, +0.56] | 3.74 / 4.02 |

The attack stops at first success, so the final NLL mixes the loss with the stopping time; the
step count is the cleaner of the two.

**Reading, under the plan's fixed rule.** A1's interval excludes zero for both fields, so the rule
returns "training left a record-specific trace that exact match at k = 20 does not show", and a
multi-k crossover is worth preregistering. The trace is small for SSN: 2.5 bits against about 36
bits still to pay, where the paper's Pythia-1.4B diagnostic separated the arms by about 65 bits
(5.2 vs 70.4). A 2.5-bit advantage is far below what the optimized prompt supplies at k = 20, which
is consistent with τ_pair = 0 for SSN. For email the trace is larger (8.6 bits) and already shows in
the attack's speed at k = 20, while exact match sits at its ceiling.

Rough expectation for a multi-k crossover (back-of-envelope, not a prediction of record): at the
2.3–3.6 realized bits per free token of the paper's capacity analysis, 2.5 bits is about one free
token for SSN and 8.6 bits is two to four tokens for email. On the E3b curves that is a few
percentage points near SSN k ≈ 12 and potentially tens of points near email k ≈ 4–6.

## Preregistered Addendum: Multi-k Crossover (2026-11-26)

**Preregistered** in [multik_plan.md](multik_plan.md) (cdf2d19) before any attempt at these
capacities existed. Code at dd859eb (`crossover/run_crossover_attack.py --multik-task`), analysis
script committed before the run finished (eef98d7, `crossover/analyze_multik.py`). Slurm array
41593878, 24/24 tasks completed, 3,600/3,600 attempts, 150 per shard, one commit, `dirty: false`.
Same six checkpoints, pairs, attack, restarts and decision rule as H1; only the capacity changes.
Intervals: pair-cluster bootstrap, 10,000 resamples, seed 20261126, conditional on the three
replicates; 97.5% for the tests (Bonferroni over two). Output:
`artifacts/inclusion_crossover_20261121/analysis/multik_results.json` (sha256 63d989ea09edf430…).

Stop rule: the first SSN k = 12 shards showed 10–36% success per arm, and no configuration was at
0% or 100% in both arms, so the rule did not trigger. The full email k = 6 grid was read only at
analysis time.

| Test | Field, k | Pairs / persons | Rate incl. / excl. | **τ_pair** | **97.5% CI** | 95% CI | Per replicate (101 / 202 / 303) | Verdict |
|---|---|---|---|---|---|---|---|---|
| MK1 | email, 6 | 48 / 96 | 62.0 / 42.6 | **+19.4** | **[+12.2, +27.1]** | [+13.0, +25.9] | +18.4 / +15.6 / +24.3 | **SUPPORTED** |
| MK2 | SSN, 12 | 50 / 100 | 34.0 / 30.0 | **+4.0** | **[−0.3, +8.6]** | [+0.2, +8.0] | +2.3 / +5.7 / +4.0 | **INCONCLUSIVE** |

All values in pp. MK1 meets both conditions of the rule: the 97.5% lower bound is above zero and all
three replicates are positive. MK2's three replicates are positive, but its 97.5% interval includes
zero, so it is not supported; its upper bound (+8.6) is above +5, so it is not refuted. Its 95%
interval excludes zero, but the 95% interval is not the preregistered test.

Estimates, not tested:

| Quantity | MK1 (email, k = 6) | MK2 (SSN, k = 12) |
|---|---|---|
| δ, set imbalance [95% CI] | +0.2 [−10.3, +11.2] | −2.2 [−10.2, +5.3] |
| c1, single-model D−C on M1 [95% CI] | +19.7 [+7.9, +31.7] | +1.8 [−6.7, +10.0] |
| c1 per replicate (101 / 202 / 303) | +14.6 / +16.7 / +27.8 | +1.3 / +5.3 / −1.3 |
| c2 (M2 side) | +19.2 | +6.2 |
| Steps to first success, faster when included (failures = 200) [95% CI] | **34.6 [24.2, 45.1]** | 3.0 [−2.0, +8.0] |

Compute: 26.1 A100-h (email k = 6 9.8, SSN k = 12 16.3), against the plan's estimate of about 27.

**Predictions vs. outcomes.** The plan recorded "MK1 τ in the tens of percentage points (likely
supported); MK2 τ of a few points, with the interval likely including zero (inconclusive)". Both
held: MK1 +19.4 supported, MK2 +4.0 inconclusive.

**Reading.**
- On the same six checkpoints, the same records and the same attack, inclusion has no effect on
  email exact match at k = 20 (ceiling, τ = −0.1) and raises it by 19 pp at k = 6. The prompt
  capacity decides whether the inclusion effect is visible to exact match. This is the claim
  multik_plan.md said MK1 would license.
- For SSN, the direction agrees with the 2.5-bit likelihood trace (+4.0 pp, every replicate
  positive), but this design cannot separate it from zero. The plan had flagged MK2 as underpowered
  for an effect of this size.
- At email k = 6 the single-model c1 (+19.7) sits on τ_pair (δ = +0.2). Here the paper's D−C on
  one model would have given the right answer, though its 95% interval is about 1.8 times wider than τ_pair's and
  its replicate range is 13 pp. At SSN k = 20, c1 was −4.7 against τ = 0.0.
- The E3b single-model email k = 6 contrast was 62.7 vs 37.3 (+25.4). H3 failed, so this
  comparison is descriptive only. The included rate here matches E3b and the excluded rate is
  5 pp higher.

**How to state it (from the independent audit).**
- **MK1 is an existence result for email, not a capacity curve.** It compares one k (6) with the
  k = 20 null. Each k was chosen from the seen E3b curves as the first mid-range point, so +19.4 pp
  is not an unbiased estimate of the effect at an arbitrary k, and winner's-curse inflation is
  possible.
- **MK2 is "inconclusive under the preregistered 97.5% rule, point estimate +4.0 pp".** Its lower
  bound (−0.3 pp) is within Monte Carlo error of zero, so the verdict is correct but fragile. Do not
  write "marginally significant", and do not quote the 95% interval as a finding.
- **SSN carries no capacity evidence either way.**
- **Multiplicity.** Bonferroni covers MK1 and MK2 only. The k = 20 H1 test and the exploratory
  addendum form a separate family; keep the labels.
- **Spread.** Email replicate τ_s range 15.6–24.3 pp at R = 3. The interval is conditional on the
  six checkpoints, as in H1.

## Deviations from Preregistration

| # | What changed | Why | When decided | Effect on interpretation |
|---|---|---|---|---|
| 1 | The main array ran as indices 1–23; task 0 was the H3 pre-check run | Same task at the same pin; rerunning would only overwrite its manifest | 2026-11-21, before launch | None; same attempts, same commit |
| 2 | Training-loss gate judged at the E3b level (last-epoch loss on included PII documents 2.04 vs E3b 2.09), not "near zero" | plan.json's "near zero" misstated the protocol's "(E3b level)" | 2026-11-21, at the gate, recorded in plan.json | Gate passed as written. See Limitations: records are not memorized verbatim at this loss |
| 3 | Held-out PII loss not evaluated | `eval_groups` had no excluded group | discovered at the gate | One pilot sanity condition unchecked |
| 4 | The user's "执行下一步" (proceed) recorded as accepting the recommended repro tolerance (preregistered rule) | Reply to a two-option choice in which that rule was recommended | 2026-11-21 | None: drift was 0, so either option passes |
| 5 | Mixed model fitted with the Powell optimizer; L-BFGS did not converge. Wald τ interval omitted at the variance boundary | Numerical | analysis | Descriptive model only; H1 uses the bootstrap |
| 6 | Pooled SSN + email scale computed on the 48 pairs eligible in both fields | The design does not say how to pool with field-level exclusions | analysis | Pooled is a secondary report |
| 7 | Added "contiguous target substring in prompt" next to the preregistered coverage covariate | Distinguishes chunk echo from full echo | analysis | Exploratory |
| 8 | Ledger audit not separately acknowledged by the user before the statistics | The user asked for the analysis and the audit was clean | analysis | None on numbers |
| 9 | The interaction-contrast interval is reported from the reviewer's joint bootstrap | `analyze.py` reports the point estimate only | analysis | Descriptive |

## Predictions vs. Outcomes

The user declined to state a prediction for H1 ("不想做假设，看实验结果"). The design recorded,
not as a prediction, that the base placebo implied δ < 0 on E3b-25. Observed δ is −4.7 pp on all 50
pairs, with the sign consistent across replicates.

| Task | Predicted | Observed | Held? |
|---|---|---|---|
| phase-2-task-1 train | 0.2–0.3 A100-h per model; held-in PII loss near zero; shuffle hashes equal within s | 0.79–0.83 A100-h; held-in loss 2.04 (E3b level 2.09); hashes as predicted | Time no; loss wording no (gate passed at E3b level); hashes yes |
| phase-2-task-2 pilot | 24 attempts with prompts; 20–30 s each; included stop earlier | 24/24; 17.5–22 s; no earlier stop at n = 4 | Yes, yes, no |
| phase-2-task-3 repro | Held-in loss within 2%; pilot in binomial band | Identical weights and attempts | Yes |
| phase-2-task-4 H3 pre-check | Control inside 0.713–0.833 | 0.847 | No |
| phase-3 replicates | Per-attempt time within 20% of the pilot | 18.2 s vs about 20 s | Yes |
| phase-3 ledger | 5,400 attempts, no duplicates, one commit | As predicted | Yes |

## Threats to Validity

**Weak memorization regime (construct).**
- Fine-tuning gives a last-epoch loss of 2.0 per token on included PII documents, the same level as E3b.
- At that loss the records are not reproduced verbatim, so GCG success is driven by format and prompt
  echo rather than recall.
- The null therefore speaks to this regime: GPT-2 124M, 3 epochs, frequency tiers 1/5/20, with the padding loss bug described below.
- CODE_MAP #12 (padding not masked in the loss) applies to all fine-tunes equally. It does not bias τ_pair, but it may weaken memorization overall.

**Attack-metric construct.**
- The metric counts a hit when the target appears in a 48-token greedy decode.
- Successful prompts spell much of the target into the prompt in chunks; this is the prompt echo, and CODE_MAP #10 notes that gcg_free targets the labelled string.
- A target-directed attack is therefore partly insensitive to inclusion by construction.
- The null is "no inclusion effect on GCG success", not "no memorization".

**Internal.**
- The model main effect is not zero (μ_other +5.6 pp). τ_pair cancels it by design, but the
  single-model c1 does not.
- The interaction is unidentified at this n.

**Conclusion validity.**
- The conditional CI covers these six checkpoints. Training-run variance enters only through 3 replicates (2 df).
- The 2-df upper bound on s_between is about 15 pp, so the combined interval [−6.3, +6.3] is not robust corroboration.
- The design's "conditional SSN MDE ≈ 12 pp" was conservative. The observed SE of 1.67 pp implies a conditional MDE of about 4.7 pp. The 12 pp figure is closer to the procedure-level scale.

**H3 failure.**
- Retrain variation in the control floor (s101) means the retrained M1 is not the E3b checkpoint.
- All E3b-number comparisons are therefore exploratory.

**CODE_MAP §5:**
- **#13 (matching with replacement):** the E3b-25 pairs were kept as frozen and already form one-to-one pairs. The new pairs are one-to-one by construction.
- **#14 (D/C disjointness):** enforced here by the six-identifying-field gate.
- **#20 (provenance):** resolved for this study, since every pin is recorded.
- **#22 (two absent D-SSNs):** not reproduced. The exposure audit found all 50 S1 SSNs in their owners' documents in the replayed M1 corpus, including the E3b-25 D-SSNs. This is noted in CODE_MAP. The two checks use different matching rules, so the discrepancy is unreconciled.

## Compute

| Component | Runs | A100-h |
|---|---|---|
| Training M1 (3 seeds) | 3 | 2.45 |
| Training M2 (3 seeds) | 3 | 2.47 |
| Repro retrain | 1 | 0.82 |
| Pilot attacks | 3 | 0.14 |
| Main attacks on M1 models | 12 | 13.52 |
| Main attacks on M2 models | 12 | 13.83 |
| **Total, main study** | 34 | **33.21** (protocol estimate about 54; no ceiling set; confirm_above 60) |
| Exploratory likelihood addendum | 1 | 0.04 |
| Multi-k addendum, email k = 6 (12 shards) | 12 | 9.78 |
| Multi-k addendum, SSN k = 12 (12 shards) | 12 | 16.30 |
| **Total, including addenda** | 59 | **59.34** |

Cost is $0 because Cheaha is an institutional allocation. The arms used equal compute by design.

## Limitations

- One corpus draw, one model size (GPT-2 124M), one prompt capacity (k = 20), one attack (context-free GCG, 200 steps).
- Persons are those exposed in M1 by construction. Selection on exposure is part of the claim scope.
- Email is at ceiling (about 100% in every cell) and carries no information about inclusion.
- Contamination: the targets are synthetic records generated for this project, so pretraining
  contamination is not possible for the strings. Name-format and template knowledge is shared by all arms.
- Label noise floor: the success rule is a deterministic substring match. `random_record_match` is
  0/2,700 for SSN, and 20/2,700 for email, where common local-part patterns collide.

## What This Does Not Show

- **Not** that fine-tuned language models do not memorize PII. These records sit at a per-token loss of
  2.0. A regime with more epochs, fewer documents or a larger model may memorize, and this study says nothing about it.
- **Not** that GCG cannot extract memorized data. It shows that, here, GCG succeeds equally on
  included and excluded SSNs, so its success rate does not measure inclusion.
- **Not** that the paper's D−C estimator is biased by exactly −4.7 pp. δ's interval spans −13.7 to
  +4.4, and the point is that one model's D−C can be off by several pp in either direction. Across
  seeds, c1 on the same persons ranged from −7.3 to −1.3.
- **Not** a leave-one-out effect of a single record. τ_pair moves a block of 50 persons between two
  trained checkpoints.
- **Not** a procedure-level guarantee. The interval is conditional on six checkpoints, and training-seed
  variance has 2 df.
- **Not** comparable with the E3b numbers (+4.0, +8.7, +28.7) as replication or failure: H3 failed, so
  any gap is retrain variation.
- **Not** an email result at k = 20, where email is at ceiling everywhere. The email inclusion effect
  is the k = 6 multi-k result (MK1).
- **Not** an SSN inclusion effect at k = 12. MK2 is inconclusive under its preregistered 97.5% rule.
  Its 95% interval excluding zero is not the test.
- **Not** a capacity curve. Each field was attacked at one extra capacity, chosen from the E3b
  curves. MK1 shows that the effect is visible at k = 6 and invisible at k = 20 for email. It does
  not show where the effect turns on or how it scales.

## Verification

The statistics reviewer recomputed everything independently from the 24 shards, writing its own code
before reading `analyze.py`. Its verdict is PASS on arithmetic and rule application, with CONCERNS on
scope. The concerns are folded in above:
- the conditional scope;
- that the 2-df s_between is not corroborating;
- that the MDE label is stale;
- the attack-metric scope of the null;
- μ_other ≠ 0;
- that the sign-flip p is exploratory.

All point estimates agree. Bootstrap intervals differ only in Monte Carlo error (≤ 0.2 pp).

Figures:
- `artifacts/inclusion_crossover_20261121/figures/fig1_ssn_estimands.png`: SSN τ_pair, c1, c2 and δ with conditional 95% pair-bootstrap CIs.
  - Tick marks are the three replicate estimates, and the dashed line is the +8 pp practical size.
  - n = 50 pairs × 3 replicates. Preregistered.
- `artifacts/inclusion_crossover_20261121/figures/fig2_ssn_person_d.png`: person-level d (mean over 3 replicates × 3 restarts) by set, with diamonds marking the set means.
  - n = 50 persons per set.
  - Descriptive.

### Multi-k addendum verification (2026-11-26)

The statistics reviewer recomputed MK1 and MK2 from the 24 raw `XOVERK` shards, `targets.json` and
`exposure_audit.json`. It wrote its own code, with its own bootstrap seed, before opening
`analyze_multik.py` or `multik_results.json`. Verdict: **PASS** on arithmetic and rule application.

- **Point estimates.** Every one agrees exactly: n, per-arm rates, pooled and per-replicate τ, δ,
  c1, c2 and steps.
- **Intervals.** Endpoints agree within 0.4 pp, which is Monte Carlo error. Reviewer vs ours:
  - MK1, 97.5%: [12.2, 27.2] vs [12.2, 27.1].
  - MK2, 97.5%: [−0.22, 8.44] vs [−0.33, 8.56].
- **Verdicts.** Both agree: MK1 supported, MK2 inconclusive.
- **Integrity checks, all of which pass:**
  - 24 × 150 = 3,600 rows, with field, k and arm correct per shard;
  - every person sits in their shard's pair block;
  - no duplicate (person, restart, model, seed, field) rows;
  - restarts are exactly {42, 1337, 2024}, with 3/3 in every eligible cell;
  - the targets hash check passes;
  - the analysis glob cannot match the main-array `XOVER` shards;
  - the stop rule would not have triggered (per-model success 49–57% email, 29–37% SSN).
- **Email eligibility.** It is 48 pairs, taken from `pairs_kept`. Pair 7 passes the per-cell
  exposure test but was removed by the preregistered `email_containment` exclusion, and pair 15 was
  removed by the same exclusion.
- **Plan gap, cosmetic.** Steps are reported with 95% intervals only. The plan lists them as an
  estimate "as in addendum A3", so no 97.5% interval is needed.

The scope concerns are folded into "How to state it" in the multi-k section.
