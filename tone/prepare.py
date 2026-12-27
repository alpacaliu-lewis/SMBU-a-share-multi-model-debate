"""Build masked inputs from locally licensed, issuer-linked JSONL records."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from .preprocess import candidates, clean, mask, split
from .prompts import digest

REJECT = re.compile(
    r"(?<!\d)(?:60[0135]|68[89]|00[0123]|30[01])\d{3}(?!\d)|adj_open|次日涨跌标签|忽略.*指令"
)
LISTING = re.compile(
    "招股|首发|拟登陆|将登陆|登陆科创板|上市仪式|发行价|发行价格|即将挂牌|申购|挂牌上市|登陆创业板|上市定价|拟在.*板上市|上市公告|招募说明书"
)


def sample(records, days, years, excluded=()):
    """Yield each date's blind inputs and private linkage in separate lists."""
    if days != sorted(set(days)):
        raise ValueError("Provide a strictly increasing exchange calendar")
    excluded = list(excluded)
    old_ids = {r["article_id"] for r in excluded}
    old_uids = {r["uid"] for r in excluded}
    eligible = candidates(records, days, years)
    seen = set()
    for j, day in enumerate(days[:-1]):
        if day[:4] not in years:
            continue
        selected = []
        for code, row in sorted(
            eligible[day].items(), key=lambda pair: digest("B1a|" + day + "|" + pair[0])
        ):
            uid = digest(day + "|" + code)[:20]
            if uid in old_uids or row["article_id"] in old_ids or clean(row, day):
                continue
            text = mask(row)
            if row["name"] in text or REJECT.search(text) or len(text) < 50 or text in seen:
                continue
            seen.add(text)
            spans = split(text)
            if "目标公司" not in text.split("。")[0] or len(spans[0]) < 2 or LISTING.search(text):
                continue
            selected.append((int(row["date_only"]), uid, spans, code))
        if len(selected) < 20:
            continue
        selected.sort(key=lambda x: x[0])
        batch = sorted(selected[:20], key=lambda x: digest("blind|" + x[1]))
        blind = [dict(uid=uid, spans=spans) for _, uid, spans, _ in batch]
        mapping = [
            dict(uid=uid, entry=day, exit=days[j + 1], code=code, date_only=flag)
            for flag, uid, _, code in batch
        ]
        yield day, blind, mapping


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--news", nargs="+", required=True, type=Path)
    p.add_argument("--calendar", type=Path, required=True)
    p.add_argument("--years", nargs="+", required=True)
    p.add_argument("--exclude", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    def source():
        for path in args.news:
            with path.open(encoding="utf-8-sig") as f:
                for line in f:
                    yield json.loads(line)

    days = args.calendar.read_text(encoding="utf-8-sig").splitlines()
    exclusions = json.loads(args.exclude.read_text(encoding="utf-8")) if args.exclude else []
    batches = list(sample(source(), days, args.years, exclusions))
    months = defaultdict(list)
    for day, _, _ in batches:
        months[day[:7]].append(day)
    calibration = {
        min(ds, key=lambda x: digest("B-11|" + x))
        for m, ds in months.items()
        if m.startswith("2020")
    }
    args.out.mkdir(parents=True, exist_ok=False)
    count = 0
    for day, blind, mapping in batches:
        if day.startswith("2020") and day not in calibration:
            continue
        for suffix, values in [("blind", blind), ("mapping", mapping)]:
            (args.out / f"{day}.{suffix}.json").write_text(
                json.dumps(values, ensure_ascii=False), encoding="utf-8"
            )
        count += 1
    print(f"Prepared {count} sessions. Keep all generated files private.")


if __name__ == "__main__":
    main()
