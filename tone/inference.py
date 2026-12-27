"""Adapter for one fresh, blinded session. The caller supplies model transport."""

from concurrent.futures import ThreadPoolExecutor

from .graph import make
from .prompts import MODELS, msg, parse


def forecast_day(batch, complete, cut=10):
    """Return the initial notes, review flags and separate histories.

    complete(model_id, messages) must return raw JSON text. The callback is
    invoked concurrently for each model and chunk. No transport or key is bundled.
    """
    if len(batch) != 20 or len({r["uid"] for r in batch}) != 20:
        raise ValueError("A session needs twenty distinct cases")
    for item in batch:
        if set(item) != {"uid", "spans"} or not 1 <= len(item["spans"]) <= 3:
            raise ValueError("Pass only masked uid and spans")
        if not all(isinstance(s, str) and s.strip() for s in item["spans"]):
            raise ValueError("Empty span")

    def request(chunk, stage, i, prev):
        messages = msg(chunk, stage, i, prev)
        return parse(complete(MODELS[i], messages), chunk)

    with ThreadPoolExecutor(max_workers=6) as executor:
        state = make(request, executor, cut).invoke({"batch": batch})
    return {key: state[key] for key in ("initial", "flags", "rounds")}
