import json
import unittest
from types import SimpleNamespace

import ask

ITEMS = [{"id": 1, "title": "성수 카페", "summary": "", "category": "맛집·카페", "deadline": None, "days_left": None,
          "place": "성수", "keywords": [], "is_ad": False}]


def fake_client(raw, status="completed"):
    calls = []
    response = SimpleNamespace(status=status, output_text=json.dumps(raw))
    def create(**kw):
        calls.append(kw)
        return response
    return SimpleNamespace(responses=SimpleNamespace(create=create), calls=calls)


class AskTest(unittest.TestCase):
    def test_keeps_only_real_items_without_duplicates(self):
        raw = {"answer": "여기요", "picks": [{"item_id": 1, "reason": "성수에 있어요"},
                                           {"item_id": 99, "reason": "없는 자료"}, {"item_id": 1, "reason": "중복"}]}
        result = ask.ask("성수 갈 건데", ITEMS, fake_client(raw))
        self.assertEqual(result["picks"], [{"item_id": 1, "reason": "성수에 있어요"}])

    def test_no_items_skips_ai(self):
        client = fake_client({})
        result = ask.ask("아무거나", [], client)
        self.assertEqual((result["picks"], client.calls), ([], []))

    def test_rejects_empty_and_long_question(self):
        with self.assertRaises(ValueError):
            ask.ask("   ", ITEMS)
        with self.assertRaises(ValueError):
            ask.ask("가" * 301, ITEMS)

    def test_ai_failure_becomes_ask_error(self):
        with self.assertRaises(ask.AskError):
            ask.ask("질문", ITEMS, fake_client({"answer": "", "picks": []}, "incomplete"))


if __name__ == "__main__":
    unittest.main()
