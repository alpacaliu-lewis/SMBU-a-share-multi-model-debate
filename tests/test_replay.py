import json
import unittest
from collections import Counter

from tone.preprocess import clean, mask, split
from tone.prompts import msg, parse
from tone.replay import ROOT, accuracy, portfolios, reconstruct, table
from tone.screen import choose, opp, screen


class ProtocolTests(unittest.TestCase):
    def test_boundaries(self):
        votes = [(45, 1, 1), (50, 1, 1), (55, 1, 1)]
        self.assertTrue(opp(votes))
        self.assertFalse(screen({"a": votes}, 10)["a"]["wide"])
        self.assertFalse(opp([(50, 1, 1), (50, 1, 1), (55, 1, 1)]))
        self.assertEqual(choose({"b": 50, "c": 50, "a": 50}, 1), (["a"], ["c"]))

    def test_no_peer_probabilities_or_labels(self):
        batch = [{"uid": "example", "spans": ["text"], "ret": 0.9876, "code": "secret"}]
        prev = {"example": [[41, 1, 1], [87, 1, 2], [93, 1, 3]]}
        solo = json.loads(msg(batch, "solo1", 0, prev)[1]["content"])[0]
        peer = json.loads(msg(batch, "peer1", 0, prev)[1]["content"])[0]
        self.assertEqual(solo, [1, ["text"], [41, 1, 1]])
        self.assertEqual(peer[:3], solo)
        self.assertCountEqual(peer[3:], [[1, 2], [1, 3]])
        self.assertEqual(json.loads(msg(batch, "blind", 0, None)[1]["content"]), [[1, ["text"]]])

    def test_answer_validation(self):
        batch = [{"spans": ["text"]}]
        self.assertEqual(parse("[[1,50,1,10]]", batch), [[50, 1, 10]])
        for invalid in ("[[1,101,1,2]]", "[[1,50,2,3]]", "[[1,50,1,13]]"):
            with self.assertRaises(ValueError):
                parse(invalid, batch)

    def test_news_cutoff(self):
        row = dict(
            available_at="2021-03-17 08:30:00",
            title="测试企业公布合同",
            name="测试企业",
            code="600000.SH",
            body="测试企业600000发布公告。",
            published_at="2021-03-17",
        )
        self.assertEqual(clean(row, "2021-03-17"), "")
        row["available_at"] = "2021-03-17 08:30:01"
        self.assertEqual(clean(row, "2021-03-17"), "buffer")
        spans = split(mask(row))
        self.assertNotIn("600000", "".join(spans))
        self.assertIn("目标公司", "".join(spans))


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cut, cls.panel = reconstruct(ROOT / "data")
        cls.daily = list(portfolios(cls.panel))

    def test_population(self):
        self.assertEqual(self.cut, 10)
        self.assertEqual(len(self.panel), 7320)
        self.assertEqual(sum(r["ret"] is not None for r in self.panel), 7252)
        self.assertEqual(Counter(r["rounds"] for r in self.panel), {0: 5669, 1: 1616, 2: 35})
        self.assertEqual(len(self.daily), 732)

    def test_hits(self):
        hits = {
            (sample, method): hits
            for year, sample, method, n, hits, *_ in accuracy(self.panel)
            if year == "combined"
        }
        self.assertEqual(
            [hits["reviewed", m] for m in ("initial", "solo", "debate", "hybrid")],
            [829, 834, 839, 842],
        )
        self.assertEqual(
            hits["neutral_no_opposition", "debate"] - hits["neutral_no_opposition", "solo"], 8
        )
        self.assertEqual(hits["opposition", "solo"] - hits["opposition", "debate"], 3)

    def test_portfolios(self):
        self.assertEqual(
            table(self.daily, 3),
            [
                ["Initial Prediction", "30.60", "15.98", "25.69"],
                ["Solo Review", "37.37", "15.73", "30.10"],
                ["Multi-Model Debate", "35.50", "20.30", "30.39"],
                ["Hybrid Review", "38.41", "21.45", "32.71"],
                ["Hybrid gain over initial ranking", "+7.81", "+5.47", "+7.02"],
            ],
        )
        self.assertEqual(table(self.daily, 1)[-1][1:], ["+7.77", "-3.83", "+3.87"])


if __name__ == "__main__":
    unittest.main()
