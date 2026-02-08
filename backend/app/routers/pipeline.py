import asyncio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.batch import Batch
from app.pipeline.state import BatchPipelineState, active_pipelines
from app.pipeline.orchestrator import run_batch

router = APIRouter(prefix="/api/v1/batches", tags=["pipeline"])


@router.post("/{batch_id}/run", status_code=202)
async def run_pipeline(batch_id: str, db: AsyncSession = Depends(get_db)):
    """Trigger the pipeline for a batch. Returns 202 immediately."""
    result = await db.execute(select(Batch).where(Batch.id == batch_id))
    batch = result.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    if batch.status == "processing":
        raise HTTPException(status_code=409, detail="Batch is already processing")

    # Check if already has an active pipeline
    if batch_id in active_pipelines and active_pipelines[batch_id].is_running:
        raise HTTPException(status_code=409, detail="Pipeline already running for this batch")

    # Create pipeline state
    state = BatchPipelineState(batch_id=batch_id)
    active_pipelines[batch_id] = state

    # Spawn background task
    asyncio.create_task(run_batch(batch_id))

    return {"batch_id": batch_id, "message": "Pipeline started"}


@router.get("/{batch_id}/stream")
async def stream_pipeline(batch_id: str):
    """SSE stream for pipeline progress events."""
    state = active_pipelines.get(batch_id)
    if not state:
        raise HTTPException(status_code=404, detail="No active pipeline for this batch")

    async def event_generator():
        try:
            while True:
                try:
                    event = await asyncio.wait_for(state.event_queue.get(), timeout=30)
                    yield event.to_sse()

                    if event.event_type in ("batch_completed", "batch_failed", "stream_end"):
                        break
                except asyncio.TimeoutError:
                    # Send heartbeat
                    yield "event: heartbeat\ndata: {}\n\n"
        finally:
            # Clean up after stream ends
            if batch_id in active_pipelines and not active_pipelines[batch_id].is_running:
                del active_pipelines[batch_id]

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{batch_id}/sources/{source_id}/override")
async def override_judge(
    batch_id: str,
    source_id: str,
    action: str = "force_approve",
):
    """Override the Judge's decision for a specific source."""
    state = active_pipelines.get(batch_id)
    if not state or not state.is_running:
        raise HTTPException(status_code=404, detail="No active pipeline for this batch")

    if action not in ("force_approve", "force_revise"):
        raise HTTPException(status_code=400, detail="Action must be force_approve or force_revise")

    state.override_flags[source_id] = action
    return {"message": f"Override {action} set for source {source_id}"}
