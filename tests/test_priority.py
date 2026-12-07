"""Unit tests for the weighted, normalized PriorityEngine."""

from __future__ import annotations

from datetime import datetime, timedelta

from agent.priority_engine import PriorityEngine
from database.models import AcademicTask, Subject


def test_priority_weights_normalize_automatically():
    engine = PriorityEngine({"urgency": 6, "importance": 4, "difficulty": 0, "effort": 0, "weakness": 0, "completion_gap": 0})
    assert abs(sum(engine.weights.values()) - 1.0) < 1e-6
    assert abs(engine.weights["urgency"] - 0.6) < 1e-6
    assert abs(engine.weights["importance"] - 0.4) < 1e-6


def test_deadline_urgency_ordering():
    ref = datetime(2026, 12, 6, 12, 0, 0)
    subj = Subject(student_id=1, name="AI", difficulty=3, performance_score=75.0)
    urgent_task = AcademicTask(
        id=1,
        student_id=1,
        subject_id=1,
        title="Due Tomorrow",
        deadline=(ref + timedelta(hours=12)).isoformat(),
        estimated_hours=2.0,
        difficulty=3,
        importance=3,
    )
    later_task = AcademicTask(
        id=2,
        student_id=1,
        subject_id=1,
        title="Due Next Month",
        deadline=(ref + timedelta(days=25)).isoformat(),
        estimated_hours=2.0,
        difficulty=3,
        importance=3,
    )

    engine = PriorityEngine()
    eval_urgent = engine.evaluate_task(urgent_task, subj, reference_time=ref)
    eval_later = engine.evaluate_task(later_task, subj, reference_time=ref)

    assert eval_urgent.score > eval_later.score
    assert eval_urgent.normalized_factors["urgency"] > eval_later.normalized_factors["urgency"]
    assert eval_urgent.category in ("Critical", "High")


def test_overdue_task_escalates_to_critical():
    ref = datetime(2026, 12, 6, 12, 0, 0)
    subj = Subject(student_id=1, name="CV", difficulty=4, performance_score=60.0)
    overdue = AcademicTask(
        id=10,
        student_id=1,
        subject_id=1,
        title="Missed Lab",
        deadline=(ref - timedelta(hours=5)).isoformat(),
        estimated_hours=2.0,
        difficulty=2,
        importance=2,
    )

    engine = PriorityEngine()
    result = engine.evaluate_task(overdue, subj, reference_time=ref)

    assert result.is_overdue is True
    assert result.category == "Critical"
    assert result.score >= 75.0
    assert "Overdue" in result.reason


def test_completed_task_gets_zero_priority():
    ref = datetime(2026, 12, 6, 12, 0, 0)
    subj = Subject(student_id=1, name="ML", difficulty=5, performance_score=50.0)
    done = AcademicTask(
        id=11,
        student_id=1,
        subject_id=1,
        title="Completed Assignment",
        deadline=(ref + timedelta(hours=2)).isoformat(),
        estimated_hours=4.0,
        completed_hours=4.0,
        difficulty=5,
        importance=5,
        status="Completed",
    )

    engine = PriorityEngine()
    result = engine.evaluate_task(done, subj, reference_time=ref)

    assert result.score == 0.0
    assert result.category == "Low"
    assert result.is_overdue is False


def test_weak_subject_increases_priority():
    ref = datetime(2026, 12, 6, 12, 0, 0)
    weak_subj = Subject(student_id=1, name="AI", difficulty=4, performance_score=45.0, is_weak=True)
    strong_subj = Subject(student_id=1, name="DBMS", difficulty=4, performance_score=92.0, is_weak=False)

    task_a = AcademicTask(
        id=1, student_id=1, subject_id=1, title="Task A",
        deadline=(ref + timedelta(days=4)).isoformat(),
        estimated_hours=3.0, difficulty=3, importance=3,
    )
    task_b = AcademicTask(
        id=2, student_id=1, subject_id=2, title="Task B",
        deadline=(ref + timedelta(days=4)).isoformat(),
        estimated_hours=3.0, difficulty=3, importance=3,
    )

    engine = PriorityEngine()
    eval_weak = engine.evaluate_task(task_a, weak_subj, reference_time=ref)
    eval_strong = engine.evaluate_task(task_b, strong_subj, reference_time=ref)
    assert eval_weak.score > eval_strong.score
