"""Unit tests for the constraint-aware SchedulingEngine."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from agent.priority_engine import PriorityEngine
from agent.scheduling_engine import SchedulingEngine
from database.models import AcademicTask, StudyPreference, Subject


def test_scheduler_excludes_completed_and_respects_daily_hours():
    ref = datetime(2026, 12, 6, 9, 0, 0)
    prefs = StudyPreference(
        student_id=1,
        daily_study_hours=3.0,
        session_duration_minutes=60,
        break_duration_minutes=10,
        preferred_start_hour=9,
        planning_horizon_days=5,
    )
    subj = Subject(id=1, student_id=1, name="AI", difficulty=3, performance_score=70.0)
    tasks = [
        AcademicTask(
            id=1, student_id=1, subject_id=1, title="Done Task",
            deadline=(ref + timedelta(days=1)).isoformat(),
            estimated_hours=4.0, completed_hours=4.0, difficulty=3, importance=5, status="Completed",
        ),
        AcademicTask(
            id=2, student_id=1, subject_id=1, title="Pending Task",
            deadline=(ref + timedelta(days=2)).isoformat(),
            estimated_hours=5.0, completed_hours=0.0, difficulty=3, importance=4, status="Pending",
        ),
    ]

    PriorityEngine().evaluate_all(tasks, {1: subj}, reference_time=ref)
    result = SchedulingEngine().generate_schedule(
        student_id=1,
        tasks=tasks,
        subjects_by_id={1: subj},
        preferences=prefs,
        start_date=ref.date(),
        reference_time=ref,
    )

    # Completed task must never be scheduled
    assert all(s.task_id != 1 for s in result.sessions)
    # Pending task has 5h effort -> total scheduled must not exceed 5h (300 mins)
    total_mins = sum(s.duration_minutes for s in result.sessions)
    assert total_mins == 300

    # No single day exceeds 3.0h (180 mins)
    mins_per_day = defaultdict(int)
    for s in result.sessions:
        mins_per_day[s.scheduled_date] += s.duration_minutes
    assert all(m <= 180 for m in mins_per_day.values())
    assert len(result.sessions) >= 5
    assert any(s.break_minutes == 10 for s in result.sessions)


def test_scheduler_avoids_overallocating_beyond_remaining_effort():
    ref = datetime(2026, 12, 6, 9, 0, 0)
    prefs = StudyPreference(
        student_id=1,
        daily_study_hours=4.0,
        session_duration_minutes=50,
        break_duration_minutes=10,
        planning_horizon_days=3,
    )
    subj = Subject(id=1, student_id=1, name="DBMS", difficulty=2, performance_score=80.0)
    task = AcademicTask(
        id=7, student_id=1, subject_id=1, title="Short Review",
        deadline=(ref + timedelta(days=2)).isoformat(),
        estimated_hours=2.0, completed_hours=1.25, difficulty=2, importance=3, status="In Progress",
    )  # 0.75h = 45 minutes remaining

    PriorityEngine().evaluate_all([task], {1: subj}, reference_time=ref)
    result = SchedulingEngine().generate_schedule(
        student_id=1,
        tasks=[task],
        subjects_by_id={1: subj},
        preferences=prefs,
        start_date=ref.date(),
        reference_time=ref,
    )

    assert len(result.sessions) == 1
    assert result.sessions[0].duration_minutes == 45


def test_scheduler_balances_difficult_subjects_across_days():
    ref = datetime(2026, 12, 6, 9, 0, 0)
    prefs = StudyPreference(
        student_id=1,
        daily_study_hours=4.0,
        session_duration_minutes=60,
        break_duration_minutes=10,
        planning_horizon_days=4,
    )
    hard_subj = Subject(id=1, student_id=1, name="Distributed Systems", difficulty=5, performance_score=65.0)
    easy_subj = Subject(id=2, student_id=1, name="DBMS", difficulty=2, performance_score=85.0)

    tasks = [
        AcademicTask(
            id=1, student_id=1, subject_id=1, title="Hard DS 1",
            deadline=(ref + timedelta(days=6)).isoformat(),
            estimated_hours=3.0, difficulty=5, importance=4,
        ),
        AcademicTask(
            id=2, student_id=1, subject_id=1, title="Hard DS 2",
            deadline=(ref + timedelta(days=6)).isoformat(),
            estimated_hours=3.0, difficulty=5, importance=4,
        ),
        AcademicTask(
            id=3, student_id=1, subject_id=2, title="Easy DBMS 1",
            deadline=(ref + timedelta(days=5)).isoformat(),
            estimated_hours=3.0, difficulty=2, importance=4,
        ),
    ]
    subjects_by_id = {1: hard_subj, 2: easy_subj}
    PriorityEngine().evaluate_all(tasks, subjects_by_id, reference_time=ref)
    result = SchedulingEngine().generate_schedule(
        student_id=1,
        tasks=tasks,
        subjects_by_id=subjects_by_id,
        preferences=prefs,
        start_date=ref.date(),
        reference_time=ref,
    )

    day_one = ref.date().isoformat()
    day_one_sessions = [s for s in result.sessions if s.scheduled_date == day_one]
    hard_on_day_one = [s for s in day_one_sessions if s.subject_id == 1]
    easy_on_day_one = [s for s in day_one_sessions if s.subject_id == 2]
    # Day 1 should mix rather than fill all 4 slots with hard tasks
    assert len(hard_on_day_one) <= 2
    assert len(easy_on_day_one) >= 1
