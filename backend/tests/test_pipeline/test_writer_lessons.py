"""Comprehensive tests for cross-session learning (build_writer_lessons).

Tests use an isolated in-memory SQLite database so they never touch
production data and can run in any order.
"""

import json
import uuid
import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta

from app.pipeline.orchestrator import (
    build_writer_lessons,
    MIN_EVALUATIONS,
    WEAK_THRESHOLD,
    MAX_LESSONS,
    CRITERIA_COLUMNS,
    CRITERIA_LABELS,
)
from app.models.evaluation import Evaluation
from tests.conftest import make_evaluation, seed_draft


# ---------------------------------------------------------------------------
# TEST 1: Cold start - not enough evaluations
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cold_start_empty_db(db):
    """With zero evaluations, should return empty string."""
    result = await build_writer_lessons(db)
    assert result == "", f"Expected empty string, got: {result!r}"


@pytest.mark.asyncio
async def test_cold_start_below_minimum(db):
    """With fewer than MIN_EVALUATIONS (5) round-0 evals, should return empty."""
    draft_id = await seed_draft(db)
    for i in range(MIN_EVALUATIONS - 1):  # 4 evaluations
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=3,  # Very low - would trigger lessons if enough data
            honesty=3,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result == "", f"Expected empty with {MIN_EVALUATIONS - 1} evals, got: {result!r}"


@pytest.mark.asyncio
async def test_cold_start_exactly_at_minimum(db):
    """With exactly MIN_EVALUATIONS round-0 evals with weak scores, should return lessons."""
    draft_id = await seed_draft(db)
    for i in range(MIN_EVALUATIONS):  # Exactly 5
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=4,
            honesty=4,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result != "", "Expected lessons with exactly MIN_EVALUATIONS weak evals"
    assert "Helpfulness" in result
    assert "Honesty" in result


# ---------------------------------------------------------------------------
# TEST 2: Only round-0 evaluations are counted
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_only_round0_counted(db):
    """Revision evaluations (round > 0) should NOT contribute to the count."""
    draft_id = await seed_draft(db)

    # Add 3 round-0 evals (below minimum)
    for i in range(3):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=3,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))

    # Add 10 round-1 evals (should be ignored)
    for i in range(10):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=1,
            helpfulness=3,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i + 3),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result == "", "Revision evals should not count toward minimum"


# ---------------------------------------------------------------------------
# TEST 3: All criteria above threshold returns empty
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_all_above_threshold(db):
    """When all 7 criteria average >= WEAK_THRESHOLD, no lessons should be generated."""
    draft_id = await seed_draft(db)
    for i in range(8):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=8,
            harmlessness=9,
            honesty=7,
            hook_strength=8,
            voice_match=7,
            engagement_potential=8,
            clarity=9,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result == "", f"Expected empty when all scores >= threshold, got: {result!r}"


@pytest.mark.asyncio
async def test_borderline_at_threshold(db):
    """Scores exactly at WEAK_THRESHOLD (6.0) should NOT trigger lessons."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=6,  # Exactly at threshold
            harmlessness=6,
            honesty=6,
            hook_strength=6,
            voice_match=6,
            engagement_potential=6,
            clarity=6,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result == "", f"Scores exactly at threshold should not trigger lessons, got: {result!r}"


# ---------------------------------------------------------------------------
# TEST 4: Weak criteria produce correct lessons
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_single_weak_criterion(db):
    """One criterion below threshold should produce exactly 1 lesson."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=8,
            harmlessness=8,
            honesty=4,  # Only this one is weak
            hook_strength=8,
            voice_match=8,
            engagement_potential=8,
            clarity=8,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "AVOID THESE RECURRING MISTAKES" in result
    assert "Honesty" in result
    assert "avg 4.0/10" in result

    # Should NOT contain any other criteria
    for criterion in ["Helpfulness", "Harmlessness", "Hook Strength", "Voice Match", "Engagement Potential", "Clarity"]:
        assert criterion not in result, f"Should not mention {criterion} - only Honesty is weak"


@pytest.mark.asyncio
async def test_two_weak_criteria(db):
    """Two criteria below threshold should produce exactly 2 lessons, worst first."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=8,
            harmlessness=8,
            honesty=3,  # Weakest
            hook_strength=5,  # Second weakest
            voice_match=8,
            engagement_potential=8,
            clarity=8,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "Honesty" in result
    assert "Hook Strength" in result

    # Verify worst-first ordering
    honesty_pos = result.index("Honesty")
    hook_pos = result.index("Hook Strength")
    assert honesty_pos < hook_pos, "Weakest criterion (Honesty) should appear first"


# ---------------------------------------------------------------------------
# TEST 5: MAX_LESSONS cap (2 lessons max)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_max_lessons_cap(db):
    """Even with 5 weak criteria, only the worst 2 should appear."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=2,    # Worst
            harmlessness=8,   # Good - should NOT appear
            honesty=3,        # 2nd worst
            hook_strength=4,  # 3rd worst - should be CUT
            voice_match=5,    # 4th worst - should be CUT
            engagement_potential=5,  # 5th worst - should be CUT
            clarity=8,        # Good - should NOT appear
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)

    # Count the number of lesson lines (lines starting with "- ")
    lesson_lines = [line for line in result.split("\n") if line.startswith("- ")]
    assert len(lesson_lines) == MAX_LESSONS, f"Expected {MAX_LESSONS} lessons, got {len(lesson_lines)}: {lesson_lines}"

    # The 2 worst should be present
    assert "Helpfulness" in result, "Helpfulness (avg 2.0) should be included"
    assert "Honesty" in result, "Honesty (avg 3.0) should be included"

    # The 3rd+ worst should NOT be present
    assert "Hook Strength" not in result, "Hook Strength (avg 4.0) should be capped out"
    assert "Voice Match" not in result, "Voice Match (avg 5.0) should be capped out"


