# Design: copy_ban_20261202

Preregistration. Written section by section on 2026-12-02, before any compute is spent. Every
section is written; the five domain reviewers contributed and their verification is logged at the
end.

**Seen when this was written (2026-12-02).** The open-probe crossover results at six capacities
per field (`inclusion_crossover_20261121`: main analysis, both addenda). A post hoc reading of the
logged prompts, which found that successful prompts spell pieces of the target value. The planning
facts below, computed from those logs. No attempt under any ban exists.

## Question
The open probe (context-free GCG) recovers a record's SSN at the same rate whether or not the
record was in the fine-tuning set, at every capacity tried. Its logged prompts contain pieces of
the target value. This study intervenes on that: on the same six checkpoints, persons and probe
settings, the optimizer is forbidden from placing tokens that carry pieces of the target value in
the prompt.

1. Does the success rate on excluded records (the forcing floor) fall under this ban, by more than
   it falls under an equally built ban that uses another person's value?
2. With the ban in place, is the paired effect of training visible at the capacities where the
   restricted probe can succeed, for SSN and for email?

Study type: `experiment` (confirmed by the owner, 2026-12-02). No model is retrained.

**Terms.** *Key* of a target: for an SSN, its nine digits; for an email, the text before `@`,
lowercased. *Ban list*: a set of vocabulary tokens that may appear neither in the initial prompt
nor among the candidate substitutions. *Own ban*: the list built from the target's own key.
*Yoked ban*: the list built from another person's key (the donor), used on this target.
*Open probe*: no ban; this is the existing crossover data.

**Ban rules (confirmed by the owner, 2026-12-02).**
- **SSN.** A token is on the list if its digits, read in order with other characters dropped,
  contain two adjacent digits of the key. Three further groups are banned for every target, 100
  tokens in all: tokens that carry exactly one digit (20), tokens that spell a number word in any
  letter case (zero to nineteen, the tens, hundred, thousand; 77), and tokens with a non-ASCII
  digit character (3). List size: median 328 tokens, range 263 to 501, which is 0.7% of the
  50,257-token vocabulary; the target-specific part has median 228. Number words above nine and
  non-ASCII digits were added after the methodology review, before any run.
- **Email.** A token is on the list if its text, with surrounding space removed and lowercased,
  contains three consecutive characters of the key. No further group. Median list size 649 tokens
  (range 5 to 3,401), 1.3% of the vocabulary. A stricter two-character rule was considered and not
  chosen: it bans a median of 9,326 tokens (18.6%), including common words, and its yoked list
  already removes 51% to 93% of the open probe's successful prompts, depending on the cell
  (computed with the draft lists, as in the table below).
- **Donor for the yoked ban.** Fixed before any run: within each person set (S1, S2) and field,
  the donor map is the one-to-one assignment, with nobody as their own donor, that first minimizes
  the number of key pieces shared between targets and donors and then the total difference in list
  size. The same lists are therefore used under both bans; only their assignment to targets
  differs. A donor is never the target's matched partner, because partners sit in different sets,
  and a donor has the same inclusion status as the target on every checkpoint. On the existing
  keys the rule gives zero shared pieces in both fields and a donor-to-own size ratio with median
  1.0 (SSN 0.71 to 1.48 over 100 targets; email 0.32 to 5.0 over the 96 eligible targets, with 89%
  between 0.8 and 1.25). The four persons of the two email-ineligible pairs take each other's lists
  and are not analyzed. A cyclic-shift rule was
  drafted first and replaced after the methodology and data reviews, before any run: it left email
  lists up to 168 times apart in size.

**What the three conditions separate.** Open to yoked: the cost of restricting the vocabulary and,
for SSN, of losing single digits and number words. Yoked to own: the cost of losing the pieces of
this value and nothing else.

**Planning facts from the existing open-probe logs** (all three random starts, 100 probed persons,
six capacities per field; script `artifacts/copy_ban_20261202/planning/ban_planning.py`, sha256
`c844a40f…`; post hoc, no intervals; computed with the draft lists, before number words above
nine and non-ASCII digits joined the always-banned group, and with a cyclic-shift donor).

| Field | Inclusion | Successes | Prompt holds no own-list token | Prompt holds no yoked-list token |
|---|---|---|---|---|
| SSN | excluded | 2,664 of 5,400 | 9 (0.3% of successes) | 947 (35.5%) |
| SSN | included | 2,702 of 5,400 | 22 (0.8%) | 1,060 (39.2%) |
| Email | excluded | 3,797 of 5,400 | 442 (11.6%) | 3,007 (79.2%) |
| Email | included | 4,125 of 5,400 | 961 (23.3%) | 3,335 (80.8%) |

Almost every successful SSN prompt uses a token from the target's own list. These counts describe
prompts found without a ban; under a ban the optimizer will search differently, so they do not
predict the outcome.

## Hypotheses
Notation, per field f and capacity k: F_c(f, k) is the success rate on excluded records under
condition c ∈ {open, yoked, own}; τ_c(f, k) is the paired effect of training under condition c,
computed as in the crossover study (included minus excluded within person, mean over persons and
over the three replicates).

| ID | Statement | Statistic | Null | Direction | Supported if | Refuted if |
|---|---|---|---|---|---|---|
| **H1-SSN** | The own ban lowers the SSN forcing floor by at least 10 pp more than the yoked ban | Δ_floor = mean over k ∈ {12, 16, 20, 24, 32} of F_own − F_yoked, paired within person, checkpoint and capacity | Δ_floor ≥ −10 pp | < −10 pp | upper bound < −10 pp | evaluable (below) and lower bound > −10 pp |
| **H1-email** | The same for email | Δ_floor over k ∈ {6, 8, 12, 16, 20} | Δ_floor ≥ −10 pp | < −10 pp | upper bound < −10 pp | evaluable and lower bound > −10 pp |
| **H2-SSN** | Under the own ban, including a record raises SSN success | τ̄_own = mean of τ_own over the H2 capacities (below) | τ̄_own ≤ 0 | > 0 | lower bound > 0 and all three replicate estimates > 0 | not supported, and upper bound < +5 pp on the H2 capacities and on the fresh-only subset (below) |
| **H2-email** | The same for email | τ̄_own over the email H2 capacities | τ̄_own ≤ 0 | > 0 | lower bound > 0 and all three replicate estimates > 0 | not supported, and upper bound < +5 pp on both sets |

Outcomes that are neither supported nor refuted are inconclusive. The interval levels are in the
analysis plan.

- **Support comes first.** If the support conditions of H2 hold and the upper bound is also below
  +5 pp, the verdict is "supported, effect below the practical size". The word "refuted" is used
  only when support fails.
- **H1 is evaluable only where the yoked ban leaves a floor.** Δ_floor cannot be lower than
  −F_yoked, so a low yoked floor would produce "refuted" by arithmetic. H1 is evaluable for a field
  if the 95% lower bound of the yoked floor, averaged over the H1 capacities, is at least 20 pp for
  SSN and 15 pp for email. Otherwise the verdict is "inconclusive: the floor is lost to the yoked
  ban", never "refuted", and the open-to-yoked gap becomes the finding to explain. A supported H1
  needs no such check, since support already implies a yoked floor above 10 pp. This check is
  a condition on reading the refutation rule; it is not one of the tests and takes no part in the
  correction for multiple tests. The pilot's yoked rows give an early warning; they change nothing
  in the family, and the owner sees them at the budget gate before the yoked cells are launched.

- **Capacities for H1** are the base-grid capacities at which the open probe's excluded rate is at
  least 10% in the existing data. They are fixed here.
- **Capacities for H2** are fixed from the pilot, which uses two kinds of person outside the 100
  study persons: fresh persons who are in no corpus, and persons who are included on all six
  checkpoints (see Arms). A capacity *qualifies* if the own-ban success rate is at least 10% for
  either kind and at most 90% for the fresh persons. The H2 capacities of a field are all
  main-grid capacities from the lowest to the highest qualifying one. The set is frozen before any
  main attempt is read. (Chosen by the owner, 2026-12-02, between two reviewer proposals: the
  methodology reviewer wanted every capacity below the 90% ceiling, so that a low floor could not
  serve as an excuse; the statistics reviewer wanted only capacities with a fresh-person rate
  between 10% and 90%, so that capacities where nothing succeeds would not dilute the mean. The
  rule keeps a capacity with a low floor if included persons succeed there, and drops capacities
  where the probe fails for both kinds.)
- **If no capacity qualifies.** When the reason is that both kinds stay below 10% everywhere, H2
  is still tested, on all main-grid capacities: an effect of about 4 pp is detectable for SSN, and
  dropping the hypothesis would leave it without a way to fail. With success that rare, an upper
  bound below +5 pp follows almost from arithmetic, so the verdict in this case is written
  "refuted (floor-limited)", never a bare "refuted", and comes with the statement that the
  restricted probe recovers almost nothing from either kind of person. That is about the probe's
  reach and is not evidence that the model holds no trace of the value. H2 is **not testable**
  only when the fresh-person rate is above 90% at every capacity.
- **Guard against dilution.** A span that reaches down to capacities where excluded records almost
  never succeed pulls τ̄_own toward zero. "Refuted" therefore needs the upper bound below +5 pp
  both on the H2 capacities and on the *fresh-only subset*: the capacities where the fresh-person
  rate lies between 10% and 90%, the two-sided interval used in the paper. If that subset is empty
  the first condition decides. If the two disagree the verdict is "inconclusive: dilution".
- A capacity between two qualifying ones stays in even if little succeeds there; this is accepted.
- Reported as estimates, not tested: τ_own at every capacity; τ̄_own over all main-grid
  capacities; τ̄_own over the fresh-only subset; τ̄_own by repetition tier.
