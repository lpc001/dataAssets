from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, BigIntPK


class OpenClient(Base):
    __tablename__ = "ast_open_client"
    __table_args__ = {"comment": "开放接口调用方"}

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    client_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, comment="调用方编码")
    client_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="调用方名称")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    contact: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="联系人")
    owner_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="责任人")
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="ACTIVE", comment="状态（ACTIVE/DISABLED）"
    )
    api_key_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="API Key 前缀")
    api_key_cipher: Mapped[str] = mapped_column(Text, nullable=False, comment="API Key 密文")
    rate_limit_qpm: Mapped[int] = mapped_column(Integer, nullable=False, default=60, comment="每分钟请求上限")
    concurrency_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=5, comment="并发上限")
    violation_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, comment="触发自动降级的单位时间违规次数"
    )
    degrade_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=60, comment="自动降级持续秒数"
    )
    degraded_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="自动降级截止时间")
    degrade_reason: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="自动降级原因")
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否内置调用方")
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最后调用时间")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="更新时间")


class OpenClientDataset(Base):
    __tablename__ = "ast_open_client_dataset"
    __table_args__ = (
        UniqueConstraint("client_id", "dataset_id", name="uq_ast_open_client_dataset"),
        {"comment": "开放接口调用方数据集授权"},
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    client_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_open_client.id", ondelete="CASCADE"), nullable=False, comment="调用方ID"
    )
    dataset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_dataset.id", ondelete="CASCADE"), nullable=False, comment="数据集ID"
    )
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="授权时间")


class OpenCallLog(Base):
    __tablename__ = "ast_open_call_log"
    __table_args__ = {"comment": "开放接口调用日志"}

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="请求追踪ID")
    client_id: Mapped[int | None] = mapped_column(BigIntPK, nullable=True, index=True, comment="调用方ID")
    client_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="调用方编码")
    client_name: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="调用方名称")
    method: Mapped[str] = mapped_column(String(8), nullable=False, comment="请求方法")
    path: Mapped[str] = mapped_column(String(512), nullable=False, comment="请求路径")
    endpoint: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="接口标识")
    dataset_code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="数据集编码")
    indicator_code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="指标编码")
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, comment="HTTP状态码")
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否成功")
    error_code: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="错误编码")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误说明")
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="耗时毫秒")
    request_payload: Mapped[str | None] = mapped_column(Text, nullable=True, comment="请求参数摘要")
    response_rows: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="返回行数")
    client_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="客户端IP")
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="User-Agent")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True, comment="调用时间")
