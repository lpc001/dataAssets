import hashlib
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.asset import Asset
from app.models.asset_column import AssetColumn
from app.models.caliber import Caliber
from app.models.datasource import DataSource
from app.models.dataset import Dataset, DatasetAsset, DatasetCaliber, DatasetIndicator, DatasetVersion
from app.models.indicator import Indicator
from app.models.resource_column import ResourceColumn
from app.models.resource_table import ResourceTable
from app.models.user import User
from app.schemas.dataset import (
    DatasetAssetOut,
    DatasetCaliberOut,
    DatasetCheckIssue,
    DatasetCreate,
    DatasetDetail,
    DatasetFormOptions,
    DatasetIndicatorOut,
    DatasetOptionAsset,
    DatasetOptionCaliber,
    DatasetOptionIndicator,
    DatasetOut,
    DatasetPreviewDimensionIn,
    DatasetPreviewFieldOut,
    DatasetPreviewFieldsOut,
    DatasetPreviewIn,
    DatasetPreviewOut,
    DatasetPublishCheckOut,
    DatasetUpdate,
    DatasetVersionOut,
)
from app.services.indicator_preview import aggregate_preview
from app.services.permissions import require_perm

router = APIRouter(prefix="/datasets", tags=["主题数据集"])

ALLOWED_STATUS = {"DRAFT", "PUBLISHED", "RETIRED"}


def _check_status(status: str) -> None:
    if status not in ALLOWED_STATUS:
        raise HTTPException(status_code=400, detail=f"不支持的数据集状态：{status}")


def _dedupe(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(ids))


def _counts(db: Session, dataset_id: int) -> tuple[int, int, int]:
    assets = db.scalar(select(func.count()).select_from(DatasetAsset).where(DatasetAsset.dataset_id == dataset_id)) or 0
    indicators = db.scalar(
        select(func.count()).select_from(DatasetIndicator).where(DatasetIndicator.dataset_id == dataset_id)
    ) or 0
    calibers = db.scalar(
        select(func.count()).select_from(DatasetCaliber).where(DatasetCaliber.dataset_id == dataset_id)
    ) or 0
    return int(assets), int(indicators), int(calibers)


def _next_dataset_code(db: Session, domain_code: str | None) -> str:
    prefix = f"DS-{(domain_code or 'GEN').upper()}-"
    codes = db.scalars(select(Dataset.dataset_code).where(Dataset.dataset_code.like(f"{prefix}%"))).all()
    numbers = [int(c[len(prefix):]) for c in codes if c[len(prefix):].isdigit()]
    return f"{prefix}{(max(numbers) if numbers else 0) + 1:03d}"


def _latest_version(db: Session, dataset_id: int) -> DatasetVersion | None:
    return db.scalar(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version_no.desc())
        .limit(1)
    )