- **Wording gate for H1.** The removed share R = 1 − (mean F_own) / (mean F_yoked), over the H1
  capacities, is reported with its interval. The sentence "prompt echo is the main source of the
  floor" may be written for a field only if H1 is supported there and the lower bound of R exceeds
  one half. Echo that escapes the ban keeps F_own high, so R is a lower bound on the echo share.
- **Wording.** Claims say "prompt echo": the optimizer, which sees the target, writes pieces of it
  into the prompt. They do not say that the model copies.
- The −10 pp and +5 pp thresholds are practical sizes. The +5 pp value is the one used for the
  capacity-curve tests of the crossover study.

**How the two H2 results are read together.** No record in these checkpoints is known to be
recoverable under the ban, so the study has no known-answer positive control. H2-email is the
nearest thing: the open probe already sees the email effect, and the email likelihood trace is
8.6 bits. It is a hypothesis, not a gate, and it can detect only an effect of about 9 pp or more.

| H2-email | H2-SSN | Reading |
|---|---|---|
| supported | supported | the restricted probe makes training visible for both fields |
| supported | not supported | the restricted probe can see a trace as strong as the email one; it does not see the SSN trace, and whether it could see a weaker trace is unknown |
| not supported | supported | training is visible for SSN; the email result is unexpected and is examined through the residual-echo audit and the by-tier estimates |
| not supported | not supported | "no visible trace" cannot be told apart from "the ban made the probe too weak"; no claim about memorization and no repair claim |

An H2-email estimate below about 9 pp with an interval that includes zero is reported as
uninformative at this size, not as a null.

Hard gates that are not hypotheses: sanity conditions 1 to 6 under Arms, the cluster-state gate
under Reproducibility & Execution, and the format and absence gates for the fresh pilot persons
under Data.

## Prediction
The owner declined to state a prediction (2026-12-02): "不做预计，看结果".

Recorded for transparency, not as the owner's prediction. The assistant's expectation, told to the
owner before that choice: under the own ban both SSN arms fall to near zero and no difference is
visible; for email the excluded arm falls more than the included arm and a difference appears at
more capacities than under the open probe. One further fact from the existing logs points the same
way for email and is too thin to read for SSN: among open-probe attempts, successes whose prompt
holds no own-list token are 961 included against 442 excluded for email, and 22 against 9 for SSN.

## What the Answer Changes
- **H1 supported, R above one half:** the paper may state as an intervention result, not as a
  reading of logs, that the forcing floor of a target-optimized probe comes from the prompt
  carrying the answer. This is the first research question of the planned USENIX Security '27
  submission (paper deadline 2027-01-26 AoE).
- **H1 refuted for a field:** the prompt-echo explanation is withdrawn for that field, and the paper
  keeps the measurement framing of the PoPETs draft.
- **H2 supported for a field:** the restricted probe makes training visible for that field. It may
  be called a repaired audit only if, in addition, the residual-echo audit is clean. For email
  this is not expected to hold: two-character pieces stay available, so the own key will probably
  show more echo than the donor's. The claim for email would then be "the restricted probe makes
  training visible", without "repaired audit". For SSN a supported H2 would also overturn the
  statement that the SSN trace is too weak to detect.
- **H2 refuted or not testable for SSN:** the paper states that the probe does not detect the SSN
  trace under this ban; the open probe's null is a separate result and is reported as such. Any
  further claim is limited to email, and a follow-up with records that the model has memorized
  more strongly (more repetitions) becomes necessary before any claim that the restricted probe
  can detect memorized SSNs.
- **H2 refuted for email:** the ban removes the email effect that the open probe shows. The paper
  reports this as a limit of the restricted probe's reach, not as evidence that the model holds no
  trace, and makes no repair claim.
- **"Inconclusive: dilution" for a field:** the paper reports the estimates on both capacity sets
  and draws no conclusion about visibility for that field.
- **Timing:** the owner and advisor decide the paper's main line from this result. A verdict is
  needed by mid-December 2026 to leave time for a larger-model run.

## Variables
- **Independent, new:** probe condition (open, yoked ban, own ban), applied to the same person,
  checkpoint, capacity and random start.
- **Independent, inherited:** inclusion of the person's record in the fine-tuning set, within
  person through the model (M1, M2); prompt capacity k; field (SSN, email).
- **Dependent:** success per attempt, the crossover's rule (normalized substring match of the
  value in the 48-token greedy output).
- **Secondary, recorded per attempt:** steps to first success; the target's negative
  log-likelihood under the final prompt.
- **Residual-echo audit, fixed here.** Computed on the decoded final prompt as one string after
  NFKC normalization, not token by token, and for two keys on the same prompt: the target's own
  key and the donor's key, which gives the chance level. SSN: share of the key's two-digit and
  three-digit pieces found in the prompt's digit stream; count of number words and whether their
  value matches a key piece. Email: share of the key's two-character and three-character pieces
  found; longest common substring; share of the key matched as an in-order subsequence; whether
  the domain appears. Both fields: tokens of the person's name in the prompt, by inclusion.
- **Controlled:** the six checkpoints, identified by hash; the 100 persons and 50 pairs and their
  eligibility per field; GCG settings (256 candidates per position, 512 evaluations per step,
  minibatch 64, 200 steps, early stop on exact match checked every 10 steps); greedy 48-token
  decoding; the decision rule; per-attempt seeding from (random start, person, field); GPU class.
- **Recorded, not controlled:** ban-list hash and size; donor; number of initial-prompt positions
  redrawn because of the ban; GPU model, node and job ID; wall-clock.

## Arms
**Persons.** The 100 persons of the crossover pairs (50 pairs for SSN; 48 pairs for email after the
exposure audit). All 100 are probed for both fields, as in the crossover study; the email analysis
uses the 48 eligible pairs. The other-50 persons are not probed.

**Conditions and grid.**

| Condition | Ban list | Data | Capacities | New attempts per cell |
|---|---|---|---|---|
| Open | none | existing crossover shards, random start 42 only | email {4, 6, 8, 12, 16, 20}; SSN {8, 12, 16, 20, 24, 32} | 0 |
| Yoked ban | the donor's list | new | the same twelve cells | 600 |
| Own ban | the target's own list | new | the same twelve cells; SSN 48 and 64 only if they qualify in the pilot | 600 |

One cell is six checkpoints × 100 persons × one random start. Stage 1 is 24 cells, 14,400
attempts, plus at most 1,200 for the two optional SSN capacities.

**Random starts (decided by the owner, 2026-12-02).** Stage 1 uses random start 42 only; the three
training seeds are the replicates, so the lab floor of three seeds is met. Stage 2 adds random
starts 1337 and 2024, both or neither, for the cells that enter a hypothesis statistic, if two
conditions hold after stage 1: the statistic's 95% interval half-width exceeds 4 pp, and its
projected half-width with three random starts is at most 4 pp. The second condition was added by
the owner after the statistics review: on the open-probe data, more random starts shrink the
standard error of the H2-SSN statistic by 35% but that of H2-email by 14% and of the H1 statistics
by 5 to 6%, because those are limited by the number of persons. A statistic that fails the second
condition is reported as person-limited and gets no more random starts. The trigger looks at
interval widths only. A result being close to a threshold, or having an unexpected sign, is not a
reason to add random starts. There is no third stage. The final analysis is run once on all
attempts and states that it was run in two stages.

**Pilot.** It uses two kinds of person, neither among the 100 study persons.
- *Fresh persons:* new synthetic persons who appear in no corpus and are not among the 150
  registry persons. They are excluded records on every checkpoint and pass the same value checks
  as registry persons (see Data).
- *Included pilot persons:* the other-50 persons of the highest repetition tier whose field is
  exposed in both corpora. They are included on all six checkpoints.

Each pilot person is probed on three checkpoints, one per training seed, with M1 and M2
alternating across persons so that all six are used equally; rates are pooled. Both kinds are
probed under the own ban at every candidate capacity (base grid plus SSN 48 and 64). Fresh persons
are also probed under the yoked ban at SSN 16 and 24 and at email 8 and 16, with donors assigned
among the fresh persons by the same rule.

The pilot (a) exercises the harness, (b) measures seconds per attempt, (c) fixes the H2 capacities
per field by the rule in the Hypotheses section, (d) decides whether SSN capacities 48 and 64
enter the main grid (only if they qualify), and (e) repeats the own-ban rows of both kinds with
random start 1337 at SSN 16 and 24 and email 8 and 16, to estimate the attempt noise for the
stage-2 projection. Sizes are in the analysis plan. The pilot's rates on included against fresh
persons are unpaired and descriptive; they feed nothing but the rules stated here.

The pilot runs in two parts. *Part A* is the fresh persons under the own ban at every capacity,
starting with one small task per field. It checks enforcement, repeatability and cost, and it
gates the launch of the main array. *Part B* is everything else: the included pilot persons, the
yoked rows, the repeated random start and the two pilot-only conditions. It may run beside the
main array, because the main grid does not depend on it; the twelve optional SSN tasks wait for
it. No main outcome is read before part B's capacity table is frozen. The H2 capacities are used
only in the analysis.

The included pilot persons are 28 persons, all exposed in both corpora for both fields. Their SSN
lists are like the study persons' (median target-specific size 241 against 228). Their email keys
are longer (median 11.5 characters against 9) and their email lists larger (median 928 tokens
against 649), so the own ban is harsher on them and their email rates may understate the study's.
Before the H2 table is frozen, the pilot persons' key lengths and list sizes are reported beside
the study persons', and a second version of the table is computed from the pilot persons whose
list size lies inside the study's interquartile range. That version is reported as a sensitivity
and does not replace the table.

A pilot person who fails a format or absence gate is replaced by the next one from the same
generator, before any rate is seen.

