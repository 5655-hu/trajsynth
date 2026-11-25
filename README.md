# trajsynth

Parametric synthetic running-trajectory generator, paired with a gait-phase IMU
synthesiser and a **cross-generator evaluation protocol** for trajectory
authenticity / anti-spoofing research.

Everything is standard-library Python: no dependencies, no data download.

> **中文注释（全文导读）**：这是一个参数化的"合成跑步轨迹"生成器。给定跑道周长、
> 圈数、目标配速、噪声强度与丢点率，它生成一条 1 Hz 的闭环轨迹（体育场形或圆形），
> 并可由轨迹派生出 50 Hz 的加速度计 / 陀螺仪序列，以及 1 Hz 的计步、气压序列。
> 另外附带一套"按生成器族留一"（leave-one-family-out）的评测协议，用来量化轨迹真伪
> 判别模型在没见过的生成器上还能不能泛化。实现全部使用标准库：不装依赖、不下载数据。
> 下文保留英文原文，每节之后附中文注释。

## What this is / 这个仓库包含什么

- A generator of closed-loop running traces at 1 Hz with configurable geometry,
  pace band, GNSS-like noise (white jitter + slow bias drift), altitude drift
  and signal dropout.
- A gait-phase model that turns a trace into 50 Hz accelerometer / gyroscope
  samples plus 1 Hz step-counter, step-detector and barometer streams, stamped
  on the same clock as the trajectory.
- A labelled corpus builder with five generator families, and a protocol for
  measuring how well a detector generalises to a family it has never seen.

> **中文注释**：三件事——①按参数生成轨迹；②把轨迹派生成传感器序列；③按五个语料族
> 批量造带标签的语料，并定义"留一族"的评测协议。轨迹侧可控的量有几何（体育场 / 圆形）、
> 配速带、类 GNSS 噪声（白噪声 + 缓慢偏置漂移）、高度漂移、丢点；传感器侧的关键点是
> 时间戳与轨迹同源，不会出现"位置在动、加速度恒定"的典型破绽。

## What this is not / 它不是什么

- Not a recorder, and not a model of any specific attendance or fitness
  application. It does not target any deployed verification system, and it
  deliberately contains no per-application tuning.
- Not a physics-based simulator: the gait waveform is a parametric approximation
  (heel-strike and toe-off peaks), not rigid-body dynamics from motion capture.

> **中文注释**：这一节是边界声明，很重要。它不是录制器，也不针对任何已上线的打卡 /
> 健身 App 建模或调参——代码里没有任何"对齐某 App 阈值"的逻辑。它也不是物理仿真器：
> 步态波形是参数化近似（触地峰 + 蹬伸峰），不是动捕数据驱动的刚体动力学。

## Files / 文件

| File 文件 | Role 作用 |
|---|---|
| `trajsynth.py` | trace generator, 1 Hz, stadium/circle geometry, optional GPX（轨迹生成器，可导出 GPX） |
| `imusynth.py` | trace → 50 Hz IMU + step counter + barometer（轨迹 → 传感器序列） |
| `make_corpus.py` | builds the labelled multi-family corpus + `manifest.csv`（批量语料 + 清单） |
| `features.py` | geometric / kinematic descriptor extraction → CSV（描述子提取） |
| `PROTOCOL.md` | cross-generator evaluation protocol and reporting template（评测协议与报告模板） |

> **中文注释**：五个文件就是一条流水线：`trajsynth.py` 出轨迹 → `imusynth.py` 出传感器
> 层 → `make_corpus.py` 批量成族 → `features.py` 抽特征 → `PROTOCOL.md` 规定怎么评。

## Quickstart / 快速开始

```bash
# one trace, 1600 m on a 400 m stadium loop, 5:50/km
# 单条轨迹：400 m 跑道 × 4 圈 = 1600 m，配速 5:50 / km
python trajsynth.py --perimeter 400 --laps 4 --pace 350 --seed 7 \
    --out trace.json --gpx trace.gpx

# derive the IMU layer
# 派生传感器层（placement 可选 hand / pocket / armband）
python imusynth.py trace.json --placement hand --out trace.imu.json

# a 5-family corpus, 25 traces each, with IMU streams
# 五族语料，每族 25 条，同时生成传感器序列
python make_corpus.py --n 25 --out corpus --imu

# descriptor table for classification experiments
# 抽 15 列描述子，输出给分类实验用
python features.py corpus --out features.csv
```

