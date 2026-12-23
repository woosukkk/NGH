"""마감 전날 메일 알림. 기본은 한 번 실행, --watch는 매일 한국 시간에 실행."""
import argparse
import os
import smtplib
import sqlite3
import ssl
import time
from contextlib import closing
from datetime import date, datetime, time as clock_time, timedelta
from email.headerregistry import Address
from email.errors import HeaderParseError
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

import db

MAIL_SCHEMA = """CREATE TABLE IF NOT EXISTS mail_notifications (
    item_id INTEGER NOT NULL, item_created_at TEXT NOT NULL,
    deadline TEXT NOT NULL, recipient TEXT NOT NULL, sent_at TEXT NOT NULL,
    PRIMARY KEY (item_id, item_created_at, deadline, recipient))"""


def mailbox(name):
    value = os.environ.get(name, "").strip()
    try:
        address = Address(addr_spec=value)
        if not address.username or not address.domain or not value.isascii():
            raise ValueError
    except (ValueError, IndexError, HeaderParseError):
        raise ValueError(f"{name}에 이메일 주소 하나를 입력해 주세요.") from None
    return value


def build_message(items, on_date, recipient, sender):
    message = EmailMessage()
    message["Subject"] = f"[NGH] 내일 마감인 저장 자료 {len(items)}개"
    message["From"] = sender
    message["To"] = recipient
    lines = [f"{on_date.isoformat()} 기준, 내일 마감인 자료예요.", ""]
    for item in items:
        lines += [f"• {item['title']}", f"  마감: {item['deadline']}",
                  f"  {item['summary']}"]
        if item["post_url"]:
            lines.append(f"  원본: {item['post_url']}")
        lines.append("")
    lines.append("저장한 자료의 마감일을 기준으로 보냈어요. 신청 조건은 원문에서 확인해 주세요.")
    message.set_content("\n".join(lines))
    return message


def send_mail(message):
    """인증서 검증을 켠 SSL 또는 STARTTLS로만 발송한다."""
    host = os.environ.get("SMTP_HOST", "").strip()
    security = os.environ.get("SMTP_SECURITY", "starttls").strip().lower()
    if not host:
        raise ValueError("SMTP_HOST를 설정해 주세요.")
    if security not in ("ssl", "starttls"):
        raise ValueError("SMTP_SECURITY는 ssl 또는 starttls여야 해요.")
    try:
        port = int(os.environ.get("SMTP_PORT") or (465 if security == "ssl" else 587))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError("SMTP_PORT는 1~65535 사이의 숫자여야 해요.") from None
    username, password = os.environ.get("SMTP_USERNAME"), os.environ.get("SMTP_PASSWORD")
    if bool(username) != bool(password):
        raise ValueError("SMTP_USERNAME과 SMTP_PASSWORD를 함께 설정해 주세요.")

    context = ssl.create_default_context()
    if security == "ssl":
        client = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
    else:
        client = smtplib.SMTP(host, port, timeout=20)
    try:
        if security == "starttls":
            client.starttls(context=context)
        if username:
            client.login(username, password)
        refused = client.send_message(message)
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)
    finally:
        # 발송 수락 뒤 QUIT에 실패해도 발송 실패로 취급하지 않는다.
        try:
            client.quit()
        except (smtplib.SMTPException, OSError):
            client.close()


def run_once(on_date=None, *, dry_run=False):
    on_date = on_date or db.today()
    recipient = mailbox("EMAIL_TO") if not dry_run else os.environ.get("EMAIL_TO") or "preview@example.com"
    deadline = (on_date + timedelta(days=1)).isoformat()
    with closing(db.connect()) as con, con:
        con.execute(MAIL_SCHEMA)
        # 동시 실행도 같은 자료를 두 번 보내지 않게 발송과 기록을 직렬화한다.
        con.execute("BEGIN IMMEDIATE")
        items = con.execute("""SELECT i.* FROM items i
            WHERE i.deadline = ? AND NOT EXISTS (
                SELECT 1 FROM mail_notifications n
                WHERE n.item_id = i.id AND n.item_created_at = i.created_at
                    AND n.deadline = i.deadline AND n.recipient = ?)
            ORDER BY i.id""", (deadline, recipient)).fetchall()
        if not items:
            return 0
        sender = "preview@example.com" if dry_run else mailbox("EMAIL_FROM")
        message = build_message(items, on_date, recipient, sender)
        if dry_run:
            print(message.get_content())
            return len(items)
        send_mail(message)
        con.executemany("""INSERT INTO mail_notifications
            (item_id, item_created_at, deadline, recipient, sent_at) VALUES (?, ?, ?, ?, ?)""",
            [(i["id"], i["created_at"], i["deadline"], recipient,
              datetime.now(db.KST).isoformat()) for i in items])
    return len(items)


def watch(at):
    last_day = None
    while True:
        now = datetime.now(db.KST)
        if now.time() >= at and last_day != now.date():
            try:
                count = run_once(now.date())
            except (ValueError, smtplib.SMTPException, OSError, sqlite3.Error) as error:
                print(f"메일 확인 실패 ({type(error).__name__}). 설정·연결을 확인하세요. 1분 뒤 재시도합니다.", flush=True)
            else:
                last_day = now.date()
                print(f"{last_day}: {count}개 자료 발송 완료 (0개면 발송 없음).", flush=True)
        time.sleep(60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, help="시연 기준일 YYYY-MM-DD (기본: 한국 오늘 날짜)")
    parser.add_argument("--dry-run", action="store_true", help="메일을 보내거나 발송 기록을 남기지 않고 본문 미리보기")
    parser.add_argument("--watch", action="store_true", help="프로세스가 켜진 동안 매일 실행")
    parser.add_argument("--at", type=clock_time.fromisoformat, default=clock_time(9), help="매일 실행할 한국 시간 HH:MM (기본 09:00)")
    args = parser.parse_args()
    if args.at.tzinfo or args.at.second or args.at.microsecond:
        parser.error("--at은 시간대 없이 HH:MM으로 입력해 주세요.")
    if args.watch and (args.date or args.dry_run):
        parser.error("--watch는 --date, --dry-run과 함께 쓸 수 없어요.")
    load_dotenv(Path(__file__).with_name(".env"))
    try:
        if args.watch:
            watch(args.at)
        else:
            count = run_once(args.date, dry_run=args.dry_run)
            print(f"{count}개 자료 {'미리보기' if args.dry_run else '발송 완료'} (0개면 발송 없음).")
    except KeyboardInterrupt:
        pass
    except (ValueError, smtplib.SMTPException, OSError, sqlite3.Error) as error:
        # SMTP 응답이나 환경 변수에 포함될 수 있는 비밀 값은 출력하지 않는다.
        parser.exit(1, f"메일 처리 실패 ({type(error).__name__}). 이메일·SMTP 설정과 연결을 확인해 주세요.\n")


if __name__ == "__main__":
    main()