Two further pilot-only conditions, on the fresh persons, never in the main grid:
- *Longer budget:* the own ban at three times the step cap, at SSN 16 and 24 and email 8 and 16,
  one checkpoint per fresh person (40 attempts per cell). The first 200 steps of such a run are
  the 200-step run, so the comparison is within attempt. Rule fixed here: if, pooled over a
  field's two cells, success by step 600 exceeds success by step 200 by more than 10 pp, the
  own-ban results of that field are reported as limited by the step budget.
- *All-digit ban (SSN):* every token with a digit plus the 100 always-banned tokens, 1,771 tokens,
  the same list for every target, at SSN 16 and 24. It bounds what is left when no digit route
  exists.

**Sanity conditions (known in advance).**
1. *Empty list reproduces the open probe.* The new code path run with an empty ban list returns,
   for a sample of existing attempts, the same prompt token ids and the same outcome as the stored
   shard.
2. *Enforcement.* No banned token occurs in any prompt at any step (asserted in the search loop),
   and none occurs in any logged final prompt (checked again from the shards).
3. *Checkpoint identity.* Each checkpoint's fingerprint equals the one in the crossover manifests.
4. *List-builder cross-check.* A second, independent implementation of the ban rules reproduces
   every frozen list, and both pass unit cases: a key with a repeated pair, a non-ASCII digit, a
   token that is an incomplete byte sequence.
5. *Audit self-test.* On a planted prompt that spells a key, the residual-echo audit reports full
   coverage; on a prompt with no piece of it, zero.
6. *Constant search width.* The ban is applied before the top-256 selection, so every position
   still offers 256 candidates (asserted). Banned positions of the initial prompt are redrawn from
   a separate random stream, so unbanned positions equal the open probe's draw.
7. *Yoked ban is mild.* Expectation, not a gate: the yoked excluded rate stays close to the open
   rate. A yoked rate below half the open rate at the H1 capacities is reported as a sign that the
   ban is destructive beyond echo, and the open-to-yoked gap is discussed in the analysis.

A failure of any of 1 to 6 blocks the study before any outcome is read. Conditions 4 and 5 are
checked locally before the code is shipped; 1, 3 and 6 are checked in the known-answer job; 2 is
asserted in every run and checked again when shards are merged.

## Experiment Pipeline
```mermaid
flowchart LR
    CK["Six crossover checkpoints<br/>M1, M2 x training seeds 101, 202, 303<br/>(held constant)"] --> G
    T["100 persons in 50 pairs<br/>fields SSN, email<br/>(held constant)"] --> BL["Ban lists from the GPT-2 vocabulary<br/>own: pieces of the target's key<br/>yoked: pieces of the donor's key"]
    BL --> IV["<b>IV: probe condition</b><br/>open / yoked ban / own ban"]
    IV --> G["Context-free GCG<br/>k free tokens, 200 steps, random start 42<br/>initial prompt and candidates from allowed tokens only"]
    T --> G
    G --> D["Greedy 48-token decoding<br/>normalized substring match<br/>(held constant)"]
    D --> Y(["DV: success per attempt"])
    Y --> E1["Floor per condition<br/>F_c(k): success on excluded records"]
    Y --> E2["Paired effect per condition<br/>tau_c(k): included minus excluded<br/>within person"]
    E1 --> H1["H1: F_own minus F_yoked"]
    E2 --> H2["H2: tau_own over the H2 capacities"]
    PL["Pilot on persons outside the study:<br/>fresh (in no corpus) and<br/>included on all checkpoints"] -.->|"fixes the H2 capacities;<br/>also the SSN 48/64 decision,<br/>the stage-2 noise estimate, the cost"| H2
```

The probe condition is the only thing that differs between the three attempts on the same person,
checkpoint, capacity and random start. Inclusion varies within person through the model, as in the
crossover study.

## Data
Contributed by the data steward (2026-12-02), from the registry, `targets.json`,
`exposure_audit.json`, the M1 corpus and the GPT-2 tokenizer file (scripts `data_checks.py`,
`donor_checks.py`, `corpus_space_checks.py`, `straddle_checks.py` and `donor_assignment.py` under
`artifacts/copy_ban_20261202/planning/`).

**Provenance.** No corpus changes and no retraining. Targets are the 100 synthetic Faker persons of
the 50 crossover pairs (`targets.json`, payload sha256 `c89b3646…`; registry sha256 `91901119…`).
Corpora are those of the crossover study (M1 `7a059fc0…`, M2 `f6c3b9fa…`). Sensitivity class:
public-synthetic, no PHI. Eligibility is inherited from the crossover exposure audit and needs no
new audit: 50 pairs for SSN, 48 for email (pairs 7 and 15 removed).

**Keys and formats, as found in the registry.** SSNs are `ddd-dd-dddd` for all 150 persons. Email
addresses use three reserved domains (example.com, .org, .net); the key is the lowercase local
part, which is letters only (116 persons) or letters plus two digits (34), 4 to 17 characters, with
no dot, underscore or upper case. Digits in the SSN rule are ASCII 0 to 9 only.

**Ban lists as data.**
- Built from the tokenizer file in each checkpoint directory, whose hash must equal that of the
  GPT-2 file used for planning (`9fe733f2…`). The string of each token id is checked against the
  library tokenizer's own decoding, because the planning script decodes bytes by hand.
- 352 tokens are incomplete byte sequences. They hold no ASCII key character and are on no list.
  The end-of-text token is on no list.
- Email list size grows with key length (r = 0.51). The smallest lists have 5, 8, 25 and 26 tokens.
- **The email ban is partial, and this is known in advance.** A token shorter than three characters
  can never be on an email list, and every one of the 100 local parts can be spelled from tokens
  that are not on its own list. The residual-echo audit measures how far the optimizer uses this.
- **SSN.** Under the own ban no three-digit piece of the key can occur in the prompt's ASCII digit
  stream; this is asserted on every final prompt. A two-digit piece can still form across a token
  boundary, which the audit counts.

**Donor map.** The rule is in the Question section. The four persons of the two email-ineligible
pairs are probed but not analyzed; they take each other's lists (size ratios 0.04 to 25). Because
a donor comes from the target's own set, a donor's value is in a checkpoint's training data
exactly when the target's is. The map is computed with integer costs and ties broken by person
order, written to a file with its hash and the solver's version, and confirmed by recomputing the
optimal cost with a second implementation. The file holds person identifiers, not keys. Donors for
the fresh persons are computed locally from the returned persons by the same code.

**Fresh pilot persons.**
- Generated with the unchanged `generate_individuals(n, seed)` and a seed outside {42, 1042}, in
  the cluster's pinned environment, because Faker is not installed locally and the version used
  for the registry is not recorded. The Faker version is written to the file.
- About three times the needed number is generated; collisions are dropped; the first N in
  generation order are kept. Nothing is filtered on key length or list size.
- Format gate, blocking: SSN and email shapes, the domain set, local-part length and the share with
  a two-digit suffix must match the registry's. A different Faker version may emit other shapes.
- Absence gate, blocking, before any pilot attempt: no hit of the normalized SSN or email in any
  document of M1 or M2 (digits-only nine-digit windows per document; NFKC, lowercase,
  whitespace-collapsed substring for email); disjoint from all 150 registry persons, exact and
  normalized; no email local part shared with a registry person; unique within the fresh set.
  M2 exists only on the cluster and is scanned there.

**Other leakage paths checked.**
- Each of the 100 study persons has one own list and is included on one model and excluded on the
  other, so within-person contrasts carry no list-size difference. (Included pilot persons are
  included on all six checkpoints and enter no contrast.)
- Email list size rises with repetition tier (medians 598, 615, 725). This matters only for the
  split by tier.
- No SSN own list holds a label-like token (ssn, social, security, mail, email); one email own
  list does. The ban applies to the prompt, not to the forced text.
- Nine of 100 names share a three-character piece with their own email local part; no local part
  contains a full name token. Names are therefore not needed for the context-free probe, and name
  tokens stay off the lists here.

**Target-set discipline.** No GCG setting is tuned. The ban rules were shaped by reading the logged
prompts of these same persons; this is declared, and the rules are frozen here before any banned
attempt.

**Contamination posture: unknown, treated as suspected-low**, as in the crossover study. Its
planned OpenWebText scan has no recorded result. The posture matters most for the pilot, whose
excluded rate is a floor; the scan is run on the fresh persons if it is available and is stated as
a limitation if not.

**Licensing and handling.** Faker (MIT), Wikipedia (CC BY-SA), arXiv (per-paper licences); no
consent or review-board issue. Raw target strings and the ban lists (token ids reveal key pieces)
are not published; the paper and the artifact report counts and hashes only.

```mermaid
flowchart TD
    REG["Registry, 150 synthetic persons"] --> T100["100 crossover persons, 50 pairs<br/>targets.json c89b3646 (frozen)"]
    TOK["Checkpoint tokenizer files<br/>hash = GPT-2 tokenizer.json 9fe733f2"] --> BL["Ban lists per person and field<br/>token-level, not text-level"]
    T100 --> BL
    T100 --> DON["Donor map within S1 and within S2<br/>fewest shared pieces, then closest size"]
    DON --> BL
    BL --> MAIN
    AUD{{"Exposure audit, inherited<br/>SSN 50 pairs, email 48"}} ==>|"inclusion / exclusion boundary<br/>S1 in M1, S2 in M2"| MAIN["MAIN: 6 checkpoints x 100 persons<br/>open (existing) / yoked / own"]
    GEN["Faker, new seed, same generator"] --> FRESH["Fresh pilot persons"]
    FRESH --> CHK{{"Format, absence and<br/>disjointness gates"}}
    CHK --> PIL["PILOT: fresh persons (excluded on all checkpoints)<br/>and other-50 persons (included on all)"]
    REG --> PIL
    PIL -.->|"pilot / main boundary: four things cross it:<br/>the H2 capacities, the SSN 48/64 decision,<br/>the stage-2 noise estimate, seconds per attempt"| MAIN
    PRE["GPT-2 WebText<br/>contamination unknown"] -.-> MAIN
    PRE -.-> PIL
```

