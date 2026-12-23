from datetime import datetime

from pydantic import BaseModel, Field


class DatasetAssetOut(BaseModel):
    id: int
    asset_id: int
    asset_code: str | None = None
    asset_name: str
    table_name: str | None = None
    group_type: str | None = None
    domain_code: str | None = None
    status: str | None = None


class DatasetIndicatorOut(BaseModel):
    id: int
    indicator_id: int
    indicator_code: str
    indicator_name: str
    theme: str | None = None
    unit: str | None = None
    status: str | None = None
    caliber_id: int | None = None


class DatasetCaliberOut(BaseModel):
    id: int
    caliber_id: int
    caliber_code: str
    caliber_name: str
    value_type: str | None = None
    apply_layer: str | None = None
    caliber_kind: str | None = None
    status: str | None = None


class DatasetOptionAsset(BaseModel):
    id: int
    asset_code: str | None = None
    asset_name: str
    table_name: str | None = None
    group_type: str | None = None
    domain_code: str | None = None


class DatasetOptionIndicator(BaseModel):
    id: int
    indicator_code: str
    indicator_name: str
    theme: str | None = None
    domain_code: str | None = None
    unit: str | None = None
    status: str | None = None
    caliber_id: int | None = None
    source_type: str | None = None
    caliber_code: str | None = None
    caliber_name: str | None = None


class DatasetOptionCaliber(BaseModel):
    id: int
    caliber_code: str
    caliber_name: str
    caliber_kind: str | None = None
    apply_layer: str | None = None
    status: str | None = None


class DatasetFormOptions(BaseModel):
    assets: list[DatasetOptionAsset] = Field(default_factory=list)
    indicators: list[DatasetOptionIndicator] = Field(default_factory=list)
    calibers: list[DatasetOptionCaliber] = Field(default_factory=list)


class DatasetOut(BaseModel):
    id: int
    dataset_code: str
    dataset_name: str
    domain_code: str | None = None
    business_theme: str | None = None
    business_goal: str | None = None
    description: str | None = None
    grain: str | None = None
    version: str
    status: str
    quality_status: str | None = None
    quality_evidence: str | None = None
    source_model_version: str | None = None
    application_pages: str | None = None
    owner_name: str | None = None
    asset_count: int = 0
    indicator_count: int = 0
    caliber_count: int = 0
    latest_version_no: int | None = None
    latest_version_label: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class DatasetVersionOut(BaseModel):
    id: int
    dataset_id: int
    version_no: int
    version_label: str
    status: str
    snapshot_hash: str
    created_by: str | None = None
    created_at: datetime | None = None
    comment: str | None = None


class DatasetDetail(DatasetOut):
    assets: list[DatasetAssetOut] = Field(default_factory=list)
    indicators: list[DatasetIndicatorOut] = Field(default_factory=list)
    calibers: list[DatasetCaliberOut] = Field(default_factory=list)
    versions: list[DatasetVersionOut] = Field(default_factory=list)


class DatasetCheckIssue(BaseModel):
    rule_code: str
    severity: str
    message: str


class DatasetPublishCheckOut(BaseModel):
    dataset_id: int
    dataset_code: str
    dataset_name: str
    can_publish: bool
    blocking_count: int
    warning_count: int
    issues: list[DatasetCheckIssue] = Field(default_factory=list)


class DatasetPreviewDimensionIn(BaseModel):
    asset_column_id: int
    time_grain: str | None = None


class DatasetPreviewIn(BaseModel):
    indicator_id: int
    dimensions: list[DatasetPreviewDimensionIn] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)


class DatasetPreviewFieldOut(BaseModel):
    id: int
    column_name: str
    business_name: str | None = None
    data_type: str | None = None
    dimension_type: str


class DatasetPreviewFieldsOut(BaseModel):
    indicator_id: int
    indicator_code: str
    indicator_name: str
    unit: str | None = None
    aggregation: str
    source_asset_id: int
    source_table: str
    source_column: str
    fields: list[DatasetPreviewFieldOut] = Field(default_factory=list)


class DatasetPreviewOut(BaseModel):
    indicator_id: int
    indicator_code: str
    indicator_name: str
    unit: str | None = None
    hint: str
    columns: list[str]
    rows: list[list]


class DatasetCreate(BaseModel):
    dataset_code: str | None = Field(default=None, max_length=64)
    dataset_name: str = Field(min_length=1, max_length=128)
    domain_code: str | None = Field(default=None, max_length=8)
    business_theme: str | None = Field(default=None, max_length=128)
    business_goal: str | None = None
    description: str | None = None
    grain: str | None = Field(default=None, max_length=512)
    version: str = Field(default="V0.1", max_length=16)
    status: str = Field(default="DRAFT", max_length=16)
    quality_status: str | None = Field(default=None, max_length=32)
    quality_evidence: str | None = None
    source_model_version: str | None = Field(default=None, max_length=64)
    application_pages: str | None = None
    owner_name: str | None = Field(default=None, max_length=64)
    asset_ids: list[int] = Field(default_factory=list)
    indicator_ids: list[int] = Field(default_factory=list)
    caliber_ids: list[int] = Field(default_factory=list)


class DatasetUpdate(BaseModel):
    dataset_code: str | None = Field(default=None, max_length=64)
    dataset_name: str | None = Field(default=None, min_length=1, max_length=128)
    domain_code: str | None = Field(default=None, max_length=8)
    business_theme: str | None = Field(default=None, max_length=128)
    business_goal: str | None = None
    description: str | None = None
    grain: str | None = Field(default=None, max_length=512)
    version: str | None = Field(default=None, max_length=16)
    status: str | None = Field(default=None, max_length=16)
    quality_status: str | None = Field(default=None, max_length=32)
    quality_evidence: str | None = None
    source_model_version: str | None = Field(default=None, max_length=64)
    application_pages: str | None = None
    owner_name: str | None = Field(default=None, max_length=64)
    asset_ids: list[int] | None = None
    indicator_ids: list[int] | None = None
    caliber_ids: list[int] | None = None
