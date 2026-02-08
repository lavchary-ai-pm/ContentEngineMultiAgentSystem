from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.style_settings import StyleSettings
from app.schemas.style import StyleSettingsResponse, StyleSettingsUpdate

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


async def get_or_create_settings(db: AsyncSession) -> StyleSettings:
    result = await db.execute(select(StyleSettings).where(StyleSettings.id == 1))
    settings = result.scalar_one_or_none()
    if not settings:
        settings = StyleSettings(id=1)
        db.add(settings)
        await db.commit()
        await db.refresh(settings)
    return settings


@router.get("/style", response_model=StyleSettingsResponse)
async def get_style_settings(db: AsyncSession = Depends(get_db)):
    settings = await get_or_create_settings(db)
    return settings


@router.put("/style", response_model=StyleSettingsResponse)
async def update_style_settings(
    payload: StyleSettingsUpdate, db: AsyncSession = Depends(get_db)
):
    settings = await get_or_create_settings(db)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(settings, field, value)

    await db.commit()
    await db.refresh(settings)
    return settings
