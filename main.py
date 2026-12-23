import mimetypes

from fastapi import FastAPI, HTTPException

import db

# 윈도우 레지스트리가 .js를 text/plain으로 바꿔 두면 브라우저가 실행을 거부한다
mimetypes.add_type("text/javascript", ".js")

app = FastAPI()


@app.get("/api/items")
def get_items():
    items = db.list_items()
    return {"items": items, "alerts": db.alerts(items)}


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int):
    if not db.delete_item(item_id):
        raise HTTPException(404, detail="이미 삭제되었거나 없는 자료예요.")
    return get_items()


app.frontend("/", directory="static")