def _to_out(db: Session, ds: Dataset) -> DatasetOut:
    a, i, c = _counts(db, ds.id)
    latest = _latest_version(db, ds.id)
    return DatasetOut(
        id=ds.id,
        dataset_code=ds.dataset_code,
        dataset_name=ds.dataset_name,
        domain_code=ds.domain_code,
        business_theme=ds.business_theme,
        business_goal=ds.business_goal,
        description=ds.description,
        grain=ds.grain,
        version=ds.version,
        status=ds.status,
        quality_status=ds.quality_status,
        quality_evidence=ds.quality_evidence,
        source_model_version=ds.source_model_version,
        application_pages=ds.application_pages,
        owner_name=ds.owner_name,
        asset_count=a,
        indicator_count=i,
        caliber_count=c,
        latest_version_no=latest.version_no if latest else None,
        latest_version_label=latest.version_label if latest else None,
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


def _asset_rows(db: Session, dataset_id: int) -> list[DatasetAssetOut]:
    rows = db.execute(
        select(DatasetAsset, Asset, ResourceTable)
        .join(Asset, Asset.id == DatasetAsset.asset_id)
        .join(ResourceTable, ResourceTable.id == Asset.resource_table_id)
        .where(DatasetAsset.dataset_id == dataset_id)
        .order_by(DatasetAsset.sort, DatasetAsset.id)
    ).all()
    return [
        DatasetAssetOut(
            id=link.id,
            asset_id=asset.id,
            asset_code=asset.asset_code,
            asset_name=asset.asset_name,
            table_name=resource.table_name,
            group_type=asset.group_type,
            domain_code=asset.domain_code,
            status=asset.status,
        )
        for link, asset, resource in rows
    ]


def _indicator_rows(db: Session, dataset_id: int) -> list[DatasetIndicatorOut]:
    rows = db.execute(
        select(DatasetIndicator, Indicator)
        .join(Indicator, Indicator.id == DatasetIndicator.indicator_id)
        .where(DatasetIndicator.dataset_id == dataset_id)
        .order_by(DatasetIndicator.sort, DatasetIndicator.id)
    ).all()
    return [
        DatasetIndicatorOut(
            id=link.id,
            indicator_id=indicator.id,
            indicator_code=indicator.indicator_code,
            indicator_name=indicator.indicator_name,
            theme=indicator.theme,
            unit=indicator.unit,
            status=indicator.status,
            caliber_id=indicator.caliber_id,
        )
        for link, indicator in rows
    ]


def _caliber_rows(db: Session, dataset_id: int) -> list[DatasetCaliberOut]:
    rows = db.execute(
        select(DatasetCaliber, Caliber)
        .join(Caliber, Caliber.id == DatasetCaliber.caliber_id)
        .where(DatasetCaliber.dataset_id == dataset_id)
        .order_by(DatasetCaliber.sort, DatasetCaliber.id)
    ).all()
    return [
        DatasetCaliberOut(
            id=link.id,
            caliber_id=caliber.id,
            caliber_code=caliber.caliber_code,
            caliber_name=caliber.caliber_name,
            value_type=caliber.value_type,
            apply_layer=caliber.apply_layer,
            caliber_kind=caliber.caliber_kind,
            status=caliber.status,
        )
        for link, caliber in rows
    ]


def _version_rows(db: Session, dataset_id: int) -> list[DatasetVersionOut]:
    rows = db.scalars(
        select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.version_no.desc())
    ).all()
    return [
        DatasetVersionOut(
            id=v.id,
            dataset_id=v.dataset_id,
            version_no=v.version_no,
            version_label=v.version_label,
            status=v.status,
            snapshot_hash=v.snapshot_hash,
            created_by=v.created_by,
            created_at=v.created_at,
            comment=v.comment,
        )
        for v in rows
    ]


def _detail(db: Session, ds: Dataset) -> DatasetDetail:
    base = _to_out(db, ds)
    return DatasetDetail(
        **base.model_dump(),
        assets=_asset_rows(db, ds.id),
        indicators=_indicator_rows(db, ds.id),
        calibers=_caliber_rows(db, ds.id),
        versions=_version_rows(db, ds.id),
    )


def _dim_type(data_type: str | None) -> str:
    dtype = (data_type or "").lower()
    return "TIME" if ("date" in dtype or "time" in dtype) else "CATEGORY"


