from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models.batch import Batch
from app.models.source import Source
from app.schemas.batch import BatchCreate, BatchResponse, BatchListResponse

router = APIRouter(prefix="/api/v1/batches", tags=["batches"])


@router.post("", response_model=BatchResponse, status_code=201)
async def create_batch(payload: BatchCreate, db: AsyncSession = Depends(get_db)):
    batch = Batch(source_count=len(payload.sources))

    for src in payload.sources:
        source = Source(
            batch_id=batch.id,
            source_type=src.source_type,
            url=src.content if src.source_type != "text" else None,
            raw_content=src.content if src.source_type == "text" else None,
            title=src.title,
        )
        batch.sources.append(source)

    db.add(batch)
    await db.commit()
    await db.refresh(batch, ["sources"])
    return batch


@router.get("", response_model=BatchListResponse)
async def list_batches(
    status: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    query = select(Batch).options(selectinload(Batch.sources))
    count_query = select(func.count(Batch.id))

    if status:
        query = query.where(Batch.status == status)
        count_query = count_query.where(Batch.status == status)

    query = query.order_by(Batch.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    batches = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    return BatchListResponse(batches=batches, total=total)


@router.get("/{batch_id}", response_model=BatchResponse)
async def get_batch(batch_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Batch)
        .options(selectinload(Batch.sources))
        .where(Batch.id == batch_id)
    )
    batch = result.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    return batch
