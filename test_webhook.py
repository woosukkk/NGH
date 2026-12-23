import hashlib
import hmac
import os
import tempfile
import unittest

import db
import webhook


def dm(message):
    return {"entry": [{"messaging": [{"sender": {"id": "7"}, "message": {"mid": "m1", **message}}]}]}


class WebhookTest(unittest.TestCase):
    def test_signature(self):
        good = "sha256=" + hmac.new(b"s", b"{}", hashlib.sha256).hexdigest()
        self.assertTrue(webhook.valid_signature(b"{}", good, "s"))
        self.assertFalse(webhook.valid_signature(b"{ }", good, "s"))
        self.assertFalse(webhook.valid_signature(b"{}", "", "s"))
        empty = "sha256=" + hmac.new(b"", b"{}", hashlib.sha256).hexdigest()
        self.assertFalse(webhook.valid_signature(b"{}", empty, ""))

    def test_reel_with_and_without_caption(self):
        reel = {"type": "ig_reel", "payload": {"url": "https://x.test/v"}}
        [m] = webhook.read_messages(dm({"attachments": [reel]}))
        self.assertEqual((m["sender_id"], m["post_url"], m["caption"]), ("7", "https://x.test/v", ""))
        reel["payload"]["title"] = "캡션"
        self.assertEqual(webhook.read_messages(dm({"attachments": [reel]}))[0]["caption"], "캡션")

    def test_dashboard_test_format(self):
        value = {"sender": {"id": "7"}, "message": {"mid": "m1", "text": "안녕"}}
        [m] = webhook.read_messages({"entry": [{"changes": [{"field": "messages", "value": value}]}]})
        self.assertEqual(m["caption"], "안녕")

    def test_own_messages_and_read_receipts_are_ignored(self):
        self.assertEqual(webhook.read_messages(dm({"is_echo": True, "text": "x"})), [])
        self.assertEqual(webhook.read_messages({"entry": [{"messaging": [{"sender": {"id": "7"}, "read": {}}]}]}), [])

    def test_retry_is_saved_once_and_content_is_removed_after_analysis(self):
        with tempfile.TemporaryDirectory() as folder:
            os.environ["DB_PATH"] = os.path.join(folder, "t.db")
            self.addCleanup(os.environ.pop, "DB_PATH")
            [m] = webhook.read_messages(dm({"text": "내용"}))
            db.add_message(m)
            db.add_message(m)
            self.assertEqual([p["caption"] for p in db.pending_messages()], ["내용"])
            db.finish_message("m1")
            db.add_message(m)
            self.assertEqual(db.pending_messages(), [])


if __name__ == "__main__":
    unittest.main()