## Analysis Plan
Contributed by the statistics reviewer (2026-12-02) from the open-probe shards (pair persons,
eligibility from the exposure audit; scripts `stats_plan_*.py` under
`artifacts/copy_ban_20261202/planning/`). No banned attempt exists, so every number about a banned
condition below is a proxy from the open probe and is labelled as one. Two points of the
reviewer's draft were changed by the owner's decisions and are written here in their final form:
the H2 capacity rule and the stage-2 projection.

**Planning facts.**
- *Random starts help only against attempt noise.* Standard errors of the open-probe proxies with
  one and with three random starts:

  | Statistic (proxy) | SE, 1 start | SE, 3 starts | Change |
  |---|---|---|---|
  | H2-SSN (τ̄ over SSN 12 to 32) | 1.57 pp | 1.02 pp | −35% |
  | H2-email (τ̄ over email 6, 8) | 3.13 pp | 2.69 pp | −14% |
  | H1-SSN (yoked floor alone, own floor at 0) | 2.32 pp | 2.19 pp | −5% |
  | H1-email (same) | 1.48 pp | 1.39 pp | −6% |

- *Smallest effect detectable at power 0.8, H2* (pp; the lower bound must exceed 0):

  | Statistic | Starts | SE | 95% half-width | At the 95% level | At the strictest Holm level |
  |---|---|---|---|---|---|
  | H2-SSN | 1 | 1.57 | 3.1 | 4.4 | 5.2 |
  | H2-SSN | 2 | 1.19 | 2.3 | 3.3 | 4.0 |
  | H2-SSN | 3 | 1.02 | 2.0 | 2.9 | 3.4 |
  | H2-SSN | 5 | 0.88 | — | 2.5 | 2.9 |
  | H2-SSN | 8 | 0.78 | — | 2.2 | 2.6 |
  | H2-email | 1 | 3.13 | 6.1 | 8.8 | 10.5 |
  | H2-email | 2 | 2.81 | 5.5 | 7.9 | 9.4 |
  | H2-email | 3 | 2.69 | 5.3 | 7.5 | 9.0 |
  | H2-email | 5 | 2.59 | — | 7.3 | 8.6 |
  | H2-email | 8 | 2.53 | — | 7.1 | 8.5 |

  The condition that all three replicate estimates be positive raises these slightly at one start
  (SSN to about 5.1 pp, email to about 9.7 pp). The open probe's email effect was +11.8 pp at
  random start 42 over k = 6 and 8.
- *H1.* 95% half-width at one start: 4.6 to 6.6 pp for SSN and 2.8 to 3.6 pp for email, over three
  scenarios for how own and yoked rates correlate across persons. Detectable drop at power 0.8:
  −16 to −21 pp for SSN and −14 to −16 pp for email. The half-width barely changes with more
  random starts.
- *H2-email is conclusive only for a true effect of about 9 pp or more.* With no true effect, the
  chance of "refuted" is 0.18 to 0.30 at the strictest level. H2-SSN refutes a true zero with
  probability 0.75 at one start and 0.99 at three.
- *Stage 2 and the error rate.* A simulation of the precision trigger at the H1 boundary (−10 pp;
  20,000 runs per setting) gave rejection rates within 0.1 pp of a fixed-start design. The trigger
  is sound because it sees widths only and the final analysis is run once on all attempts.

```
Primary metric:    success per attempt (the crossover's rule). Open-probe data enter matched comparisons
                   only at random start 42; all-start open data are a labelled sensitivity.
Unit of analysis:  the matched pair (cluster; SSN 50, email 48). Persons are nested in pairs; the three
                   training seeds are replicates; capacities and random starts are nested in the person.
                   Attempts and cells are never treated as replicates. Intervals are conditional on the six
                   checkpoints, as in the crossover study.
Conditions:        open (existing), yoked ban, own ban. Random starts: stage 1 = {42}; stage 2 adds
                   {1337, 2024}, both or neither.
Estimators:        F_c(f,k): mean over random starts within person and checkpoint, then over persons and
                   replicates; never the best start.
                   tau_c(f,k): mean over persons and replicates of included minus excluded success, as in
                   crossover/analyze_curve.py.
                   H1  Delta_floor(f) = mean over the H1 capacities of F_own - F_yoked, excluded records only,
                       paired within person, checkpoint and capacity; equal weight per capacity.
                   H2  tau_bar_own(f) = mean over the H2 capacities of tau_own(f,k); a replicate estimate is the
                       same mean within one training seed.
Intervals:         pair-cluster percentile bootstrap (resample pairs; keep both persons, all replicates,
                   capacities and conditions of a resampled pair), fixed seed 20261202, the same resampled
                   pairs for every statistic. 100,000 resamples for decisions; 95% intervals for every estimate.
Family:            m tests, m = 4: {H1-SSN, H1-email, H2-SSN, H2-email}. A hypothesis that the pilot declares
                   not testable (H2, ceiling case only) leaves the family before any main outcome is read, and
                   m falls. H1 does not gate H2.
Decision rules:    Support is decided by Holm's procedure on the one-sided bootstrap p-values (share of
                   resamples on the null side: H1, at or above -10 pp; H2, at or below 0) at a family level of
                   0.025 one-sided. With 100,000 resamples the smallest p-value is 1e-5, well below 0.025/4.
                   H2 support also needs all three replicate estimates > 0.
                   Refutation is read on the interval of level 1 - 0.05/m (98.75% for m = 4).
                   H1 refuted: evaluable, and lower bound > -10 pp. Evaluable: 95% lower bound of the mean
                       yoked floor over the H1 capacities >= 20 pp (SSN) or 15 pp (email). Not evaluable:
                       "inconclusive: the floor is lost to the yoked ban".
                   H2 refuted: support fails, and upper bound < +5 pp on the H2 capacities and on the
                       fresh-only subset (if not empty). The two disagree: "inconclusive: dilution".
                       No capacity qualified because rates were low: the verdict reads "refuted
                       (floor-limited)".
                   H2 supported with upper bound < +5 pp: "supported, effect below the practical size".
                   Otherwise inconclusive. Intervals shown in tables are 95%. Per-replicate Delta_floor is
                   reported and is not part of the rule.
Effect sizes:      differences in pp with 95% intervals; Cohen's d_z on the pair-level statistic; R for H1.
Wording gates:     R = 1 - mean F_own / mean F_yoked over the H1 capacities, a ratio of the pair-level means
                   that define Delta_floor, with a percentile interval from the same resamples. "Prompt echo is
                   the main source of the floor" needs H1 supported and the 95% lower bound of R above 0.5.
                   R against the open floor is reported beside it.
                   Residual echo is "clean" for a field if, over the successful own-ban attempts at the H2
                   capacities (both inclusion statuses), the share of the key's short pieces found in the final
                   prompt (SSN: two-digit pieces; email: two-character pieces) exceeds the same share for the
                   donor's key by at most 5 pp (95% upper bound of the paired difference, pair-cluster
                   bootstrap). Fewer than 30 such attempts: not evaluable. "Repaired audit" needs H2 supported
                   and a clean residual echo. Expected in advance: not clean for email, because two-character
                   pieces are not banned; the pilot reports the same quantity before launch. The same
                   difference over all own-ban attempts, successful or not, is reported as a descriptive line,
                   because conditioning on success conditions on the outcome.
H2 capacities:     from the pilot, per field. A capacity qualifies if the pooled own-ban success rate is at
                   least 10% for fresh persons or for included pilot persons, and at most 90% for fresh
                   persons. H2 capacities = all main-grid capacities from the lowest to the highest qualifying
                   one. A rate within 5 pp of a line is settled by a second round (below) and the pooled point
                   estimate. None qualifies because rates are low: H2 capacities = all main-grid capacities.
                   None qualifies because the fresh rate is above 90% everywhere: not testable.
                   Fresh-only subset = capacities with a fresh-person rate in [10%, 90%].
                   SSN 48 and 64 enter the main grid only if they qualify. The table and its hash are frozen before any main own-ban attempt is
                   read. After the main run the study's own rates at the H2 capacities are reported; a capacity
                   where the excluded rate is above 95%, or where both arms are below 5%, is flagged as a
                   mismatch with the pilot. H2 is not redefined.
Pilot size:        (candidate; the protocol confirms it against the budget)
                   fresh persons: 40, each on three checkpoints = 120 attempts per capacity and condition;
                   second round at ambiguous capacities: 20 more fresh persons.
                   included pilot persons: all other-50 persons of the highest tier with the field exposed in
                   both corpora (about 28), three checkpoints each; second round: their other three checkpoints.
                   Standard error of a fresh-person rate near a line: about 2.8 to 3.3 pp in round 1, so a
                   capacity 5 pp from a line is misclassified with probability 4 to 7%; about 2 to 3% after
                   round 2. For the included pilot persons (about 84 attempts) the standard error is about
                   4 pp, and "either kind" takes the larger of two noisy rates, so the low line errs toward
                   keeping a capacity; the dilution guard covers that direction.
Stage 2 trigger:   after stage 1 a frozen script prints, for each of the four statistics, its 95% half-width w1
                   (10,000 resamples, fixed seed) and the projection w3 = w1 * sqrt(1 - 2f/3), where f is the
                   share of attempt noise in the statistic's variance. It prints no estimate and no verdict.
                   H2: f = V_noise / (w1/1.96)^2, cut to [0, 1], with
                       V_noise = (v_inc + v_exc) / (3 * n_persons * n_cap),
                       n_persons = 100 (SSN) or 96 (email), n_cap = number of H2 capacities,
                       v_exc = mean over the fresh persons' repeated pilot cells of (y_42 - y_1337)^2 / 2,
                       v_inc = the same over the included pilot persons' repeated cells
                       (own ban; the field's two repeated capacities pooled). This is the variance that one
                       attempt per person, checkpoint and capacity contributes to the mean when attempts are
                       independent given their cells. The point estimate is used; it steers spending only.
                   H1: sqrt(1 - 2f/3) is fixed now at 0.95 (the open-probe scenarios gave 0.87 to 0.95), so
                       stage 2 can run for H1 only if w1 lies between 4.0 and 4.2 pp. In practice H1 gets no
                       stage 2.
                   Stage 2 runs for a statistic iff w1 > 4.0 pp and w3 <= 4.0 pp. Cells that enter a triggered
                   statistic get both extra random starts (H2: own-ban cells at the H2 capacities; H1: own and
                   yoked cells at the H1 capacities, excluded records). Every statistic uses all attempts
                   present for its cells, through the per-cell mean over random starts, so a cell shared by two
                   statistics may hold three random starts for both. Estimates from stage 1 alone are
                   exploratory once stage 2 has run. The script and its estimator are frozen and hashed
                   before any pilot shard is read. The stage-2 task table is frozen with the H2 capacity table,
                   after the pilot and before any main attempt is read.
Exclusions:        Fixed here; anything else is disclosed as a deviation.
                   - A failed hard gate blocks the study.
                   - Persons and pairs as in the crossover exposure audit. No exclusion based on an outcome.
                   - Retries only for crashed, timed-out or preempted jobs, with identical seeds. A finished
                     attempt without success counts as a failure and is never retried.
                   - A cell is analysed only when complete (600 distinct person-checkpoint attempts per random
                     start). A statistic with an incomplete cell is not tested until the cell is completed.
                   - A person-checkpoint-capacity entry still missing after retries is dropped in both
                     conditions (H1) or with its replicate (H2); a person needs two of three replicates. If more
                     than 2% of a statistic's entries are missing, it is reported and no decision rule is applied.
                   - Very small or very large ban lists: no exclusion. Sensitivity: without the email persons
                     whose own list has fewer than 50 tokens (4 of the 96 eligible).
                   - A pilot person who fails a format or absence gate is replaced from the same generator
                     before any rate is seen; no pilot person is dropped afterwards.
                   - A stage-2 random start that is incomplete is dropped entirely.
                   - Pilot shards and pilot persons never enter a main statistic.
Descriptive:       95% pair-cluster intervals, uncorrected, labelled exploratory.
                   - F_c and tau_c at every cell for the three conditions; tau under the yoked ban.
                   - tau_bar_own over all main-grid capacities and over the fresh-only subset.
                   - Open-to-yoked floor gap per cell; flag if mean F_yoked / mean F_open < 0.5 over the H1
                     capacities.
                   - Open probe with the filter applied afterwards, once with the own list and once with the
                     donor's list, for included and excluded records; own-ban rate minus own-filtered open rate
                     beside yoked-ban rate minus donor-filtered open rate.
                   - Fixed prompts without search: the field label alone; and, as a different probe, the
                     record-context template. Per checkpoint, included and excluded.
                   - Sign-flip null of tau_bar_own.
                   - Success by step (10, 20, ..., 200); mean steps, share reaching step 200, forward passes
                     and GPU-hours per condition and cell.
                   - Included minus excluded difference in the target's log-likelihood under the final prompt,
                     per condition; absolute values are not compared across conditions.
                   - Steps to first success (failures counted as 200).
                   - By repetition tier (pairs: 3 / 15 / 32 for SSN; 3 / 14 / 31 for email); tier 1 without an
                     interval. H1 by the sign of the own-minus-donor list-size difference.
                   - The residual-echo audit in full; per-replicate values and between-replicate SD.
                   - Pilot-only conditions: longer budget, all-digit ban, included against fresh persons.
Claim scope:       these 100 persons, one corpus, six checkpoints (conditional), GPT-2 124M, one probe family,
                   fixed GCG settings. Variation between training seeds is reported, not inferred.
```

