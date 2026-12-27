"""Replay the frozen judgments and reproduce the report without network access."""

import argparse
import csv
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .screen import choose, gap, opp, score, screen

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("DS", "GLM", "Haiku")
METHODS = ("initial", "solo", "debate", "hybrid")
LABELS = ("Initial Prediction", "Solo Review", "Multi-Model Debate", "Hybrid Review")


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def save(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def verify(folder):
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        checksum, name = line.split()
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {name}")


def threshold(path):
    spreads = []
    for row in read(path):
        values = [int(row[m]) for m in MODELS]
        spreads.append(max(values) - min(values))
    # The higher order statistic, matching quantile(..., method="higher").
    return sorted(spreads)[math.ceil(0.9 * (len(spreads) - 1))]


def load_notes(path):
    notes = defaultdict(dict)
    for r in read(path):
        key = (r["case"], int(r["step"]), r["arm"])
        model = r["model"]
        p, e, v = (int(r[k]) for k in ("score", "evidence", "reason"))
        if (
            model not in MODELS
            or model in notes[key]
            or not (0 <= p <= 100 and 1 <= e <= 3 and 1 <= v <= 12)
        ):
            raise ValueError(f"Invalid or duplicate judgment: {key}")
        notes[key][model] = (p, e, v)
    return {key: [items[m] for m in MODELS] for key, items in notes.items()}


def review(initial, notes, cut):
    """Route on forecasts alone. No return or price availability enters the screen."""
    flags = screen(initial, cut)
    for case, first in initial.items():
        flag = flags[case]
        peer = solo = first
        rounds = 0
        if any(flag.values()):
            for step in (1, 2):
                rounds = step
                peer = notes.pop((case, step, "peer"))
                solo = notes.pop((case, step, "solo"))
                if not (gap(peer) > cut and opp(peer)):
                    break
        branch = solo if flag["cross"] else peer
        yield dict(
            case=case,
            rounds=rounds,
            wide=flag["wide"],
            cross=flag["cross"],
            rank=flag["k1"] or flag["k3"],
            neutral=any(p == 50 for p, _, _ in first),
            initial=score(first),
            solo=score(solo),
            debate=score(peer),
            hybrid=score(branch),
        )


def reconstruct(folder):
    verify(folder)
    cut = threshold(folder / "calibration.csv")
    notes = load_notes(folder / "judgments.csv")
    daily = defaultdict(dict)
    for case, step, arm in list(notes):
        if step == 0 and arm == "initial":
            daily[case[:8]][case] = notes.pop((case, step, arm))
    panel = []
    for day, cases in sorted(daily.items()):
        if len(cases) != 20:
            raise ValueError(f"Expected twenty forecasts on {day}")
        panel.extend(review(cases, notes, cut))
    if notes:
        raise ValueError("Unexpected reviews outside the paired schedule")
    # Join labels only after both paths and hybrid assignments are fixed.
    outcomes = {r["case"]: r for r in read(folder / "outcomes.csv")}
    for row in panel:
        obs = outcomes.pop(row["case"])
        row["ret"] = float(obs["return"]) if obs["return"] else None
        row["date_only"] = int(obs["date_only"])
    if outcomes:
        raise ValueError("Unmatched labels")
    return cut, panel


def portfolios(panel):
    days = defaultdict(dict)
    for r in panel:
        if r["ret"] is not None:
            days[r["case"][:8]][r["case"]] = r
    for day, stocks in sorted(days.items()):
        if len(stocks) < 15:
            continue
        for size in (1, 3):
            spreads = {}
            for method in METHODS:
                short_ids, long_ids = choose({c: r[method] for c, r in stocks.items()}, size)

                def leg(ids):
                    return mean(stocks[c]["ret"] for c in ids)

                spreads[method] = 10000 * (leg(long_ids) - leg(short_ids))
            yield dict(day=day, size=size, **spreads)


def table(daily, size):
    samples = [
        [r for r in daily if r["size"] == size and r["day"].startswith(period)]
        for period in ("2021", "2024", "")
    ]
    values = [[mean(r[m] for r in s) for s in samples] for m in METHODS]
    rows = [[label, *(f"{x:.2f}" for x in nums)] for label, nums in zip(LABELS, values)]
    rows.append(
        [
            "Hybrid gain over initial ranking",
            *(f"{h - b:+.2f}" for h, b in zip(values[-1], values[0])),
        ]
    )
    return rows


def accuracy(panel):
    for year in ("2021", "2024", ""):
        subset = [r for r in panel if r["case"].startswith(year) and r["ret"] is not None]
        samples = {"all": subset, "reviewed": [r for r in subset if r["rounds"]]}
        reviewed = samples["reviewed"]
        samples.update(
            {
                "wide": [r for r in reviewed if r["wide"]],
                "no_opposition": [r for r in reviewed if not r["cross"]],
                "neutral_no_opposition": [r for r in reviewed if not r["cross"] and r["neutral"]],
                "opposition": [r for r in reviewed if r["cross"]],
                "rank_only_neutral": [
                    r
                    for r in reviewed
                    if r["rank"] and not r["wide"] and not r["cross"] and r["neutral"]
                ],
            }
        )
        for sample, rows in samples.items():
            for m in METHODS:
                hits = sum((r[m] > 50) == (r["ret"] > 0) for r in rows)
                brier = mean((r[m] / 100 - int(r["ret"] > 0)) ** 2 for r in rows)
                yield [
                    year or "combined",
                    sample,
                    m,
                    len(rows),
                    hits,
                    f"{100 * hits / len(rows):.2f}",
                    f"{brier:.6f}",
                ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    cut, panel = reconstruct(ROOT / "data")
    daily = list(portfolios(panel))
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    header = ["Strategy", "2021", "2024", "Combined"]
    print(f"Threshold: {cut} pp | {len(panel)} stock-days | {len(daily) // 2} sessions")
    save(
        out / "accuracy.csv",
        ["period", "sample", "method", "n", "hits", "accuracy_pct", "brier"],
        accuracy(panel),
    )
    save(
        out / "daily_spreads.csv",
        ["day", "size", *METHODS],
        ([r["day"], r["size"], *(f"{r[m]:.8f}" for m in METHODS)] for r in daily),
    )
    for k in (1, 3):
        rows = table(daily, k)
        save(out / ("table9.csv" if k == 3 else "one_per_side.csv"), header, rows)
        print(f"\n{k} stock(s) per side, daily gross spread (bp)")
        for label, *nums in [header, *rows]:
            print(f"{label:<34}" + "".join(f"{v:>12}" for v in nums))


if __name__ == "__main__":
    main()
