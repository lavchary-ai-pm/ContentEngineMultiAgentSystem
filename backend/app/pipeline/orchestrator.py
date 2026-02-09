import json
import asyncio
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import async_session
from app.models.batch import Batch
from app.models.source import Source
from app.models.extraction import Extraction
from app.models.angle import Angle
from app.models.draft import Draft
from app.models.evaluation import Evaluation
from app.models.agent_log import AgentLog
from app.models.style_settings import StyleSettings

from app.agents.extractor import ExtractorAgent
from app.agents.researcher import ResearcherAgent
from app.agents.writer import WriterAgent
from app.agents.judge import JudgeAgent
from app.agents.base import AgentError

from app.services.content_extractor import extract_content
from app.services.email_service import send_batch_email
from app.pipeline.state import BatchPipelineState, active_pipelines
from app.pipeline.events import PipelineEvent

MAX_REVISIONS = 2
APPROVAL_THRESHOLD = 7.0

# Friendly names for score criteria
CRITERIA_LABELS = {
    "helpfulness": "Helpfulness",
    "harmlessness": "Harmlessness",
    "honesty": "Honesty",
    "hook_strength": "Hook Strength",
    "voice_match": "Voice Match",
    "engagement_potential": "Engagement Potential",
    "clarity": "Clarity",
}

MIN_EVALUATIONS = 5  # Need at least this many past evaluations before injecting lessons
WEAK_THRESHOLD = 6.0  # Only warn about criteria averaging below this
MAX_LESSONS = 2  # Cap lessons to avoid prompt bloat

CRITERIA_COLUMNS = [
    "helpfulness", "harmlessness", "honesty",
    "hook_strength", "voice_match", "engagement_potential", "clarity",
]


async def build_writer_lessons(db: AsyncSession) -> str:
    """Query past evaluations to find recurring weak criteria.

    Returns a short prompt fragment (2 lessons max, ~40 tokens) warning
    the Writer about its most common mistakes. Returns empty string if
    there aren't enough evaluations or no criteria are below threshold.
    """
    # Only look at round-0 evaluations (initial drafts reveal natural weaknesses)
    count_result = await db.execute(
        select(func.count(Evaluation.id)).where(Evaluation.revision_number == 0)
    )
    total = count_result.scalar() or 0
    if total < MIN_EVALUATIONS:
        return ""

    # Average each criterion across the last 20 initial-draft evaluations
    subquery = (
        select(Evaluation.id)
        .where(Evaluation.revision_number == 0)
        .order_by(Evaluation.created_at.desc())
        .limit(20)
    ).subquery()

    avg_result = await db.execute(
        select(
            func.avg(Evaluation.helpfulness),
            func.avg(Evaluation.harmlessness),
            func.avg(Evaluation.honesty),
            func.avg(Evaluation.hook_strength),
            func.avg(Evaluation.voice_match),
            func.avg(Evaluation.engagement_potential),
            func.avg(Evaluation.clarity),
        ).where(Evaluation.id.in_(select(subquery.c.id)))
    )
    row = avg_result.one()

    # Build list of (criterion, avg_score) for weak criteria
    weak = []
    for i, col in enumerate(CRITERIA_COLUMNS):
        avg = float(row[i]) if row[i] is not None else 7.0
        if avg < WEAK_THRESHOLD:
            weak.append((col, round(avg, 1)))

    if not weak:
        return ""

    # Sort by worst first, cap at MAX_LESSONS
    weak.sort(key=lambda x: x[1])
    weak = weak[:MAX_LESSONS]

    # For each weak criterion, grab the most recent reasoning snippet
    lines = [
        "\nAVOID THESE RECURRING MISTAKES (from your past drafts):"
    ]
    for criterion, avg in weak:
        label = CRITERIA_LABELS.get(criterion, criterion)

        # Get the most recent score_reasoning for this criterion
        recent = await db.execute(
            select(Evaluation.score_reasoning_json)
            .where(
                Evaluation.revision_number == 0,
                Evaluation.score_reasoning_json.isnot(None),
            )
            .order_by(Evaluation.created_at.desc())
            .limit(1)
        )
        reasoning_row = recent.scalar()
        hint = ""
        if reasoning_row:
            try:
                reasoning = json.loads(reasoning_row)
                raw = reasoning.get(criterion, "")
                if raw:
                    # Take the first 150 chars as a concrete example
                    hint = f' Recent issue: "{raw[:150]}"'
            except (json.JSONDecodeError, AttributeError):
                pass

        lines.append(f"- {label} (avg {avg}/10): This is a recurring weak spot.{hint}")

    return "\n".join(lines)


