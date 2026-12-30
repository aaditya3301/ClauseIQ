import hmac
import time
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from starlette.concurrency import run_in_threadpool

import config
import document_processor as documents
import llm_processor as ai
from vector_store import rank

app = FastAPI(title="ClauseIQ", version="2.0.0")
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Questions = Annotated[list[Question], Field(min_length=1, max_length=10)]


class Query(BaseModel):
    documents: str = Field(min_length=1, max_length=4096)
    questions: Questions


def authorize(authorization: str = Header("")):
    if len(config.TOKEN) < 32:
        raise HTTPException(503, "Configure a strong API_TOKEN first.")
    if not hmac.compare_digest(authorization.encode(), ("Bearer " + config.TOKEN).encode()):
        raise HTTPException(401, "Enter a valid access token.")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/health")
def health():
    return {"status": "ready" if len(config.TOKEN) >= 32 else "unconfigured",
            "mode": "ai" if config.KEY else "local"}


def process(data, filename, questions):
    start = time.monotonic()
    chunks = documents.extract(data, filename)
    vectors = ai.embed([body for _, body in chunks] + questions) if config.KEY and config.PROVIDER == "developer" else None
    hits = list(rank(chunks, questions, vectors))
    if config.KEY and config.PROVIDER == "vertex" and len(chunks) <= 5:
        for group in hits:
            found = {loc for _, loc, _ in group}
            group.extend((0, loc, body) for loc, body in chunks if loc not in found)
    answers = [ai.answer(q, h) for q, h in zip(questions, hits)]
    return {
        "mode": health()["mode"], "answers": answers,
        "processing_time": round(time.monotonic()-start, 3),
        "relevance_scores": [h[0][0] if h else 0 for h in hits],
        "sources": [[{"location": loc, "text": text} for _, loc, text in h] for h in hits],
    }


async def bounded(request, limit):
    data = bytearray()
    async for part in request.stream():
        if len(data) + len(part) > limit:
            raise HTTPException(413, "Request too large. Maximum document size is 5 MiB.")
        data.extend(part)
    return bytes(data)


@app.post("/api/v1/upload", dependencies=[Depends(authorize)])
async def upload(request: Request, question: Question, filename: str = "document.pdf"):
    data = await bounded(request, config.LIMIT)
    return await run_in_threadpool(process, data, filename, [question])


@app.post("/api/v1/query", dependencies=[Depends(authorize)],
          openapi_extra={"requestBody": {"required": True, "content": {
              "application/json": {"schema": Query.model_json_schema()}}}})
async def query(request: Request):
    try:
        item = Query.model_validate_json(await bounded(request, 32768))
    except ValidationError:
        raise HTTPException(422, "Supply a document URL and 1–10 nonempty questions.") from None
    data, name = await run_in_threadpool(documents.download, item.documents)
    return await run_in_threadpool(process, data, name, item.questions)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)
