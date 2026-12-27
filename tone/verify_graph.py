"""Run the actual paired LangGraph on archived judgments, with no model calls."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from .graph import make
from .replay import MODELS, ROOT, load_notes, reconstruct


def main():
    folder = ROOT / "data"
    cut, expected = reconstruct(folder)
    notes = load_notes(folder / "judgments.csv")
    consumed = set()
    days = defaultdict(list)
    for item in expected:
        days[item["case"][:8]].append({"uid": item["case"]})

    def reader(batch, stage, model, prev):
        # No article, label, return, or credential is needed here.
        step, arm = (0, "initial") if stage == "blind" else (int(stage[-1]), stage[:-1])
        return [notes[row["uid"], step, arm][model] for row in batch]

    with ThreadPoolExecutor(max_workers=3) as executor:
        graph = make(reader, executor, cut)
        for batch in days.values():
            state = graph.invoke({"batch": batch})
            for step, branches in enumerate([{"initial": state["initial"]}, *state["rounds"]]):
                for arm, rows in branches.items():
                    for case, triplet in rows.items():
                        key = (case, step, arm)
                        if key in consumed or triplet != notes[key]:
                            raise ValueError(f"Mismatch in {key}")
                        consumed.add(key)
    if consumed != set(notes):
        raise ValueError("Unconsumed judgments")
    print(
        f"Verified {len(consumed) * len(MODELS):,} judgments on {len(days)} sessions through LangGraph."
    )


if __name__ == "__main__":
    main()
