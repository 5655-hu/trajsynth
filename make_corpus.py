#!/usr/bin/env python3
"""make_corpus.py - build a labelled multi-family synthetic trace corpus.

Each family varies geometry, pace band, GNSS noise and dropout so that a
classifier trained on some families can be evaluated on a held-out family
(cross-generator generalisation). Optionally derives IMU streams.
"""

import argparse
import csv
import json
import os

import imusynth
import trajsynth

FAMILIES = {
    "F1_stadium_fast": dict(perimeter=400.0, laps=4.0, pace=330.0,
                            noise=0.020, dropout=0.0, ratio=0.55),
    "F2_stadium_mid": dict(perimeter=400.0, laps=4.0, pace=360.0,
                           noise=0.040, dropout=0.005, ratio=0.72),
    "F3_circle_slow": dict(perimeter=200.0, laps=6.0, pace=390.0,
                           noise=0.060, dropout=0.02, ratio=1.0),
    "F4_short_noisy": dict(perimeter=250.0, laps=3.0, pace=420.0,
                           noise=0.090, dropout=0.05, ratio=0.68),
    "F5_long_mixed": dict(perimeter=500.0, laps=5.0, pace=345.0,
                          noise=0.055, dropout=0.03, ratio=0.9),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=20, help="traces per family")
    ap.add_argument("--out", default="corpus")
    ap.add_argument("--seed", type=int, default=1000)
    ap.add_argument("--anchor", default="0,0")
    ap.add_argument("--imu", action="store_true", help="also write IMU streams")
    ap.add_argument("--families", default=",".join(sorted(FAMILIES)))
    a = ap.parse_args()

    lat, lon = (float(v) for v in a.anchor.split(","))
    chosen = [f.strip() for f in a.families.split(",") if f.strip() in FAMILIES]
    if not chosen:
        raise SystemExit("no valid family selected")

    manifest = []
    for fam in chosen:
        cfg = dict(FAMILIES[fam])
        fam_dir = os.path.join(a.out, fam)
        os.makedirs(fam_dir, exist_ok=True)
        for i in range(a.n):
            seed = a.seed + i
            trace = trajsynth.build(anchor=(lat, lon), seed=seed, **cfg)
            name = f"tr_{i:03d}.json"
            path = os.path.join(fam_dir, name)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(trace, fh, ensure_ascii=False)

            row = {"file": os.path.relpath(path, a.out), "family": fam,
                   "seed": seed, "distance_m": trace["meta"]["distance_m"],
                   "pace_target": cfg["pace"], "noise": cfg["noise"],
                   "dropout": cfg["dropout"], "curve": trace["meta"]["curve"]}

            if a.imu:
                stream = imusynth.build(trace, seed=seed)
                imu_path = path.replace(".json", ".imu.json")
                with open(imu_path, "w", encoding="utf-8") as fh:
                    json.dump(stream, fh, separators=(",", ":"))
                row["imu_steps"] = stream["steps"]

            manifest.append(row)
            print(f"{fam} {name} pts={len(trace['points'])}")

    with open(os.path.join(a.out, "manifest.csv"), "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(manifest[0]))
        writer.writeheader()
        writer.writerows(manifest)

    print(json.dumps({"families": chosen, "per_family": a.n,
                      "total": len(manifest), "out": a.out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
