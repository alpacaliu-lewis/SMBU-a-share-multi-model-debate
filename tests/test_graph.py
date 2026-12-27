import json
import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("langgraph"), "optional LangGraph dependency")
class GraphTests(unittest.TestCase):
    def test_two_rounds_and_no_extra_fields(self):
        from tone.inference import forecast_day
        from tone.prompts import MODELS

        def stub(model, messages):
            records = json.loads(messages[-1]["content"])
            score = [40, 50, 60][MODELS.index(model)]
            return json.dumps([[row[0], score, 1, 10] for row in records])

        batch = [dict(uid=str(i), spans=["一段合成文本。"]) for i in range(20)]
        state = forecast_day(batch, stub)
        self.assertEqual(len(state["rounds"]), 2)
        for turn in state["rounds"]:
            self.assertEqual(set(turn["peer"]), set(turn["solo"]))
            self.assertEqual(len(turn["peer"]), 20)
        batch[0]["ret"] = 0.25
        with self.assertRaises(ValueError):
            forecast_day(batch, stub)
