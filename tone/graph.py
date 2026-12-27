"""LangGraph workflow with an injectable model callback for deterministic testing."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .screen import gap, opp, screen


def get_notes(pack, stage, prev, api, executor):
    if not pack:
        return {}
    batches = [pack[i : i + 10] for i in range(0, len(pack), 10)]
    tasks = [
        (chunk, [executor.submit(api, chunk, stage, i, prev) for i in range(3)])
        for chunk in batches
    ]
    out = {}
    for chunk, t in tasks:
        result = [item.result() for item in t]
        for k, r in enumerate(chunk):
            out[r["uid"]] = [y[k] for y in result]
    return out


class Data(TypedDict, total=False):
    batch: list
    initial: dict
    flags: dict
    todo: list
    rounds: list


def make(api, executor, cut):
    g = StateGraph(Data)

    def blind(s):
        a = get_notes(s["batch"], "blind", None, api, executor)
        v = screen(a, cut)
        return dict(
            initial=a, flags=v, todo=[r for r in s["batch"] if any(v[r["uid"]].values())], rounds=[]
        )

    def update(s):
        history = s["rounds"]
        step = len(history) + 1
        r = {
            arm: get_notes(
                s["todo"],
                arm + str(step),
                history[-1][arm] if history else s["initial"],
                api,
                executor,
            )
            for arm in ["peer", "solo"]
        }
        return dict(
            rounds=history + [r],
            todo=[
                p
                for p in s["todo"]
                if step < 2 and gap(r["peer"][p["uid"]]) > cut and opp(r["peer"][p["uid"]])
            ],
        )

    def route(s):
        return "check" if s["todo"] else END

    g.add_node("blind", blind)
    g.add_node("check", update)
    g.add_edge(START, "blind")
    for k in ["blind", "check"]:
        g.add_conditional_edges(k, route, {"check": "check", END: END})
    return g.compile()
