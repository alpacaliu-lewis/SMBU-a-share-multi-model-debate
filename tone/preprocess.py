"""Filtering and masking for pre-linked records, before any price join."""

import re
from datetime import datetime, timedelta


def mask(r):
    plain = r["title"] + "。" + r["body"]
    ident = r["name"]
    plain = re.sub(
        r"[\u4e00-\u9fffA-Za-z0-9]{2,24}(?:股份有限公司|有限责任公司|集团有限公司|有限公司)",
        "某企业",
        plain,
    )
    plain = plain.replace(ident, "目标公司")
    plain = re.sub(
        r"(?:SH|SZ)?\s*" + re.escape(r["code"][:6]) + r"(?:[.,]?(?:SH|SZ))?", "", plain, flags=re.I
    )
    plain = re.sub(r"https?://\S+|来源[:：].*|[(（]?文章出处[:：].*", "", plain)
    plain = re.sub(
        r"(?<!\d)(?:19|20)\d\d(?=年|[-/.]\d)",
        lambda m: {0: "本", -1: "上", -2: "前", 1: "明"}.get(
            int(m[0]) - int(r["published_at"][:4]), "某"
        ),
        plain,
    )
    plain = re.sub(r"\d{1,2}月\d{1,2}日", "某日", plain)
    plain = re.sub(r"(?<!\d)(?:19|20)\d{2}[-/.]\d{1,2}[-/.]\d{1,2}", "某日", plain)
    plain = re.sub(r"(?<!\d)(?:60[0135]|68[89]|00[0123]|30[01])\d{3}(?!\d)", "", plain)
    plain = re.sub(r"\s+", " ", plain)
    return re.sub(r"[(（]\s*[,，]?\s*[)）]", "", plain).strip()[:420]


def clean(row, entry):
    stamp = datetime.fromisoformat(row["available_at"])
    day = datetime.fromisoformat(entry + " 09:30:00")
    if not stamp + timedelta(minutes=60) <= day:
        return "buffer"
    if re.search(
        "涨停|跌停|股价|开盘|收盘|上市首日|盘中|涨幅|跌幅|换手率|成交额|高开|低开|龙虎榜|复盘|申购|中签|上市仪式|今日登陆|新股|估值预测|预计次日|上市交易首日|上市首日",
        row["title"] + "。" + row["body"][:420],
    ):
        return "market_language"
    return ""


def split(txt):
    # Three original spans, chosen by position. Models report a supporting span index.
    s = re.sub(r"原标题[:：].{0,45}?(?=。)|\(文章$", "", txt).strip("。 ")[:178]
    z = [p for p in re.split("(?<=。)|(?<=；)|(?<=,)|(?<=，)", s) if p.strip()]
    if len(z) < 2:
        return [s]
    out = [""]
    seen = 0
    for part in z:
        if (len(out) == 1 and seen > 5) or (len(out) == 2 and seen >= len(s) * 0.55):
            out.append("")
        seen += len(part)
        out[-1] += part
    return out


def candidates(records, days, years):
    """Pre-linked firm records, local exchange dates and eligible years."""
    import bisect
    from collections import defaultdict

    source = defaultdict(list)
    for record in records:
        a = dict(record)
        if a["match"] != "code":
            continue
        stamp = a["published_at"]
        date = stamp[:10]
        flag = stamp.endswith("00:00:00")
        if flag:
            stamp = date + " 23:59:59"
        ix = (
            bisect.bisect_right(days, date)
            if stamp[11:] >= "09:30:00"
            else bisect.bisect_left(days, date)
        )
        if ix < 1 or ix >= len(days) - 1 or days[ix][:4] not in years:
            continue
        if re.search(
            "IPO|拟上市|路演|上市首日|今日登陆|将登陆|首次公开发行|上市倒计时|即将上市|即将登陆|首发上会|中签|新股|新三板|消息汇总|新股发行|盘后数据|收盘数据|异动快报|股价涨|股价跌|今日涨停|今日跌停|融资净买入|融资余额|成交异动|股价创新高",
            a["title"],
            re.I,
        ):
            continue
        body = a["body"]
        name = a["name"]
        if not re.search(re.escape(name) + r".{0,25}?" + a["code"][:6], body) and not re.search(
            a["code"][:6] + r".{0,12}?" + re.escape(name), body
        ):
            continue
        if len(body) < 50:
            continue
        if re.search(
            "截至发稿.*股价|后续更新|次日股价|次日收盘|次日开盘|次日涨|次日跌|更新于|编辑于|盘后更新",
            body,
        ):
            continue
        a["available_at"] = stamp
        a["date_only"] = int(flag)
        a["entry"] = days[ix]
        source[a["code"]].append(a)
    eligible = defaultdict(dict)
    for c, x in source.items():
        seen = set()
        for r in sorted(x, key=lambda a: (a["available_at"], a["article_id"])):
            h = re.sub(r"\W", "", r["title"])
            z = re.sub(r"\W", "", r["body"])[:120]
            if h in seen or z in seen:
                continue
            seen.update([h, z])
            k = eligible[r["entry"]]
            if c not in k:
                k[c] = r
    return eligible
