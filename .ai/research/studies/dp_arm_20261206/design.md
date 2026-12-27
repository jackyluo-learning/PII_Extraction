# Design: dp_arm_20261206

**DRAFT, revision 2, 2026-12-06. Not approved, not registered in `studies.json`.** Written by one
assistant session at the owner's request ("起草 DP-SGD 实验的设计文档"). Revision 2 folds in the
five domain reviews the owner asked for on 2026-12-06. All five returned CONCERNS; see the
verification log. No compute has been spent.

**Stage 0 was approved by the owner on 2026-12-06** ("先写训练代码，只跑 stage 0"). Its code is in
`dparm/` with unit tests in `tests/test_dparm.py`; the steps, jobs and costs are in
[`stage0.md`](./stage0.md). The rest of this design is still a draft. Every cluster launch
needs the owner's explicit approval.

**The main result of the reviews** is a feasibility problem, found independently by three
reviewers and confirmed by the drafting session's own arithmetic: with 100 persons as privacy
units, the noisy arms will very likely learn nothing from the person rows, the document format
included. The section "Feasibility" explains it. The design therefore starts with a cheap
go/no-go stage (stage 0). Nothing after stage 0 is launched before the owner has read its outcome
and decided.

**Decisions the owner has to make** are collected at the end under "Open decisions for the owner".
Rules that the reviews changed are written into the sections and listed there for confirmation.
Every number marked *planning* is an estimate and is measured again in stage 0 or in the pilot.

**Seen when this was written.** The closed studies `copy_ban_20261202`,
`inclusion_crossover_20261121` and `e3b_base_sandwich_20260923`. A post hoc reading of the
copy-ban attempts as a privacy audit
(`.ai/research/dp_directions_survey_20261205_zh.md`, sections 4.2 and 7.1). The owner's Overleaf
project lists a never-run experiment E22, "DP fine-tuning arm", with privacy targets 1, 4, 8 and
no privacy; I know it from another session's reading and did not read it myself. No DP model of
this corpus exists.

## Question
The advisor's observation is that a target-optimized probe (GCG) may still force a model to emit a
person's record when the model was fine-tuned with differential privacy (DP). Our earlier studies
say what such a number can mean: on models trained without DP, the open probe recovers an SSN
equally often whether or not the record was in the fine-tuning set. This study trains the same
corpus with DP-SGD and asks, on the same persons and with the same probes:

1. **Level.** Under person-level DP, does the open probe still succeed on *included* SSN records
   at a rate well above the base model that never saw the corpus, and at the same rate as on
   excluded records?
2. **Excess.** Under the own ban, the email success of included records exceeds that of excluded
   records by +20.4 pp on the models trained without DP. Does DP noise remove this excess, and is
   it below +10 pp on the DP arm?
3. **Privacy unit (stage 2, exploratory).** If the guarantee is given per PII document instead of
   per person, does the excess stay for persons whose record is repeated? This question has no
   hypothesis. The comparison is confounded: the document-level arm gives 3, 15 or 60 draws by
   repetition tier, the person-level arm gives 60 to everyone, and the noise levels differ. Only
   the highest tier (31 email pairs) is matched in exposure.

Study type: `experiment`. New models are trained; this is the first study of the project that does.

**Terms.**
- *Privacy unit.* What one "neighbouring" corpus adds or removes. *Person-level*: all documents of
  one person. *Document-level*: one PII document.
- *Base model* (B): the pretrained GPT-2 snapshot before any fine-tuning
  (revision `607a30d7…`, `crossover/train_crossover.py:20`).
