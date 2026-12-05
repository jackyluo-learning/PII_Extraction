# PII_Extraction — Lab Notebook

## Lab Notebook

One entry per completed study, newest first. Five lines each: Question, Finding, Evidence, Caveat,
Cost. A refuted hypothesis gets an entry of exactly the same standing as a supported one.

### 2026-12-05: copy_ban_20261202 (copy-ban probe on the six crossover checkpoints)

- **Question:** If context-free GCG may not place tokens that carry pieces of the target value in
  the prompt, does success on records that were not trained on (the forcing floor) fall more than
  under an equally built ban made from another person's value, and does the paired effect of
  training then become visible?
- **Finding:** H1-SSN supported, H1-email inconclusive, H2-SSN supported, H2-email supported. For
  SSN, prompt echo is the main source of the forcing floor at this budget, and the restricted
  probe shows a small effect of training that the open probe does not show. For email the
  restricted probe makes training more visible; it is not a repaired audit.
- **Evidence:** SSN floor 49.3% under the yoked ban and 11.6% under the own ban; Delta_floor =
  -37.7 pp, 95% interval [-43.0, -32.5], 50 pairs; removed share R = 0.76 [0.72, 0.81]. Email
  Delta_floor = -12.0 pp [-14.9, -9.2], 48 pairs, against a threshold of -10 pp. Paired effect
  under the own ban: SSN +5.6 pp [+2.3, +8.8] (replicates +8.8, +2.7, +5.2; open probe -0.4 pp
  [-3.7, +2.8] on the shared capacities); email +20.4 pp [+15.5, +25.5] (open probe +8.0 pp).
  Four tests, Holm at 0.025 one-sided, pair-cluster bootstrap. `analysis.md` in the study folder.
- **Caveat:** The SSN effect is small, was not expected, rests on one random start and is not
  replicated; it is absent at k = 64 and is +1.1 pp [-3.1, +5.2] for records repeated 5 times.
  Own-ban success is limited by the 200-step budget (pilot: +15 to +20 pp by step 600). The email
  ban is partial and its residual echo is not clean. GPT-2 124M, synthetic persons, one corpus.
  The cross-check and the review were done by the analysing session, not by an independent
  reviewer.
- **Cost:** 182.6 A100-hours (NVIDIA A100 80GB, UAB Cheaha), 230 runs, of about 252 planned;
  stage 2 was not triggered. No retraining.