def build_focused_feedback(eval_data: dict) -> str:
    """Build focused revision feedback targeting the 2 weakest criteria.

    Includes both the Judge's per-criterion reasoning (what went wrong)
    and the general feedback (actionable fix instructions).
    """
    scores = eval_data.get("scores", {})
    score_reasoning = eval_data.get("score_reasoning", {})
    general_feedback = eval_data.get("feedback", "")

    if not scores:
        return general_feedback or "Improve the draft."

    # Sort criteria by score (lowest first)
    sorted_criteria = sorted(scores.items(), key=lambda x: x[1])

    # Take the 2 weakest
    weakest = sorted_criteria[:2]

    lines = ["FIX THESE 2 ISSUES ONLY. Do not change anything else in the draft.\n"]

    for i, (criterion, score) in enumerate(weakest, 1):
        label = CRITERIA_LABELS.get(criterion, criterion)
        reasoning = score_reasoning.get(criterion, "")
        if len(reasoning) > 600:
            reasoning = reasoning[:600] + "..."
        lines.append(f"Issue {i}: {label} (scored {score}/10)")
        if reasoning:
            lines.append(f"  What went wrong: {reasoning}")
        lines.append("")

    # Include the Judge's actionable feedback
    if general_feedback:
        lines.append(f"HOW TO FIX: {general_feedback}")

    return "\n".join(lines)


async def emit(state: BatchPipelineState, event_type: str, data: dict):
    await state.event_queue.put(PipelineEvent(event_type, data))


async def log_agent(
    db: AsyncSession,
    source_id: str,
    batch_id: str,
    agent_name: str,
    agent_result: dict,
):
    log = AgentLog(
        source_id=source_id,
        batch_id=batch_id,
        agent_name=agent_name,
        input_tokens=agent_result.get("input_tokens"),
        output_tokens=agent_result.get("output_tokens"),
        latency_ms=agent_result.get("latency_ms"),
        success=True,
        output_summary=agent_result.get("summary", "")[:200],
    )
    db.add(log)
    await db.flush()


async def log_agent_error(
    db: AsyncSession,
    source_id: str,
    batch_id: str,
    agent_name: str,
    error: str,
):
    log = AgentLog(
        source_id=source_id,
        batch_id=batch_id,
        agent_name=agent_name,
        success=False,
        error_message=error[:500],
    )
    db.add(log)
    await db.flush()


