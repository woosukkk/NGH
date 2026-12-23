import os
import tempfile
import unittest
from datetime import timedelta

import db


class AlertsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        os.environ["DB_PATH"] = os.path.join(self.dir.name, "t.db")
        self.addCleanup(os.environ.pop, "DB_PATH")

    def add(self, title, category, days=None):
        deadline = (db.today() + timedelta(days=days)).isoformat() if days is not None else None
        return db.add_item({"title": title, "summary": "", "category": category, "deadline": deadline})

    def test_deadline_first_then_similar(self):
        similar = self.add("비슷", "혜택")
        self.add("지난 것", "혜택", -1)
        self.add("모레", "정보", 2)
        tomorrow = self.add("내일", "정보", 1)
        today = self.add("오늘", "혜택", 0)
        self.add("새 것", "혜택")
        self.assertEqual([a["item_id"] for a in db.alerts(db.list_items())], [today, tomorrow, similar])

    def test_empty(self):
        self.assertEqual(db.alerts(db.list_items()), [])

    def test_bad_deadline_is_not_saved(self):
        with self.assertRaises(ValueError):
            db.add_item({"title": "x", "summary": "", "category": "정보", "deadline": "이번 주"})
        self.assertEqual(db.list_items(), [])


if __name__ == "__main__":
    unittest.main()