def _publish_issues(db: Session, ds: Dataset) -> list[DatasetCheckIssue]:
    issues: list[DatasetCheckIssue] = []
    assets = _asset_rows(db, ds.id)
    indicators = _indicator_rows(db, ds.id)
    calibers = _caliber_rows(db, ds.id)
    if not (ds.dataset_name or "").strip():
        issues.append(DatasetCheckIssue(rule_code="D01", severity="BLOCK", message="数据集名称不能为空"))
    if not assets:
        issues.append(DatasetCheckIssue(rule_code="D02", severity="BLOCK", message="至少关联一个标准模型资产"))
    if not indicators:
        issues.append(DatasetCheckIssue(rule_code="D03", severity="BLOCK", message="至少关联一个指标"))
    offline_assets = [a for a in assets if a.status != "PUBLISHED"]
    if offline_assets:
        names = "、".join(a.asset_name for a in offline_assets[:3])
        suffix = "等" if len(offline_assets) > 3 else ""
        issues.append(DatasetCheckIssue(rule_code="D04", severity="BLOCK", message=f"模型资产未发布或已下线：{names}{suffix}"))
    retired_indicators = [i for i in indicators if i.status == "RETIRED"]
    if retired_indicators:
        names = "、".join(i.indicator_code for i in retired_indicators[:3])
        suffix = "等" if len(retired_indicators) > 3 else ""
        issues.append(DatasetCheckIssue(rule_code="D05", severity="BLOCK", message=f"指标已废止：{names}{suffix}"))
    retired_calibers = [c for c in calibers if c.status == "RETIRED"]
    if retired_calibers:
        names = "、".join(c.caliber_code for c in retired_calibers[:3])
        suffix = "等" if len(retired_calibers) > 3 else ""
        issues.append(DatasetCheckIssue(rule_code="D06", severity="BLOCK", message=f"口径已废止：{names}{suffix}"))
    if not calibers:
        issues.append(DatasetCheckIssue(rule_code="D07", severity="WARN", message="尚未关联口径"))
    missing_calibers = [i for i in indicators if not i.caliber_id]
    if missing_calibers:
        names = "、".join(i.indicator_code for i in missing_calibers[:5])
        suffix = "等" if len(missing_calibers) > 5 else ""
        issues.append(
            DatasetCheckIssue(rule_code="D08", severity="WARN", message=f"{len(missing_calibers)} 项指标未关联口径：{names}{suffix}")
        )
    indicator_caliber_ids = {i.caliber_id for i in indicators if i.caliber_id}
    dataset_caliber_ids = {c.caliber_id for c in calibers}
    indicator_calibers_not_in_dataset = [i for i in indicators if i.caliber_id and i.caliber_id not in dataset_caliber_ids]
    if indicator_calibers_not_in_dataset:
        names = "、".join(i.indicator_code for i in indicator_calibers_not_in_dataset[:5])
        suffix = "等" if len(indicator_calibers_not_in_dataset) > 5 else ""
        issues.append(
            DatasetCheckIssue(
                rule_code="D13",
                severity="WARN",
                message=f"{len(indicator_calibers_not_in_dataset)} 项指标引用的口径尚未加入数据集：{names}{suffix}",
            )
        )
    unused_calibers = [c for c in calibers if c.caliber_id not in indicator_caliber_ids]
    if unused_calibers:
        names = "、".join(c.caliber_code for c in unused_calibers[:5])
        suffix = "等" if len(unused_calibers) > 5 else ""
        issues.append(
            DatasetCheckIssue(
                rule_code="D14",
                severity="WARN",
                message=f"{len(unused_calibers)} 条数据集口径未被指标引用：{names}{suffix}",
            )
        )
    draft_indicators = [i for i in indicators if i.status == "DRAFT"]
    if draft_indicators:
        issues.append(DatasetCheckIssue(rule_code="D09", severity="WARN", message=f"{len(draft_indicators)} 项指标仍为草稿状态"))
    draft_calibers = [c for c in calibers if c.status == "DRAFT"]
    if draft_calibers:
        issues.append(DatasetCheckIssue(rule_code="D10", severity="WARN", message=f"{len(draft_calibers)} 条口径仍为草稿状态"))
    if not (ds.quality_status or "").strip():
        issues.append(DatasetCheckIssue(rule_code="D11", severity="WARN", message="尚未填写质量状态"))
    if not (ds.quality_evidence or "").strip():
        issues.append(DatasetCheckIssue(rule_code="D12", severity="WARN", message="尚未填写质量规则与验证证据"))
    return issues


def _snapshot_payload(db: Session, ds: Dataset) -> tuple[str, str]:
    assets = [a.model_dump() for a in _asset_rows(db, ds.id)]
    indicators = [i.model_dump() for i in _indicator_rows(db, ds.id)]
    calibers = [c.model_dump() for c in _caliber_rows(db, ds.id)]
    payload = {
        "dataset": {
            "dataset_code": ds.dataset_code,
            "dataset_name": ds.dataset_name,
            "domain_code": ds.domain_code,
            "business_theme": ds.business_theme,
            "business_goal": ds.business_goal,
            "description": ds.description,
            "grain": ds.grain,
            "version": ds.version,
            "quality_status": ds.quality_status,
            "quality_evidence": ds.quality_evidence,
            "source_model_version": ds.source_model_version,
            "application_pages": ds.application_pages,
            "owner_name": ds.owner_name,
            "created_at": ds.created_at,
            "updated_at": ds.updated_at,
        },
        "assets": assets,
        "indicators": indicators,
        "calibers": calibers,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return raw, hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _preview_source(db: Session, dataset_id: int, indicator_id: int, require_datasource: bool = True):
    if db.scalar(
        select(DatasetIndicator.id).where(
            DatasetIndicator.dataset_id == dataset_id, DatasetIndicator.indicator_id == indicator_id
        )
    ) is None:
        raise HTTPException(status_code=400, detail="指标不属于该数据集")
    indicator = db.get(Indicator, indicator_id)
    if indicator is None:
        raise HTTPException(status_code=404, detail="指标不存在")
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
    datasource = db.get(DataSource, resource.datasource_id) if require_datasource else None
    if require_datasource and datasource is None:
        raise HTTPException(status_code=404, detail="数据源不存在")
    return indicator, asset, measure, resource, datasource


def _get_or_404(db: Session, dataset_id: int) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="主题数据集不存在")
    return ds