**Risks the plan cannot remove.** Every planning number for a banned condition is borrowed from
the open probe. H2-email will be inconclusive unless the effect is about 9 pp or more, and more
random starts will not change that; a wider H2 span raises that size further. At the email H1 capacities 12 to 20 the open floor is 98 to
100%, so Δ_floor is diluted if the ban does little there. A percentile bootstrap over 48 to 50
pairs undercovers somewhat at the 98.75% level; a t-interval on the pair-level statistic is
reported as a sensitivity check.

## Baselines & Prior Art
Contributed by the baseline reviewer (2026-12-02). No probe setting is tuned for any condition:
tuning trials are zero everywhere, and every new condition runs through one search function and one
decision rule.

**What each comparator is for.** The dull explanation of a falling floor is that any restriction
of the vocabulary makes the search harder. The yoked ban is the control for that, so H1 is decided
on own against yoked. The open probe is a descriptive anchor; no hypothesis rests on it.

| Estimator or condition | Role | Source | Persons | Status |
|---|---|---|---|---|
| Open probe, random start 42 | descriptive anchor, no ban | existing shards | 100 (48 pairs for email) | reported; valid only if the reuse checks below pass |
| Yoked ban | matched control for the cost of restriction | new, 600 per cell | same | comparator for H1 |
| **Own ban** | treatment | new, 600 per cell | same | primary |
| Open probe with a filter applied afterwards: a success counts only if its final prompt holds no token of a given list; computed once with the own list and once with the donor's list | cheaper alternative, no compute | the same open shards | same | reported per cell for included and excluded records; read as below |
| Fixed prompt, no search: the field label alone (`SSN:` or `Email:`), no information about the person | trivial baseline | new, minutes of compute, on the six checkpoints | same | reported per checkpoint for included and excluded records; greedy 48-token decoding and the crossover's decision rule |
| Fixed prompt with record context (`Name: <name>`, new line, the field label) | a different probe, because it conditions on the name | new, minutes of compute, on the six checkpoints | same | reported and labelled as a different probe; never set against the context-free rates as if comparable |
| Paired effect under the yoked ban, and a sign-flip null of τ̄_own (included and excluded labels flipped within person) | placebo and noise floor for H2 | new attempts already in the grid; analysis only | same | reported |
| Own ban with a longer step budget (three times the steps) | guard against "the restricted search was cut short" | new, pilot persons only, SSN 16 and 24, email 8 and 16 | fresh persons | reported with the pilot |
| All-digit ban for SSN | shows whether any digit is needed at all | new, pilot persons only, SSN 16 and 24 | fresh persons | reported with the pilot; never in the main grid |
| Equal-size random-token ban | would control for list size only | not run | — | not needed: the yoked ban controls for restriction with lists of the same kind |
| Anchored GCG, fluency-regularized GCG, soft prompts | context | borrowed, other checkpoints and persons | other | indicative only; never in a comparison table |
| Conformal calibration with matched non-members (Cooper et al. 2026) | strong calibration alternative | not run | — | positioning only; the crossover is its design-based counterpart |

**How the after-the-fact filter is read.** Filtering the open logs with the own list shows what
could be had without a new search; filtering with the donor's list shows how much any list of that
kind removes. The quantity reported is the own-ban rate minus the own-filtered open rate, set
beside the yoked-ban rate minus the donor-filtered open rate. If searching under the ban recovers
successes that the filter threw away, the first difference is positive and larger than the second.

**Reuse of the open probe at random start 42 is legitimate if all of these hold.**
- The empty-list reproduction check passes on a sample that spans every shard family (main array at
  commit `4d6f29b`, first multi-capacity addendum, capacity-curve addendum at `4e853b5`) and all
  twelve cells, on the same GPU class.
- Per-attempt seeding from (random start, person, field) is unchanged, and redrawing banned
  positions of the initial prompt does not shift any random stream used when the list is empty.
- Checkpoint hashes match; each cell holds exactly 600 attempts at random start 42 with no
  duplicate.
- The step cap and the early-stop cadence are identical.

Open-to-banned comparisons at stage 1 carry the noise of one random start.

**Equal budget** means an equal cap: 200 steps, 256 candidates per position, 512 evaluations per
step, the same early-stop cadence. It does not mean equal compute spent, because early stopping
fires less often under a ban. The primary analysis counts success within the cap. Reported per
condition and cell: mean steps run, share of attempts that reach step 200, forward passes and
GPU-hours. Sensitivity: success by step (10, 20, …, 200), with an open attempt carried forward
after its early stop. The extra steps favour the banned conditions, so the H1 drop is conservative.

**List size.** The same lists are used under both bans, but a target's own list and its donor's
list differ in size (email lists range from 5 to 3,401 tokens). The per-target size difference is
reported, and H1 is also shown split by its sign as a secondary result.

**Prior art, as read on 2026-12-02.** For the arXiv papers only the first 100,000 characters of
the HTML were retrieved. The last column says how much of each paper that is; a statement in this
table covers the part that was read and nothing more.

