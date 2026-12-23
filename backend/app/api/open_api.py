"""面向应用的发布数据集只读接口。"""

import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.asset import Asset
from app.models.asset_column import AssetColumn
from app.models.datasource import DataSource
from app.models.dataset import Dataset, DatasetAsset, DatasetIndicator, DatasetVersion
from app.models.indicator import Indicator
from app.models.resource_column import ResourceColumn
from app.models.resource_table import ResourceTable
from app.models.user import User
from app.schemas.open_api import (
    OpenApiConfigOut,
    OpenApiEndpointOut,
    OpenAssetOut,
    OpenDatasetDetail,
    OpenDatasetOut,
    OpenIndicatorOut,
    OpenPreviewDimensionIn,
    OpenPreviewFieldOut,
    OpenPreviewFieldsOut,
    OpenPreviewIn,
    OpenPreviewOut,
)
from app.services.indicator_preview import aggregate_preview
from app.services.permissions import require_perm


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> None:
    configured = (settings.OPEN_API_TOKEN or "").strip()
    if not configured:
        raise HTTPException(status_code=503, detail="开放接口尚未配置 OPEN_API_TOKEN")
    token = (x_api_key or "").strip()
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token or not secrets.compare_digest(token, configured):
        raise HTTPException(
            status_code=401,
            detail="无效的开放接口令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )


router = APIRouter(
    prefix="/open-api",
    tags=["开放接口"],
    dependencies=[Depends(require_api_key)],
)

admin_router = APIRouter(prefix="/open-api", tags=["开放接口配置"])


@admin_router.get("/config", response_model=OpenApiConfigOut)
def get_open_api_config(
    request: Request,
    _user: User = Depends(require_perm("ast:dataset")),
) -> OpenApiConfigOut:
    base_url = str(request.base_url).rstrip("/") + "/open-api"
    docs_url = str(request.base_url).rstrip("/") + "/docs"
    token = (settings.OPEN_API_TOKEN or "").strip()
    return OpenApiConfigOut(
        base_url=base_url,
        auth_header="X-API-Key",
        token_configured=bool(token),
        token=token,
        docs_url=docs_url,
        endpoints=[
            OpenApiEndpointOut(
                method="GET", path="/datasets", description="已发布数据集列表（可按 domain_code 过滤）"
            ),
            OpenApiEndpointOut(
                method="GET",
                path="/datasets/{dataset_code}",
                description="数据集详情、资产、指标、版本号与快照哈希",
            ),
            OpenApiEndpointOut(
                method="GET",
                path="/datasets/{dataset_code}/indicators/{indicator_code}/fields",
                description="指标可用的预览字段",
            ),
            OpenApiEndpointOut(
                method="POST",
                path="/datasets/{dataset_code}/indicators/{indicator_code}/preview",
                description="按维度预览指标聚合结果",
            ),
        ],
    )


def _latest_version(db: Session, dataset_id: int) -> DatasetVersion | None:
    return db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version_no.desc())
        .limit(1)
    )


def _get_published_dataset(db: Session, dataset_code: str) -> Dataset:
    ds = db.scalar(
        select(Dataset).where(
            Dataset.dataset_code == dataset_code,
            Dataset.status == "PUBLISHED",
        )
    )
    if ds is None:
        raise HTTPException(status_code=404, detail="已发布数据集不存在")
    return ds


def _to_out(db: Session, ds: Dataset) -> OpenDatasetOut:
    latest = _latest_version(db, ds.id)
    asset_count = db.scalar(
        select(func.count()).select_from(DatasetAsset).where(DatasetAsset.dataset_id == ds.id)
    ) or 0
    indicator_count = db.scalar(
        select(func.count())
        .select_from(DatasetIndicator)
        .where(DatasetIndicator.dataset_id == ds.id)
    ) or 0
    return OpenDatasetOut(
        dataset_code=ds.dataset_code,
        dataset_name=ds.dataset_name,
        domain_code=ds.domain_code,
        business_theme=ds.business_theme,
        business_goal=ds.business_goal,
        description=ds.description,
        grain=ds.grain,
        version=ds.version,
        latest_version_no=latest.version_no if latest else None,
        latest_version_label=latest.version_label if latest else None,
        published_at=latest.created_at if latest else None,
        quality_status=ds.quality_status,
        quality_evidence=ds.quality_evidence,
        source_model_version=ds.source_model_version,
        application_pages=ds.application_pages,
        owner_name=ds.owner_name,
        asset_count=int(asset_count),
        indicator_count=int(indicator_count),
    )


