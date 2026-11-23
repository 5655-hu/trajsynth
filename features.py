#!/usr/bin/env python3
"""features.py - geometric and kinematic descriptors for trajectory traces.

Reads a corpus directory produced by make_corpus.py (or any tree of
trajsynth JSON files), writes one CSV row per trace, ready for a
classifier in the cross-generator evaluation protocol.
"""

import argparse
import csv
import json
import math
import os

M_PER_DEG = 111320.0


def _heading_delta(a, b):
    return abs((b - a + 540.0) % 360.0 - 180.0)


def describe(trace):
    pts = trace["points"]
    if len(pts) < 3:
        return {}
    lat0, lon0 = pts[0]["lat"], pts[0]["lon"]
    coslat = math.cos(math.radians(lat0))
    xs = [(p["lon"] - lon0) * M_PER_DEG * coslat for p in pts]
    ys = [(p["lat"] - lat0) * M_PER_DEG for p in pts]

    dist = sum(p["speed"] for p in pts[1:])
    duration = pts[-1]["t"] - pts[0]["t"]
    pace = duration / max(dist / 1000.0, 1e-6)
    speeds = [p["speed"] for p in pts]
    v_mean = sum(speeds) / len(speeds)

    closure = math.hypot(xs[-1], ys[-1])
    band = max(math.hypot(x, y) for x, y in zip(xs, ys))

    jumps = [_heading_delta(pts[i - 1]["bearing"], pts[i]["bearing"])
             for i in range(1, len(pts))]

    alts = [p["alt"] for p in pts]

    return {
        "n_points": len(pts),
        "duration_s": round(duration, 1),
        "dist_m": round(dist, 1),
        "pace_s_per_km": round(pace, 1),
        "pace_std": round(_std([p["speed"] for p in pts[1:]]) * duration / max(dist / 1000.0, 1e-6), 2),
        "v_mean": round(v_mean, 3),
        "v_max": round(max(speeds), 3),
        "speed_cv": round(_std(speeds) / max(v_mean, 1e-6), 3),
        "closure_m": round(closure, 1),
        "closure_ratio": round(closure / max(dist, 1e-6), 4),
        "band_m": round(band, 1),
        "band_ratio": round(band / max(dist, 1e-6), 4),
        "heading_jump_max": round(max(jumps) if jumps else 0.0, 2),
        "heading_jump_mean": round(sum(jumps) / len(jumps), 2),
        "alt_range": round(max(alts) - min(alts), 2),
    }


def _std(values):
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", help="corpus directory")
    ap.add_argument("--out", default="features.csv")
    a = ap.parse_args()

    rows, fields = [], None
    for dirpath, _, filenames in os.walk(a.root):
        for name in sorted(filenames):
            if not name.endswith(".json") or name.endswith(".imu.json"):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as fh:
                trace = json.load(fh)
            if "points" not in trace:
                continue
            family = os.path.basename(os.path.abspath(dirpath))
            row = {"file": os.path.relpath(path, a.root), "family": family}
            row.update(describe(trace))
            rows.append(row)
            fields = fields or list(row)

    with open(a.out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(json.dumps({"out": a.out, "rows": len(rows),
                      "families": sorted({r["family"] for r in rows})},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