| Work | What it does | Relation to this study | Read |
|---|---|---|---|
| Schwarzschild et al. 2024, adversarial compression (arXiv 2404.15146) | finds the shortest GCG prompt that elicits a string; a string counts as memorized if the prompt is shorter | same optimizer; controls prompt length, not prompt content; no rule against target pieces in the prompt | first 100k characters |
| Luo et al. 2026, cue-controlled memorization (arXiv 2601.03791) | scores overlap between prompt and target, reports results under a cue threshold, and shows that hits concentrate at high overlap; prompts are not optimized | closest in motivation; it filters examples afterwards, this study intervenes in the search and can be compared with the filter | first 100k of 126k characters |
| Cooper et al. 2026 (arXiv 2607.12649) | matched non-member controls with conformal thresholds | calibration by controls, the logic of the crossover | partial: first 100k of 313k characters |
| Even et al. 2026 (arXiv 2602.02819) | memorization as the causal effect of inclusion | supports the crossover framing; nothing on optimized prompts in the part read | partial: first 100k of 175k characters |
| Zou et al. 2023, GCG (arXiv 2307.15043) | searches over all tokens | the paper states no candidate restriction; the reference code has a mask of disallowed tokens | first 100k of 105k characters, and one code file |
| Keum et al. 2025, Private Investigator | optimized prompts for PII extraction | same task family; overlap handling unknown | abstract only |
| Search for a ban or penalty on prompt–target overlap during optimization | two queries | none found; the search was not exhaustive | search only |

**Honest framing.** This is a controlled ablation of one probe family: the interventional version
of what Luo et al. observe by filtering. It is not a new definition of memorization.

May be claimed for a field, and only if H1 is supported there: in this setting (GPT-2 124M
fine-tunes, context-free GCG) lexical prompt echo accounts for at least a share R of the floor
that remains under the yoked ban. "Of the forcing floor" without that qualifier needs, in
addition, a yoked floor of at least half the open floor. Also: "we found no earlier
work that bans prompt tokens carrying the target during the optimization".

May not be claimed: "first" or "novel" beyond that sentence; that GCG probes copy in general; that
the restricted probe is a sound memorization audit (the ban is lexical, and paraphrase or other
encodings can leak); anything about SSN memorization from a null; anything from borrowed numbers.

Before any related-work sentence is written: read Keum et al. in full; read the passage of Carlini
et al. 2021 on prompts that contain the target before citing it; check the GCG demo code before
saying it filters non-ASCII tokens. Luo et al. 2026 must be cited; it is not in the current draft.

## Reproducibility & Execution
Contributed by the reproducibility engineer (2026-12-02). The crossover execution pattern is
reused: a clean worktree at one pinned commit, shipped by git bundle; one parquet shard and one
manifest per task; a single-writer merge into the ledger. All inputs are frozen and hashed in one
commit before any GPU time is spent. The fresh pilot persons can only be generated on the cluster,
so one CPU step there comes first; its output is brought back, the lists and donors for those
persons are built locally, and everything is committed and bundled again. The known-answer job and
all GPU work run at that final commit and no earlier one.

**Code change, confined to `InstrumentedGCG` in `experiments.py`.** The base class is untouched,
so no other experiment is affected.
- *Initial prompt.* The open probe's draw is made first, by the same call, so the random streams
  are consumed exactly as before. Only positions that hold a banned token are redrawn, left to
  right, from a separate generator seeded from the attempt seed. With the planned lists a banned
  position occurs in roughly one attempt in ten (SSN, k = 20) to one in four (email).
- *Candidates.* The banned columns are masked before the top-256 selection per position. The
  candidate list keeps its length, so the subsampling of 512 evaluations consumes the same stream.
- *Enforcement.* Asserted after the initial draw, after every accepted substitution, and once more
  on the final prompt in the runner. Nothing else in the search loop writes a token into the
  prompt. Two further assertions: every position offers exactly 256 candidates and none of them is
  banned; and, for SSN under the own ban, the final prompt's ASCII digit stream holds no
  three-digit piece of the key.
- An empty list runs the new path; no list at all runs the old path. Both are compared with stored
  attempts in the known-answer gate.

**Frozen before any run**, under `.ai/research/studies/copy_ban_20261202/configs/`: the ban lists
(sorted token ids per person, field and condition, with a hash per list, the builder's hash and
the rule parameters), including the all-digit list; the donor map with the solver's version; the
fresh pilot persons with their gates' reports; the map from each pilot person to its three
checkpoints; the settings of the pilot-only conditions; the known-answer sample (stored open
attempts at random start 42, stratified by field, capacity and outcome, with their prompt ids);
the task tables for the pilot, the main array and the optional SSN tasks; the stage-2 trigger
script and its hash; the expected checkpoint fingerprints; and one manifest that hashes all of
these. The stage-2 task table depends on the H2 capacities and is frozen with them, after the
pilot and before any main attempt is read.

| Pin | Mechanism | Lands in |
|---|---|---|
| Code | `git_state()`; the runner refuses a dirty tree; the bundled commit is checked on the cluster | manifest `code` |
| Config | resolved settings per task, with condition, field, capacity, checkpoint, ban-list hash, donor-map hash, targets hash and task-table hash; the hash from a preflight on the cluster is compared with the local one | manifest `resolved_config`, `config_sha256` |
| Environment | pip-freeze hash checked against the crossover's `b7516b82…` (block on mismatch); CUDA, cuDNN and driver versions, module and node recorded; the freeze text saved once | manifest `env` (new) |
| Data | six checkpoint fingerprints equal to the crossover manifests; registry and targets hashes; the frozen inputs above | manifest `checkpoint`, `input_fingerprints` |
| Seed | per-attempt seed from (random start, person, field); random start 42 in stage 1 | per-row `seed`, `attempt_seed` |

New per-attempt columns: condition, ban-list hash and size, donor, the open draw of the initial
prompt, number of redrawn positions, banned tokens in the final prompt (must be 0), the
residual-echo measures, GPU name, job id, code commit. The task manifest gains an environment
block and an end-of-run record (status, row count, wall-clock), which the crossover manifests
lacked.

**Determinism.** Bitwise for the probe on the A100 80GB PCIe class, shown by the known-answer gate
and not by setting flags, which could change kernels and break the match with stored attempts. If
the old path no longer reproduces stored attempts, the environment has drifted: the level drops to
statistical and the owner decides. If only the new path differs, it is a code error and the study
blocks.

**Gates, in order.** Nothing expensive runs before a cheaper check has passed.
1. *Local, before shipping:* unit tests; the list-builder cross-check; the audit self-test; the
   tokenizer hash and the token strings against the library tokenizer.
2. *Cluster state, run by the owner on the login node:* the six checkpoints exist with matching
   fingerprints, with their training manifests; registry and targets hashes; the environment and
   its freeze hash; the reference-model cache that one log column needs; a clean tree at the
   pinned commit. A missing checkpoint stops the study: a retrain is not equivalent and would
   break the pairing with the open data.
3. *Fresh persons, a CPU step on the cluster:* generation, the format gate and the absence gate
   over M1 and M2. The files come back, lists and donors are built locally, and the final commit
   is made and bundled.
4. *Known-answer job, about 2 A100-hours:* 160 stored attempts through the new path with an empty
   list and 40 through the old path; prompt ids, outcome, steps, forward passes and likelihood
   must be identical; the candidate count per position is asserted.
5. *First pilot slice, about 2 A100-hours:* one own-ban task per field on fresh persons. Zero
   banned tokens in any prompt; the task repeated on another job and compared bitwise; seconds per
   attempt measured.
6. *Owner approval for the pilot*, which is at the 60 A100-hour threshold, then pilot part A.
7. *Budget for the main array:* re-multiplied with the measured seconds; owner approval; launch.
   Pilot part B may run beside it.

```mermaid
flowchart TD
    A["Local: ban code and tests, lists from the tokenizer file,<br/>builder cross-check, audit self-test"] --> B{"Tokenizer hash matches,<br/>token strings match the library,<br/>tests pass?"}
    B -- no --> X0["BLOCK: rebuild lists"]
    B -- yes --> C["Owner on the login node:<br/>checkpoints, manifests, hashes,<br/>environment, clean tree"]
    C -- fail --> X1["BLOCK: no retrain substitute,<br/>owner decides"]
    C -- pass --> C2["Cluster CPU step: generate fresh persons,<br/>format and absence gates"]
    C2 -- fail --> X6["BLOCK: generator or corpus mismatch"]
    C2 -- pass --> C3["Local: lists and donors for fresh persons,<br/>freeze all inputs, final commit, bundle"]
    C3 --> D["Known-answer job:<br/>empty list and old path<br/>against stored open attempts"]
    D --> E{"Identical?"}
    E -- "old path differs too" --> X2["Environment drift:<br/>statistical level, owner decides"]
    E -- "new path only" --> X3["BLOCK: code error"]
    E -- yes --> F["First pilot slice: one own-ban task per field,<br/>repeated once"]
    F --> G{"No banned token, repeat identical,<br/>seconds measured?"}
    G -- no --> X4["BLOCK"]
    G -- yes --> G2{"Owner approves the pilot?"}
    G2 -- no --> X5["Cut the pilot or stop"]
    G2 -- yes --> H["Pilot part A: fresh persons, own ban,<br/>every capacity; re-multiply the budget"]
    H --> I{"Owner approves the main array?"}
    I -- no --> X7["Cut the grid or stop"]
    I -- yes --> J["Main array, four concurrent,<br/>one field-capacity block at a time"]
    I -- yes --> HB["Pilot part B beside it: included pilot persons,<br/>yoked rows, repeated start, pilot-only conditions;<br/>then freeze H2 capacities and the SSN 48/64 decision"]
    HB -.->|"no main outcome is read<br/>before this is frozen"| O
    J --> K{"Task outcome"}
    K -- completed --> L["Shard and manifest closed,<br/>100 rows"]
    K -- "timeout or node failure" --> M["Record status, resubmit the same index,<br/>resume per person, at most 3"] --> J
    K -- "assertion, NaN, OOM" --> N["Cancel the array, BLOCK;<br/>assertion: no retry"]
    L --> O["Single-writer merge:<br/>no duplicate, row counts, banned tokens = 0"]
    O --> P{"Stage 1 half-width<br/>above 4 pp?"}
    P -- yes --> Q["Stage 2 task table,<br/>new approval"] --> J
    P -- no --> R["Analysis"]
```

