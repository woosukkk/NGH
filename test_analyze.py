import json
import os
import tempfile
import unittest
from types import SimpleNamespace

import analyze
import db


def fake_client(raw, status="completed"):
    response = SimpleNamespace(status=status, output_text=json.dumps(raw))
    return SimpleNamespace(responses=SimpleNamespace(create=lambda **kw: response))


GOOD = {"title": "공모전", "summary": "요약", "category": "대외활동", "deadline": "2026-12-31",
        "place": None, "keywords": ["공모전"], "links": ["https://example.com", "javascript:alert(1)"], "is_ad": False}


class CleanTest(unittest.TestCase):
    def test_bad_values_are_dropped(self):
        item = analyze.clean({**GOOD, "deadline": "내일까지", "category": "이상한것"})
        self.assertIsNone(item["deadline"])
        self.assertEqual(item["category"], "기타")
        self.assertEqual(item["links"], ["https://example.com"])


class ProcessTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        os.environ["DB_PATH"] = os.path.join(self.dir.name, "t.db")
        self.addCleanup(os.environ.pop, "DB_PATH")

    def add(self, mid, caption):
        db.add_message({"mid": mid, "sender_id": "s", "post_url": "https://instagram.com/reel/" + mid, "caption": caption})

    def test_saves_item_and_deletes_original(self):
        self.add("m1", "공모전 12/31 마감")
        self.assertEqual(analyze.process_pending(fake_client(GOOD)), 1)
        item = db.list_items()[0]
        self.assertEqual((item["title"], item["deadline"], item["post_url"]), ("공모전", "2026-12-31", "https://instagram.com/reel/m1"))
        self.assertEqual(db.pending_messages(), [])

    def test_failure_stays_pending(self):
        self.add("m1", "내용")
        self.assertEqual(analyze.process_pending(fake_client(GOOD, "incomplete")), 0)
        self.assertEqual(len(db.pending_messages()), 1)
        self.assertEqual(db.list_items(), [])

    def test_empty_caption_gets_placeholder(self):
        self.add("m1", "")
        self.assertEqual(analyze.process_pending(fake_client(GOOD)), 1)
        self.assertEqual(db.list_items()[0]["title"], "(캡션 없는 게시물)")


if __name__ == "__main__":
    unittest.main()
