"""Run the preparation pipeline with synthetic records and no external data."""

import unittest

from tone.prepare import sample


def article(i):
    name, code = f"样本企业{i}", f"600{i:03d}.SH"
    return dict(
        article_id=str(i),
        match="code",
        code=code,
        name=name,
        title=f"{name}签署设备采购合同",
        body=f"{name}（{code}）公告签订新合同，计划采购{i + 1}套设备。"
        "各方已经完成前期技术评估，后续交付进度与实际付款方式以双方最终约定为准。",
        published_at="2024-01-02 08:00:00",
        future_return="hidden",
    )


class PreparationTests(unittest.TestCase):
    def test_blind_draw_and_timing(self):
        dates = ["2023-12-29", "2024-01-02", "2024-01-03"]
        records = [article(i) for i in range(21)]
        records[-1]["published_at"] = "2024-01-02 08:30:01"
        draws = list(sample(records, dates, ["2024"]))
        self.assertEqual(draws, list(sample(reversed(records), dates, ["2024"])))
        ((day, blind, mapping),) = draws
        self.assertEqual(day, dates[1])
        self.assertEqual(len(blind), 20)
        self.assertEqual([a["uid"] for a in blind], [a["uid"] for a in mapping])
        for item, link in zip(blind, mapping):
            self.assertEqual(set(item), {"uid", "spans"})
            self.assertEqual(link["exit"], dates[2])
            self.assertNotEqual(link["code"], records[-1]["code"])
            text = "".join(item["spans"])
            self.assertIn("目标公司", text)
            self.assertNotIn(link["code"][:6], text)
            self.assertNotIn("样本企业", text)
        self.assertEqual(list(sample(records[1:], dates, ["2024"])), [])