# ---------------------------------------------------------------------------
# TEST 6: Score reasoning snippets
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_reasoning_included(db):
    """When score_reasoning_json is available, the hint should appear in lessons."""
    draft_id = await seed_draft(db)
    reasoning = json.dumps({
        "honesty": "Post fails to cite the original author. No mention of source title anywhere.",
        "helpfulness": "Good actionable advice provided.",
    })
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=4,
            score_reasoning_json=reasoning,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "Honesty" in result
    assert "Recent issue:" in result
    assert "fails to cite" in result


@pytest.mark.asyncio
async def test_reasoning_truncated_at_150_chars(db):
    """Long reasoning should be truncated to 150 characters."""
    draft_id = await seed_draft(db)
    long_reasoning = "A" * 300
    reasoning = json.dumps({"honesty": long_reasoning})
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=4,
            score_reasoning_json=reasoning,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    # The hint should contain at most 150 A's
    assert "A" * 150 in result
    assert "A" * 151 not in result


@pytest.mark.asyncio
async def test_no_reasoning_still_works(db):
    """Lessons should still be generated even without score_reasoning_json."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=4,
            score_reasoning_json=None,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "Honesty" in result
    assert "recurring weak spot" in result
    assert "Recent issue:" not in result  # No reasoning available


# ---------------------------------------------------------------------------
# TEST 7: Uses only the most recent 20 evaluations
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_uses_last_20_evaluations(db):
    """Old evaluations beyond the 20-window should not affect averages."""
    draft_id = await seed_draft(db)

    # 25 OLD evaluations with terrible honesty (avg 2.0)
    for i in range(25):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=2,
            created_at=datetime.now(timezone.utc) - timedelta(days=30 + i),
        ))

    # 20 RECENT evaluations with great honesty (avg 8.0)
    for i in range(20):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=8,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    # The recent 20 evals all have honesty=8, which is above threshold
    # So Honesty should NOT appear in lessons despite old evals being bad
    assert "Honesty" not in result, "Old evaluations outside the 20-window should be ignored"


# ---------------------------------------------------------------------------
# TEST 8: Edge cases - null scores
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_null_scores_default_to_7(db):
    """NULL criterion scores should default to 7.0 (above threshold)."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(Evaluation(
            id=str(uuid.uuid4()),
            draft_id=draft_id,
            revision_number=0,
            helpfulness=None,
            harmlessness=None,
            honesty=None,
            hook_strength=None,
            voice_match=None,
            engagement_potential=None,
            clarity=None,
            overall_score=5.0,
            decision="REVISE",
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert result == "", "NULL scores should default to 7.0 (above threshold) and produce no lessons"