async def run_batch(batch_id: str):
    """Main pipeline entry point. Runs all sources in a batch sequentially."""
    state = active_pipelines.get(batch_id)
    if not state:
        return

    state.is_running = True

    async with async_session() as db:
        try:
            # Load batch and sources
            result = await db.execute(select(Batch).where(Batch.id == batch_id))
            batch = result.scalar_one_or_none()
            if not batch:
                await emit(state, "batch_failed", {"batch_id": batch_id, "error": "Batch not found"})
                return

            batch.status = "processing"
            await db.commit()

            result = await db.execute(
                select(Source).where(Source.batch_id == batch_id).order_by(Source.created_at)
            )
            sources = result.scalars().all()

            # Load style settings
            settings_result = await db.execute(select(StyleSettings).where(StyleSettings.id == 1))
            style_row = settings_result.scalar_one_or_none()
            style_settings = {
                "post_length": style_row.post_length if style_row else "medium",
                "tone": style_row.tone if style_row else "conversational",
                "content_angle": style_row.content_angle if style_row else "story_driven",
                "cta_style": style_row.cta_style if style_row else "question",
                "emoji_usage": style_row.emoji_usage if style_row else "none",
                "sentence_structure": style_row.sentence_structure if style_row else "short_punchy",
                "never_use_keywords": style_row.never_use_keywords if style_row else "",
                "voice_profile": style_row.voice_profile if style_row else None,
            }

            await emit(state, "batch_started", {
                "batch_id": batch_id,
                "total_sources": len(sources),
            })

            successful_drafts = 0

            for i, source in enumerate(sources):
                await emit(state, "source_started", {
                    "source_id": source.id,
                    "source_index": i,
                    "title": source.title or f"Source {i + 1}",
                    "source_type": source.source_type,
                })

                try:
                    draft = await process_source(
                        db, batch_id, source, style_settings, state
                    )
                    if draft:
                        successful_drafts += 1
                        await emit(state, "source_completed", {
                            "source_id": source.id,
                            "draft_id": draft.id,
                            "final_score": draft.final_overall_score,
                            "status": "approved" if not draft.has_caveats else "max_revisions",
                        })
                except Exception as e:
                    source.status = "failed"
                    source.error_message = str(e)[:500]
                    await db.commit()

                    await emit(state, "source_skipped", {
                        "source_id": source.id,
                        "reason": str(e)[:200],
                    })
                    continue

                # Small delay between sources to avoid rate limits
                await asyncio.sleep(0.5)

            # Update batch
            batch.drafts_generated = successful_drafts
            batch.status = "completed" if successful_drafts > 0 else "failed"
            batch.completed_at = datetime.now(timezone.utc)
            await db.commit()

            if successful_drafts > 0:
                # Send email notification
                email_sent = False
                try:
                    # Gather source summaries for the email
                    draft_results = await db.execute(
                        select(Draft).where(Draft.batch_id == batch_id)
                    )
                    batch_drafts = draft_results.scalars().all()
                    source_summaries = []
                    for d in batch_drafts:
                        src_result = await db.execute(
                            select(Source).where(Source.id == d.source_id)
                        )
                        src = src_result.scalar_one_or_none()
                        source_summaries.append({
                            "title": src.title if src else "Untitled",
                            "source_type": src.source_type if src else "",
                            "score": round(d.final_overall_score, 1) if d.final_overall_score else None,
                            "has_caveats": d.has_caveats,
                        })

                    email_recipient = style_row.email_recipient if style_row else None
                    app_url = style_row.app_url if style_row else None
                    email_sent = await send_batch_email(
                        batch_id=batch_id,
                        total_drafts=successful_drafts,
                        source_summaries=source_summaries,
                        recipient_email=email_recipient,
                        app_url=app_url,
                    )
                    if email_sent:
                        batch.email_sent = True
                        await db.commit()
                except Exception as e:
                    import logging
                    logging.getLogger(__name__).warning(f"Email notification failed: {e}")

                await emit(state, "batch_completed", {
                    "batch_id": batch_id,
                    "total_drafts": successful_drafts,
                    "email_sent": email_sent,
                })
            else:
                await emit(state, "batch_failed", {
                    "batch_id": batch_id,
                    "error": "All sources failed",
                })

        except Exception as e:
            try:
                batch.status = "failed"
                await db.commit()
            except Exception:
                pass
            await emit(state, "batch_failed", {
                "batch_id": batch_id,
                "error": str(e)[:200],
            })
        finally:
            state.is_running = False
            # Signal end of stream
            await emit(state, "stream_end", {})


