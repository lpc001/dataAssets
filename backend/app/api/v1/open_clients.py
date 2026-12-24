"""对外服务功能组：调用方注册、授权、限流策略、调用日志与监控。"""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Integer, cast, delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.crypto import decrypt_text, encrypt_text
from app.core.database import get_db
from app.models.dataset import Dataset
from app.models.open_client import OpenCallLog, OpenClient, OpenClientDataset
from app.models.user import User
from app.schemas.open_client import (
    OpenCallLogOut,
    OpenCallLogPage,
    OpenClientCreate,
    OpenClientDatasetOut,
    OpenClientDatasetUpdate,
    OpenClientDetail,
    OpenClientOut,
    OpenClientStat,
    OpenClientUpdate,
    OpenMonitorSummary,
    OpenTimelinePoint,
)
from app.services.open_governance import clear_degrade, generate_api_key
from app.services.permissions import require_perm

router = APIRouter(tags=["对外服务"])


def _authorized_datasets(db: Session, client: OpenClient) -> list[Dataset]:
    if client.is_builtin:
        return db.scalars(
            select(Dataset).where(Dataset.status == "PUBLISHED").order_by(Dataset.dataset_code)
        ).all()
    return db.scalars(
        select(Dataset)
        .join(OpenClientDataset, OpenClientDataset.dataset_id == Dataset.id)
        .where(OpenClientDataset.client_id == client.id)
        .order_by(Dataset.dataset_code)
    ).all()


def _to_client_out(db: Session, client: OpenClient, include_key: bool = False, detail: bool = False):
    datasets = _authorized_datasets(db, client)
    base = OpenClientOut(
        id=client.id,
        client_code=client.client_code,
        client_name=client.client_name,
        description=client.description,
        contact=client.contact,
        owner_name=client.owner_name,
        status=client.status,
        api_key_prefix=client.api_key_prefix,
        rate_limit_qpm=client.rate_limit_qpm,
        concurrency_limit=client.concurrency_limit,
        violation_threshold=client.violation_threshold,
        degrade_seconds=client.degrade_seconds,
        degraded_until=client.degraded_until,
        degrade_reason=client.degrade_reason,
        is_builtin=client.is_builtin,
        last_used_at=client.last_used_at,
        authorized_dataset_count=len(datasets),
        created_at=client.created_at,
        updated_at=client.updated_at,
    )
    if not detail:
        return base
    return OpenClientDetail(
        **base.model_dump(),
        api_key=decrypt_text(client.api_key_cipher) if include_key else None,
        authorized_datasets=[
            OpenClientDatasetOut(
                dataset_id=ds.id,
                dataset_code=ds.dataset_code,
                dataset_name=ds.dataset_name,
                status=ds.status,
            )
            for ds in datasets
        ],
    )


def _get_client(db: Session, client_id: int) -> OpenClient:
    client = db.get(OpenClient, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="调用方不存在")
    return client


def _validate_dataset_ids(db: Session, dataset_ids: list[int]) -> list[int]:
    ids = sorted(set(dataset_ids))
    if not ids:
        return []
    rows = db.scalars(select(Dataset).where(Dataset.id.in_(ids))).all()
    found = {ds.id: ds for ds in rows}
    missing = [str(i) for i in ids if i not in found]
    if missing:
        raise HTTPException(status_code=400, detail=f"数据集不存在：{', '.join(missing)}")
    unpublished = [ds.dataset_code for ds in rows if ds.status != "PUBLISHED"]
    if unpublished:
        raise HTTPException(
            status_code=400, detail=f"只能授权已发布数据集：{', '.join(unpublished)}"
        )
    return ids


def _next_client_code(db: Session) -> str:
    codes = db.scalars(select(OpenClient.client_code)).all()
    numbers = [int(code[3:]) for code in codes if code.startswith("CLI") and code[3:].isdigit()]
    return f"CLI{(max(numbers) if numbers else 0) + 1:04d}"


@router.get("/open-clients", response_model=list[OpenClientOut])
def list_open_clients(
    keyword: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> list[OpenClientOut]:
    stmt = select(OpenClient)
    if keyword:
        pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(OpenClient.client_code.ilike(pattern), OpenClient.client_name.ilike(pattern))
        )
    if status:
        stmt = stmt.where(OpenClient.status == status)
    rows = db.scalars(stmt.order_by(OpenClient.id)).all()
    return [_to_client_out(db, client) for client in rows]


