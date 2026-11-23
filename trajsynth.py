#!/usr/bin/env python3
"""trajsynth - parametric synthetic running-trajectory generator.

Generates 1 Hz geodetic point streams along closed loop geometry
(stadium / circle) with configurable speed profile, GNSS-like noise
(white jitter plus slow bias drift), altitude drift and signal dropout.

Intended for benchmarking trajectory analysis algorithms: map matching,
compression, clustering, stay-point detection and authenticity /
anti-spoofing classifiers. Standard library only.
"""

import argparse
import json
import math
import random

M_PER_DEG = 111320.0


def stadium_point(s, perimeter, r):
    """Point at arc length s on a stadium curve of given perimeter."""
    straight = (perimeter - 2.0 * math.pi * r) / 2.0
    s = s % perimeter
    if s < straight:
        return -straight / 2.0 + s, -r
    s -= straight
    if s < math.pi * r:
        th = -math.pi / 2.0 + s / r
        return straight / 2.0 + r * math.cos(th), r * math.sin(th)
    s -= math.pi * r
    if s < straight:
        return straight / 2.0 - s, r
    s -= straight
    th = math.pi / 2.0 + s / r
    return -straight / 2.0 + r * math.cos(th), r * math.sin(th)


def choose_radius(perimeter, ratio):
    rmax = perimeter / (2.0 * math.pi)
    return max(6.0, min(rmax * ratio, rmax))


def build(perimeter=400.0, laps=4, pace=350.0, seed=1, noise=0.03,
          dropout=0.0, anchor=(0.0, 0.0), ratio=0.7, alt0=10.0,
          start_ramp=40.0):
    """Return a trace dict. pace is seconds per km; noise is relative sigma."""
    rng = random.Random(seed)
    total = perimeter * laps
    r = choose_radius(perimeter, ratio)
    v0 = 1000.0 / pace
    lat0, lon0 = anchor
    coslat = math.cos(math.radians(lat0))

    bias = [0.0, 0.0]
    alt = alt0
    dist = 0.0
    t = 0
    prev = None
    bearing = None
    points = []

    while dist < total:
        t += 1
        ramp = 0.45 + 0.55 * min(t / start_ramp, 1.0)
        remain = (total - dist) / v0
        if remain < 60.0:
            ramp *= max(0.55, remain / 60.0)

        v = v0 * ramp * (1.0 + rng.gauss(0.0, noise))
        v = min(max(v, v0 * 0.85), v0 * 1.15)
        v = max(v, 1.0)

        x, y = stadium_point(dist, perimeter, r)
        bias[0] += rng.gauss(0.0, 0.004)
        bias[1] += rng.gauss(0.0, 0.004)
        x += bias[0] + rng.gauss(0.0, 0.22)
        y += bias[1] + rng.gauss(0.0, 0.22)

        lat = lat0 + y / M_PER_DEG
        lon = lon0 + x / (M_PER_DEG * coslat)

        if prev is None:
            b = 90.0
        else:
            b = math.degrees(math.atan2(x - prev[0], y - prev[1])) % 360.0
            if bearing is not None:
                delta = (b - bearing + 540.0) % 360.0 - 180.0
                b = (bearing + max(-30.0, min(30.0, delta))) % 360.0
        bearing = b
        prev = (x, y)

        alt = min(alt0 + 1.2, max(alt0 - 1.2, alt + rng.gauss(0.0, 0.12)))

        if rng.random() >= dropout:
            points.append({
                "t": t,
                "lat": round(lat, 7),
                "lon": round(lon, 7),
                "speed": round(v, 3),
                "bearing": round(b, 2),
                "alt": round(alt, 2),
            })

        dist += v

    meta = {
        "generator": "trajsynth",
        "perimeter": perimeter,
        "laps": laps,
        "pace_target": pace,
        "noise": noise,
        "dropout": dropout,
        "radius_ratio": ratio,
        "curve": "circle" if r >= perimeter / (2.0 * math.pi) - 1e-6 else "stadium",
        "anchor": [lat0, lon0],
        "distance_m": round(total, 1),
        "seed": seed,
    }
    return {"meta": meta, "points": points}


def to_gpx(trace, name="trajsynth"):
    rows = []
    for p in trace["points"]:
        rows.append(
            '<trkpt lat="{:.7f}" lon="{:.7f}"><ele>{:.2f}</ele>'
            "<time>1970-01-01T00:00:{:02d}Z</time><speed>{:.3f}</speed>"
            "<course>{:.2f}</course></trkpt>".format(
                p["lat"], p["lon"], p["alt"], int(p["t"]) % 60, p["speed"], p["bearing"])
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<gpx version="1.1" creator="trajsynth" '
        'xmlns="http://www.topografix.com/GPX/1/1">\n'
        f"<trk><name>{name}</name><trkseg>\n"
        + "\n".join(rows)
        + "\n</trkseg></trk></gpx>\n"
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--perimeter", type=float, default=400.0)
    ap.add_argument("--laps", type=float, default=4.0)
    ap.add_argument("--pace", type=float, default=350.0, help="seconds per km")
    ap.add_argument("--ratio", type=float, default=0.7, help="semicircle radius / max radius")
    ap.add_argument("--noise", type=float, default=0.03)
    ap.add_argument("--dropout", type=float, default=0.0)
    ap.add_argument("--anchor", default="0,0")
    ap.add_argument("--alt", type=float, default=10.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gpx", default=None)
    a = ap.parse_args()

    lat, lon = (float(v) for v in a.anchor.split(","))
    trace = build(perimeter=a.perimeter, laps=a.laps, pace=a.pace, seed=a.seed,
                  noise=a.noise, dropout=a.dropout, anchor=(lat, lon),
                  ratio=a.ratio, alt0=a.alt)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(trace, fh, ensure_ascii=False)
    if a.gpx:
        with open(a.gpx, "w", encoding="utf-8") as fh:
            fh.write(to_gpx(trace))
    print(json.dumps({"out": a.out, "points": len(trace["points"]),
                      "curve": trace["meta"]["curve"],
                      "duration_s": trace["points"][-1]["t"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