def _validate_ids(db: Session, model, ids: list[int], label: str) -> list[int]:
    ids = _dedupe(ids)
    if not ids:
        return []
    existing = set(db.scalars(select(model.id).where(model.id.in_(ids))).all())
    missing = [i for i in ids if i not in existing]
    if missing:
        raise HTTPException(status_code=400, detail=f"{label}不存在：{missing}")
    return ids


def _replace_assets(db: Session, dataset_id: int, ids: list[int]) -> None:
    ids = _validate_ids(db, Asset, ids, "模型资产")
    db.execute(delete(DatasetAsset).where(DatasetAsset.dataset_id == dataset_id))
    for idx, asset_id in enumerate(ids):
        db.add(DatasetAsset(dataset_id=dataset_id, asset_id=asset_id, sort=idx))


def _replace_indicators(db: Session, dataset_id: int, ids: list[int]) -> None:
    ids = _validate_ids(db, Indicator, ids, "指标")
    db.execute(delete(DatasetIndicator).where(DatasetIndicator.dataset_id == dataset_id))
    for idx, indicator_id in enumerate(ids):
        db.add(DatasetIndicator(dataset_id=dataset_id, indicator_id=indicator_id, sort=idx))


def _replace_calibers(db: Session, dataset_id: int, ids: list[int]) -> None:
    ids = _validate_ids(db, Caliber, ids, "口径")
    db.execute(delete(DatasetCaliber).where(DatasetCaliber.dataset_id == dataset_id))
    for idx, caliber_id in enumerate(ids):
        db.add(DatasetCaliber(dataset_id=dataset_id, caliber_id=caliber_id, sort=idx))


@router.get("", response_model=list[DatasetOut])
def list_datasets(
    domain_code: str | None = Query(None),
    status: str | None = Query(None),
    keyword: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    stmt = select(Dataset)
    if domain_code:
        stmt = stmt.where(Dataset.domain_code == domain_code)
    if status:
        stmt = stmt.where(Dataset.status == status)
    if keyword:
        pattern = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                Dataset.dataset_code.ilike(pattern),
                Dataset.dataset_name.ilike(pattern),
                Dataset.business_theme.ilike(pattern),
                Dataset.description.ilike(pattern),
            )
        )
    rows = db.scalars(stmt.order_by(Dataset.id)).all()
    return [_to_out(db, ds) for ds in rows]


