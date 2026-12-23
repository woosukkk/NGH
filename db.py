"""저장한 자료(SQLite)와 '지금 볼 것' 계산."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
SCHEMA = """CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, post_url TEXT, title TEXT NOT NULL, summary TEXT NOT NULL,
    category TEXT NOT NULL, deadline TEXT, place TEXT, keywords TEXT NOT NULL, links TEXT NOT NULL, is_ad INTEGER NOT NULL,
    created_at TEXT NOT NULL)"""
MESSAGES = """CREATE TABLE IF NOT EXISTS messages (
    mid TEXT PRIMARY KEY, sender_id TEXT, post_url TEXT, caption TEXT, done INTEGER NOT NULL DEFAULT 0)"""


def today():
    return datetime.now(KST).date()


def connect():
    con = sqlite3.connect(os.environ.get("DB_PATH", "data.db"))
    con.row_factory = sqlite3.Row
    con.execute(SCHEMA)
    con.execute(MESSAGES)
    return con


def add_message(message):
    """받은 DM을 분석 대기로 저장한다. Meta가 같은 DM을 다시 보내면 무시한다."""
    with closing(connect()) as con, con:
        con.execute("INSERT OR IGNORE INTO messages (mid, sender_id, post_url, caption)"
                    " VALUES (:mid, :sender_id, :post_url, :caption)", message)


def pending_messages():
    """아직 분석하지 않은 DM."""
    with closing(connect()) as con:
        return [dict(r) for r in con.execute(
            "SELECT mid, sender_id, post_url, caption FROM messages WHERE done = 0 ORDER BY rowid")]


def finish_message(mid):
    """분석이 끝난 DM의 원문을 지운다. 재전송을 걸러야 해서 mid는 남긴다."""
    with closing(connect()) as con, con:
        con.execute("UPDATE messages SET done = 1, sender_id = NULL, post_url = NULL, caption = NULL WHERE mid = ?",
                    (mid,))


def add_item(item):
    """AI 분석 결과 하나를 저장한다. 형식은 docs/정리.md의 '분석 → 저장'."""
    if item.get("deadline"):
        date.fromisoformat(item["deadline"])  # AI가 만든 날짜라 형식이 틀리면 여기서 막는다
    with closing(connect()) as con, con:
        return con.execute(
            "INSERT INTO items (post_url, title, summary, category, deadline, place, keywords, links, is_ad, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (item.get("post_url"), item["title"], item["summary"], item["category"],
             item.get("deadline") or None, item.get("place") or None,
             json.dumps(item.get("keywords", []), ensure_ascii=False), json.dumps(item.get("links", []), ensure_ascii=False),
             bool(item.get("is_ad")), datetime.now(KST).isoformat()),
        ).lastrowid


def delete_item(item_id):
    """저장한 자료 하나를 삭제한다. 없으면 False를 돌려준다."""
    with closing(connect()) as con, con:
        return con.execute("DELETE FROM items WHERE id = ?", (item_id,)).rowcount > 0


def list_items():
    """최근 저장한 것부터."""
    with closing(connect()) as con:
        rows = con.execute("SELECT * FROM items ORDER BY id DESC").fetchall()
    return [
        {**dict(r), "links": json.loads(r["links"]), "keywords": json.loads(r["keywords"]),
         "is_ad": bool(r["is_ad"]),
         "days_left": (date.fromisoformat(r["deadline"]) - today()).days if r["deadline"] else None}
        for r in rows
    ]


def alerts(items):
    """지금 볼 것: 마감이 오늘·내일인 자료, 그다음 방금 저장한 것과 비슷한 자료."""
    found = [
        {"item_id": i["id"], "reason": f"{'오늘' if i['days_left'] == 0 else '내일'} 마감이에요"}
        for i in sorted((i for i in items if i["days_left"] in (0, 1)), key=lambda i: i["days_left"])
    ]
    if items:
        newest, seen = items[0], {a["item_id"] for a in found}
        # shortcut: 같은 분류면 비슷하다고 본다, 임베딩 검색이 생기면 교체
        found += [
            {"item_id": i["id"], "reason": f"방금 저장한 것과 비슷해요: {newest['title']}"}
            for i in items[1:]
            if i["category"] == newest["category"] and i["id"] not in seen
            and (i["days_left"] is None or i["days_left"] >= 0)
        ][:2]
    return found