@pytest.mark.asyncio
async def test_malformed_reasoning_json(db):
    """Malformed JSON in score_reasoning_json should be handled gracefully."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=4,
            score_reasoning_json="NOT VALID JSON {{{",
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    # Should still produce lessons - just without reasoning hints
    assert "Honesty" in result
    assert "Recent issue:" not in result  # Gracefully skipped


# ---------------------------------------------------------------------------
# TEST 9: Writer agent integration - lessons only on round 0
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_writer_injects_lessons_on_round_0():
    """Writer should append historical_lessons to system prompt only on round 0."""
    from unittest.mock import AsyncMock, patch
    from app.agents.writer import WriterAgent

    writer = WriterAgent()
    mock_response = {
        "result": {"content": "Test post", "angle_type": "surprising_truth"},
        "input_tokens": 100,
        "output_tokens": 200,
        "latency_ms": 500,
    }

    captured_prompts = []

    async def mock_call(system_prompt, user_message, agent_name, **kwargs):
        captured_prompts.append(system_prompt)
        return mock_response

    writer.call = mock_call

    lessons = "\nAVOID THESE RECURRING MISTAKES:\n- Honesty (avg 4.0/10): recurring weak spot."

    # Round 0 - should include lessons
    await writer.run(
        extraction={"key_insights": []},
        angle={"angle_type": "test"},
        style_settings={},
        revision_number=0,
        historical_lessons=lessons,
    )
    assert "AVOID THESE RECURRING MISTAKES" in captured_prompts[0], "Lessons should be in round 0 prompt"

    # Round 1 - should NOT include lessons
    captured_prompts.clear()
    await writer.run(
        extraction={"key_insights": []},
        angle={"angle_type": "test"},
        style_settings={},
        revision_number=1,
        previous_draft="Previous draft text",
        judge_feedback="Fix honesty",
        historical_lessons=lessons,
    )
    assert "AVOID THESE RECURRING MISTAKES" not in captured_prompts[0], "Lessons should NOT be in revision prompts"


@pytest.mark.asyncio
async def test_writer_works_without_lessons():
    """Writer should work normally when historical_lessons is empty."""
    from app.agents.writer import WriterAgent

    writer = WriterAgent()
    mock_response = {
        "result": {"content": "Test post", "angle_type": "surprising_truth"},
        "input_tokens": 100,
        "output_tokens": 200,
        "latency_ms": 500,
    }

    captured_prompts = []

    async def mock_call(system_prompt, user_message, agent_name, **kwargs):
        captured_prompts.append(system_prompt)
        return mock_response

    writer.call = mock_call

    await writer.run(
        extraction={"key_insights": []},
        angle={"angle_type": "test"},
        style_settings={},
        revision_number=0,
        historical_lessons="",
    )
    assert "AVOID THESE RECURRING MISTAKES" not in captured_prompts[0], "Empty lessons should not add anything"


# ---------------------------------------------------------------------------
# TEST 10: Average calculation correctness
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_average_calculation_mixed_scores(db):
    """Verify averages are computed correctly with varied scores."""
    draft_id = await seed_draft(db)

    # 5 evals: honesty scores = [3, 4, 5, 6, 7] -> avg = 5.0
    honesty_scores = [3, 4, 5, 6, 7]
    for i, score in enumerate(honesty_scores):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=score,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "Honesty" in result
    assert "avg 5.0/10" in result


@pytest.mark.asyncio
async def test_average_rounds_to_one_decimal(db):
    """Average should be rounded to 1 decimal place."""
    draft_id = await seed_draft(db)

    # 6 evals: honesty scores = [3, 4, 4, 5, 5, 5] -> avg = 4.333...
    honesty_scores = [3, 4, 4, 5, 5, 5]
    for i, score in enumerate(honesty_scores):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=score,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "avg 4.3/10" in result


# ---------------------------------------------------------------------------
# TEST 11: Sorting - weakest criterion appears first
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_worst_first_ordering(db):
    """The criterion with the lowest average should appear first."""
    draft_id = await seed_draft(db)
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            helpfulness=8,
            harmlessness=8,
            honesty=5,        # Second worst (5.0)
            hook_strength=3,  # Worst (3.0)
            voice_match=8,
            engagement_potential=8,
            clarity=8,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)
    hook_pos = result.index("Hook Strength")
    honesty_pos = result.index("Honesty")
    assert hook_pos < honesty_pos, "Hook Strength (3.0) should appear before Honesty (5.0)"


# ---------------------------------------------------------------------------
# TEST 12: Output format validation
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_output_format(db):
    """Validate the exact format of the lessons output."""
    draft_id = await seed_draft(db)
    reasoning = json.dumps({"honesty": "Missing author attribution."})
    for i in range(6):
        db.add(make_evaluation(
            draft_id=draft_id,
            revision_number=0,
            honesty=4,
            score_reasoning_json=reasoning,
            created_at=datetime.now(timezone.utc) - timedelta(hours=i),
        ))
    await db.flush()

    result = await build_writer_lessons(db)

    # Result starts with \n, then header, then lesson lines
    assert result.startswith("\nAVOID THESE RECURRING MISTAKES")

    lines = result.strip().split("\n")
    # After strip, first line is the header
    assert "AVOID THESE RECURRING MISTAKES" in lines[0]

    # Lesson lines should start with "- "
    lesson_lines = [l for l in lines if l.startswith("- ")]
    assert len(lesson_lines) >= 1
    assert "Honesty" in lesson_lines[0]
    assert "avg 4.0/10" in lesson_lines[0]
    assert "recurring weak spot" in lesson_lines[0]
    assert "Recent issue:" in lesson_lines[0]


# ---------------------------------------------------------------------------
# TEST 13: Multiple drafts across different batches
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_evaluations_across_multiple_drafts(db):
    """Lessons should aggregate evaluations from different drafts/batches."""
    draft_id_1 = await seed_draft(db)
    draft_id_2 = await seed_draft(db)
    draft_id_3 = await seed_draft(db)

    # 2 evals per draft, 6 total, all with weak honesty
    for draft_id in [draft_id_1, draft_id_2, draft_id_3]:
        for i in range(2):
            db.add(make_evaluation(
                draft_id=draft_id,
                revision_number=0,
                honesty=4,
                created_at=datetime.now(timezone.utc) - timedelta(hours=i),
            ))
    await db.flush()

    result = await build_writer_lessons(db)
    assert "Honesty" in result, "Should aggregate across multiple drafts"
    assert "avg 4.0/10" in result