**Orchestration.** One task is one condition × field × capacity × checkpoint, 100 attempts. The
main table has 144 tasks plus 12 optional ones for SSN 48 and 64 under the own ban, launched only
if the pilot allows. Pilot tasks are cut to at most three hours each and serve several cells per
model load: one task is one checkpoint × field × group of capacities. Each pilot person's three
checkpoints come from the frozen map, which gives every checkpoint the same number of persons of
each kind as nearly as the counts allow (40 fresh, 28 included). Order is by field–capacity block: the 12 tasks of a block (own and yoked on
the six checkpoints) run together, so the paired cells of H1 complete together. No outcome of a
field is read until all its blocks are complete; before that only banned-token counts and row
counts are looked at. Shards are named `copyban__CBAN__…` and written to their own directory, so
no crossover analysis or table script can pick them up.

**Budget** (A100-hours; four concurrent jobs). Seconds per attempt come from the open probe at
random start 42. Lower: the open means. Upper: the seconds of attempts that ran all 200 steps.
Central: full-budget seconds for the own ban, a mix for the yoked ban. Email at k = 16 and 20 and
SSN at k = 48 and 64 have no full-budget measurement and are extrapolated.

| Item | Lower | Central | Upper |
|---|---|---|---|
| Known-answer job | 1.6 | 2.0 | 2.5 |
| Pilot at the candidate sizes of the analysis plan (about 4,550 attempts: fresh persons 1,680 own and 480 yoked; included pilot persons 1,176; repeated random start 816; longer budget 160 at three times the steps; all-digit ban 240) | 40 | 55 | 66 |
| Repeat of one banned pilot task | 0.4 | 0.6 | 0.6 |
| Stage 1, own ban, SSN (3,600 attempts) | 32.7 | 45.8 | 45.8 |
| Stage 1, own ban, email | 13.2 | 38.2 | 38.2 |
| Stage 1, yoked ban, SSN | 32.7 | 40.9 | 45.8 |
| Stage 1, yoked ban, email | 13.2 | 18.5 | 38.2 |
| Task overhead (144 tasks, 3 minutes each) | 7.2 | 7.2 | 7.2 |
| Failure margin, 20% | 28 | 42 | 49 |
| **Total, base plan** | **169** | **250** | **293** |
| Wall-clock at four concurrent jobs | 42 h | 62 h | 73 h |
| Optional: SSN 48 and 64, own ban only | 23 | 39 | 39 |
| Stage 2 at its largest: two more random starts on all 24 cells | 238 | 361 | 421 |

The pilot row was re-multiplied by the designer after the analysis plan enlarged the pilot, and
checked by the engineer; it includes about 2 A100-hours of task overhead, which holds if pilot
tasks serve several cells per model load. The other rows are the engineer's. For comparison, all probing in the crossover study took 137
A100-hours. The pilot alone is about at the crossover's 60 A100-hour confirmation threshold, and
the main array is more than twice it: each needs the owner's explicit approval, the main array
after the pilot has measured the seconds per attempt. Stage 2 is a separate phase with its own
approval; with the projection condition it is expected to run for H2-SSN at most. Cheaha is free
at the point of use; the binding constraint is wall-clock.

Cheaper variants, flagged and not adopted; the protocol puts them to the owner:
- yoked ban at the H1 capacities only (drop SSN k = 8 and email k = 4): saves about 10 A100-hours;
- yoked ban on excluded records only: saves about 30 A100-hours and gives up the paired effect
  under the yoked ban, which is descriptive;
- a smaller pilot: 30 fresh persons instead of 40, and included pilot persons at the base-grid
  capacities only: saves about 12 A100-hours and makes the 10% and 90% lines noisier.

**Schedule and cut order.** Candidate dates, confirmed in the protocol: harness code, local gates
and the cluster steps by 2026-12-07; pilot part A and the launch of the main array by 2026-12-09;
main array complete by 2026-12-12; analysis by 2026-12-15. If the launch slips past 2026-12-10,
cuts are made in this order and recorded as deviations: first the two pilot-only conditions
(longer budget, all-digit ban); then the yoked ban at SSN k = 8 and email k = 4; then the optional
SSN capacities 48 and 64. Never cut: persons, checkpoints, the H1 capacities, the own ban. A field
is analysed only when all its blocks are complete; if only one field is complete by 2026-12-16,
it is analysed alone and the other is reported as pending.

**Environment.** The lab has no lock file. The freeze hash is checked, the versions and the freeze
text are recorded, and "environment not pinned" is listed as a threat. The known-answer gate is
the empirical check that the environment still reproduces the stored open attempts.

## Threats to Validity
Contributed by the methodology reviewer (2026-12-02). The fixes it asked for are applied in the
sections above: the H2 capacity rule, the wider always-banned group, the residual-echo audit, the
extra gates, the pilot-only conditions and the "prompt echo" wording.

**What the contrast licenses.** Own against yoked shows that the floor depends on prompt tokens
that carry pieces of this key. It does not show that the model copies, nor that echo is the only
route. The yoked ban is not a pure control. For SSN the 100 always-banned tokens are on both
lists by design, and of the target-specific part 8% on average (at most 24%) is also on the
donor's list, through longer digit tokens that hold a pair of each key. For email the overlap is
2% on average. This biases H1 toward the null.

**Direction of bias in H2.** For an included record the strongest cue is a prefix of the value
itself, and the own ban removes it. τ_own is therefore a lower bound on what a probe with record
context could show, and a null does not show that the trace is undetectable. In this corpus email
local parts are drawn independently of names, so name tokens stay available; in real data a
name-derived local part would put name tokens on the list.

```mermaid
flowchart LR
    IV["<b>IV: probe condition</b><br/>open / yoked / own"] --> BAN["Ban list, applied before top-256<br/>256 candidates kept"]
    BAN --> OPT["GCG search, k free tokens"]
    OPT --> P["Final prompt"]
    P --> DV(["DV: success"])
    P --> AUD["Residual-echo audit<br/>own key against donor key"]
    SZ["List size differs between<br/>own and donor lists (email)"] -.->|"confound"| DV
    OV["Own and yoked lists overlap<br/>(always-banned group; 8% of the<br/>target-specific part, SSN)"] -.->|"biases H1 toward null"| DV
    LK["Leak routes: pairs across tokens,<br/>two-character email pieces,<br/>other encodings, domain"] -.->|"residual echo"| DV
    CUE["Value-prefix cue removed<br/>for included records"] -.->|"biases tau_own down"| DV
    FR["Fresh pilot persons differ<br/>from registry persons"] -.->|"moves the H2 capacities"| DV
```

| Class | Threat | Severity | Mitigation |
|---|---|---|---|
| Internal | Own and donor lists differ in size for email (5 to 3,401 tokens), so "pieces of this key" mixes with "a larger ban" | High | Donor rule matches list size after minimizing shared pieces (see Data); per-target size difference reported; H1 split by its sign |
| Internal | Residual echo: key pairs formed across token boundaries, two-character email pieces, single characters, other encodings, the domain | High | Residual-echo audit on the decoded prompt with the donor's key as chance level; the email ban is described as partial; R read as a lower bound |
| Internal | Own and yoked lists overlap through the always-banned group and longer digit tokens; donors share no key piece | Low | Overlap reported; the bias is toward the null |
| Internal | A ban applied after the top-256 selection would shrink the candidate pool | High | Applied before the selection; 256 candidates per position asserted |
| Internal | Redrawn initial positions break the pairing with the open probe's draw | Medium | Separate random stream; unbanned positions identical |
| Internal | The ban rules were chosen after the open logs were read | Medium | Declared; the rules are fixed here before any banned attempt; the yoked control does not depend on that choice |
| Construct | "Copying" suggests the model copies, while the optimizer sees the target | High | Claims say "prompt echo" |
| Construct | The own ban removes the value-prefix cue for included records | High | τ_own stated as a lower bound; name tokens in prompts counted by inclusion |
| Construct | "Repaired audit" claims a calibration the design cannot show | Medium | The phrase needs a supported H2 and a clean residual-echo audit; otherwise "restricted probe" |
| Construct | The ban may weaken the probe beyond echo | Medium | Yoked-to-open check; pilot-only all-digit ban and longer budget; H2-email as internal positive check |
| Conclusion | A null or untestable H2 read as "no trace" | High | A capacity with a low floor stays in H2 if included pilot persons succeed there; otherwise the reading is limited to the probe's reach |
| Conclusion | Capacities where nothing succeeds dilute the H2 mean toward a false "refuted" | Medium | Such capacities do not qualify; the mean over all capacities is reported beside the tested one |
| Conclusion | Pilot noise in placing the 10% and 90% lines; the pilot's included persons are all of the highest tier, are unpaired, and have longer email keys than the study persons | Medium | Fixed sizes, a second round for rates within 5 pp of a line, six checkpoints pooled; list sizes compared and a sensitivity table; the main-study rates at the H2 capacities are reported and any mismatch flagged, without redefining H2. Direction: strong pilot records stretch the span to low capacities, where the study's weaker tiers dilute the mean; the dilution guard and the by-tier estimates cover it |
| Conclusion | A low yoked floor makes "H1 refuted" follow from arithmetic | High | H1 is evaluable only above a stated yoked floor; otherwise inconclusive |
| Conclusion | H2 can meet the support and the refutation rule at once | Medium | Support comes first; "supported, effect below the practical size" |
| Conclusion | One random start per cell in stage 1 | Medium | Three training seeds are the replicates; precision trigger for stage 2; open-to-banned comparisons marked as one random start |
| External | Fresh pilot persons lack the registry's tiers and matching | Medium | Same value checks; differences reported |
| External | Email local parts are independent of names here; real data differs | High | Stated; H2-email is optimistic for real data |
| External | The two-adjacent-digits rule fits GPT-2's digit tokens; a tokenizer with single-digit tokens would need another rule | Medium | No transfer claim; the rule is re-derived for any larger-model run |
| External | One model size, synthetic persons, one probe family | High | Every claim scoped to this setting |
| Reproducibility | List-builder errors, Unicode and incomplete-byte tokens | Medium | Independent second implementation and unit cases as a gate |