Useful knobs on `trajsynth.py`: `--perimeter`, `--laps`, `--pace` (s/km),
`--ratio` (semicircle radius / max radius; 1.0 gives a circle), `--noise`
(relative speed sigma), `--dropout` (per-sample missing probability),
`--anchor "lat,lon"`, `--alt`, `--seed`.

> **中文注释**：参数含义——`--perimeter` 跑道周长；`--laps` 圈数；`--pace` 配速（秒/公里）；
> `--ratio` 半圆半径与最大半径之比，取 1.0 就退化成圆形；`--noise` 速度的相对噪声；
> `--dropout` 每个采样点的丢失概率；`--anchor` 经纬度锚点；`--alt` 海拔；`--seed` 随机种子。
> 同一条种子 + 同一组参数 → 完全可复现。

## Trace schema / 轨迹数据结构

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

> **中文注释**：`t` 是从起点算起的秒数；`speed` 为 m/s；`bearing` 是以正北为 0、
> 顺时针为正的角度；`alt` 为米。丢点只删点、时钟照走，所以产生的是"真实缺口"，
> 而不是重采样后的均匀点列——这一点对评测很关键，均匀重采样会抹掉检测器最依赖的
> 间隔统计特征。

## Corpus families / 五个语料族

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

> **中文注释**：五族刻意在几何、时长、噪声、丢点上拉开差距。目的不是"多造数据"，
> 而是让"在一个族上调出来的检测器"与"能跨族迁移的检测器"成为两个可区分的模型。
> 评测按族留一进行，具体流程与报告模板见 `PROTOCOL.md`。

## Positioning / 与已有工作的关系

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

> **中文注释**：合成轨迹并不是新方向——Brinkhoff 的网络生成器、BerlinMOD、
> MNTG、以及较新的 TrajGen 都已占位；合成 IMU 同样成熟——IMUSim（动捕驱动）、
> IMUGPT（文本驱动）、WIMUSim（物理仿真）。本仓库的差异点在于"小、无依赖、
> 单一活动"，并且输出显式绑定"族留一"评测协议：泛化能力是被测出来的，不是假设的。
> 它面向的检测侧工作包括传感器 / 轨迹一致性模型（DeepPOSE 式重建）、图方法轨迹异常
> 检测、以及规则 + 学习混合的生产级流水线。

## Limitations / 局限

- Single activity (running on closed loops), single device assumption.
- No multipath / urban canyon / tunnel model beyond dropout and bias drift.
- Gait waveform is parametric, not biomechanically derived; it will not match a
  real accelerometer trace sample-for-sample.
- No real-world traces are included. Any real/synthetic comparison has to be
  collected separately, which makes the protocol a benchmark harness rather
  than a labelled dataset.

> **中文注释**：四条要如实写进任何引用它的论文里：只覆盖"闭环跑步 + 单设备"；
> 没有多径 / 城市峡谷 / 隧道的建模，只有丢点和偏置漂移；步态是参数化波形，不与真实
> 加速度序列逐点对齐；仓库不含真实轨迹，真实/合成对比必须自行采集，所以它是评测台，
> 不是标注数据集。

## Scope and ethics / 用途与边界

This code is for algorithm evaluation and defensive research: measuring how
trajectory-authenticity detectors behave on synthetic inputs, and where they
fail. Submitting synthetic records as real activity to any accountability
system is outside the intended use and is not supported by this project.

> **中文注释**：用途限定在算法评测与防御性研究——测检测器在合成输入上的行为与失效边界。
> 把合成记录当作真实活动提交给任何考核系统，不在本项目支持范围内。

## License / 许可

MIT. See `LICENSE`.

## References / 参考文献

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
