"""Integration tests for StudyPilotAgent lifecycle, persistence, and decision logs."""

from __future__ import annotations

from datetime import datetime, timedelta

from database.db import DatabaseManager
from utils.sample_data import seed_demo_data


def test_agent_full_cycle_and_sqlite_persistence(tmp_path):
    db_path = tmp_path / "persist.db"
    db1 = DatabaseManager(db_path)
    from agent.study_agent import StudyPilotAgent

    agent1 = StudyPilotAgent(db1)
    student = seed_demo_data(db1, agent1, reset=True)
    assert student.id is not None

    # Verify priorities, sessions, and decision logs were persisted
    tasks1 = db1.list_tasks(student.id)
    sessions1 = db1.list_study_sessions(student.id)
    logs1 = db1.list_agent_decisions(student.id)
    assert len(tasks1) >= 5
    assert any(t.priority_score > 0 for t in tasks1)
    assert len(sessions1) > 0
    assert len(logs1) >= 1
    db1.close()

    # Re-open SQLite from scratch to verify restart persistence
    db2 = DatabaseManager(db_path)
    agent2 = StudyPilotAgent(db2)
    restored_student = db2.get_primary_student()
    assert restored_student is not None
    assert restored_student.name == student.name
    assert len(db2.list_tasks(restored_student.id)) == len(tasks1)
    assert len(db2.list_study_sessions(restored_student.id)) == len(sessions1)
    explanation = agent2.explain_decision(restored_student.id)
    assert explanation["last_cycle_id"] == logs1[0].cycle_id
    db2.close()


def test_agent_recommendations_answer_all_six_questions(seeded_context):
    agent = seeded_context["agent"]
    task_service = seeded_context["task_service"]
    student = seeded_context["student"]
    subj_ai = seeded_context["subj_ai"]
    subj_dbms = seeded_context["subj_dbms"]

    now = datetime.now()
    task_service.add_task(
        student_id=student.id,
        subject_id=subj_ai.id,
        title="AI Search Assignment",
        deadline=(now + timedelta(hours=20)).isoformat(timespec="minutes"),
        estimated_hours=3.0,
        difficulty=5,
        importance=5,
        trigger_adaptation=False,
    )
    task_service.add_task(
        student_id=student.id,
        subject_id=subj_dbms.id,
        title="DBMS Normalization Sheet",
        deadline=(now + timedelta(days=5)).isoformat(timespec="minutes"),
        estimated_hours=2.0,
        difficulty=2,
        importance=3,
        trigger_adaptation=False,
    )

    result = agent.execute_action(trigger_event="test_cycle", student_id=student.id)
    assert len(result.recommendations) == 6
    questions = [r.question for r in result.recommendations]
    assert "What should I study next?" in questions
    assert "Which subject requires more attention?" in questions
    assert "Which deadline is most urgent?" in questions
    assert "Am I falling behind?" in questions
    assert "What should I complete today?" in questions
    assert "How should I reorganise my schedule?" in questions
    assert "AI Search Assignment" in result.recommendations[0].headline