def _dataset_assets(db: Session, dataset_id: int) -> list[OpenAssetOut]:
    rows = db.execute(
        select(DatasetAsset, Asset, ResourceTable)
        .join(Asset, Asset.id == DatasetAsset.asset_id)
        .join(ResourceTable, ResourceTable.id == Asset.resource_table_id)
        .where(DatasetAsset.dataset_id == dataset_id)
        .order_by(DatasetAsset.sort, DatasetAsset.id)
    ).all()
    return [
        OpenAssetOut(
            asset_code=asset.asset_code,
            asset_name=asset.asset_name,
            table_name=resource.table_name,
            group_type=asset.group_type,
            domain_code=asset.domain_code,
        )
        for _link, asset, resource in rows
    ]


def _dataset_indicators(db: Session, dataset_id: int) -> list[OpenIndicatorOut]:
    rows = db.execute(
        select(DatasetIndicator, Indicator)
        .join(Indicator, Indicator.id == DatasetIndicator.indicator_id)
        .where(DatasetIndicator.dataset_id == dataset_id)
        .order_by(DatasetIndicator.sort, DatasetIndicator.id)
    ).all()
    return [
        OpenIndicatorOut(
            indicator_code=indicator.indicator_code,
            indicator_name=indicator.indicator_name,
            indicator_def=indicator.indicator_def,
            formula=indicator.formula,
            unit=indicator.unit,
            cycle=indicator.cycle,
            calc_type=indicator.calc_type or "SIMPLE",
            theme=indicator.theme,
            domain_code=indicator.domain_code,
            status=indicator.status,
            source_filter=indicator.source_filter,
            denominator_aggregation=indicator.denominator_aggregation,
            denominator_filter=indicator.denominator_filter,
            ratio_divisor=indicator.ratio_divisor,
        )
        for _link, indicator in rows
    ]


