import io
import os
import smtplib
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from unittest.mock import patch

import db
import notifications as mail


class NotificationsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, {"DB_PATH": os.path.join(folder.name, "t.db"),
                         "EMAIL_TO": "user@example.com", "EMAIL_FROM": "ngh@example.com"})
        env.start()
        self.addCleanup(env.stop)
        self.day = date(2026, 12, 23)

    def add(self, title="공모전", deadline="2026-12-24"):
        return db.add_item({"title": title, "summary": "신청 조건 확인", "category": "정보",
                            "deadline": deadline, "post_url": "https://example.com/post"})

    def test_only_tomorrow_is_sent_and_success_is_not_sent_again(self):
        self.add()
        self.add("행사")
        for deadline in (None, "2026-12-22", "2026-12-23", "2026-12-25"):
            self.add("대상 아님", deadline)
        with patch.object(mail, "send_mail") as send:
            self.assertEqual(mail.run_once(self.day), 2)
            self.assertEqual(mail.run_once(self.day), 0)
        send.assert_called_once()
        message = send.call_args.args[0]
        self.assertEqual(str(message["To"]), "user@example.com")
        self.assertIn("공모전", message.get_content())
        self.assertIn("행사", message.get_content())
        self.assertNotIn("대상 아님", message.get_content())

    def test_empty_does_not_connect_to_smtp(self):
        with patch.object(mail, "send_mail") as send:
            self.assertEqual(mail.run_once(self.day), 0)
        send.assert_not_called()

    def test_failure_can_be_retried(self):
        self.add()
        with patch.object(mail, "send_mail", side_effect=smtplib.SMTPException):
            with self.assertRaises(smtplib.SMTPException):
                mail.run_once(self.day)
        with patch.object(mail, "send_mail") as send:
            self.assertEqual(mail.run_once(self.day), 1)
        send.assert_called_once()

    def test_dry_run_needs_no_smtp_and_does_not_mark_sent(self):
        self.add()
        with patch.dict(os.environ, {"EMAIL_TO": ""}), redirect_stdout(io.StringIO()) as out, patch.object(mail, "send_mail") as send:
            self.assertEqual(mail.run_once(self.day, dry_run=True), 1)
            self.assertIn("공모전", out.getvalue())
            send.assert_not_called()
        with patch.object(mail, "send_mail"):
            self.assertEqual(mail.run_once(self.day), 1)

    def test_new_items_and_changed_deadlines_can_be_notified(self):
        item_id = self.add()
        with patch.object(mail, "send_mail"):
            self.assertEqual(mail.run_once(self.day), 1)
            self.add("새 행사")
            self.assertEqual(mail.run_once(self.day), 1)
            with closing(db.connect()) as con, con:
                con.execute("UPDATE items SET deadline = '2026-12-25' WHERE id = ?", (item_id,))
            self.assertEqual(mail.run_once(date(2026, 12, 24)), 1)

    def test_reused_item_id_is_not_mistaken_for_deleted_item(self):
        item_id = self.add()
        with patch.object(mail, "send_mail"):
            self.assertEqual(mail.run_once(self.day), 1)
            with closing(db.connect()) as con, con:
                con.execute("DELETE FROM items WHERE id = ?", (item_id,))
            self.assertEqual(self.add("새 자료"), item_id)
            self.assertEqual(mail.run_once(self.day), 1)

    def test_invalid_address_is_rejected_before_sending(self):
        self.add()
        for value in ("", "no-address", "a@example.com\nBcc: b@example.com", "a@example.com, b@example.com"):
            with self.subTest(value=value), patch.dict(os.environ, {"EMAIL_TO": value}), patch.object(mail, "send_mail") as send:
                with self.assertRaises(ValueError):
                    mail.run_once(self.day)
                send.assert_not_called()

    def test_default_day_uses_korea_date(self):
        self.add()
        with patch.object(db, "today", return_value=self.day), patch.object(mail, "send_mail"):
            self.assertEqual(mail.run_once(), 1)

    def test_concurrent_runs_send_only_once(self):
        self.add()
        with patch.object(mail, "send_mail") as send, ThreadPoolExecutor(max_workers=2) as pool:
            counts = list(pool.map(lambda _: mail.run_once(self.day), range(2)))
        self.assertEqual(sorted(counts), [0, 1])
        send.assert_called_once()


class TransportTest(unittest.TestCase):
    def test_starttls_precedes_login_and_send(self):
        message = mail.build_message([], date(2026, 12, 23), "a@example.com", "b@example.com")
        with patch.dict(os.environ, {"SMTP_HOST": "smtp.example.com", "SMTP_SECURITY": "starttls", "SMTP_PORT": "587", "SMTP_USERNAME": "user", "SMTP_PASSWORD": "secret"}), patch.object(mail.smtplib, "SMTP") as smtp:
            smtp.return_value.send_message.return_value = {}
            mail.send_mail(message)
            self.assertEqual([call[0] for call in smtp.return_value.method_calls],
                             ["starttls", "login", "send_message", "quit"])

    def test_ssl_and_quit_failure_after_acceptance(self):
        message = mail.build_message([], date(2026, 12, 23), "a@example.com", "b@example.com")
        with patch.dict(os.environ, {"SMTP_HOST": "smtp.example.com", "SMTP_SECURITY": "ssl", "SMTP_PORT": "465", "SMTP_USERNAME": "", "SMTP_PASSWORD": ""}), patch.object(mail.smtplib, "SMTP_SSL") as smtp:
            smtp.return_value.send_message.return_value = {}
            smtp.return_value.quit.side_effect = smtplib.SMTPServerDisconnected
            mail.send_mail(message)
            smtp.return_value.close.assert_called_once()


class WatchTest(unittest.TestCase):
    def test_runs_once_per_day_after_configured_time(self):
        times = [datetime(2026, 12, 23, 8, 59, tzinfo=db.KST),
                 datetime(2026, 12, 23, 9, 0, tzinfo=db.KST),
                 datetime(2026, 12, 23, 9, 1, tzinfo=db.KST),
                 datetime(2026, 12, 24, 9, 0, tzinfo=db.KST)]
        with patch.object(mail, "datetime") as clock, patch.object(mail, "run_once", return_value=0) as run, patch.object(mail.time, "sleep", side_effect=[None, None, None, KeyboardInterrupt]), redirect_stdout(io.StringIO()):
            clock.now.side_effect = times
            with self.assertRaises(KeyboardInterrupt):
                mail.watch(time(9))
        self.assertEqual([call.args[0] for call in run.call_args_list], [date(2026, 12, 23), date(2026, 12, 24)])

    def test_failed_check_retries_next_minute(self):
        with patch.object(mail, "datetime") as clock, patch.object(mail, "run_once", side_effect=[smtplib.SMTPException, 1]) as run, patch.object(mail.time, "sleep", side_effect=[None, KeyboardInterrupt]), redirect_stdout(io.StringIO()):
            clock.now.return_value = datetime(2026, 12, 23, 10, tzinfo=db.KST)
            with self.assertRaises(KeyboardInterrupt):
                mail.watch(time(9))
        self.assertEqual(run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
