import logging
import mimetypes

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import ask
import db

load_dotenv()
log = logging.getLogger("uvicorn.error")

# 윈도우 레지스트리가 .js를 text/plain으로 바꿔 두면 브라우저가 실행을 거부한다
mimetypes.add_type("text/javascript", ".js")

app = FastAPI()


class Question(BaseModel):
    question: str


@app.get("/api/items")
def get_items():
    items = db.list_items()
    return {"items": items, "alerts": db.alerts(items)}


@app.post("/api/ask")
def post_ask(body: Question):
    try:
        return ask.ask(body.question, db.list_items())
    except ValueError as error:
        raise HTTPException(400, str(error))
    except ask.AskError as error:
        log.exception("질문 답변 실패")
        raise HTTPException(502, str(error))


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int):
    if not db.delete_item(item_id):
        raise HTTPException(404, detail="이미 삭제되었거나 없는 자료예요.")
    return get_items()


app.frontend("/", directory="static")