def _resolve_indicator(db: Session, ds: Dataset, indicator_code: str):
    row = db.execute(
        select(Indicator)
        .join(DatasetIndicator, DatasetIndicator.indicator_id == Indicator.id)
        .where(
            DatasetIndicator.dataset_id == ds.id,
            Indicator.indicator_code == indicator_code,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="指标不存在或不属于该数据集")
    indicator = row[0]
    if not indicator.source_asset_column_id:
        raise HTTPException(status_code=400, detail="指标未挂载来源字段，无法预览")
    measure = db.get(AssetColumn, indicator.source_asset_column_id)
    if measure is None:
        raise HTTPException(status_code=400, detail="指标来源字段不存在")
    asset = db.get(Asset, measure.asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="指标来源资产不存在")
    resource = db.get(ResourceTable, asset.resource_table_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="指标来源资源表不存在")
    datasource = db.get(DataSource, resource.datasource_id)
    if datasource is None:
        raise HTTPException(status_code=404, detail="数据源不存在")
    return indicator, measure, asset, resource, datasource


@router.get("/datasets", response_model=list[OpenDatasetOut])
def list_open_datasets(
    domain_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[OpenDatasetOut]:
    stmt = select(Dataset).where(Dataset.status == "PUBLISHED")
    if domain_code:
        stmt = stmt.where(Dataset.domain_code == domain_code)
    rows = db.scalars(stmt.order_by(Dataset.dataset_code)).all()
    return [_to_out(db, ds) for ds in rows]


@router.get("/datasets/{dataset_code}", response_model=OpenDatasetDetail)
def get_open_dataset(dataset_code: str, db: Session = Depends(get_db)) -> OpenDatasetDetail:
    ds = _get_published_dataset(db, dataset_code)
    latest = _latest_version(db, ds.id)
    base = _to_out(db, ds)
    return OpenDatasetDetail(
        **base.model_dump(),
        assets=_dataset_assets(db, ds.id),
        indicators=_dataset_indicators(db, ds.id),
        snapshot_hash=latest.snapshot_hash if latest else None,
    )


@router.get(
    "/datasets/{dataset_code}/indicators/{indicator_code}/fields",
    response_model=OpenPreviewFieldsOut,
)
def get_open_indicator_fields(
    dataset_code: str,
    indicator_code: str,
    db: Session = Depends(get_db),
) -> OpenPreviewFieldsOut:
    ds = _get_published_dataset(db, dataset_code)
    indicator, _measure, asset, resource, _datasource = _resolve_indicator(
        db, ds, indicator_code
    )
    rows = db.execute(
        select(AssetColumn, ResourceColumn)
        .join(ResourceColumn, ResourceColumn.id == AssetColumn.resource_column_id)
        .where(AssetColumn.asset_id == asset.id)
        .order_by(AssetColumn.ordinal, AssetColumn.id)
    ).all()
    fields = []
    for column, rc in rows:
        dtype = (rc.data_type or "").lower()
        fields.append(
            OpenPreviewFieldOut(
                column_name=column.column_name,
                business_name=column.business_name,
                data_type=rc.data_type,
                dimension_type="TIME" if ("date" in dtype or "time" in dtype) else "CATEGORY",
            )
        )
    return OpenPreviewFieldsOut(
        dataset_code=ds.dataset_code,
        indicator_code=indicator.indicator_code,
        indicator_name=indicator.indicator_name,
        unit=indicator.unit,
        source_table=resource.table_name,
        source_column=_measure.column_name,
        fields=fields,
    )


@router.post(
    "/datasets/{dataset_code}/indicators/{indicator_code}/preview",
    response_model=OpenPreviewOut,
)
def preview_open_indicator(
    dataset_code: str,
    indicator_code: str,
    payload: OpenPreviewIn,
    db: Session = Depends(get_db),
) -> OpenPreviewOut:
    ds = _get_published_dataset(db, dataset_code)
    indicator, measure, asset, resource, datasource = _resolve_indicator(
        db, ds, indicator_code
    )
    calc_type = (indicator.calc_type or "SIMPLE").upper()
    denominator_column = None
    denominator_agg = indicator.denominator_aggregation or "SUM"
    if calc_type == "RATIO":
        if not indicator.denominator_asset_column_id:
            raise HTTPException(status_code=400, detail="指标缺少分母字段")
        denominator = db.get(AssetColumn, indicator.denominator_asset_column_id)
        if denominator is None or denominator.asset_id != asset.id:
            raise HTTPException(status_code=400, detail="指标分母字段无效")
        denominator_column = denominator.column_name

    columns_by_name = {
        c.column_name: c
        for c in db.scalars(select(AssetColumn).where(AssetColumn.asset_id == asset.id)).all()
    }
    dims = []
    labels = []
    for dim in payload.dimensions:
        column = columns_by_name.get(dim.column_name)
        if column is None:
            raise HTTPException(status_code=400, detail=f"维度字段不存在：{dim.column_name}")
        rc = db.get(ResourceColumn, column.resource_column_id)
        dtype = (rc.data_type or "").lower() if rc else ""
        is_time = "date" in dtype or "time" in dtype
        if is_time and not dim.time_grain:
            raise HTTPException(status_code=400, detail="时间维度必须提供 time_grain")
        name = (
            f"{column.column_name}_{dim.time_grain.lower()}"
            if is_time and dim.time_grain
            else column.column_name
        )
        dims.append(
            {
                "alias": "t0",
                "column": column.column_name,
                "time_grain": dim.time_grain if is_time else None,
                "name": name,
            }
        )
        labels.append(name)
    try:
        columns, rows = aggregate_preview(
            datasource,
            resource.schema_name,
            resource.table_name,
            measure.column_name,
            indicator.aggregation or "SUM",
            dims,
            joins=None,
            limit=payload.limit,
            denominator_column=denominator_column,
            denominator_aggregation=denominator_agg,
            source_filter=indicator.source_filter,
            denominator_filter=indicator.denominator_filter,
            ratio_divisor=indicator.ratio_divisor or 1.0,
            share=calc_type == "SHARE",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"预览失败：{exc.__class__.__name__}") from exc
    hint = indicator.formula or f"{indicator.aggregation or 'SUM'}({measure.column_name})"
    if labels:
        hint += f" 按 {', '.join(labels)}"
    latest = _latest_version(db, ds.id)
    return OpenPreviewOut(
        dataset_code=ds.dataset_code,
        dataset_version=latest.version_label if latest else ds.version,
        indicator_code=indicator.indicator_code,
        indicator_name=indicator.indicator_name,
        unit=indicator.unit,
        hint=hint,
        columns=columns,
        rows=rows,
        generated_at=datetime.now(),
    )
