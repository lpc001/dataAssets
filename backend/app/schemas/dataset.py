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
    created_at: datetime | None = None
    updated_at: datetime | None = None


class DatasetDetail(DatasetOut):
    assets: list[DatasetAssetOut] = Field(default_factory=list)
    indicators: list[DatasetIndicatorOut] = Field(default_factory=list)
    calibers: list[DatasetCaliberOut] = Field(default_factory=list)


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
