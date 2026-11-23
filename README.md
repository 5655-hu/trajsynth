# trajsynth

Parametric synthetic running-trajectory generator, paired with a gait-phase IMU
synthesiser and a **cross-generator evaluation protocol** for trajectory
authenticity / anti-spoofing research.

Everything is standard-library Python: no dependencies, no data download.

> 中文摘要：一套参数化的合成跑步轨迹生成器（体育场形 / 圆形闭环），可派生
> 50 Hz 加速度计与陀螺仪序列，并附带"按生成器族留一"的评测协议。用途是给
> 轨迹分析算法（地图匹配、压缩、聚类、真伪判别）提供可控、带标签的测试基准。

## What this is

- A generator of closed-loop running traces at 1 Hz with configurable geometry,
  pace band, GNSS-like noise (white jitter + slow bias drift), altitude drift
  and signal dropout.
- A gait-phase model that turns a trace into 50 Hz accelerometer / gyroscope
  samples plus 1 Hz step-counter, step-detector and barometer streams, stamped
  on the same clock as the trajectory.
- A labelled corpus builder with five generator families, and a protocol for
  measuring how well a detector generalises to a family it has never seen.

## What this is not

- Not a recorder, and not a model of any specific attendance or fitness
  application. It does not target any deployed verification system, and it
  deliberately contains no per-application tuning.
- Not a physics-based simulator: the gait waveform is a parametric approximation
  (heel-strike and toe-off peaks), not rigid-body dynamics from motion capture.

## Files

| File | Role |
|---|---|
| `trajsynth.py` | trace generator, 1 Hz, stadium/circle geometry, optional GPX |
| `imusynth.py` | trace → 50 Hz IMU + step counter + barometer |
| `make_corpus.py` | builds the labelled multi-family corpus + `manifest.csv` |
| `features.py` | geometric / kinematic descriptor extraction → CSV |
| `PROTOCOL.md` | cross-generator evaluation protocol and reporting template |

## Quickstart

```bash
# one trace, 1600 m on a 400 m stadium loop, 5:50/km
python trajsynth.py --perimeter 400 --laps 4 --pace 350 --seed 7 \
    --out trace.json --gpx trace.gpx

# derive the IMU layer
python imusynth.py trace.json --placement hand --out trace.imu.json

# a 5-family corpus, 25 traces each, with IMU streams
python make_corpus.py --n 25 --out corpus --imu

# descriptor table for classification experiments
python features.py corpus --out features.csv
```

Useful knobs on `trajsynth.py`: `--perimeter`, `--laps`, `--pace` (s/km),
`--ratio` (semicircle radius / max radius; 1.0 gives a circle), `--noise`
(relative speed sigma), `--dropout` (per-sample missing probability),
`--anchor "lat,lon"`, `--alt`, `--seed`.

## Trace schema

```json
{
  "meta": {"generator": "trajsynth", "perimeter": 400.0, "laps": 4.0,
           "pace_target": 350.0, "noise": 0.03, "dropout": 0.0,
           "radius_ratio": 0.7, "curve": "stadium",
           "anchor": [0.0, 0.0], "distance_m": 1600.0, "seed": 7},
  "points": [{"t": 1, "lat": 0.0, "lon": 0.0, "speed": 2.857,
              "bearing": 90.0, "alt": 10.0}]
}
```

`t` is seconds from the start. `speed` is m/s, `bearing` degrees clockwise from
north, `alt` metres. Dropout removes points but keeps the clock running, which
produces genuine gaps rather than resampled ones.

## Corpus families

| Family | Geometry | Perimeter × laps | Pace | Noise | Dropout |
|---|---|---|---|---|---|
| `F1_stadium_fast` | stadium | 400 × 4 | 5:30/km | 0.020 | 0 |
| `F2_stadium_mid` | stadium | 400 × 4 | 6:00/km | 0.040 | 0.5% |
| `F3_circle_slow` | circle | 200 × 6 | 6:30/km | 0.060 | 2% |
| `F4_short_noisy` | stadium | 250 × 3 | 7:00/km | 0.090 | 5% |
| `F5_long_mixed` | stadium | 500 × 5 | 5:45/km | 0.055 | 3% |

The families are deliberately different in geometry, duration and noise level.
That is the point: a detector tuned on one family is a different model from one
that transfers. See `PROTOCOL.md`.

## Positioning

Synthetic trajectory generation is an established line of work: Brinkhoff's
network-based generator and BerlinMOD for moving-object benchmarks, MNTG as a
web wrapper, and more recently TrajGen for corner-case trajectory datasets.
Synthetic IMU generation is similarly mature: IMUSim from motion capture,
IMUGPT from text, WIMUSim from physics simulation.

What is less covered is the intersection this repository targets: a *small,
dependency-free, single-activity* generator whose output is explicitly paired
with a **family-held-out evaluation protocol**, so that generalisation to an
unseen generator is measured rather than assumed. Detection-side work it is
meant to be used against includes sensor/trajectory consistency models
(DeepPOSE-style reconstruction), graph-based trajectory anomaly detection, and
production fitness-platform pipelines that combine rule-based and learned
checks.

## Limitations

- Single activity (running on closed loops), single device assumption.
- No multipath / urban canyon / tunnel model beyond dropout and bias drift.
- Gait waveform is parametric, not biomechanically derived; it will not match a
  real accelerometer trace sample-for-sample.
- No real-world traces are included. Any real/synthetic comparison has to be
  collected separately, which makes the protocol a benchmark harness rather
  than a labelled dataset.

## Scope and ethics

This code is for algorithm evaluation and defensive research: measuring how
trajectory-authenticity detectors behave on synthetic inputs, and where they
fail. Submitting synthetic records as real activity to any accountability
system is outside the intended use and is not supported by this project.

## License

MIT. See `LICENSE`.

## References

- Brinkhoff, T. A framework for generating network-based moving objects (2002).
- Düntgen, C., Behr, T., Güting, R. H. BerlinMOD: a benchmark for moving object
  databases. VLDB Journal (2009).
- Walther, P. et al. TrajGen: interactive trajectory generation in the browser.
  MDM (2026).
- Young, A. D. et al. IMUSim: a simulation environment for inertial sensing.
- Leng, Z. et al. IMUGPT: generating virtual on-body accelerometer data from
  textual descriptions.
- Huang, Z. et al. Physically plausible data augmentations for wearable
  IMU-based HAR using physics simulation (WIMUSim).
- Xu, Q. et al. DeepPOSE: detecting GPS spoofing attacks via deep recurrent
  neural networks.