@router.post("", response_model=DatasetDetail, status_code=201)
def create_dataset(
    payload: DatasetCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    _check_status(payload.status)
    if payload.status != "DRAFT":
        raise HTTPException(status_code=400, detail="新建数据集请使用草稿状态，发布请调用发布接口")
    data = payload.model_dump(exclude={"asset_ids", "indicator_ids", "caliber_ids"})
    code = (data.get("dataset_code") or "").strip()
    if not code:
        code = _next_dataset_code(db, data.get("domain_code"))
    elif db.scalar(select(Dataset.id).where(Dataset.dataset_code == code)):
        raise HTTPException(status_code=409, detail="数据集编码已存在")
    data["dataset_code"] = code
    now = datetime.now()
    ds = Dataset(**data, created_at=now, updated_at=now)
    db.add(ds)
    db.flush()
    _replace_assets(db, ds.id, payload.asset_ids)
    _replace_indicators(db, ds.id, payload.indicator_ids)
    _replace_calibers(db, ds.id, payload.caliber_ids)
    db.commit()
    db.refresh(ds)
    return _detail(db, ds)


@router.get("/form-options", response_model=DatasetFormOptions)
def dataset_form_options(
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    asset_rows = db.execute(
        select(Asset, ResourceTable)
        .join(ResourceTable, ResourceTable.id == Asset.resource_table_id)
        .where(Asset.status == "PUBLISHED")
        .order_by(Asset.id)
    ).all()
    indicators = db.scalars(
        select(Indicator).where(Indicator.status != "RETIRED").order_by(Indicator.indicator_code)
    ).all()
    calibers = db.scalars(
        select(Caliber).where(Caliber.status != "RETIRED").order_by(Caliber.caliber_code)
    ).all()
    caliber_by_id = {c.id: c for c in calibers}
    return DatasetFormOptions(
        assets=[
            DatasetOptionAsset(
                id=asset.id,
                asset_code=asset.asset_code,
                asset_name=asset.asset_name,
                table_name=resource.table_name,
                group_type=asset.group_type,
                domain_code=asset.domain_code,
            )
            for asset, resource in asset_rows
        ],
        indicators=[
            DatasetOptionIndicator(
                id=indicator.id,
                indicator_code=indicator.indicator_code,
                indicator_name=indicator.indicator_name,
                theme=indicator.theme,
                domain_code=indicator.domain_code,
                unit=indicator.unit,
                status=indicator.status,
                caliber_id=indicator.caliber_id,
                source_type=indicator.source_type,
                caliber_code=caliber_by_id[indicator.caliber_id].caliber_code if indicator.caliber_id in caliber_by_id else None,
                caliber_name=caliber_by_id[indicator.caliber_id].caliber_name if indicator.caliber_id in caliber_by_id else None,
            )
            for indicator in indicators
        ],
        calibers=[
            DatasetOptionCaliber(
                id=caliber.id,
                caliber_code=caliber.caliber_code,
                caliber_name=caliber.caliber_name,
                caliber_kind=caliber.caliber_kind,
                apply_layer=caliber.apply_layer,
                status=caliber.status,
            )
            for caliber in calibers
        ],
    )


@router.get("/{dataset_id}/publish-check", response_model=DatasetPublishCheckOut)
def dataset_publish_check(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    ds = _get_or_404(db, dataset_id)
    issues = _publish_issues(db, ds)
    blocking = sum(1 for i in issues if i.severity == "BLOCK")
    warnings = sum(1 for i in issues if i.severity == "WARN")
    return DatasetPublishCheckOut(
        dataset_id=ds.id,
        dataset_code=ds.dataset_code,
        dataset_name=ds.dataset_name,
        can_publish=blocking == 0,
        blocking_count=blocking,
        warning_count=warnings,
        issues=issues,
    )


@router.get("/{dataset_id}/preview-fields", response_model=DatasetPreviewFieldsOut)
def dataset_preview_fields(
    dataset_id: int,
    indicator_id: int = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    _get_or_404(db, dataset_id)
    indicator, asset, measure, resource, _datasource = _preview_source(
        db, dataset_id, indicator_id, require_datasource=False
    )
    rows = db.execute(
        select(AssetColumn, ResourceColumn)
        .join(ResourceColumn, ResourceColumn.id == AssetColumn.resource_column_id)
        .where(AssetColumn.asset_id == asset.id)
        .order_by(AssetColumn.ordinal)
    ).all()
    fields = [
        DatasetPreviewFieldOut(
            id=col.id,
            column_name=col.column_name,
            business_name=col.business_name,
            data_type=rc.data_type,
            dimension_type=_dim_type(rc.data_type),
        )
        for col, rc in rows
    ]
    return DatasetPreviewFieldsOut(
        indicator_id=indicator.id,
        indicator_code=indicator.indicator_code,
        indicator_name=indicator.indicator_name,
        unit=indicator.unit,
        aggregation=indicator.aggregation or "SUM",
        source_asset_id=asset.id,
        source_table=resource.table_name,
        source_column=measure.column_name,
        fields=fields,
    )


@router.post("/{dataset_id}/preview", response_model=DatasetPreviewOut)
def dataset_preview(
    dataset_id: int,
    payload: DatasetPreviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    _get_or_404(db, dataset_id)
    indicator, asset, measure, resource, datasource = _preview_source(db, dataset_id, payload.indicator_id)
    dims = []
    labels = []
    for dim in payload.dimensions:
        column = db.get(AssetColumn, dim.asset_column_id)
        if column is None or column.asset_id != asset.id:
            raise HTTPException(status_code=400, detail="维度字段需来自指标的来源资产")
        rc = db.get(ResourceColumn, column.resource_column_id)
        dim_type = _dim_type(rc.data_type if rc else None)
        if dim_type == "TIME" and not dim.time_grain:
            raise HTTPException(status_code=400, detail="时间维度必须选择时间粒度")
        name = column.column_name if dim_type != "TIME" else f"{column.column_name}_{(dim.time_grain or '').lower()}"
        dims.append(
            {
                "alias": "t0",
                "column": column.column_name,
                "time_grain": dim.time_grain if dim_type == "TIME" else None,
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
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"预览失败：{exc.__class__.__name__}") from exc
    hint = f"{indicator.aggregation or 'SUM'}({measure.column_name})" + (f" 按 {', '.join(labels)}" if labels else "")
    return DatasetPreviewOut(
        indicator_id=indicator.id,
        indicator_code=indicator.indicator_code,
        indicator_name=indicator.indicator_name,
        unit=indicator.unit,
        hint=hint,
        columns=columns,
        rows=rows,
    )


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    return _detail(db, _get_or_404(db, dataset_id))


@router.patch("/{dataset_id}", response_model=DatasetDetail)
def update_dataset(
    dataset_id: int,
    payload: DatasetUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    ds = _get_or_404(db, dataset_id)
    data = payload.model_dump(exclude_unset=True)
    asset_ids = data.pop("asset_ids", None)
    indicator_ids = data.pop("indicator_ids", None)
    caliber_ids = data.pop("caliber_ids", None)
    if "status" in data:
        raise HTTPException(status_code=400, detail="数据集状态请通过发布/废止接口变更")
    if "dataset_code" in data:
        code = (data.get("dataset_code") or "").strip()
        if not code:
            data.pop("dataset_code", None)
        else:
            data["dataset_code"] = code
            if code != ds.dataset_code and db.scalar(
                select(Dataset.id).where(Dataset.dataset_code == code, Dataset.id != ds.id)
            ):
                raise HTTPException(status_code=409, detail="数据集编码已存在")
    content_changed = bool(data) or asset_ids is not None or indicator_ids is not None or caliber_ids is not None
    for key, value in data.items():
        setattr(ds, key, value)
    ds.updated_at = datetime.now()
    if content_changed and ds.status == "PUBLISHED":
        ds.status = "DRAFT"
    if asset_ids is not None:
        _replace_assets(db, ds.id, asset_ids)
    if indicator_ids is not None:
        _replace_indicators(db, ds.id, indicator_ids)
    if caliber_ids is not None:
        _replace_calibers(db, ds.id, caliber_ids)
    db.commit()
    db.refresh(ds)
    return _detail(db, ds)


@router.post("/{dataset_id}/publish", response_model=DatasetDetail)
def publish_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    ds = _get_or_404(db, dataset_id)
    issues = _publish_issues(db, ds)
    blocks = [i.message for i in issues if i.severity == "BLOCK"]
    if blocks:
        raise HTTPException(status_code=409, detail="发布校验未通过：" + "；".join(blocks))
    snapshot, snapshot_hash = _snapshot_payload(db, ds)
    last_no = db.scalar(
        select(func.max(DatasetVersion.version_no)).where(DatasetVersion.dataset_id == ds.id)
    ) or 0
    now = datetime.now()
    db.add(
        DatasetVersion(
            dataset_id=ds.id,
            version_no=int(last_no) + 1,
            version_label=ds.version or "V0.1",
            status="PUBLISHED",
            snapshot=snapshot,
            snapshot_hash=snapshot_hash,
            created_by=user.username,
            created_at=now,
            comment=f"发布版本 {ds.version or 'V0.1'}",
        )
    )
    ds.status = "PUBLISHED"
    ds.updated_at = now
    db.commit()
    db.refresh(ds)
    return _detail(db, ds)


@router.post("/{dataset_id}/retire", response_model=DatasetDetail)
def retire_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
):
    ds = _get_or_404(db, dataset_id)
    ds.status = "RETIRED"
    ds.updated_at = datetime.now()
    db.commit()
    db.refresh(ds)
    return _detail(db, ds)


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_perm("ast:dataset")),
) -> None:
    ds = _get_or_404(db, dataset_id)
    for model in (DatasetAsset, DatasetIndicator, DatasetCaliber, DatasetVersion):
        db.execute(delete(model).where(model.dataset_id == ds.id))
    db.delete(ds)
    db.commit()
