import json
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from urllib.parse import unquote

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.open_api import router as open_api_router
from app.api.v1 import api_router
from app.core.database import Base, SessionLocal, engine
from app.models.open_client import OpenCallLog, OpenClient
from app.services.open_governance import ensure_builtin_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 基础框架不引入迁移工具，启动时按模型建表；后续接正式业务时再换 Alembic
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_builtin_client(db)
    finally:
        db.close()
    yield


app = FastAPI(title="数据资产管理平台", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _write_open_call_log(request: Request, status_code: int, started: float) -> None:
    client = getattr(request.state, "open_client", None)
    success = status_code < 400
    error_code = getattr(request.state, "open_error_code", None)
    error_message = getattr(request.state, "open_error_message", None)
    if not success and not error_code:
        error_code = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            422: "BAD_REQUEST",
            429: "RATE_LIMITED",
            502: "UPSTREAM_ERROR",
            503: "AUTO_DEGRADED",
        }.get(status_code, "INTERNAL_ERROR")
    path = request.url.path
    endpoint = getattr(request.state, "open_endpoint", None)
    dataset_code = getattr(request.state, "open_dataset_code", None)
    indicator_code = getattr(request.state, "open_indicator_code", None)
    if endpoint is None:
        if path == "/open-api/datasets":
            endpoint = "datasets.list"
        else:
            match = re.match(
                r"^/open-api/datasets/([^/]+)(?:/indicators/([^/]+)/(fields|preview))?$", path
            )
            if match:
                dataset_code = dataset_code or unquote(match.group(1))
                if match.group(2):
                    indicator_code = indicator_code or unquote(match.group(2))
                    endpoint = "indicators." + match.group(3)
                else:
                    endpoint = "datasets.detail"
    payload = getattr(request.state, "open_payload", None)
    payload_text = None
    if payload is not None:
        try:
            payload_text = json.dumps(payload, ensure_ascii=False, default=str)[:4000]
        except Exception:  # noqa: BLE001
            payload_text = str(payload)[:4000]
    db = SessionLocal()
    try:
        if client is not None:
            persisted = db.get(OpenClient, client.id)
            if persisted is not None:
                persisted.last_used_at = datetime.now()
        db.add(
            OpenCallLog(
                request_id=getattr(request.state, "request_id", uuid.uuid4().hex),
                client_id=client.id if client is not None else None,
                client_code=client.client_code if client is not None else None,
                client_name=client.client_name if client is not None else None,
                method=request.method,
                path=request.url.path,
                endpoint=endpoint,
                dataset_code=dataset_code,
                indicator_code=indicator_code,
                status_code=status_code,
                success=success,
                error_code=error_code,
                error_message=error_message,
                duration_ms=int((time.perf_counter() - started) * 1000),
                request_payload=payload_text,
                response_rows=getattr(request.state, "open_response_rows", None),
                client_ip=request.client.host if request.client else None,
                user_agent=(request.headers.get("user-agent") or "")[:255] or None,
                created_at=datetime.now(),
            )
        )
        db.commit()
    finally:
        db.close()


@app.middleware("http")
async def open_api_audit_middleware(request: Request, call_next):
    if not request.url.path.startswith("/open-api/"):
        return await call_next(request)
    request_id = (request.headers.get("X-Request-Id") or "").strip() or uuid.uuid4().hex
    request.state.request_id = request_id
    started = time.perf_counter()
    response = None
    try:
        response = await call_next(request)
    except Exception:
        try:
            _write_open_call_log(request, 500, started)
        except Exception:  # noqa: BLE001
            pass
        raise
    try:
        _write_open_call_log(request, response.status_code, started)
    except Exception:  # noqa: BLE001
        pass
    response.headers["X-Request-Id"] = request_id
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
app.include_router(open_api_router)
