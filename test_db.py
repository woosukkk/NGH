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

    def test_place_and_keywords_are_kept(self):
        db.add_item({"title": "카페", "summary": "", "category": "맛집", "place": "성수", "keywords": ["커피"]})
        item = db.list_items()[0]
        self.assertEqual((item["place"], item["keywords"]), ("성수", ["커피"]))

    def test_empty(self):
        self.assertEqual(db.alerts(db.list_items()), [])

    def test_delete_removes_item_and_its_alert_but_keeps_other_items(self):
        keep = self.add("남길 것", "정보", 0)
        remove = self.add("지울 것", "혜택", 1)
        self.assertTrue(db.delete_item(remove))
        self.assertEqual([i["id"] for i in db.list_items()], [keep])
        self.assertEqual([a["item_id"] for a in db.alerts(db.list_items())], [keep])
        self.assertFalse(db.delete_item(remove))
        self.assertEqual([i["id"] for i in db.list_items()], [keep])

    def test_delete_last_item_leaves_empty_items_and_alerts(self):
        item_id = self.add("마지막", "정보", 0)
        self.assertTrue(db.delete_item(item_id))
        self.assertEqual(db.list_items(), [])
        self.assertEqual(db.alerts(db.list_items()), [])

    def test_bad_deadline_is_not_saved(self):
        with self.assertRaises(ValueError):
            db.add_item({"title": "x", "summary": "", "category": "정보", "deadline": "이번 주"})
        self.assertEqual(db.list_items(), [])


if __name__ == "__main__":
    unittest.main()