@router.post("/open-clients", response_model=OpenClientDetail, status_code=201)
def create_open_client(
    payload: OpenClientCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    code = (payload.client_code or "").strip() or _next_client_code(db)
    if db.scalar(select(OpenClient).where(OpenClient.client_code == code)):
        raise HTTPException(status_code=409, detail="调用方编码已存在")
    dataset_ids = _validate_dataset_ids(db, payload.dataset_ids)
    key = generate_api_key()
    now = datetime.now()
    client = OpenClient(
        client_code=code,
        client_name=payload.client_name.strip(),
        description=payload.description,
        contact=payload.contact,
        owner_name=payload.owner_name or user.username,
        status="ACTIVE",
        api_key_prefix=key[:12],
        api_key_cipher=encrypt_text(key),
        rate_limit_qpm=payload.rate_limit_qpm,
        concurrency_limit=payload.concurrency_limit,
        violation_threshold=payload.violation_threshold,
        degrade_seconds=payload.degrade_seconds,
        is_builtin=False,
        created_at=now,
        updated_at=now,
    )
    db.add(client)
    db.flush()
    for dataset_id in dataset_ids:
        db.add(OpenClientDataset(client_id=client.id, dataset_id=dataset_id, created_at=now))
    db.commit()
    db.refresh(client)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.get("/open-clients/{client_id}", response_model=OpenClientDetail)
def get_open_client(
    client_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    client = _get_client(db, client_id)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.patch("/open-clients/{client_id}", response_model=OpenClientDetail)
def update_open_client(
    client_id: int,
    payload: OpenClientUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    client = _get_client(db, client_id)
    data = payload.model_dump(exclude_unset=True)
    if "status" in data:
        if data["status"] not in {"ACTIVE", "DISABLED"}:
            raise HTTPException(status_code=400, detail="状态只能是 ACTIVE 或 DISABLED")
        if client.is_builtin and data["status"] != "ACTIVE":
            raise HTTPException(status_code=400, detail="内置调用方不可停用")
    for key, value in data.items():
        if key in {"client_name"} and value is not None:
            value = value.strip()
        setattr(client, key, value)
    client.updated_at = datetime.now()
    db.commit()
    db.refresh(client)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.post("/open-clients/{client_id}/rotate-key", response_model=OpenClientDetail)
def rotate_open_client_key(
    client_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    client = _get_client(db, client_id)
    key = generate_api_key()
    client.api_key_prefix = key[:12]
    client.api_key_cipher = encrypt_text(key)
    client.updated_at = datetime.now()
    db.commit()
    db.refresh(client)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.put("/open-clients/{client_id}/datasets", response_model=OpenClientDetail)
def set_open_client_datasets(
    client_id: int,
    payload: OpenClientDatasetUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    client = _get_client(db, client_id)
    if client.is_builtin:
        raise HTTPException(status_code=400, detail="内置调用方默认拥有全部已发布数据集授权")
    dataset_ids = _validate_dataset_ids(db, payload.dataset_ids)
    db.execute(delete(OpenClientDataset).where(OpenClientDataset.client_id == client.id))
    now = datetime.now()
    for dataset_id in dataset_ids:
        db.add(OpenClientDataset(client_id=client.id, dataset_id=dataset_id, created_at=now))
    client.updated_at = now
    db.commit()
    db.refresh(client)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.post("/open-clients/{client_id}/reset-degrade", response_model=OpenClientDetail)
def reset_open_client_degrade(
    client_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenClientDetail:
    client = _get_client(db, client_id)
    clear_degrade(client)
    client.updated_at = datetime.now()
    db.commit()
    db.refresh(client)
    return _to_client_out(db, client, include_key=True, detail=True)


@router.get("/open-logs", response_model=OpenCallLogPage)
def list_open_logs(
    client_id: int | None = Query(default=None),
    success: bool | None = Query(default=None),
    error_code: str | None = Query(default=None),
    dataset_code: str | None = Query(default=None),
    indicator_code: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenCallLogPage:
    stmt = select(OpenCallLog)
    if client_id is not None:
        stmt = stmt.where(OpenCallLog.client_id == client_id)
    if success is not None:
        stmt = stmt.where(OpenCallLog.success == success)
    if error_code:
        stmt = stmt.where(OpenCallLog.error_code == error_code)
    if dataset_code:
        stmt = stmt.where(OpenCallLog.dataset_code == dataset_code)
    if indicator_code:
        stmt = stmt.where(OpenCallLog.indicator_code == indicator_code)
    if keyword:
        pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                OpenCallLog.request_id.ilike(pattern),
                OpenCallLog.path.ilike(pattern),
                OpenCallLog.client_code.ilike(pattern),
                OpenCallLog.error_message.ilike(pattern),
            )
        )
    if date_from:
        stmt = stmt.where(OpenCallLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(OpenCallLog.created_at <= date_to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(OpenCallLog.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return OpenCallLogPage(
        items=[
            OpenCallLogOut(
                id=row.id,
                request_id=row.request_id,
                client_id=row.client_id,
                client_code=row.client_code,
                client_name=row.client_name,
                method=row.method,
                path=row.path,
                endpoint=row.endpoint,
                dataset_code=row.dataset_code,
                indicator_code=row.indicator_code,
                status_code=row.status_code,
                success=row.success,
                error_code=row.error_code,
                error_message=row.error_message,
                duration_ms=row.duration_ms,
                request_payload=row.request_payload,
                response_rows=row.response_rows,
                client_ip=row.client_ip,
                user_agent=row.user_agent,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/open-monitor/summary", response_model=OpenMonitorSummary)
def open_monitor_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenMonitorSummary:
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(
        select(
            func.count(OpenCallLog.id),
            func.sum(cast(OpenCallLog.success, Integer)),
            func.avg(OpenCallLog.duration_ms),
        ).where(OpenCallLog.created_at >= today)
    ).one()
    total = int(rows[0] or 0)
    success = int(rows[1] or 0)
    avg_ms = float(rows[2] or 0)
    errors = total - success
    rate_limited = db.scalar(
        select(func.count())
        .select_from(OpenCallLog)
        .where(OpenCallLog.created_at >= today, OpenCallLog.error_code == "RATE_LIMITED")
    ) or 0
    concurrency_limited = db.scalar(
        select(func.count())
        .select_from(OpenCallLog)
        .where(OpenCallLog.created_at >= today, OpenCallLog.error_code == "CONCURRENCY_LIMITED")
    ) or 0
    auto_degraded = db.scalar(
        select(func.count())
        .select_from(OpenCallLog)
        .where(OpenCallLog.created_at >= today, OpenCallLog.error_code == "AUTO_DEGRADED")
    ) or 0
    active_clients = db.scalar(
        select(func.count()).select_from(OpenClient).where(OpenClient.status == "ACTIVE")
    ) or 0
    degraded_clients = db.scalar(
        select(func.count())
        .select_from(OpenClient)
        .where(OpenClient.degraded_until.is_not(None), OpenClient.degraded_until > datetime.now())
    ) or 0
    return OpenMonitorSummary(
        today_calls=total,
        today_success=success,
        today_errors=errors,
        success_rate=round(success / total, 4) if total else 0,
        avg_duration_ms=round(avg_ms, 2),
        active_clients=int(active_clients),
        degraded_clients=int(degraded_clients),
        rate_limited=int(rate_limited),
        concurrency_limited=int(concurrency_limited),
        auto_degraded=int(auto_degraded),
    )


@router.get("/open-monitor/clients", response_model=list[OpenClientStat])
def open_monitor_clients(
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> list[OpenClientStat]:
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    clients = db.scalars(select(OpenClient).order_by(OpenClient.id)).all()
    result = []
    for client in clients:
        total, success, avg_ms = db.execute(
            select(
                func.count(OpenCallLog.id),
                func.sum(cast(OpenCallLog.success, Integer)),
                func.avg(OpenCallLog.duration_ms),
            ).where(
                OpenCallLog.created_at >= today,
                OpenCallLog.client_id == client.id,
            )
        ).one()
        calls = int(total or 0)
        ok = int(success or 0)
        result.append(
            OpenClientStat(
                client_id=client.id,
                client_code=client.client_code,
                client_name=client.client_name,
                status=client.status,
                today_calls=calls,
                today_errors=calls - ok,
                avg_duration_ms=round(float(avg_ms or 0), 2),
                last_used_at=client.last_used_at,
                degraded_until=client.degraded_until,
                is_degraded=client.degraded_until is not None and client.degraded_until > datetime.now(),
            )
        )
    return result


@router.get("/open-monitor/timeline", response_model=list[OpenTimelinePoint])
def open_monitor_timeline(
    hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _user: User = Depends(require_perm("ast:dataset")),
) -> list[OpenTimelinePoint]:
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(hours=hours - 1)
    rows = db.scalars(
        select(OpenCallLog).where(OpenCallLog.created_at >= start).order_by(OpenCallLog.id)
    ).all()
    buckets: dict[str, dict] = {}
    for i in range(hours):
        point = start + timedelta(hours=i)
        buckets[point.strftime("%Y-%m-%d %H:00")] = {"calls": 0, "errors": 0, "total_ms": 0}
    for row in rows:
        if row.created_at is None:
            continue
        key = row.created_at.strftime("%Y-%m-%d %H:00")
        bucket = buckets.get(key)
        if bucket is None:
            continue
        bucket["calls"] += 1
        if not row.success:
            bucket["errors"] += 1
        bucket["total_ms"] += row.duration_ms or 0
    return [
        OpenTimelinePoint(
            hour=hour,
            calls=data["calls"],
            errors=data["errors"],
            avg_duration_ms=round(data["total_ms"] / data["calls"], 2) if data["calls"] else 0,
        )
        for hour, data in sorted(buckets.items())
    ]
