"""인스타 DM 웹훅 수신. 터널로 외부에 공개되므로 앱 화면(main.py)과 따로 띄운다."""
import hashlib
import hmac
import json
import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

import db

log = logging.getLogger("uvicorn.error")
app = FastAPI()


def valid_signature(body, header, secret):
    if not secret:  # 빈 키로 만든 서명은 누구나 만들 수 있다
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())


def read_messages(payload):
    """웹훅 본문에서 받은 DM을 docs/정리.md의 '연동 → 분석' 형식으로 꺼낸다."""
    found = []
    for entry in payload.get("entry", []):
        # Meta 대시보드의 테스트 버튼은 messaging 대신 changes로 보낸다
        events = entry.get("messaging", []) + [
            c["value"] for c in entry.get("changes", []) if c.get("field") == "messages"
        ]
        for event in events:
            message = event.get("message") or {}
            if not message.get("mid") or message.get("is_echo") or message.get("is_deleted"):
                continue
            attachments = message.get("attachments") or [{}]
            for a in attachments:
                # 내용은 남기지 않고 종류와 항목 이름만 남긴다. title이 있으면 캡션이 온 것
                log.info("DM 수신: type=%s keys=%s text=%s", a.get("type"),
                         sorted(a.get("payload") or {}), bool(message.get("text")))
            shared = attachments[0].get("payload") or {}
            found.append({
                "mid": message["mid"],
                "sender_id": event["sender"]["id"],
                "post_url": shared.get("url"),
                # 공식 문서에는 url만 있다. title은 오면 쓰고, 없으면 함께 보낸 글을 쓴다
                "caption": shared.get("title") or message.get("text") or "",
            })
    return found


@app.get("/webhook")
def verify(request: Request):
    query, token = request.query_params, os.environ.get("VERIFY_TOKEN", "")
    if (token and query.get("hub.mode") == "subscribe"
            and hmac.compare_digest(query.get("hub.verify_token", "").encode(), token.encode())):
        return PlainTextResponse(query.get("hub.challenge", ""))
    raise HTTPException(403)


@app.post("/webhook")
async def receive(request: Request):
    body = await request.body()
    if not valid_signature(body, request.headers.get("x-hub-signature-256", ""), os.environ.get("APP_SECRET")):
        log.warning("서명이 맞지 않아 거부했습니다. APP_SECRET을 확인하세요.")
        raise HTTPException(403)
    for message in read_messages(json.loads(body)):
        db.add_message(message)
    return {"ok": True}
