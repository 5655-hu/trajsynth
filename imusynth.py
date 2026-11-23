#!/usr/bin/env python3
"""imusynth - derive high-rate IMU streams from a synthetic trajectory.

Given a 1 Hz trajectory produced by trajsynth.py, emit
  * 50 Hz 3-axis accelerometer and gyroscope samples,
  * 1 Hz step counter and step detector events,
  * 1 Hz barometric pressure samples,
all stamped on the same clock as the trajectory.

The waveform is a gait-phase model (heel strike peak, toe-off peak,
opposite-signed lateral swing) rather than white noise, so accelerometer
peak counts track the step events. Standard library only.
"""

import argparse
import json
import math
import random

G = 9.81
HPA0 = 1013.25

PLACEMENT_GAIN = {"hand": 1.0, "pocket": 0.55, "armband": 0.8}


def pressure(h):
    return HPA0 * (1.0 - 2.25577e-5 * h) ** 5.25588


def step_events(points, stride):
    """Derive step timestamps from speed, using step length `stride`.

    Steps are placed at fractional times inside each 1 Hz interval so that
    consecutive events keep a realistic spacing (`cadence/60` seconds).
    """
    events = []
    carry = 0.0
    prev_t = points[0]["t"]
    for p in points:
        dt = max(p["t"] - prev_t, 1e-6)
        start = prev_t
        prev_t = p["t"]
        cadence = min(215.0, max(150.0, 60.0 * p["speed"] / stride))
        added = cadence / 60.0 * dt
        crossings = int(carry + added) - int(carry)
        for k in range(crossings):
            fraction = (math.floor(carry) + k + 1.0 - carry) / added
            events.append(start + fraction * dt)
        carry += added
    events.sort()
    return events


def build(trace, hz=50, placement="hand", stride=1.05, seed=1):
    rng = random.Random(seed)
    points = trace["points"]
    steps = step_events(points, stride)
    duration = points[-1]["t"]
    gain = PLACEMENT_GAIN.get(placement, 1.0)

    accel, gyro = [], []
    n = int(duration * hz)
    j = 0
    for i in range(n):
        t = i / hz
        while j + 1 < len(steps) and steps[j + 1] <= t:
            j += 1
        t0 = steps[j] if j < len(steps) and steps[j] <= t else t
        t1 = steps[j + 1] if j + 1 < len(steps) else t0 + 0.35
        period = max(0.22, t1 - t0)
        phase = max(0.0, (t - t0) / period)
        cadence = 60.0 / period
        amp = max(0.85, 1.45 - 0.28 * (cadence - 180.0) / 40.0) * gain

        heel = math.exp(-((phase - 0.10) / 0.045) ** 2)
        toe = math.exp(-((phase - 0.55) / 0.10) ** 2)

        az = G + amp * G * (0.85 * heel + 0.06 * toe)
        ay = 0.95 * gain * math.sin(2 * math.pi * phase) - 0.35 * gain * heel
        ax = 0.42 * gain * math.sin(math.pi * phase) * (1 if int(t / period) % 2 == 0 else -1)

        accel.append([round(t, 3),
                      round(ax + rng.gauss(0, 0.06), 3),
                      round(ay + rng.gauss(0, 0.06), 3),
                      round(az + rng.gauss(0, 0.09), 3)])
        gyro.append([round(t, 3),
                     round(rng.gauss(0, 0.05), 3),
                     round(0.9 * gain * math.sin(2 * math.pi * phase) + rng.gauss(0, 0.08), 3),
                     round(1.6 * gain * math.sin(2 * math.pi * phase + 0.6) + rng.gauss(0, 0.10), 3)])

    alt_at = {int(p["t"]): p["alt"] for p in points}
    counter, detector, baro = [], [], []
    seen = 0
    for t in range(1, int(duration) + 1):
        while seen < len(steps) and steps[seen] <= t:
            detector.append(round(steps[seen], 3))
            seen += 1
        counter.append([float(t), float(seen)])
        baro.append([float(t), round(pressure(alt_at.get(t, 10.0)) + rng.gauss(0, 0.03), 2)])

    return {
        "hz": hz,
        "duration": round(duration, 1),
        "placement": placement,
        "stride": stride,
        "steps": len(steps),
        "accel": accel,
        "gyro": gyro,
        "step_counter": counter,
        "step_detector": detector,
        "pressure": baro,
    }


def count_peaks(accel, threshold_g=1.35, min_gap=0.2):
    peaks, last = 0, -9.0
    for i in range(1, len(accel) - 1):
        if accel[i][3] > accel[i - 1][3] and accel[i][3] >= accel[i + 1][3]:
            if accel[i][3] > G * threshold_g and accel[i][0] - last > min_gap:
                peaks += 1
                last = accel[i][0]
    return peaks


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace")
    ap.add_argument("--hz", type=int, default=50)
    ap.add_argument("--placement", default="hand", choices=sorted(PLACEMENT_GAIN))
    ap.add_argument("--stride", type=float, default=1.05)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    with open(a.trace, encoding="utf-8") as fh:
        trace = json.load(fh)
    out = a.out or a.trace.replace(".json", ".imu.json")
    stream = build(trace, a.hz, a.placement, a.stride, a.seed)

    with open(out, "w", encoding="utf-8") as fh:
        json.dump(stream, fh, separators=(",", ":"))

    print(json.dumps({
        "out": out,
        "samples": len(stream["accel"]),
        "steps": stream["steps"],
        "accel_peaks": count_peaks(stream["accel"]),
        "cadence_avg_spm": round(stream["steps"] / (stream["duration"] / 60.0), 1),
        "az_range": [min(p[3] for p in stream["accel"]),
                     max(p[3] for p in stream["accel"])],
        "pressure_range": [stream["pressure"][0][1], stream["pressure"][-1][1]],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