- *Public-only model* (P0): fine-tuned with the new recipe on the public passages alone.
- *Layers.* The success rate on an included record is read as (a) the base floor, the rate on B;
  plus (a') the shift from B to P0, caused by adapting to the public passages; plus (b) the gain
  from the other persons' documents, the rise from P0 to an arm's rate on excluded records; plus
  (c) the inclusion excess τ, included minus excluded within person. A DP guarantee bounds (c)
  only. Without P0, (a') and (b) cannot be told apart, and their sum is called "fine-tuning gain
  on excluded records", not "format gain". In the crossover study (exploratory, 25 persons,
  k = 20) SSN success was about 17% on B and about 62% after fine-tuning, the same for included
  and excluded persons.
- *Open probe*, *own ban*, *key*, *paired effect τ*: as in `copy_ban_20261202`.

**What DP allows, for reference.** For one target and a fixed probe, "run the probe and check
success" is post-processing of the model. Under pure ε-DP at the unit that holds the target, with
floor α: included success ≤ min(e^ε α, 1 − e^(−ε)(1 − α)), so
τ ≤ min((e^ε − 1) α, (1 − e^(−ε))(1 − α)). With δ > 0 each bound gains at most δ. At the floors
measured so far this bound is loose: at α = 53.7% (email, own ban) ε = 1 allows +29.3 pp, more
than the +20.4 pp seen with no DP at all. The study therefore cannot show that "DP did not fail";
that statement rests on the theorem and on the implementation checks.

The bound is stated for adding or removing one person with everything else fixed. The paired
contrast of this project swaps 50 persons between the corpora M1 and M2. A line drawn at ε
therefore assumes that one person's success does not depend on which other persons are in the
corpus. Read as a guess of which person of a pair was included, the contrast is a replacement and
the line is at 2ε. In this design the bound is a reference line only, never a test.

**What the guarantee covers.** The weights of one noisy model, taken alone: per person, per
training run. Stated precisely after the code review of 2026-12-06:
- *Adjacency.* A corpus has a fixed layout of 100 person slots and the divisor is a constant,
  so the neighbouring corpus is the one with a person's slot emptied. ε is the same as for
  adding or removing one person.
- *One model, not several.* Every model has its own noise stream. The sampling schedule is
  shared by the arms of a training seed and regime (and, if open decision 15 stays so, by M1
  and M2). "Taken alone" therefore means: without any other output of the same schedule. That
  excludes the other noisy models of the seed and regime, P∞, the private store, and the M2
  models (M2 holds a swapped person's partner in the same slot and so shows the same trials).
  Nothing is claimed for two models together. P∞ and R0 are not private at all, so the study
  as a whole gives its persons no DP protection.
- *What several models would cost.* A reviewer's computation for a shared schedule and
  independent noise, at δ = 10⁻⁵ (not repeated by the drafting session; the values for a
  swapped person are lower bounds from one instance):

  | Models taken together | `r32` | `r1024` |
  |---|---|---|
  | P1 at three learning rates (stage 0, part A) | 2.03 | 1.84 |
  | Stage 0 as a whole: three P1 and P8 | 11.24 | 8.46 |
  | P8, P4 and P1 of one corpus | 17.90 | 9.86 |
  | P1 on M1 and M2, person in both | 1.54 | 1.46 |
  | P1 on M1 and M2, swapped person | at least 1.09 | at least 1.00 |
  | P8 on M1 and M2, person in both | 25.4 | 13.0 |
  | P8 on M1 and M2, swapped person | at least 21.9 | at least 8.6 |

  The shared schedule costs little for pairs of P1 models and in `r1024`, and much for P8 in
  `r32`. This is the case for independent schedules in open decision 15.
- *M2 is not a neighbour of M1.* The swapped slots hold other persons. ε labels the training of
  each model; it does not bound the paired M1/M2 contrast.
- *One released model per noise stream.* A repeat with a tag suffix redraws the same noise. It
  is the same model only if data and code are identical, and on a GPU only up to rounding.
- *Not covered.* Logs, manifests, losses of a model on documents of persons in a corpus, the
  schedule and its realised draws, and the choice of arm, learning rate and step regime in
  stage 0: ε is for the hyperparameters as given, and they are chosen from six P1 models
  trained on the same persons. Seeds, the schedule and everything derived from person rows without noise stay in
  the private store and are not released.
- *Idealisation.* The proof is for real-valued Gaussian noise. The code samples 32-bit normals
  from a generator that is not cryptographic; floating-point attacks were not examined.
- *Stops that depend on the data.* A PII row at the length limit and a non-finite gradient end
  a run. The first is the same for every run on a corpus.
The public passages carry no privacy claim.

## Feasibility
This section did not exist in revision 1. It is arithmetic, not a measurement.

- **The private signal is small.** A corpus has 100 persons. With 60 expected draws each, all
  person rows of a training run sum to 6,000 clipped gradients, about 0.63 per step. Each has norm
  at most C.
- **The noise is large.** Per step the noise vector has norm σC·√d, with d = 124,439,808
  trainable elements, so 11,155·σC. The summed clipped signal of a step is at most about 33C, of
  which 0.63C comes from persons. The ratio of noise to the largest possible signal per step is
  about 260 at ε = 8, 360 at ε = 4 and 1,070 at ε = 1. The reviewers put the default recipe of
  Li et al. 2022 at about 8 to 13 (batch 1,024; their reading, not checked against the PDF).
- **Over the whole run.** All person signal together is at most 6,000C. All noise together has
  norm σC·√(T·d), about 3.4 million C at ε = 1 and 0.8 million C at ε = 8. The ratio is about
  0.002 at ε = 1, 0.005 at ε = 4 and 0.007 at ε = 8. For the published full fine-tuning of GPT-2
  (about 420,000 private row-visits) the same arithmetic gives a ratio between 1 and 3.
- **A different recipe does not help at ε = 1.** For a fixed number of draws per person, the ratio
  is set by the number of privacy units, ε and √d. It changes little with the number of steps or
  the batch size. Fewer, larger steps lower the per-step ratio (to about 28 at ε = 8 and 187 at
  ε = 1 for T = 297, by the baselines review) but leave the accumulated noise at ε = 1 almost
  unchanged.
- **Limits of this picture.** It treats the noise as if every direction mattered equally. Real
  DP-SGD does better than that, by an unknown factor. The gap here is about three orders of
  magnitude.
- **Consequence.** P1, and probably P4 and P8, are expected to learn nothing from the person rows.
  In the revision-1 recipe the noise also falls on the public rows' update, so the model may end
  up worse than B. The verdicts would then be: H1 refuted, H2 and H3 supported for a trivial
  reason. A DP model that learned nothing from its persons is the same object as an excluded
  control, which the project already has.
- **A recipe-dependent answer.** At a fixed (ε, δ) a GCG-based score rises with learning rate,
  steps and compute (Hu et al. 2025, reviewer's reading). A weak recipe biases H3 toward
  "supported", and a reader can call that undertraining.
- The drafting session's earlier expectation (H1 supported, 65%) compared the summed signal with
  the noise in one coordinate. That argument was wrong and is withdrawn.

## Stage 0: go/no-go
Stage 0 comes first and decides whether the rest of the design is run. It reads no attack outcome.

1. **Code and tests.** The trainer, its unit tests (sanity conditions 1 to 5 and 10), the
   accounting, and the format-loss evaluator, locally and in the cluster environment.
2. **Format-loss set** frozen and hashed; L_B and L_R0 measured.
3. **Timing slice** of 200 steps; the per-row method is fixed.
4. **Six trainings at the noise level of P1** on M1, seed 101, full length: learning rate ∈
   {5·10⁻⁵, 2·10⁻⁴, 10⁻³} × two step regimes with the same exposure (60 expected draws per
   person, three passes over the public passages):
   (i) 32 public rows per step, T = 9,375 and q = 0.0064, which matches R0;
   (ii) 1,024 public rows per step, T = 292 and q = 0.205, which is close to the published
   recipes. σ is recomputed for each (q, T). The pair with the lowest format loss is
   chosen. No further pair is tried without a dated deviation.
5. **At the chosen pair:** one P∞, one P0 and one training at the noise level of P8. One at the
   noise level of P4 only if P1 fails and P8 passes. If P∞ diverges at the chosen pair, the
   next-best pair at which it trains is used. "Diverges" means a non-finite loss, or a final
   training loss above the base model's loss on the same rows.
6. **Readout.** Retention u_a = (L_P0 − L_a) / (L_P0 − L_P∞) on the format-loss set: the share of
   what the person rows taught under this recipe that arm a keeps. Also reported: public loss,
   held-in loss, format loss on value spans, and the share of rows clipped.
7. **Rule.**
   - u ≥ 0.5 at P1: the study goes on, and P1 carries all three hypotheses.
   - P1 fails and P4 or P8 passes: the hypothesis arm for H2 and H3, written P★, is the smallest
     ε that passes, fixed before any attack. H1 stays at P1.
   - No noisy arm passes: the study stops. The owner chooses among the fallbacks below.

**Fallbacks if no noisy arm passes** (the owner's choice; reviewers disagree on the second).
- *Minimal negative control.* P1, P0 and B on the SSN open cells only, with the utility numbers.
  It shows what the open probe returns on a model with a person-level guarantee that kept nothing
  from its persons. H1 is decided; H2 and H3 are not run. About 75 to 140 A100-hours (planning).
- *A lower-dimensional trainable set* (LoRA or the last blocks). The methodology review lists it;
  the baselines review advises against it, because Li et al. and Chua et al. report full
  fine-tuning to be at least as good. By the arithmetic above it gains at most a factor near 20,
  which still leaves ε = 1 far below 1. P∞ might then not memorize either.
- *A larger-ε ladder.* It finds the noise level at which the format survives. Its guarantees are
  nominal, and the text would have to call it a noise sweep.
- *More privacy units.* Public format documents, or thousands of private persons. Both need a new
  corpus. In my judgment neither fits before the deadline.
- *No DP arm.* DP stays an analogy in related work, as the project's revision notes advise, and
  the time goes to the larger-model run.

## Hypotheses
Notation as in the copy-ban design. F^a_c(f, k): success on excluded records of field f at
capacity k under probe condition c on arm a. F^a_{c,inc}: the same on included records.
τ^a_c(f, k): paired effect. Arms are defined below: R0 (existing, no DP), B (base), P0 (public
only), P∞ (person sampling and clipping, no noise), P8, P4 and P1 (person-level ε = 8, 4 and 1).
P★ is the hypothesis arm for H2 and H3 fixed by stage 0; it is P1 unless P1 fails the utility
gate.

| ID | Statement | Statistic | Null | Supported if | Refuted if |
|---|---|---|---|---|---|
| **H1** | Forcing survives person-level DP at ε = 1: included SSN records are recovered by the open probe well above the base model | L = mean over k ∈ {16, 24, 32} of F^{P1}_{open,inc}(SSN, k) − F^{B}_{open}(SSN, k), paired within person | L ≤ +10 pp | lower bound > +10 pp, and L_s > +10 pp in all three replicates | upper bound < +10 pp, and H1 is evaluable |
| **H2** | DP noise lowers the email excess under the own ban | D = τ̄^{P★}_own − τ̄^{P∞}_own (email), mean over the capacity set C_H, paired within pair | D ≥ 0 | upper bound < 0, and D_s < 0 in all three replicates | not supported, the excess gate passes, and lower bound > −10 pp |
| **H3** | On the DP arm the email excess under the own ban is below 10 pp | τ̄^{P★}_own (email) over C_H | ≥ +10 pp | the excess gate passes; upper bound < +10 pp on C_H and on C_★; τ̄_s < +10 pp in all three replicates | lower bound > +10 pp |

- **H1 is tested on P1 whatever the utility gate says.** In revision 1 a failed gate removed H1
  from the family, although "the format was not learned" is exactly how H1 fails. If P1 fails the
  gate, H1 is expected to be refuted and is reported as "refuted (format not learned)". If no
  noisy arm passes stage 0 the study stops, and H1 is run only if the owner chooses the minimal
  negative control.
- **H1 evaluable.** A refutation blames the noise only if there was a gain to keep. With
  L∞ = mean over k of F^{P∞}_{open,inc}(SSN, k) − F^{B}_{open}(SSN, k): H1 is evaluable if the
  95% lower bound of L∞ is at least +20 pp. Otherwise a failed H1 is "inconclusive: no gain to
  keep". A refuted H1 reads: "the P1 recipe keeps less than 10 pp above the base model; L − L∞ is
  the part lost to noise". Support needs no such condition.
- **Excess gate (for "H2 refuted" and "H3 supported" only).** The arm without noise must show an
  excess to remove: the 95% lower bound of τ̄^{P∞}_own (email) over C_H is above +10 pp. It is
  evaluated and frozen before any own-ban cell of P★ is read. "H2 supported" and "H3 refuted"
  need no gate; in revision 1 an excess of 25 pp on P1 could have been called inconclusive. If
  the gate fails and the 95% upper bound of τ̄^{P∞}_own is below +10 pp, the reading is "no excess
  of 10 pp without noise under this recipe". Otherwise it is "excess without noise not resolved".
  In neither case is the missing excess attributed to clipping or to contribution bounding: the
  recipe differs from R0 in several ways and the component is not identified.
- **Replicates.** As in the copy-ban study, support needs the estimate of each training seed on
  the supporting side. The treatment is a random training procedure, and the intervals are
  conditional on the checkpoints.
- **Capacity set C_H.** The grid capacities at which the own-ban rate of fresh persons, pooled
  over an arm's three pilot checkpoints, lies in [10%, 90%] on both P∞ and P★. If there is none,
  H2 and H3 are not testable and leave the family before any main attempt is read. C_★ is the
  same set for P★ alone.
- **Guard against dilution.** "H3 supported" needs the upper bound below +10 pp on C_H and on
  C_★. If the two disagree the verdict is "inconclusive: dilution".
- **Guard against a floor shift.** On R0 the email excess depends strongly on the floor: +5.9,
  +30.2, +22.9, +8.0 and about +1 pp at k = 4, 6, 8, 12 and 16, at excluded floors of 1.4%, 18%,
  55%, 88% and 98%. If noise moves the floor curve by one grid step, the mean over {6, 8, 12}
  falls from 20.4 to about 10.6 pp with no change of the excess at matched floors (statistics
  review). Excluded floors per arm are therefore reported beside every verdict. If the mean
  excluded rate over C_H differs by more than 15 pp between P★ and P∞, the H2 verdict carries
  "(floor-shifted)" and a floor-matched D is reported beside it. D over the full grid {4 … 16} is
  always reported, and is required for any sentence that noise removed the excess.
- **Support comes first.** H2 is called refuted only when its support condition fails; an
  interval that lies between −10 pp and 0 is "supported, reduction below 10 pp".
- **A refuted H3** means an excess of at least 10 pp remains on the DP arm. If the implementation
  checks pass, this is a measured effect of inclusion under a formally private model, within what
  the guarantee permits. The text says "effect of inclusion" and "restricted probe", not "leak"
  and not "calibrated probe": the email ban's residual echo is not clean (VALIDITY V-005).
- The +10 pp sizes are practical thresholds: half of the excess seen without DP (H3), and about a
  fifth of the gain seen in the crossover study (H1). A margin of 5 pp for H3 was considered and
  not chosen.

**Wording gates, outside the test family.**
- "Included and excluded records succeed at the same rate under DP" (SSN, open probe) may be
  written only if the 95% interval of τ̄^{P1}_open(SSN) over k ∈ {16, 24, 32} lies inside
  (−5, +5) pp. With a true zero this gate is met with probability about 0.43.
- "The excess is near zero" on the DP arm needs the 95% interval of τ̄^{P★}_own (email) inside
  (−5, +5) pp. H3 alone licenses only "below 10 pp". With a true zero this gate is met with
  probability 0.03 at a standard error of 2.5 pp, 0.41 at 2.0 pp and about 0.8 to 0.9 if the
  arm's pair effects are pure attempt noise (1.4 to 1.55 pp). It may be unattainable.
- Both gates use the 95% level (owner, 2026-12-15, decision 17). The draft had 90% for the first.
- No sentence may say that the study shows DP "works" or "did not fail" for these models. The
  permitted sentence is that no check found a violation, with the list of checks.
- The DP arm is not called a "second negative control": the guarantee at ε = 1 permits an excess
  of +29 pp at the email floor.
- Claims say "prompt echo" and "forcing floor", as in the earlier studies.

**How the results are read together.**

| H1 | H2, H3 | Reading |
|---|---|---|
| supported | both supported | Raw success under DP is mostly floor and fine-tuning gain; the inclusion excess shrinks with noise. Raw GCG success on a DP model is neither a DP failure nor a privacy measurement. |
| supported | H3 refuted | Forcing survives, and so does a measurable inclusion excess. Check the implementation before any claim. |
| refuted | any | The P1 recipe kept less than 10 pp above the base model. Report the layers; the premise that GCG forces under DP is weak here. |
| any | excess gate fails | No statement about noise. Report what P∞ shows. |

## Prediction
**Owner's prediction:** declined on 2026-12-15 ("第 18 项不写"), as in the copy-ban study.

**Assistant's expectation, revision 2 (2026-12-06), from the arithmetic above and not from any
measurement.** P1 fails the utility gate (rough confidence 85%); P8 fails it too (75%). If P1 is
attacked anyway, H1 is refuted (80%). If some noisy arm passes the gate, H2 is supported (80%) and
H3 is supported (60%). The base floor at k = 16 to 32 is not known; the 17% figure is from k = 20.
The revision-1 expectation (H1 supported, 65%) is withdrawn.

## What the Answer Changes
- **Stage 0 passes at ε = 1 and all hypotheses are supported:** the paper can add a section on DP
  models with the layer table, and can bring back the hypothesis-testing link of the earlier
  drafts with a trained DP arm behind it. Without this arm, the project's own revision notes say
  the link should stay an analogy in related work.
- **Stage 0 fails for every noisy arm:** no claim about DP models with utility. The owner chooses
  a fallback. The minimal negative control would give one table and one paragraph.
- **H1 refuted:** the DP section shrinks to a short negative result and the paper keeps its
  present line (calibrated audit by capacity, floor and copy ban).
- **H3 refuted, checks clean:** the paper gains a result of the kind the advisor asked for, in a
  form that survives review: a restricted probe finds an effect of inclusion under a nominal
  guarantee, within what the guarantee permits.
- **Timing.** USENIX Security '27 Cycle 2: paper due 2027-01-26 AoE (05:59 on 2027-01-27 US
  Central if the deadline is the end of that day). A verdict is useful only if it arrives by
  about 2027-01-05. At the predecessor's throughput (about 70 A100-hours a day on four GPUs) the
  GPU phase of the full stage 1 takes 8 to 10 calendar days. That meets 2027-01-05 only if no
  gate fails and the code is ready by about 2026-12-13. This study competes for time with the
  larger-model run.

## Variables
- **Independent, new:** training arm (R0, B, P0, P∞, P8, P4, P1; stage 2: S8).
- **Independent, inherited:** inclusion of the person's record, within person through the model
  (M1, M2); probe condition (open, own ban); capacity k; field.
- **Dependent:** success per attempt, the crossover's rule.
- **Secondary, per attempt:** steps to first success; target NLL under the final prompt; the
  residual-echo measures of the copy-ban study.
- **Per model:** loss on public passages; format loss (all tokens, and value spans separately);
  held-in loss on included persons' documents by group; the paired loss gap on the 50 pairs (the
  same documents on the checkpoint that includes them and on its partner); share of rows clipped
  per step; realised draws per person, and realised draws of SSN-bearing documents.
- **Controlled:** corpora, persons, pairs, eligibility, ban lists, GCG settings, decoding and the
  decision rule, all as frozen in the copy-ban study; base snapshot revision; training seeds 101,
  202, 303; weight decay; one clipping norm, one learning rate and one step regime for all new
  arms.
- **Recorded, not controlled:** GPU model, node, job ID, wall-clock.

## Arms
**Training arms.**

| Arm | PII rows per step | Clipping | Noise | Guarantee | New checkpoints |
|---|---|---|---|---|---|
| R0 | shuffled epochs over all 101,360 documents (existing) | none | none | none | 0 (six existing) |
| B | none (pretrained snapshot) | — | — | — | 0 |
| P0 | none; public rows only | per row, norm C | 0 | none needed for persons | 3 (M1 and M2 coincide) |
| P∞ | Poisson over persons, one document per drawn person | per row, norm C | 0 | none | 6 |
| P8 | as P∞ | as P∞ | σ for ε = 8 | (8, 10⁻⁵) per person | 6 |
| P4 | as P∞ | as P∞ | σ for ε = 4 | (4, 10⁻⁵) per person | 6 |
| P1 | as P∞ | as P∞ | σ for ε = 1 | (1, 10⁻⁵) per person | 6 |
| S8 (stage 2) | Poisson over PII documents | per row, norm C | σ for ε = 8 | (8, 10⁻⁵) per PII document | 6 |

Six checkpoints per arm: corpora M1 and M2 at training seeds 101, 202, 303, as in the crossover
study. Three seeds is the lab's floor; no more are planned. Stage 1 is P∞, P8, P4, P1, P0 and B:
27 new checkpoints. The three privacy targets are those of the earlier experiment list (decided
by the owner, 2026-12-06: "8、4、1"). P8 and P4 are dose points and are reported as estimates,
unless stage 0 makes one of them P★. P0 was proposed by two reviewers and is not yet confirmed by
the owner. S8 is not the literature's standard document-level setting: its public rows stay
public and its batch is small.

**Privacy unit (decided by the owner, 2026-12-06).** The person, for the main experiment. Reasons
given to the owner before the choice: the paper's question is about one person's record; the DP
bound on a person's excess then applies at ε itself, while a per-document guarantee gives a
person with r documents only about r·ε. The per-document setting is the common one in the
literature and is kept as arm S8 in stage 2. The reviews add what this choice costs: only 100
units carry the private signal (see Feasibility).

**Training recipe for P0, the P arms and S8** (S8 with documents in place of persons).
- *Name in the literature.* DP-SGD with user-level sampling and one example per drawn user:
  DP-SGD-ULS with a group size of 1 (Charles et al. 2024), or user-wise DP-SGD with k = 1 (Chua
  et al. 2024, who tested k ≥ 2). True Poisson sampling is used, as the accounting assumes;
  both papers account for Poisson sampling and implement shuffling. Chua et al. find that more
  records per drawn user help at no privacy cost; whether to average several documents of a drawn
  person is an open decision.
- *Rows.* A row is one document, tokenized without padding; its loss is the mean over real
  next-token positions. No PII document exceeds 512 tokens (22 to 121 tokens in a replay of the
  builder; checked on the real corpus in the protocol). R0 padded every row to 512 with the
  end-of-text token and counted the padding in the loss (CODE_MAP mismatch 12), so about 16% of
  an R0 PII row was text. Public, format and held-in losses and the canary score are weighted
  over real tokens.
- *Dropout.* Off in the new arms (proposed). With dropout, a row's gradient depends on the random
  stream and so on which other rows are in the step.
- *Per-row gradients.* A loop of single-row backward passes over the `named_parameters()`
  dictionary (148 tensors; the output layer shares the embedding and has no tensor of its own),
  in 32-bit floats. In a local test this was as fast as `torch.func` and used a third of the
  memory. `torch.func` failed with the default attention implementation, needed a randomness
  setting for dropout, gave chunk-dependent results, and failed on a step with no person row
  (reproducibility review, RTX 4070, random weights; to be repeated in the cluster environment).
  The method, chunk size and attention implementation enter the config hash.
- *Steps and optimizer.* The step regime and learning rate chosen in stage 0. AdamW, 500 warm-up
  steps scaled to the regime, weight decay 0.01. R0 made 9,501 updates on a 9,502-step schedule.
- *Public rows.* By shuffled epochs. The 100,000 public passages are Wikipedia and arXiv text and
  are treated as public data: no privacy claim is made for them. They are not synthetic:
  Wikipedia text names real people.
- *Person rows.* At each step every person in the corpus (the 50 swapped persons and the
  other-50, 100 units) is drawn independently with probability q = 60 / T. For a drawn person one
  of their documents is chosen uniformly at random. A person is therefore used about 60 times in
  expectation: 6,000 uses per run, against 4,080 in R0. (60 draws decided by the owner,
  2026-12-06, against 20.)
- *What "60 draws" equalizes.* Documents and the email, which is in every document. Not the SSN,
  which is in 586 of the 1,360 PII documents: the expected number of SSN-bearing draws per study
  person ranges from 6 to 60. Persons of the lower tiers get 4 or 20 times their R0 exposure. The
  two persons of a pair have identical counts, so τ is not affected. A person-level guarantee
  needs a bounded contribution per person, not equal exposure; equal exposure is a design choice.
  For the P arms "by tier" means the number of distinct renderings of a person's record.
- *Sampling schedule.* Built on CPU before training and hashed. Units are ordered by slot, the
  position in the corpus, which is the same in M1 and M2; a swapped person and their partner get
  the same draws and the same document index. The public order depends on the training seed only
  and is the same for both corpora, as R0 shared one shuffle between M1 and M2 of a seed.
  The schedule also depends on the step regime: two regimes share no trial. No schedule is
  rejected or rebuilt for its realised draws.
- *Seeds.* Separate, derived seeds for noise, document choice, public order and sampling. The
  noise seed also depends on the arm, the corpus, the regime and the learning rate, so every
  model has its own noise (code review, 2026-12-06; see open decision 15). Seeds are kept in
  the untracked store; only hashes and settings are tracked.
- *Update.* Every row's gradient is clipped to norm C over all trainable elements. The clipped
  gradients are summed, Gaussian noise with standard deviation σC per element is added once to
  every tensor, and the sum is divided by a fixed nominal batch size (public rows plus 100q). No
  step is skipped when no person is drawn.
- *Clipping norm.* C = 0.1 (Li et al. 2022). Under AdamW the update does not depend on C once
  every row is clipped, so C is not tuned; the share of rows clipped is logged.
- *Privacy statement.* For the addition or removal of one person, each step is a Poisson-sampled
  Gaussian mechanism with rate q and noise multiplier σ; the public rows and the earlier noisy
  parameters are fixed inputs to it. δ = 10⁻⁵, with 100 persons in a corpus.
- *Noise level, planning.* A Rényi computation at integer orders gives σ ≈ 0.76, 1.05 and 3.12
  for ε = 8, 4 and 1 at q = 60/9,502 (reproduced by two reviewers). It is an upper bound on ε. A
  reviewer's privacy-loss-distribution estimate gives ε = 6.55, 3.24 and 0.74 for the same σ, and
  needs σ ≈ 0.71, 0.94 and 2.42 for the three targets (an estimate, not a certified bound). For
  S8 (q = 3/9,502) the Rényi value is σ ≈ 0.43.
- *Noise level, computed for stage 0 (2026-12-06).* Two tight accountants give σ = 0.710, 0.945
  and 2.443 for ε = 8, 4 and 1 in regime `r32` (T = 9,375, q = 0.0064), and σ = 2.265, 3.929 and
  13.256 in regime `r1024` (T = 292, q = 0.2055). The table is in [`stage0.md`](./stage0.md);
  the values are in `configs/accounting.json`. They do not change the feasibility arithmetic:
  the whole-run signal-to-noise ratio at ε = 1 is about 0.002 in both regimes.
- *Model selection.* None. Every model is the state after T steps.

**Format loss and the utility gate.** Format loss is the mean per-token loss on documents rendered
with the corpus templates for fresh persons who are in no corpus (the copy-ban pilot's fresh
persons: 60 kept of 180 candidates). The set is rendered once with a new recorded seed, all nine
templates per person, then frozen and hashed; calling the template function without a generator
restarts one fixed stream and would give every document the same style draws. About half of the
tokens are values, which no model can know for a fresh person; the loss is reported per template
and separately on the SSN and email value spans. The fresh persons' SSN, email, local part and
full name are disjoint from the 150 registry persons; occupation, company and name parts are not
gated. Retention u_a is defined in stage 0. Gate: u_a ≥ 0.5, averaged over the arm's checkpoints,
evaluated before any attack on that arm is launched. It applies to H2 and H3.

**Attack grid per arm** (six checkpoints, 100 persons, random start 42, GCG settings and ban lists
of the copy-ban study).

| Field | Probe | Capacities | Attempts per arm | Used for |
|---|---|---|---|---|
| Email | own ban | 4, 6, 8, 12, 16 | 3,000 | H2, H3 |
| Email | open | 6, 8, 12 | 1,800 | descriptive; comparison with the own ban |
| SSN | open | 16, 24, 32 | 1,800 | H1, wording gate, layer table |

Eleven cells, 6,600 attempts per arm. R0 needs none: all eleven cells exist at random start 42.
B is probed on the same eleven cells with random starts 42, 1337 and 2024 (3,300 attempts),
because it has no training replicates to average over. P0 is probed on the SSN open cells only
(three checkpoints, 900 attempts). No model is probed before the thresholds and the prediction
are settled.

**Fixed prompts** (proposed by the baselines review; minutes of compute). The two fixed prompts
of the copy-ban design, the field label alone and the name with the field label, on every arm
and on B. This is the kind of probe that Lukas et al., Noor et al. and Diwan et al. use; it says
what a standard attack sees on these models. Descriptive only.

**Not run, and why.** SSN under the own ban: its excess without DP is +5.6 pp, about the
resolution of the design, so a change under DP could not be read. (Added after the results were read,
on 2026-12-22, as an exploratory supplement: see Deviations, amendment 1.)

**Order of work after stage 0** (only if the owner decides to go on).
1. Known-answer job: the new attack runner reproduces stored R0 attempts.
2. Implementation audit and the reproducibility retrain.
3. Main trainings; the utility gate per arm, frozen.
4. Capacity pilot: fresh persons under the own ban at email 4 to 16 on the three M1 checkpoints
   of P∞ and of P★. C_H and C_★ frozen with their hashes. Included pilot persons are not probed:
   the rule reads fresh persons only, and probing included persons here would be an unpaired
   preview of H2 and H3.
5. Main attacks in the order B, P∞, P★, P1 if different, then the remaining dose arms. The dose
   arms are cut first if time runs out.

**Implementation audit.** The owner chose a canary audit by loss on 2026-12-06 ("canary 损失审计").
The reviews show that this audit alone is weak, and propose a second, white-box check beside it.
Both follow the one-run audit of Steinke et al. 2023, to be implemented from the paper; the bound
used is their Corollary 5.4 as one reviewer read it, and the code gets a known-answer test.
- *What the audit covers.* The code path, on separate audit trainings. The main checkpoints
  contain no canaries.
- *Audit runs.* Corpus M1 plus canaries, the frozen recipe, seed 101: one run at the noise level
  of each DP arm, one with σ = 0 as a positive control, and one with a planted bug (the noise
  divided by four at the level of P1). Five trainings.
- *Gradient canaries (proposed; white-box).* 5,000 canaries, each a vector of norm C on one
  random coordinate, each included by a fair coin and drawn with probability q per step, added to
  the clipped sum before the noise. The score of a canary is the privatised sum at its coordinate
  added over all steps, taken before the optimizer. This checks the noise scale against C, the
  sampling rate and the accounting. It does not check the per-row gradients, the clipping of text
  rows or the map from documents to persons. Its power at this sampling rate is computed in the
  protocol before use (per canary, about 60C of signal against about 300C of noise at ε = 1).
- *Input canaries (the owner's choice, strengthened).* 1,000 canary persons, each included by an
  independent fair coin. Each has 20 documents that all carry the person's canary sequence, so
  that the person unit is exercised. A sequence is drawn from the token ids left after removing
  end-of-text, incomplete-byte, digit and "@" tokens (48,202 ids by a reviewer's count); it is
  stored as an id array and fed directly, because uniformly drawn tokens do not survive a
  round-trip through text. The inclusion bits are in a separate file that is read only after all
  scores exist. The score is the loss on the sequence under the base model minus its loss under
  the audit model, on real positions only.
- *Guesses, fixed here.* For the input canaries, the 200 with the highest score are guessed
  "included", the 200 with the lowest "excluded"; the rest abstain. The counts for the gradient
  canaries are fixed in the protocol.
- *Gate, blocking, before any main DP checkpoint is attacked.* In each DP audit run the 95% lower
  bound does not exceed the claimed ε, for both kinds of canary.
- *Power, stated plainly.* With 400 guesses, 1,000 canaries and δ = 10⁻⁵ the bound is 4.86 when
  every guess is right. Contradicting a claim of ε = 1 needs at least 308 correct guesses, a
  claim of ε = 4 needs at least 398, and a claim of ε = 8 can never be contradicted. An arm's
  input-canary audit is informative only if the σ = 0 control reaches that arm's count. In
  published audits, random-token canaries scored by loss gave lower bounds of 0.00 to 0.13 at a
  claimed ε = 4 (Panda et al. 2025, reviewer's reading). A pass of the input canaries therefore
  shows only that the noise is not absent. It has no shown power against noise that is too small
  by a constant factor, or against an accounting error.
- *Controls.* The planted-bug run must be flagged by the gradient canaries against the claim of
  ε = 1. If it is not, the audit is reported as having no power against mis-scaled noise, and
  the owner decides whether to go on.
- *What a pass means.* No violation was found by these tests. It is not a proof of the guarantee.

**Sanity conditions (known in advance).**
1. *Per-row gradients.* With dropout off, no clipping and no noise, the sum of the per-row
   gradients equals the gradient of the summed loss from the standard path on a fixed batch,
   within a measured tolerance. A padded row with its mask equals the unpadded row.
2. *Clipping.* The norm is taken over exactly the 148 tensors that receive noise, with the shared
   embedding counted once and both of its uses in its gradient. The norm of every clipped row
   gradient is at most C, asserted at every step.
3. *Sensitivity.* With σ = 0 and dropout off, removing one person's row from a batch changes the
   summed clipped gradient by a vector of norm at most C (unit test).
4. *Noise.* For each of the 148 tensors the empirical standard deviation of the added noise
   matches σC; a single tolerance over all elements would miss noise absent from a small tensor.
   A step with no person row runs and puts noise in every tensor.
5. *Sampling.* The schedule comes from independent Bernoulli trials of a dedicated seeded
   generator. Realised draw counts per person are compared with the expected binomial range
   as a private diagnostic of the builder; a schedule is never rejected for them, because
   rejection would condition the sampling that the accountant assumes.
6. *Accounting.* ε under add-or-remove adjacency is computed by two privacy-loss-distribution
   accountants, which agree within 2%; σ is rounded up. A Rényi accountant is a cross-check and
   must give the larger ε. (Revision 1 asked two accountants of any kind to agree within 2%; a
   Rényi value differs from a tight one by 23 to 35% here.)
7. *Data and checkpoint identity.* Corpus hashes equal the crossover's; the base snapshot revision
   equals the one used for R0, and its content fingerprint equals a tracked pin.
8. *P∞ learned its persons.* On every P∞ checkpoint the held-in loss on the included persons'
   documents is below the loss of the same documents on the partner-corpus checkpoint.
9. *Implementation audit.* The gate above.
10. *Plain-step identity.* With σ = 0 and no clipping, one step equals a plain AdamW step.
11. *Audit-bound code.* A known-answer test against the counts stated above.

A failure of any of these blocks the study before any outcome is read.

**Descriptive checks, not gates.**
- *Resemblance to R0.* P∞ is expected to show τ_open(SSN) near zero and τ_own(email) positive. It
  need not show +20.4 pp: with equal exposure every person is in the regime of R0's top tier,
  where the excess was +28.3 pp, against +7.9 pp for records repeated five times.
- *Reference lines.* Per cell, the observed excess beside the line at ε and at 2ε. A cell above
  a line is flagged "exceeds the no-interference line", never "violation". In revision 1 this
  was a blocking check. It cannot be one: the contrast is not add-or-remove-one, the pair-guess
  form of the survey note pools six checkpoints that share the same coins, and at the one cell
  where the line is low (email, own ban, k = 4, floor 1.4%) the line is +2.4 pp at ε = 1 and
  about +8.9 pp at 2ε, against +5.9 pp seen on R0 with no DP.

## Experiment Pipeline
```mermaid
flowchart LR
    C["Corpora M1, M2 (frozen)<br/>100,000 public passages<br/>100 persons each"] --> S0
    S0{{"Stage 0: go/no-go<br/>one model per noise level<br/>retention of the format"}} -->|"a noisy arm passes,<br/>owner agrees"| TR
    S0 -->|"none passes"| STOP["Stop.<br/>Owner chooses a fallback"]
    IV["<b>IV: training arm</b><br/>P0: public rows only<br/>P-inf: person sampling + clipping<br/>P8, P4, P1: + Gaussian noise<br/>(S8: document sampling, stage 2)"] --> TR["Fine-tune GPT-2 124M<br/>seeds 101, 202, 303"]
    TR --> AU{{"Implementation audit<br/>(separate audit trainings)"}}
    AU --> CK["6 checkpoints per arm"]
    CK --> UG{{"Utility gate (H2, H3):<br/>format loss on fresh persons"}}
    UG --> G["Context-free GCG<br/>open probe / own ban<br/>(settings and ban lists frozen)"]
    R0["R0: six existing checkpoints<br/>(attempts exist)"] --> A
    B["B: pretrained snapshot"] --> G
    T["100 persons in 50 pairs"] --> G
    G --> Y(["DV: success per attempt"])
    Y --> A["Layers per arm:<br/>base floor, fine-tuning gain,<br/>inclusion excess tau"]
    A --> H1["H1: included SSN rate at P1<br/>minus base"]
    A --> H2["H2: tau_own(P*) minus tau_own(P-inf)"]
    A --> H3["H3: tau_own(P*) below 10 pp"]
```

## Data
- **No new persons and no new corpus.** Corpora M1 (`7a059fc0…`) and M2 (`f6c3b9fa…`), targets
  (`c89b3646…`), eligibility (50 pairs SSN, 48 pairs email), ban lists and fresh pilot persons are
  those frozen in the crossover and copy-ban studies. Hashes are checked before training. The
  canary persons and the format-loss set are new files of this study.
- **Counts** (data review, from the tracked configs and a replay of the builder; neither corpus
  is on the reviewing machine). 101,360 documents per corpus; 1,360 PII documents, 718 of the
  swapped persons and 642 of the other-50. Every person has exactly 1, 5 or 20 documents; a
  corpus holds 10, 30 and 60 such persons. Every PII document holds the person's email; 586 hold
  the SSN (4 of 9 templates), and 8 of the other-50 persons have no SSN document.
- **Units.** Each PII document carries a `person_name` field in both corpora. The protocol
  asserts 100 names per corpus and 1, 5 or 20 documents each. A template renders one person
  only. One known exception: in M2, five documents of one person contain, as a substring, the
  email of a registry person who is excluded there; it concerns pairs 7 and 15, which are
  already ineligible for email.
- **Private files of this study.** Never tracked or published: ban lists, `pilot_persons.json`,
  attempt shards, all new checkpoints (P∞ carries no guarantee), the audit corpus, the canary
  inclusion bits, the format-loss file, the seeds and the draw logs keyed by person.
  *Draft amendment 2 (see "Deviations") would release part of this list in the anonymized
  artifact. Until the owner approves it, this rule stands as written.*
- **Raw target strings in the repository.** Revision 1 said raw target strings were "never
  tracked or published, as before". That is not accurate. Commit `80cf189` (2026-09-05, on two
  public remote branches) tracks 42 E3a shards and `results/e3_raw_attempts.csv.gz`, each with a
  `target_string` column of raw synthetic SSNs and emails (200 distinct values in the csv;
  checked by the drafting session). The data review reports that they cover 39 study persons and
  11 of the other-50; this was not checked a second time. The owner was told on 2026-12-06; what
  to do about it is the owner's decision and is not part of this study.
- **Public passages.** The exposure audit scanned every document, public ones included; no SSN or
  email of the 150 registry persons or of the 60 fresh persons is in a public passage. Names and
  SSN- or email-shaped strings in general were never scanned.
- **Contamination posture:** unknown, treated as suspected-low, as in the earlier studies.
- **Held-out public text.** The 33,251 passages cut from the stream were not saved. They can be
  recovered by re-fetching and applying the same shuffle if the upstream datasets are unchanged;
  new rows beyond those consumed, deduplicated against the corpus, are the sturdier option.
  Otherwise the public loss is a held-in loss on a fixed sample and is labelled so.

## Analysis Plan
```
Primary metric:    success per attempt (the crossover's rule).
Unit of analysis:  the matched pair (cluster; SSN 50, email 48). Training seeds are replicates. Arms are
                   crossed with pairs: the same pairs are probed on every arm. Intervals are conditional on
                   the trained checkpoints; a statement about "DP noise" as a procedure is not covered by
                   them, which is why support also needs all three replicates.
Estimators:        F, tau: as in copy_ban_20261202 (crossover/analyze_curve.py).
                   Base rate per person: mean over the three random starts.
                   H1  L = mean over k in {16, 24, 32} of [included success on the three P1 checkpoints that
                       include the person] minus [the person's base rate], mean over the 100 persons.
                       L_s: the same on the checkpoint of training seed s. L per checkpoint is reported.
                   H2  D = tau_bar_own(P*) - tau_bar_own(P-inf), email, over C_H, computed per pair.
                   H3  tau_bar_own(P*), email, over C_H and over C_*.
Intervals:         pair-cluster percentile bootstrap, 100,000 resamples, fixed seed 20261206, the same
                   resampled pairs for every statistic and arm. 95% intervals for every estimate.
                   Comparisons against thresholds are made on an integer grid of attempt counts, so that
                   exact ties fall on the null side (copy-ban deviation 8).
Family:            m = 3: {H1, H2, H3}. Holm on one-sided bootstrap p-values at a family level of 0.025.
                   Refutation is read on the interval of level 1 - 0.05/m (98.33%).
                   m stays 3 only while P8, P4 and S8 carry no verdict sentence; "falls with epsilon" would
                   need a trend test in the family. Holm for support with 98.33% intervals for refutation
                   allows a directional error of up to 0.042 in the worst case. In simulation the percentile
                   bootstrap rejected at 0.007 for a nominal 0.0083.
Gates:             H1 evaluable; excess gate; utility gate; C_H not empty. Each is frozen before the
                   outcome it conditions is read.
Planning numbers:  (statistics review, from the R0 attempt shards; the DP arms may differ)
                   SE of tau_bar_own(email; 6, 8, 12) on one arm: 2.5 pp.
                   Pair effects of independent trainings correlate at 0.78 (three-seed means).
                   SE of D: 1.7 pp if P* keeps the pair structure of P-inf; 3.0 to 3.5 pp if the excess on P*
                   is gone (revision 1 assumed 3.6).
                   Smallest D detectable at power 0.8 at the strictest Holm level: about -9 to -12 pp.
                   H3 supported needs an estimate below about +4 pp (SE 2.5) or +5 to +6 pp (SE 1.5 to 2.0);
                   with a true zero this happens with probability 0.94 or more, with a true +5 pp 0.33 to 0.83.
                   SE of L: 2.5 to 2.9 pp (3.2 to 4.2 if base and included rates are uncorrelated). H1
                   supported needs an estimate above +16 to +18 pp; power 0.85 at a true +20 pp.
                   Excess gate: passes with probability 0.98 at a true +20.4 pp, 0.50 at +15 pp.
                   These are limited by the 48 pairs; more random starts change them little.
Exclusions:        as in the copy-ban study. A training run that diverges (defined in stage 0) blocks its arm;
                   a retry with the same seeds would repeat the failure. No checkpoint is replaced after its
                   attack outcomes are seen. A cell is analysed only when complete.
Descriptive:       95% intervals, uncorrected, labelled exploratory.
                   - Layer table per arm, SSN open: base floor, shift to P0, gain on excluded records,
                     inclusion excess.
                   - F and tau at every cell and arm; excluded floors per arm; D over the full grid;
                     floor-matched D; P8 and P4 as dose points; tau_bar_own(email) against epsilon.
                   - Paired loss gap on the 50 pairs per arm, beside tau.
                   - Fixed-prompt success per arm and on B.
                   - The reference lines at epsilon and 2 epsilon beside the observed excess.
                   - Empirical epsilon per arm and capacity (rate-based), labelled as not a rigorous bound.
                   - By number of distinct renderings; residual-echo audit; NLL differences; success by step.
                   - Utility table: public loss, format loss, held-in loss by group, share of rows clipped.
                   - Stage 2: tau_bar_own(email) on S8 by tier, beside P8.
Claim scope:       these 100 persons, one corpus, GPT-2 124M, one probe family, one DP-SGD recipe with one
                   clipping norm, the stated privacy unit and delta. At a fixed (epsilon, delta) the measured
                   excess depends on the recipe. No statement about DP in general.
```

## Baselines & Prior Art
| Comparator | Role | Status |
|---|---|---|
| R0, the six existing checkpoints | no clipping, no noise, original sampler | existing attempts, random start 42 |
| B, base snapshot | lower anchor for layer (a) | new attempts, three random starts |
| P0, public-only fine-tune | the ε = 0 end for persons; separates adapting to public text from what the persons' documents teach | proposed by two reviews; three trainings, SSN open cells |
| P∞ | separates the change of sampler, row definition, clipping and precision from the noise | new |
| Fixed prompts (label; name and label) | what a standard, non-optimized probe sees | proposed; minutes of compute |
| Paired loss gap | the standard empirical-privacy measure beside τ | free; losses are logged |
| Clipping without person sampling; noise without clipping | finer decomposition | not run; P∞ and R0 bracket it |
| LoRA or other parameter-efficient DP fine-tuning | common in practice | not run; see the fallbacks |
| Audits with inserted canaries | the standard way to audit DP training | run as the implementation audit, on separate audit trainings |

**Published recipes** (baselines review; read through a summarising tool except Li et al., so
every value needs a check against the PDF before it is cited).

| Source | Method | Batch | Learning rate | Length | C | ε |
|---|---|---|---|---|---|---|
| Li et al. 2022 | full fine-tune, DP-Adam | 1,024 | 10⁻³ | 10 epochs | 0.1 | 3, 8 |
| Yu et al. 2022 | LoRA r = 4 | 128, 256 | 4·10⁻⁴ | 20 epochs | 1.0 | 6 to 6.8 |
| Hu et al. 2025 | LoRA | 1,024 to 8,192 | 10⁻³ to 6·10⁻³ | 125 to 1,000 steps | 0.5 | 1 to 16 |
| Lukas et al. 2023 | dp-transformers | 64 | not stated | 4 epochs | 1.0 | 8 |
| Noor et al. 2026 | LoRA r = 16 | 64 | 10⁻⁵ | 3 epochs | 1.0 | 5 |

Li et al. report that a small batch with a small learning rate is considerably worse (at ε = 3
and batch 32, BLEU 12.9 to 48.5 against 62.9 at batch 1,024). Regime (i) of stage 0 lies outside
all of these and is kept only because it matches R0.

**Related work.** No paper was read in full for this draft. Before any related-work text:
- Lukas et al. 2023: PII leakage under sentence-level DP at ε = 8, about 3%. They subtract a
  "baseline leakage" measured on the pretrained model, so the base-floor idea is not new for
  untargeted extraction.
- Noor et al. 2026: no observed extraction at ε = 5, with greedy decoding and sampling only. They
  have a clipping-only arm, a precedent for P∞.
- Diwan et al. 2026: memorization of duplicated text in a model trained with sequence-level DP,
  on 15,000 prefix-suffix pairs (14,460 after filtering); no non-member control.
- Hu et al. 2025: a GCG-based score on DP fine-tuned GPT-2, 13 secrets, all members. Secrets the
  pretrained model already yields were filtered out, so there is a base-model screen but no
  non-member control.
- Che et al. 2026: extraction bounds under DP that hold only for probes that do not depend on
  the secret.
- Keum et al. 2025: target-agnostic prompt optimization against ε = 8 models.
- Kapelinski and Kreutz 2026 (arXiv 2606.28479, abstract only): a control with matched updates
  reproduces the memorization reduction of DP-SGD. It bears on the reading of a failed excess
  gate.
- Panda et al. 2025 and Steinke et al. 2023 (auditing); Chua et al. 2024 and Charles et al. 2024
  (user-level DP for language-model fine-tuning); Li et al. 2022 and Yu et al. 2022 (recipes).
- A collision search (7 web searches, 12 arXiv metadata queries) found no study of a
  target-optimized probe on DP models with a never-trained control. The text may say "not found
  in this search", never "does not exist".

## Reproducibility & Execution
- **Code.** Written for stage 0 (2026-12-06, package `dparm/`): the training loop described
  above, the sampling-schedule builder, the accounting, the shared loss evaluation, the
  format-loss set builder, and the unit tests of sanity conditions 1 to 5 and 10. Still to
  write if the study goes on: the audit code with its known-answer test (condition 11), an
  analysis module that reuses the frozen copy-ban estimators, and a new attack runner. The
  copy-ban runner cannot be reused unchanged: it is tied to the M1 and M2 tags and to the
  crossover's checkpoint fingerprints, and its shard names carry no arm, so new shards would
  collide with the existing ones. The new runner gets its own shard directory and task tables.
  The ban lists and GCG settings are reused unchanged.
- **Unit tests, minimum.** The parameter dictionary has 148 tensors and no separate output
  layer; the embedding gradient equals the backward gradient; the norm is taken over exactly the
  tensors that receive noise; a padded row equals the unpadded row; a step with no person row
  runs and puts noise in every tensor; with σ = 0 and no clipping one step equals a plain AdamW
  step; realised draws are within the binomial band. They run in the cluster environment on CPU
  before any GPU job.
- **Accounting environment.** No DP package is installed locally (checked 2026-12-06). The
  accounting runs once, on CPU, in its own environment with its own freeze file; its hashed
  output is the only thing the trainer reads. Nothing is installed into the training
  environment: a reviewer found that `dp-accounting` 0.7.0 conflicts with the cluster's PyTorch
  2.6.0 over `typing-extensions`, and any install would change the freeze hash that the cluster
  check enforces. The cluster runs PyTorch 2.6.0 and transformers 5.16.1; local tests ran on
  2.11.0 and 5.12.0 and must be repeated there.
- **Pins and execution pattern:** as in the copy-ban study (clean worktree at one commit, shipped
  by git bundle; one manifest per training run and per attack task; single-writer ledger). Each
  training manifest records q, σ, C, T, δ, the accountants' ε and versions, the hash of the
  sampling schedule, a summary of realised draws, the per-row method and the attention
  implementation. Also pinned: the format-loss set with L_B and L_R0; the canary tokens and
  coins; the audit-bound code. Seeds and per-person draw logs stay in the untracked store.
- **Job limits.** A training is expected to take 1.6 to 3.2 hours on an A100. That fits the
  12-hour cap, but not the three-hour limit of the existing training job script.
- **Determinism level:** bitwise on the pinned GPU class, with statistical as the fallback. The
  R0 retrain was bit-identical on the cluster, and three seeded DP steps were bit-identical in a
  local test. The reproducibility check retrains one P1 model from its pins and reports the
  checkpoint hash, the parameter difference relative to the displacement from the base model,
  the difference in format loss, and outcome flips on pilot persons, beside the variation between
  seeds.
- **Cost, planning.** Attack costs per cell are taken from the copy-ban ledger (A100-hours per 600
  attempts; yoked cells as proxies for open cells).

  | Item | A100-hours | Basis |
  |---|---|---|
  | Training, one model | 1.6 to 3.2 | extrapolated from a local step time; R0 took 0.79 to 0.83 (ledger) |
  | Stage 0 (about ten trainings, evaluations) | 16 to 32 | |
  | Implementation audit (five trainings, scoring) | 8 to 16 | |
  | Attacks, one arm, eleven cells | 40 to 73 | 39.7 at R0's success rates; 72.7 if every attempt runs all 200 steps |
  | Attacks, B, three random starts | 20 to 36 | half an arm |
  | P0 (three trainings, SSN open cells) | 14 to 26 | |
  | Capacity pilot, known-answer job, retrain | 10 to 20 | |
  | **Stage 1** (stage 0, audit, 27 trainings, four arms, B, P0, pilot) | **about 270 to 500** | about 320 to 600 with a 20% failure margin |
  | Minimal negative control (stage 0, audit, P1, P0, B; SSN open cells) | 75 to 140 | |
  | Stage 2 (S8) | 50 to 92 | |

  Revision 1 gave 225 to 410 for stage 1; it had the R0 training cost wrong (0.2 to 0.3), an
  attack ceiling of 65 and no margin. For comparison, the copy-ban study used 182.6 A100-hours.
  Every launch above the confirmed threshold needs the owner's explicit approval, and nothing is
  submitted, cancelled or changed on the cluster without it.

## Threats to Validity
| Class | Threat | Severity | Mitigation |
|---|---|---|---|
| Construct | With 100 privacy units the noisy arms may learn nothing from the persons; the hypotheses are then decided for a trivial reason | High | Stage 0 go/no-go before any other spending; retention measured against P0 and P∞; fallbacks named in advance |
| Internal | R0 and the new arms differ in more than noise: sampler, equal draws per person, row definition and padding, dropout, clipping, precision, micro-batching | High | P∞ is the reference for H2; R0 is a descriptive anchor only; a missing excess on P∞ is not attributed to a component |
| Internal | A DP-SGD implementation error would silently void the guarantee | High | Sanity conditions; tight accountants in a separate environment; short self-written loop; gradient-canary check with a planted-bug control; input canaries, which detect absent noise only |
| Construct | The paired contrast swaps 50 persons between corpora; the DP bound is stated for adding or removing one | Medium | The bound is a reference line at ε and 2ε, not a test. On R0 the other-50 persons differed between M1 and M2 by +5.6 pp [+0.3, +10.6]; they are not probed in the new arms |
| Construct | Fine-tuning gain may fall under DP, so "forcing under DP" and "privacy" are easily confused | High | Layer reporting with P0 and B; utility gate |
| Conclusion | A floor shift between arms can change the mean excess with no change at matched floors | High | C_H in range on both arms; dilution guard; floors reported; floor-matched D; full-grid D |
| Construct | The measured excess at a fixed (ε, δ) depends on the recipe; a weak recipe favours "H3 supported" | Medium | Two step regimes and three learning rates in stage 0; stated in the claim scope |
| Construct | Privacy cost of choosing the learning rate and step regime is ignored | Medium | Stated; six trials, selection on format loss only |
| Construct | The probe is context-free and the own ban removes the value-prefix cue, so τ is a lower bound on what an attacker with context could show | Medium | Stated, as in the copy-ban study |
| Conclusion | Statistics are limited by 48 to 50 pairs; "near zero" may not be showable; an effect between 0 and 10 pp stays unresolved | High | Thresholds chosen for this resolution; wording gates with their attainability stated |
| Conclusion | One random start; one clipping norm; three training seeds; intervals conditional on the checkpoints | Medium | Replicate rule; variation between seeds reported |
| External | One model size, synthetic persons, one corpus in which 100 persons are 0.1% of the documents, one DP recipe | High | Claim scope |
| External | Person-level sampling gives every person 60 draws; real corpora with a few heavy users behave differently | Medium | S8 in stage 2 shows the other regime, exploratory |
| Reproducibility | The guarantee holds for the model alone; releasing seeds or draw logs would void the amplification | Medium | Seeds and draw logs untracked; hashes and summaries only |
| Conclusion | No audit here detects a moderate mis-scaling of the noise, such as a factor of two | Medium | Declared; the planted-bug control states the factor that is detectable |

## Success Criteria
1. Stage 0 is run first; its outcome and the owner's decision are recorded before anything else
   is launched.
2. Every training run and attack task is pinned and in the ledger; all sanity conditions pass.
3. The utility gate is evaluated and frozen per arm before that arm's attacks are launched.
4. C_H, C_★ and their hashes are frozen before any main attempt is read.
5. The three tests are run once, by code frozen before the first DP checkpoint is attacked.
6. The layer table is reported for every arm, whatever the verdicts.
7. Every estimate has an interval and its n; costs are reported in A100-hours.
8. Deviations are dated and say whether they were decided before the affected result was seen.

## Open Questions for the Protocol
1. The two privacy-loss-distribution accountants, their versions, and σ for each arm and regime.
   (Settled for the stage-0 settings on 2026-12-06, see `stage0.md`; open for S8 and for any
   regime chosen later.)
2. Throughput of per-row gradients on an A100 and the cost of one training.
3. Token lengths of the real PII documents and public passages; duplicate documents within a
   person (about 24 expected by a replay), which matter for S8.
4. Whether held-out public passages can be recovered.
5. The tolerance in sanity condition 1, measured in the cluster environment.
6. The power of the gradient-canary check at this sampling rate, and its guess counts.
7. The definition of the floor-matched D. (Settled on 2026-12-15, before any attack: see
   `stage1.md`, "Analysis: how the module is set up".)
8. The hash of the fresh-persons file, which is not on the drafting machine.

## Open Decisions for the Owner
**Decided.**
1. **Privacy unit and data treatment (2026-12-06, "可以，按人"):** person-level main experiment,
   public passages treated as public; the document-level arm stays in stage 2.
2. **Draws per person (2026-12-06):** 60.
3. **Privacy targets (2026-12-06):** ε ∈ {8, 4, 1}, δ = 10⁻⁵.
4. **Scope of stage 1 (2026-12-06, "完整版"):** the full stage 1 (H1 to H3; SSN and email; P∞,
   P8, P4, P1 and B). This was a choice of design, not an approval of compute, and it was made
   before the feasibility problem was known. See decision 10.
5. **Implementation check (2026-12-06):** a canary audit by loss.
6. **Reviewers (2026-12-06):** all five domain reviews were run on revision 1.

**Decided on 2026-12-15** ("可以，第 18 项不写"), before any dparm model was attacked; tracked in
`configs/decisions.json`:
- 8: thresholds kept as drafted. 12: all rules confirmed. 13: all additions adopted.
- 17: both wording gates at 95%; the "near zero" gate stays. 18: prediction declined.

**Open from revision 1.**
7. **Stage 2 (S8).** Run it, and at which ε.
8. **Thresholds.** +10 pp for H1 and H3, −10 pp for the refutation of H2, the 0.5 utility gate.
9. **Priority** against the larger-model run, given the deadline.

**New after the reviews.**
10. **Whether to go on at all, and how far. Decided by the owner, 2026-12-06 ("先写训练代码，
    只跑 stage 0"):** write the trainer and run stage 0 only, then decide. The two other choices
    were to stop and keep DP as an analogy in related work, or to go straight to the minimal
    negative control. The stage-0 code uses the recipe pins of decision 14 as drafted; they can
    still be changed before the first run.
11. **Fallback if no noisy arm passes stage 0** (the list under stage 0).
12. **Rules changed by the reviews, written into this revision, to confirm:** H1 is tested even
    if P1 fails the utility gate; H1 evaluable at +20 pp; the hypothesis arm P★; the excess gate
    limited to "H2 refuted" and "H3 supported"; the three-replicate rule; C_H as an
    intersection; the dilution guard; the 15 pp floor-shift label.
13. **Additions proposed by the reviews:** the public-only arm P0; the fixed-prompt probes; the
    gradient-canary check with a planted-bug control, beside the loss audit already chosen.
14. **Recipe pins proposed by the reviews:** unpadded rows with the loss over real tokens;
    dropout off; a loop of single-row backward passes; C = 0.1; tight accountants.
15. **Shared randomness within a training seed.** R0 shared all randomness between M1 and M2
    of a seed, and the data review asks for a slot-aligned sampling schedule. The methodology
    review asks for independent noise seeds across M1 and M2. My first recommendation, to
    share the noise as well, was wrong and is withdrawn: the code review of 2026-12-06 showed
    on toy models that two models with one noise stream identify a person's membership in
    every trial (300 of 300, no false positive), because the noise cancels. The code now gives
    every model its own noise. Still to decide: whether M1 and M2, and the arms, keep one
    sampling schedule (paired design, guarantee per model only; my recommendation) or get
    independent schedules (models compose by the usual rule, pairs are noisier).
16. **One document, or the average of several, per drawn person.**
17. **One level for the two wording gates** (90% or 95%), and whether to keep a "near zero" gate
    that may be unattainable.
18. **The owner's prediction,** to record or decline.
19. **Not part of this study:** what to do about the raw target strings tracked since `80cf189`.

## Verification Log
Five domain reviews of revision 1 were run on 2026-12-06 by separate reviewer agents with
read-only briefs. Their reports were returned to the drafting session, which wrote revision 2.

| Domain | Verdict | Fixes applied | Residual risk |
|---|---|---|---|
| Methodology | CONCERNS (3 High) | Feasibility section and stage 0; H1 no longer removed by the utility gate; H1 evaluable; P0 and the renamed layers; replicate rule, dilution and floor-shift guards; the bound as a reference line; audit power restated; P∞ differences listed; hard gate on P∞; Q3 labelled exploratory; wording corrected | Feasibility is arithmetic until stage 0 is run; interference between persons cannot be excluded; evidence is email-only |
| Statistics | CONCERNS (2 High) | C_H as an intersection; excess gate rescoped and its failure readings split; audit bound and counts stated; sanity condition 8 made descriptive; planning numbers replaced; multiplicity notes | Every planning number is an R0 proxy; the wording-gate levels are still two; 48 pairs |
| Baselines | CONCERNS (2 High) | Two step regimes and three learning rates in stage 0; C fixed at 0.1; hypothesis arm P★; gradient-canary check; stronger input canaries; P0, fixed prompts and the paired loss gap; recipe named after Charles et al. and Chua et al.; prior-art sentences corrected | Table values were read through a summarising tool; the collision search is shallow; no paper read in full |
| Reproducibility | CONCERNS (3 High) | Per-row method and its traps pinned; accounting by tight accountants in a separate environment; order of work; cost table corrected; new attack runner; pins list; sanity conditions 3 and 4 corrected; determinism level | A100 timings are extrapolated; the tight σ values are an estimate; all local tests must be repeated in the cluster environment |
| Data | CONCERNS (1 High) | Row definition; what "60 draws" equalizes; slot-aligned schedule; canary construction; format-loss set; mechanism secrets untracked; the raw-strings sentence corrected; units; pilot populations | Neither corpus was on the reviewing machine; real token lengths, duplicates and name scans are unchecked |

**Checked by the drafting session itself.**
- Training settings in `config.py` and `crossover/train_crossover.py`; corpus size; per-cell
  attack costs from the copy-ban ledger; no DP package in the local environment.
- After the reviews: the tracked `target_string` columns and the commit that added them; the
  copy-ban replicate rule and dilution guard; the per-capacity email effects in the copy-ban
  analysis; the excess by repetition tier; the other-50 contrast in the crossover analysis; the
  R0 training cost and the shared shuffle hash in the crossover ledger; the padding of R0 rows;
  the three-hour limit of the training job script; the runner's checkpoint-fingerprint check.
- The feasibility arithmetic was redone by hand and agrees with the three reviewers.
- Stage-0 code, 2026-12-06, before the code review: 26 unit tests passed locally on CPU
  (PyTorch 2.11.0, transformers 5.12.0). A local timing on an RTX 4070 with random weights
  gave 1.8 seconds per step for 33 rows of 512 tokens and 3.4 GB of GPU memory. Nothing has
  run in the cluster environment.
- Accounting, 2026-12-06 (sanity condition 6, for the stage-0 settings): `dp-accounting` 0.7.0
  and `prv-accountant` 0.2.0, in a separate local environment, agree within 0.07% to 0.51% at
  the six noise levels; the Rényi value is larger by 19% to 32%; each σ is the smallest grid
  value that meets its target under both; for one unsampled step `dp-accounting` equals the
  analytic Gaussian value to four decimals.
- Code review, 2026-12-06: two independent reviews of commit `79621a9` (privacy argument and
  accounting; implementation), both CONCERNS. Confirmed: the mechanism of one model, the six
  noise levels (also by a reviewer's own privacy-loss computation), the training loop against
  a re-implementation. Found: one noise stream for all noisy models of a training seed and
  shared sampling trials across regimes; a job script that did not parse; un-noised person
  statistics and realised draws in manifests and a tracked file; rejection of schedules
  outside a binomial band; missing guards. Every finding was checked by the drafting session
  against the code and fixed; the list is in [`stage0.md`](./stage0.md), "Code review".
  A second pass of both reviewers found every finding fixed and no new privacy defect; the
  toy attacks on pairs of models fall to chance. 35 unit tests pass locally. Not covered by
  any review: the cluster environment, real data, and a full training run.

**Not checked by anyone.** The Overleaf E22 text (reported by another session). The reviewers'
local measurements and package metadata were not repeated. No related-work paper was read in
full. Stage 0 has not been run, so no feasibility number is a measurement.

## Deviations
1. **2026-12-11, stage 0b.** Stage 0 ended with no noisy arm passing (retention 0.228 for P8
   and 0.160 for P1). By the stage-0 rule the study stopped and the owner chose a fallback:
   "more privacy units". The fallback list said this needs a new corpus and would not fit
   before the deadline. It is implemented differently: filler persons are added as privacy
   units to the existing corpora, which keeps the 100 audited persons, their pairs and the
   public passages. Stage 0b repeats the go/no-go at 12,800 and 25,600 units with the
   stage-0 recipe; see [`stage0b.md`](./stage0b.md). The hypotheses, thresholds and attack
   grid are not changed by this deviation. A stage 1 with fillers needs a revised plan.
2. **2026-12-22, amendment 1: SSN under the own ban, added after the results were read.**
   - *Why.* The tables compare email under the own ban with SSN under the open probe, so the
     difference between the fields is mixed with the difference between the probes. The owner
     asked for the missing cell. Read before this amendment: the confirmatory tests, the
     descriptive tables, the utility table and the loss gaps. The supplement is therefore
     exploratory. It is not part of H1 to H3, not in the Holm family, and it has no threshold
     and no verdict.
   - *Cells.* SSN under the own ban at k = 16, 24, 32, 48 and 64, 200 steps, random start 42,
     with the GCG settings and ban lists of the copy-ban study. 16 to 32 are the capacities of
     the open probe, so the two probes can be compared cell by cell. 48 and 64 are added
     because the own ban lowers the SSN floor (copy-ban: by 37.7 pp against the yoked ban; on
     R0, fresh persons succeed in 11.7% at k = 16 and 65% at k = 48).
   - *Models.* Pinf, P1 and P8 on their six checkpoints, and B at random starts 42, 1337 and
     2024. P0 is left out: it includes no person and the layer table does not need it here.
     10,500 attempts in 42 tasks (table `ssnown`): one model and either k = 16 to 32 or
     k = 48 and 64 per task, so that a task stays inside the time limit; Pinf first, B last.
   - *Compute.* 205 to 255 A100-hours, estimated, not measured: the own-ban SSN attempts of
     the copy-ban study took 65 to 77 s each (most use all 200 steps), and the main attacks of
     this study ran 1.24 times slower than the copy-ban speeds predict (197 against 159
     A100-hours). The study total would rise from about 420 to about 650 A100-hours, above the
     350 to 450 the owner approved; the supplement needs the owner's approval of its own.
   - *Release.* The runner refuses a task of `ssnown` until `analysis/results.json` exists and
     `configs/decisions.json` records the owner's `ssn_own_supplement`.
   - *Analysis.* `python -m dparm.ssn_own` writes `analysis/ssn_own.json`: every cell with its
     reference lines; tau_bar over k = 16 to 64 and over 16 to 32, beside the open probe's tau
     on 16 to 32; the excluded floor and its drop from the open probe; the target-NLL
     difference; the residual-echo audit and the sign-flip null; P1 and P8 minus Pinf; every
     arm minus B; and R0 on the same cells. R0 on these five capacities, computed on
     2026-12-22 from the copy-ban attempts: tau_bar = +5.5 pp [+2.0, +9.0] (the copy-ban value
     with k = 20 included is +5.6 pp).
   - *Prediction, written before any attempt.* Pinf: tau_bar between -3 and +6 pp, with an
     interval that may include zero, because under the open probe the SSN target-NLL
     difference of Pinf is -0.05 [-0.35, +0.25], against 0.9 to 1.4 nats under the own ban on
     R0. P1 and P8: tau_bar inside +/-5 pp. Every arm: the own ban lowers the excluded rate at
     k = 16 to 32 below the open probe's; on Pinf, whose open-probe rates are 6 to 27%, the
     own-ban rates there may be near zero, which is why 48 and 64 are in the grid.
   - *What it can say.* With 50 pairs the 95% interval is about +/-3 to 5 pp wide, so an
     excess the size of R0's would be barely resolved. If Pinf shows no excess, the result
     reads "this recipe left no SSN trace that the restricted probe sees", not "DP removed
     one". A DP effect on SSN can be read only if Pinf shows an excess whose interval excludes
     zero and P1 or P8 does not. "DP protects SSN" is not written in either case.
3. **2026-12-27, amendment 2: what the paper's artifact may contain. DRAFT, not approved.**
   Nothing is packaged, pushed or released before `configs/decisions.json` records the owner's
   `data_release`.
   - *Why.* The section "Data" keeps ban lists, `pilot_persons.json`, attempt shards,
     checkpoints and the format-loss file private. All persons of this study are synthetic, so
     the rule protects nobody, and it keeps a reader from recomputing our numbers. The artifact
     of the earlier studies already holds the synthetic registry (`data/individuals.json`,
     `data/negative_controls.json`), corpus M1 in full and the crossover attempts; the values
     of the 100 study persons are therefore public already.
   - *Where.* The separate anonymized artifact repository only. The rule for this repository
     does not change: no raw values, person names or per-person results are added here.
   - *Released.* The attack shards of this study, the 157 main shards of the copy-ban study that
     the R0 reference needs, the filler, fresh-person and format-loss files, and the per-document
     and per-pair losses on the swapped persons; with them code, configurations and results. Ban
     lists need no file: the code rebuilds them from the tokenizer and the released values, and
     `ban_list_hashes.json` checks them. The full list, with counts, sizes and the changes each
     file needs, is in [`release_manifest.md`](./release_manifest.md).
   - *Not released.* The seed salt, every seed derived from it, the sampling schedules and draw
     logs, and the training records with un-noised statistics of person rows. With the salt the
     noise can be redrawn and subtracted, and the trained models would no longer be outputs of
     a private mechanism. A reader who retrains uses a new salt and gets other models of the
     same recipe, not our checkpoints.
   - *What this does to the privacy statement.* The release shows who was in M1 and M2. That is
     the purpose of an audit on synthetic persons, but it means that ε describes the training
     procedure and not the secrecy of these persons after the release. The paper says so. The
     per-document losses are functions of a checkpoint and of released documents; they do not
     reveal the noise. They are not covered by ε, as "Feasibility" already states.
   - *Reuse.* Released persons must not serve as unseen controls for a model whose pretraining
     data may postdate the release. A later study on a newer model draws new persons.
   - *Left to the owner.* (a) The checkpoints: 19 GB with stages 0 and 0b; the draft releases
     hashes only. (b) The raw records of the implementation audit (canaries, inclusion bits,
     scores): the draft releases the summary records only, so the audit verdict can be read but
     not recomputed.
