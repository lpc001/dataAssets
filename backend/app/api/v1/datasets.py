from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.asset import Asset
from app.models.caliber import Caliber
from app.models.dataset import Dataset, DatasetAsset, DatasetCaliber, DatasetIndicator
from app.models.indicator import Indicator
from app.models.resource_table import ResourceTable
from app.models.user import User
from app.schemas.dataset import (
    DatasetAssetOut,
    DatasetCaliberOut,
    DatasetCreate,
    DatasetDetail,
    DatasetFormOptions,
    DatasetIndicatorOut,
    DatasetOptionAsset,
    DatasetOptionCaliber,
    DatasetOptionIndicator,
    DatasetOut,
    DatasetUpdate,
)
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


def _to_out(db: Session, ds: Dataset) -> DatasetOut:
    a, i, c = _counts(db, ds.id)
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


def _detail(db: Session, ds: Dataset) -> DatasetDetail:
    base = _to_out(db, ds)
    return DatasetDetail(
        **base.model_dump(),
        assets=_asset_rows(db, ds.id),
        indicators=_indicator_rows(db, ds.id),
        calibers=_caliber_rows(db, ds.id),
    )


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
    if "status" in data and data["status"] is not None:
        _check_status(data["status"])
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
    for key, value in data.items():
        setattr(ds, key, value)
    ds.updated_at = datetime.now()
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
    a, i, _ = _counts(db, ds.id)
    if a == 0 or i == 0:
        raise HTTPException(status_code=409, detail="数据集至少关联一个标准模型资产和一个指标后才能发布")
    ds.status = "PUBLISHED"
    ds.updated_at = datetime.now()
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
    for model in (DatasetAsset, DatasetIndicator, DatasetCaliber):
        db.execute(delete(model).where(model.dataset_id == ds.id))
    db.delete(ds)
    db.commit()
