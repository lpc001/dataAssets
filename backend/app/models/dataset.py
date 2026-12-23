from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, BigIntPK


class Dataset(Base):
    __tablename__ = "ast_dataset"
    __table_args__ = {"comment": "高质量业务主题数据集"}

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    dataset_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="数据集编码")
    dataset_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="数据集名称")
    domain_code: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="所属数据域")
    business_theme: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="业务主题")
    business_goal: Mapped[str | None] = mapped_column(Text, nullable=True, comment="业务目标与管理用途")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="数据集说明")
    grain: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="数据粒度")
    version: Mapped[str] = mapped_column(String(16), nullable=False, default="V0.1", comment="版本")
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="DRAFT", comment="状态（DRAFT/PUBLISHED/RETIRED）"
    )
    quality_status: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="质量状态")
    quality_evidence: Mapped[str | None] = mapped_column(Text, nullable=True, comment="质量规则与验证证据")
    source_model_version: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="对应标准模型版本")
    application_pages: Mapped[str | None] = mapped_column(Text, nullable=True, comment="应用载体/页面")
    owner_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="责任人")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="创建时间")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="更新时间")


class DatasetAsset(Base):
    __tablename__ = "ast_dataset_asset"
    __table_args__ = (
        UniqueConstraint("dataset_id", "asset_id", name="uq_ast_dataset_asset"),
        {"comment": "数据集与标准模型资产关联"},
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    dataset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_dataset.id", ondelete="CASCADE"), nullable=False, comment="数据集ID"
    )
    asset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_asset.id"), nullable=False, comment="模型资产ID"
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="CORE", comment="角色（CORE/REFERENCE）")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="排序")


class DatasetIndicator(Base):
    __tablename__ = "ast_dataset_indicator"
    __table_args__ = (
        UniqueConstraint("dataset_id", "indicator_id", name="uq_ast_dataset_indicator"),
        {"comment": "数据集与指标关联"},
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    dataset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_dataset.id", ondelete="CASCADE"), nullable=False, comment="数据集ID"
    )
    indicator_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_indicator.id"), nullable=False, comment="指标ID"
    )
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="排序")


class DatasetVersion(Base):
    __tablename__ = "ast_dataset_version"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version_no", name="uq_ast_dataset_version"),
        {"comment": "主题数据集发布版本快照"},
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    dataset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_dataset.id", ondelete="CASCADE"), nullable=False, comment="数据集ID"
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, comment="版本序号")
    version_label: Mapped[str] = mapped_column(String(32), nullable=False, comment="版本标识")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PUBLISHED", comment="版本状态")
    snapshot: Mapped[str] = mapped_column(Text, nullable=False, comment="版本快照JSON")
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, comment="快照SHA-256")
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="发布人")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="发布时间")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="发布说明")


class DatasetCaliber(Base):
    __tablename__ = "ast_dataset_caliber"
    __table_args__ = (
        UniqueConstraint("dataset_id", "caliber_id", name="uq_ast_dataset_caliber"),
        {"comment": "数据集与口径关联"},
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键ID")
    dataset_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_dataset.id", ondelete="CASCADE"), nullable=False, comment="数据集ID"
    )
    caliber_id: Mapped[int] = mapped_column(
        BigIntPK, ForeignKey("ast_caliber.id"), nullable=False, comment="口径ID"
    )
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="排序")
