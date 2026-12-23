import mimetypes

from fastapi import FastAPI

import db

# 윈도우 레지스트리가 .js를 text/plain으로 바꿔 두면 브라우저가 실행을 거부한다
mimetypes.add_type("text/javascript", ".js")

app = FastAPI()


@app.get("/api/items")
def get_items():
    items = db.list_items()
    return {"items": items, "alerts": db.alerts(items)}


app.frontend("/", directory="static")
