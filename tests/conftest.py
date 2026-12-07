"""Shared pytest fixtures for StudyPilot tests."""

from __future__ import annotations

from datetime import datetime, timedelta
import pytest

from agent.study_agent import StudyPilotAgent
from database.db import DatabaseManager
from database.models import AcademicTask, Student, StudyPreference, Subject
from services.subject_service import SubjectService
from services.task_service import TaskService


@pytest.fixture
def db_manager(tmp_path):
    """Provide an isolated SQLite database per test."""
    db_file = tmp_path / "test_studypilot.db"
    db = DatabaseManager(db_file)
    yield db
    db.close()


@pytest.fixture
def agent(db_manager):
    """Provide a StudyPilotAgent bound to the isolated test DB."""
    return StudyPilotAgent(db_manager)


@pytest.fixture
def seeded_context(db_manager, agent):
    """Create a student, preferences, two subjects, and helper services."""
    subject_service = SubjectService(db_manager, agent)
    task_service = TaskService(db_manager, agent)

    student = db_manager.create_student(
        Student(name="Test Student", course="BTech AI", semester="Sem 5")
    )
    assert student.id is not None

    prefs = db_manager.upsert_preferences(
        StudyPreference(
            student_id=student.id,
            daily_study_hours=3.0,
            session_duration_minutes=60,
            break_duration_minutes=10,
            preferred_start_hour=9,
            planning_horizon_days=5,
        )
    )

    subj_ai = db_manager.create_subject(
        Subject(
            student_id=student.id,
            name="Artificial Intelligence",
            code="BTAM531",
            difficulty=5,
            performance_score=52.0,
            is_weak=True,
            exam_date=(datetime.now() + timedelta(days=5)).date().isoformat(),
        )
    )
    subj_dbms = db_manager.create_subject(
        Subject(
            student_id=student.id,
            name="Database Management Systems",
            code="BTDB501",
            difficulty=2,
            performance_score=88.0,
            is_weak=False,
            exam_date=(datetime.now() + timedelta(days=20)).date().isoformat(),
        )
    )

    return {
        "db": db_manager,
        "agent": agent,
        "subject_service": subject_service,
        "task_service": task_service,
        "student": student,
        "prefs": prefs,
        "subj_ai": subj_ai,
        "subj_dbms": subj_dbms,
    }
