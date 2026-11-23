# Evaluation protocol: cross-generator generalisation

The useful question about a trajectory-authenticity detector is not
"can it separate one synthetic family from real data", but **"does it still
work on a generator it has never seen"**. A model that memorises the fingerprint
of `F1_stadium_fast` and collapses on `F3_circle_slow` has measured nothing.

This protocol makes that failure visible.

## 1. Data and splits

Corpus from `make_corpus.py`, five families, `n` traces each (recommend `n >= 50`).

Primary split: **leave-one-family-out (LOFO)**. Five folds; in fold *k* the
model trains on the other four families and is tested on family *k*.

Secondary split: **within-family holdout** (80/20 by seed) as an upper bound.
The gap between the two numbers is the generalisation cost, and it is the result
worth reporting.

Real traces, if available, form a separate `REAL` class used only at test time,
never for tuning.

## 2. Baselines

| Id | Model | Input |
|---|---|---|
| B0 | hand-coded rules (pace consistency, closure distance, band radius) | trace |
| B1 | logistic regression | `features.csv` |
| B2 | gradient boosting (LightGBM / XGBoost) | `features.csv` |
| B3 | 1D-CNN or TCN over resampled points | raw `(t, x, y, v, heading)` |
| B4 | B2 restricted to geometry-only or kinematics-only features | `features.csv` subset |

B0 exists to show what a rule set costs in false positives. B4 exists to show
which feature group carries the signal.

## 3. Metrics

- AUROC (threshold-free, primary).
- TPR at FPR = 1% (what an operator would actually tolerate).
- Macro-F1 at the threshold chosen on the validation fold only.

Report mean ± std across the five LOFO folds, plus a per-fold table. A single
average without the per-fold spread hides exactly the collapse this protocol is
looking for.

## 4. Controls against self-deception

1. **Normalise before you compare.** Families differ in duration and size. Use
   ratio features (`closure_ratio`, `band_ratio`, `speed_cv`) and per-kilometre
   quantities; raw `duration_s` and `dist_m` leak family identity for free.
2. **Ablate.** Geometry-only, kinematics-only, all. If geometry-only wins, the
   model is detecting loop shape, not authenticity.
3. **Seed discipline.** `make_corpus.py` uses `seed + i`, so traces across
   families are not independent samples. Never tune per trace; never split by
   trace index within a family.
4. **Report the negative folds.** If one family collapses to AUROC < 0.6, that
   fold is the finding, not an outlier to drop.
5. **Freeze the threshold.** Pick it on validation, apply it unchanged to the
   held-out family.

## 5. Reporting template

| Fold (held out) | Trained on | AUROC | TPR@1%FPR | Macro-F1 | Notes |
|---|---|---|---|---|---|
| F1_stadium_fast | F2–F5 | | | | |
| F2_stadium_mid | F1,F3–F5 | | | | |
| F3_circle_slow | F1,F2,F4,F5 | | | | |
| F4_short_noisy | F1–F3,F5 | | | | |
| F5_long_mixed | F1–F4 | | | | |
| mean ± std | | | | | |

Plus one paragraph on which family collapsed and the most likely reason
(geometry, noise level, dropout rate, duration).

## 6. Known failure modes worth writing up

- Geometry-only models latch onto loop shape and fail the moment the family
  changes from stadium to circle.
- Noise-level features are partly a proxy for dropout, so they conflate two
  independent causes.
- Duration-normalised pace features are stable across families and therefore
  weak discriminators — expect them to carry little weight.
- If AUROC on the held-out family is close to within-family AUROC, suspect
  leakage through a size or duration feature before celebrating.