async def process_source(
    db: AsyncSession,
    batch_id: str,
    source: Source,
    style_settings: dict,
    state: BatchPipelineState,
) -> Draft:
    """Process a single source through the full 4-agent pipeline."""
    pipeline_start = datetime.now(timezone.utc)
    source.status = "processing"
    await db.commit()

    # Step 1: Extract content from source
    await emit(state, "agent_started", {
        "source_id": source.id,
        "agent": "content_extraction",
        "step_number": 0,
    })

    content_data = await extract_content(
        source.source_type,
        source.url or source.raw_content or "",
    )
    source.title = source.title or content_data["title"]
    source.extracted_text = content_data["text"]
    source.word_count = len(content_data["text"].split())
    await db.commit()

    await emit(state, "agent_completed", {
        "source_id": source.id,
        "agent": "content_extraction",
        "step_number": 0,
        "summary": f"Extracted {source.word_count} words",
    })

    # Step 2: Extractor Agent - structured insights
    await emit(state, "agent_started", {
        "source_id": source.id,
        "agent": "extractor",
        "step_number": 1,
    })

    extractor = ExtractorAgent()
    extractor_result = await extractor.run(
        source_title=source.title,
        source_type=source.source_type,
        content=content_data["text"],
    )
    extraction_data = extractor_result["extraction"]
    # Inject source URL so Writer and Judge can cite/link the original
    if source.url:
        extraction_data["source_url"] = source.url
    await log_agent(db, source.id, batch_id, "extractor", extractor_result)

    extraction = Extraction(
        source_id=source.id,
        insights_json=json.dumps(extraction_data),
        primary_topic=extraction_data.get("primary_topic", ""),
        insight_count=len(extraction_data.get("insights", [])),
    )
    db.add(extraction)
    await db.commit()

    await emit(state, "agent_completed", {
        "source_id": source.id,
        "agent": "extractor",
        "step_number": 1,
        "summary": extractor_result["summary"],
        "duration_ms": extractor_result["latency_ms"],
    })

    # Step 3: Researcher Agent - angle discovery
    await emit(state, "agent_started", {
        "source_id": source.id,
        "agent": "researcher",
        "step_number": 2,
    })

    researcher = ResearcherAgent()
    researcher_result = await researcher.run(extraction_data)
    angle_data = researcher_result["angle"]
    await log_agent(db, source.id, batch_id, "researcher", researcher_result)

    angle = Angle(
        extraction_id=extraction.id,
        angle_type=angle_data.get("selected_angle", "surprising_truth"),
        angle_json=json.dumps(angle_data),
    )
    db.add(angle)
    await db.commit()

    await emit(state, "agent_completed", {
        "source_id": source.id,
        "agent": "researcher",
        "step_number": 2,
        "summary": researcher_result["summary"],
        "duration_ms": researcher_result["latency_ms"],
    })

    # Step 4 & 5: Writer-Judge loop
    writer = WriterAgent()
    judge = JudgeAgent()

    # Cross-session learning: warn Writer about recurring weak criteria
    historical_lessons = await build_writer_lessons(db)

    draft_obj = None
    revision_count = 0
    previous_draft_content = None
    judge_feedback = None

    for round_num in range(MAX_REVISIONS + 1):
        # Writer
        await emit(state, "agent_started", {
            "source_id": source.id,
            "agent": "writer",
            "step_number": 3,
        })

        writer_result = await writer.run(
            extraction=extraction_data,
            angle=angle_data,
            style_settings=style_settings,
            revision_number=round_num,
            previous_draft=previous_draft_content,
            judge_feedback=judge_feedback,
            historical_lessons=historical_lessons,
        )
        draft_data = writer_result["draft"]
        await log_agent(db, source.id, batch_id, "writer", writer_result)

        draft_content = draft_data.get("content", "")

        await emit(state, "agent_completed", {
            "source_id": source.id,
            "agent": "writer",
            "step_number": 3,
            "summary": writer_result["summary"],
            "duration_ms": writer_result["latency_ms"],
        })

        # Create or update draft record
        if draft_obj is None:
            draft_obj = Draft(
                source_id=source.id,
                batch_id=batch_id,
                angle_type=angle_data.get("selected_angle", ""),
                content=draft_content,
                character_count=len(draft_content),
                insights_used=json.dumps(draft_data.get("insights_used", [])),
                revision_count=0,
                pipeline_started_at=pipeline_start,
            )
            db.add(draft_obj)
            await db.flush()
        else:
            draft_obj.content = draft_content
            draft_obj.character_count = len(draft_content)
            draft_obj.revision_count = round_num

        await db.commit()

        # Judge
        await emit(state, "agent_started", {
            "source_id": source.id,
            "agent": "judge",
            "step_number": 4,
        })

        judge_result = await judge.run(
            draft_content=draft_content,
            extraction=extraction_data,
            angle=angle_data,
            style_settings=style_settings,
            revision_number=round_num,
        )
        eval_data = judge_result["evaluation"]
        await log_agent(db, source.id, batch_id, "judge", judge_result)

        scores = eval_data.get("scores", {})
        overall_score = eval_data.get("overall_score", 0)
        decision = eval_data.get("decision", "REVISE")

        # Save evaluation with score reasoning
        score_reasoning = eval_data.get("score_reasoning", {})
        evaluation = Evaluation(
            draft_id=draft_obj.id,
            revision_number=round_num,
            helpfulness=scores.get("helpfulness"),
            harmlessness=scores.get("harmlessness"),
            honesty=scores.get("honesty"),
            hook_strength=scores.get("hook_strength"),
            voice_match=scores.get("voice_match"),
            engagement_potential=scores.get("engagement_potential"),
            clarity=scores.get("clarity"),
            overall_score=overall_score,
            decision=decision,
            feedback=eval_data.get("feedback", ""),
            score_reasoning_json=json.dumps(score_reasoning) if score_reasoning else None,
        )
        db.add(evaluation)
        await db.commit()

        await emit(state, "agent_completed", {
            "source_id": source.id,
            "agent": "judge",
            "step_number": 4,
            "summary": judge_result["summary"],
            "duration_ms": judge_result["latency_ms"],
            "score": overall_score,
            "decision": decision,
        })

        # Check override
        override = state.override_flags.get(source.id)
        if override == "force_approve":
            draft_obj.final_overall_score = overall_score
            draft_obj.final_scores_json = json.dumps(scores)
            draft_obj.has_caveats = False
            draft_obj.caveat_notes = "Force-approved by user"
            break

        # Hard floor checks (code-level safety net)
        harmlessness_score = scores.get("harmlessness", 10)
        min_score = min(scores.values()) if scores else 10
        hard_floor_triggered = False

        if harmlessness_score < 4:
            hard_floor_triggered = True
            decision = "REVISE"
        elif min_score < 3:
            hard_floor_triggered = True
            decision = "REVISE"

        # Decision
        if not hard_floor_triggered and (decision == "APPROVE" or overall_score >= APPROVAL_THRESHOLD):
            draft_obj.final_overall_score = overall_score
            draft_obj.final_scores_json = json.dumps(scores)
            draft_obj.has_caveats = False
            break

        if round_num >= MAX_REVISIONS:
            # Max revisions reached, approve with caveats
            draft_obj.final_overall_score = overall_score
            draft_obj.final_scores_json = json.dumps(scores)
            draft_obj.has_caveats = True
            draft_obj.caveat_notes = f"Approved after {MAX_REVISIONS} revisions. Remaining issues: {eval_data.get('feedback', '')[:200]}"
            break

        # Send back for revision - focus on the 2 weakest criteria only
        previous_draft_content = draft_content
        judge_feedback = build_focused_feedback(eval_data)
        revision_count = round_num + 1

        await emit(state, "revision_started", {
            "source_id": source.id,
            "round": round_num + 1,
            "judge_score": overall_score,
            "feedback_summary": judge_feedback[:150],
        })

        await asyncio.sleep(0.3)

    # Finalize draft
    draft_obj.pipeline_completed_at = datetime.now(timezone.utc)
    draft_obj.status = "draft"
    source.status = "completed"
    await db.commit()

    return draft_obj
