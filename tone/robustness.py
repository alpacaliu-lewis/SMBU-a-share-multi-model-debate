"""Date-paired bootstrap and leave-best-day-out sensitivity in basis points."""

import argparse
from pathlib import Path

import numpy as np

from .replay import ROOT, portfolios, reconstruct, save


def evaluate(daily):
    for year in ("2021", "2024"):
        for size in (1, 3):
            rows = [r for r in daily if r["day"].startswith(year) and r["size"] == size]
            for method, reference in [
                ("debate", "initial"),
                ("debate", "solo"),
                ("hybrid", "initial"),
            ]:
                diff = np.array([r[method] - r[reference] for r in rows])
                diff[abs(diff) < 1e-8] = 0
                draws = (
                    np.random.default_rng(4816)
                    .choice(diff, (10000, len(diff)), replace=True)
                    .mean(axis=1)
                )
                low, high = np.quantile(draws, [0.025, 0.975])
                best = int(diff.argmax())
                yield [
                    year,
                    size,
                    method,
                    reference,
                    len(rows),
                    f"{diff.mean():.2f}",
                    f"{low:.2f}",
                    f"{high:.2f}",
                    rows[best]["day"],
                    f"{np.delete(diff, best).mean():.2f}",
                ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "outputs")
    out = p.parse_args().out
    out.mkdir(exist_ok=True, parents=True)
    rows = list(evaluate(list(portfolios(reconstruct(ROOT / "data")[1]))))
    path = out / "robustness.csv"
    save(
        path,
        [
            "period",
            "size",
            "method",
            "reference",
            "days",
            "delta_bp",
            "lower_bp",
            "upper_bp",
            "best_day",
            "ex_best_bp",
        ],
        rows,
    )
    print(path.read_text(encoding="utf8"))


if __name__ == "__main__":
    main()
