from datetime import datetime

from pydantic import BaseModel, Field


class OpenClientCreate(BaseModel):
    client_name: str = Field(min_length=1, max_length=128)
    client_code: str | None = Field(default=None, max_length=32)
    description: str | None = None
    contact: str | None = Field(default=None, max_length=128)
    owner_name: str | None = Field(default=None, max_length=64)
    rate_limit_qpm: int = Field(default=60, ge=1, le=100000)
    concurrency_limit: int = Field(default=5, ge=1, le=1000)
    violation_threshold: int = Field(default=5, ge=1, le=10000)
    degrade_seconds: int = Field(default=60, ge=1, le=86400)
    dataset_ids: list[int] = Field(default_factory=list)


class OpenClientUpdate(BaseModel):
    client_name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    contact: str | None = Field(default=None, max_length=128)
    owner_name: str | None = Field(default=None, max_length=64)
    status: str | None = None
    rate_limit_qpm: int | None = Field(default=None, ge=1, le=100000)
    concurrency_limit: int | None = Field(default=None, ge=1, le=1000)
    violation_threshold: int | None = Field(default=None, ge=1, le=10000)
    degrade_seconds: int | None = Field(default=None, ge=1, le=86400)


class OpenClientDatasetOut(BaseModel):
    dataset_id: int
    dataset_code: str
    dataset_name: str
    status: str | None = None


class OpenClientOut(BaseModel):
    id: int
    client_code: str
    client_name: str
    description: str | None = None
    contact: str | None = None
    owner_name: str | None = None
    status: str
    api_key_prefix: str
    rate_limit_qpm: int
    concurrency_limit: int
    violation_threshold: int
    degrade_seconds: int
    degraded_until: datetime | None = None
    degrade_reason: str | None = None
    is_builtin: bool = False
    last_used_at: datetime | None = None
    authorized_dataset_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class OpenClientDetail(OpenClientOut):
    api_key: str | None = None
    authorized_datasets: list[OpenClientDatasetOut] = Field(default_factory=list)


class OpenClientDatasetUpdate(BaseModel):
    dataset_ids: list[int] = Field(default_factory=list)


class OpenCallLogOut(BaseModel):
    id: int
    request_id: str
    client_id: int | None = None
    client_code: str | None = None
    client_name: str | None = None
    method: str
    path: str
    endpoint: str | None = None
    dataset_code: str | None = None
    indicator_code: str | None = None
    status_code: int
    success: bool
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: int
    request_payload: str | None = None
    response_rows: int | None = None
    client_ip: str | None = None
    user_agent: str | None = None
    created_at: datetime | None = None


class OpenCallLogPage(BaseModel):
    items: list[OpenCallLogOut] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20


class OpenMonitorSummary(BaseModel):
    today_calls: int = 0
    today_success: int = 0
    today_errors: int = 0
    success_rate: float = 0
    avg_duration_ms: float = 0
    active_clients: int = 0
    degraded_clients: int = 0
    rate_limited: int = 0
    concurrency_limited: int = 0
    auto_degraded: int = 0


class OpenClientStat(BaseModel):
    client_id: int
    client_code: str
    client_name: str
    status: str
    today_calls: int = 0
    today_errors: int = 0
    avg_duration_ms: float = 0
    last_used_at: datetime | None = None
    degraded_until: datetime | None = None
    is_degraded: bool = False


class OpenTimelinePoint(BaseModel):
    hour: str
    calls: int = 0
    errors: int = 0
    avg_duration_ms: float = 0
