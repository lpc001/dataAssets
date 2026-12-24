from datetime import datetime

from pydantic import BaseModel, Field


class OpenDatasetOut(BaseModel):
    dataset_code: str
    dataset_name: str
    domain_code: str | None = None
    business_theme: str | None = None
    business_goal: str | None = None
    description: str | None = None
    grain: str | None = None
    version: str
    latest_version_no: int | None = None
    latest_version_label: str | None = None
    published_at: datetime | None = None
    quality_status: str | None = None
    quality_evidence: str | None = None
    source_model_version: str | None = None
    application_pages: str | None = None
    owner_name: str | None = None
    asset_count: int = 0
    indicator_count: int = 0


class OpenAssetOut(BaseModel):
    asset_code: str | None = None
    asset_name: str
    table_name: str | None = None
    group_type: str | None = None
    domain_code: str | None = None


class OpenIndicatorOut(BaseModel):
    indicator_code: str
    indicator_name: str
    indicator_def: str | None = None
    formula: str | None = None
    unit: str | None = None
    cycle: str | None = None
    calc_type: str
    theme: str | None = None
    domain_code: str | None = None
    status: str | None = None
    source_filter: str | None = None
    denominator_aggregation: str | None = None
    denominator_filter: str | None = None
    ratio_divisor: float | None = None


class OpenDatasetDetail(OpenDatasetOut):
    assets: list[OpenAssetOut] = Field(default_factory=list)
    indicators: list[OpenIndicatorOut] = Field(default_factory=list)
    snapshot_hash: str | None = None


class OpenPreviewDimensionIn(BaseModel):
    column_name: str
    time_grain: str | None = None


class OpenPreviewIn(BaseModel):
    dimensions: list[OpenPreviewDimensionIn] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)


class OpenPreviewOut(BaseModel):
    dataset_code: str
    dataset_version: str
    indicator_code: str
    indicator_name: str
    unit: str | None = None
    hint: str
    columns: list[str]
    rows: list[list]
    generated_at: datetime


class OpenPreviewFieldOut(BaseModel):
    column_name: str
    business_name: str | None = None
    data_type: str | None = None
    dimension_type: str


class OpenApiEndpointOut(BaseModel):
    method: str
    path: str
    description: str


class OpenApiConfigOut(BaseModel):
    base_url: str
    auth_header: str
    token_configured: bool
    token: str
    docs_url: str | None = None
    endpoints: list[OpenApiEndpointOut] = Field(default_factory=list)


class OpenApiFieldDoc(BaseModel):
    name: str
    type: str
    description: str


class OpenApiParamDoc(BaseModel):
    name: str
    location: str
    required: bool = False
    type: str
    description: str
    example: str | None = None


class OpenApiErrorDoc(BaseModel):
    status: int
    code: str
    description: str


class OpenApiEndpointDoc(BaseModel):
    id: str
    method: str
    path: str
    title: str
    description: str
    response_type: str
    auth_required: bool = True
    headers: list[OpenApiParamDoc] = Field(default_factory=list)
    path_params: list[OpenApiParamDoc] = Field(default_factory=list)
    query_params: list[OpenApiParamDoc] = Field(default_factory=list)
    body_fields: list[OpenApiParamDoc] = Field(default_factory=list)
    request_example: str | None = None
    response_fields: list[OpenApiFieldDoc] = Field(default_factory=list)
    response_example: str | None = None
    error_codes: list[OpenApiErrorDoc] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class OpenApiCatalogOut(BaseModel):
    base_url: str
    auth_header: str
    token_configured: bool
    endpoint_count: int
    endpoints: list[OpenApiEndpointDoc] = Field(default_factory=list)
    generated_at: datetime


class OpenPreviewFieldsOut(BaseModel):
    dataset_code: str
    indicator_code: str
    indicator_name: str
    unit: str | None = None
    source_table: str
    source_column: str
    fields: list[OpenPreviewFieldOut] = Field(default_factory=list)