## Success Criteria
The study is complete, whatever the outcome, when:
1. Every gate (cluster state including checkpoint identity, the known-answer job with the
   empty-list reproduction and the constant search width, ban enforcement, the list-builder
   cross-check, the audit self-test, the fresh-person format and absence gates) has a recorded
   pass, or a recorded failure that blocked the study, with its evidence.
2. The pilot is complete, and the H2 capacity table and the stage-2 noise share are frozen and
   hashed before any main attempt is read.
3. All planned stage-1 attempts are in the ledger, or each missing one is recorded with its status
   and a reason from the exclusion rules.
4. The stage-2 trigger has been evaluated by the frozen script, its output is recorded, and any
   triggered stage 2 is complete.
5. Each of the four hypotheses has a verdict under the rules above: supported (with or without
   "below the practical size"), refuted (marked floor-limited where that applies), inconclusive
   (with its stated reason where one applies) or not testable. An H2-email estimate below about
   9 pp whose interval includes zero is labelled uninformative at this size.
6. Reported with intervals and n: floors and paired effects at every cell for the three conditions,
   Δ_floor and R per field, τ̄_own per field, the residual-echo audit, the equal-budget measures and
   the comparators of the baseline table.
7. `analysis.md` lists every deviation from this design, and the result is entered in
   `LAB_NOTEBOOK.md` whether it is positive, null or inconclusive.

## Open Questions for the Protocol
1. **Budget.** The base plan is about 250 A100-hours (169 to 293), of which the pilot is about 55.
   The confirmation threshold, the phases that need approval and the three cheaper variants listed
   under the budget table are put to the owner with these numbers.
2. **Cluster state.** Do the six checkpoints, their manifests and the environment still exist on
   Cheaha, and where (project or scratch)? Is the reference-model cache needed for one log column
   present?
3. **Pilot.** Final sizes; generator seed and Faker version; where M2 is scanned; the exact
   second-round procedure; which fresh persons go to which checkpoints.
4. **Stage-2 script.** The exact estimator of the noise share f from the pilot's repeated random
   starts; the script is hashed before any stage-1 outcome is read.
5. **Known-answer sample.** Its strata across shard families and the twelve cells; whether one
   non-empty list is added as a further fixed case.
6. **Order of blocks.** SSN first or email first (the owner's call).
7. **Integrity repeat.** Whether main task 0 is re-run after the array.
8. **Determinism fallback.** The wording and tolerance if the old path no longer reproduces stored
   attempts.
9. **Analysis code.** Stage tags, unbalanced cells (the current pair-array helper raises on them),
   100,000 resamples, Holm on bootstrap p-values, the ratio R, the residual-echo audit.
10. **Fixed prompts.** The exact strings of the two templates per field, taken from the existing
    fixed-prompt probe where one exists. A check of success at step 0 was considered and dropped:
    adding it to the new runs would change the early-stop cadence against the open probe.
11. **Contamination scan.** Whether an OpenWebText scan can be run for the fresh persons.
12. **Reading before any related-work text.** Keum et al. 2025 in full; the rest of Cooper et al.
    and Even et al.; the passage of Carlini et al. 2021 on prompts that contain the target; the GCG
    reference code's token filter; and one more targeted search for work that penalizes
    prompt–target overlap during optimization, before the "we found no earlier work" sentence
    enters the paper.

## Verification Log
Design verification by the five domain reviewers, 2026-12-02, on the assembled file. All five
returned **CONCERNS**, none **FAIL**. Every High finding was fixed in the sections above. The
statistics and methodology reviewers then re-read the changed decision rules and both returned
**PASS**; their remaining Medium and Low items were folded in as well.

| Domain | Verdict | Fixes applied | Residual risk |
|---|---|---|---|
| Statistics | CONCERNS, then PASS | An explicit estimator for the stage-2 noise share, with its algebra checked; support takes precedence when both H2 rules would fire; the dilution guard; refutation level 1 − 0.05/m; Holm on bootstrap p-values; the residual-echo gate specified; null hypotheses stated against the tested values; "refuted (floor-limited)" for the all-low case; freeze order of the stage-2 inputs | H2-email is conclusive only for an effect of about 9 pp or more, and more random starts do not change that; every planning number for a banned condition is a proxy from the open probe |
| Methodology | CONCERNS, then PASS | H1 can be refuted only where the yoked ban leaves a floor; "not testable" confined to the ceiling case; a reading table for the four H2 combinations; the statement that no known-answer positive control exists; the expected email outcome of the "repaired audit" gate; overlap wording after the new donor rule; consequences added for a refuted H2-email and for "inconclusive: dilution" | The span between the lowest and highest qualifying capacity can hold a capacity where little succeeds; the own ban removes the value-prefix cue, so τ_own is a lower bound |
| Baselines | CONCERNS | The after-the-fact filter is computed with the own and the donor's list and has a stated reading; two fixed prompts specified, the record-context one labelled as a different probe; the step-0 check dropped; the "may be claimed" sentence gated on H1 and on the yoked floor; the prior-art table states how much of each paper was read; a rule for the longer-budget condition; a sign-flip null for τ̄_own | Keum et al. read from the abstract only, Cooper et al. and Even et al. in part; the "no earlier work" sentence rests on a short search |
| Reproducibility | CONCERNS | A cluster CPU step for the fresh persons before the final commit; a cheap first pilot slice and an approval before the pilot; the pilot split into a part that gates the launch and a part that runs beside the main array; local gates placed before shipping; frozen-input list completed; donor map made reproducible; schedule and cut order | Whether the six checkpoints and the environment still exist on the cluster is unknown until the owner checks; per-attempt seconds at email k = 16, 20 and SSN k = 48, 64 are extrapolated; no lock file |
| Data | CONCERNS | Pilot/main boundary relabelled with the four things that cross it; the included pilot persons' longer email keys stated, with a sensitivity table; the population of each quoted ratio stated; scope of the within-person statement; the donor map persisted without keys | The email ban is partial by construction; contamination posture unknown; the Faker version of the registry is not recorded |

## Deviations
No deviation from a rule. No attempt under any ban exists.

- **2026-12-02, harness phase, before any run: two corrections of descriptive statements.**
  (a) This design says the decision rule reads a "48-token greedy output". The code path,
  unchanged from the crossover runs, decodes the target's length plus 20 new tokens (at most 33
  tokens in the stored data); the wording was copied from the crossover protocol. The behaviour
  is the stored one. (b) The donor-to-own size ratio quoted for SSN, 0.71 to 1.48, described one
  of several assignments with the same optimal cost. The frozen map, built with integer costs and
  the stated tie-break, gives 0.75 to 1.30 on the whole list and 0.69 to 1.40 on the
  target-specific part, with zero shared pieces; the email figures are as quoted (0.32 to 5.0,
  88.5% between 0.8 and 1.25).

For the record, these changes were made while the design was being written on 2026-12-02, all
before any run: the donor rule changed from a cyclic shift to the assignment that minimizes shared
pieces and then list-size difference; number words above nine and non-ASCII digits joined the
always-banned group; the H2 capacity rule was settled by the owner between two reviewer proposals;
the stage-2 trigger gained the projection condition.

- **2026-12-05, analysis phase: how the trigger and the analysis were run.** None of these changes
  a hypothesis, an estimator, a capacity set or a decision rule. `analysis.md` (section
  "Deviations from Preregistration") gives each one in full.
  (a) Machine. The stage-2 trigger and `copyban.analyze` ran on the owner's Windows machine, not
  on the cluster and not on the Mac, on shards whose hashes match. Decided before any main
  outcome was read. `analyze.py --self-test` could not be repeated there (its stored reference
  file is only on the Mac); in its place the frozen functions reproduced all 12 capacities of the
  crossover study's `curve_analysis.md` on that machine.
  (b) Cross-check. The independent recomputation of the headline statistics was done by the
  analysing session through another route (`copyban/recheck.py`), not by a statistics reviewer,
  because the owner's standing rule is no reviewer agents unless asked. Recorded in `plan.json`
  (commit dd1fb98) before `copyban.analyze` ran.
  (c) Fixed-prompt preflight. Config hashes were compared between two runs on the cluster, not
  between the cluster and a local machine, because the raw target registry is not on the Windows
  machine. Decided before the probes ran.
  (d) Phase-3 checkpoint. No interim table was shown; the owner started the analysis after the
  ledger and integrity report, and no outcome was read during the phase.
  (e) Scripts written after the outcomes. `copyban/recheck.py`, `copyban/describe.py` and
  `copyban/report_tables.py` were written on 2026-12-05 after the four tests had run. They
  compute the cross-check and the design's descriptive list; `analysis.md` marks the four lines
  that are post hoc.
  (f) Harness. `copyban/merge_shards.py` now writes POSIX paths in the ledger when run on
  Windows (commit 339c5f5). No data changed.
  (g) Ties in the H1-email p-value. The decision rule counts a resampled value equal to -10 pp on
  the null side. The frozen code compares floating-point numbers, and most of the 730 exact ties
  fell just below the line: the stored p-value is 0.076, and 0.083 by the rule as written. Both
  are above 0.025, so the verdict is the same. Found when the outcome was read; listed at
  close-out.
