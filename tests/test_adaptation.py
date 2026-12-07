"""End-to-end tests for adaptive rescheduling and feedback demonstration."""

from __future__ import annotations

from datetime import datetime, timedelta


def test_viva_end_to_end_demonstration_flow(seeded_context):
    """Verify the 8-step viva demonstration:
    1. Add 3 tasks -> 2. Analyse -> 3. Rank -> 4. Schedule ->
    5. Complete 1 task -> 6. Receive feedback -> 7. Regenerate -> 8. Explain diff.
    """
    db = seeded_context["db"]
    agent = seeded_context["agent"]
    task_service = seeded_context["task_service"]
    student = seeded_context["student"]
    subj_ai = seeded_context["subj_ai"]
    subj_dbms = seeded_context["subj_dbms"]

    now = datetime.now()
    t1, _ = task_service.add_task(
        student_id=student.id,
        subject_id=subj_ai.id,
        title="Heuristic Search Lab",
        deadline=(now + timedelta(hours=18)).isoformat(timespec="minutes"),
        estimated_hours=2.0,
        difficulty=5,
        importance=5,
        task_type="Assignment",
        trigger_adaptation=False,
    )
    t2, _ = task_service.add_task(
        student_id=student.id,
        subject_id=subj_ai.id,
        title="Bayesian Networks Revision",
        deadline=(now + timedelta(days=3)).isoformat(timespec="minutes"),
        estimated_hours=3.0,
        difficulty=4,
        importance=4,
        task_type="Exam Prep",
        trigger_adaptation=False,
    )
    t3, _ = task_service.add_task(
        student_id=student.id,
        subject_id=subj_dbms.id,
        title="SQL Indexing Practice",
        deadline=(now + timedelta(days=5)).isoformat(timespec="minutes"),
        estimated_hours=2.0,
        difficulty=2,
        importance=3,
        task_type="Study",
        trigger_adaptation=False,
    )

    initial_res = agent.execute_action(trigger_event="initial_viva_plan", student_id=student.id)
    assert initial_res.analysis.pending_tasks == 3
    # Task 1 should rank highest
    ranked = sorted(db.list_tasks(student.id), key=lambda t: -t.priority_score)
    assert ranked[0].id == t1.id
    assert len(initial_res.schedule.sessions) >= 5
    assert any(s.task_id == t1.id for s in initial_res.schedule.sessions)

    # Step 5-8: Student completes Task 1 -> agent adapts and explains what changed
    completed_t1, adapt_res = task_service.complete_task(t1.id, trigger_adaptation=True)
    assert completed_t1.status == "Completed"
    assert adapt_res is not None
    assert adapt_res.adaptation_report is not None
    assert adapt_res.adaptation_report.adapted is True

    # Completed task must be excluded from new planned sessions
    new_planned = [
        s for s in db.list_study_sessions(student.id) if s.session_status == "Planned"
    ]
    assert all(s.task_id != t1.id for s in new_planned)
    assert "Heuristic Search Lab" in adapt_res.adaptation_report.explanation
    assert adapt_res.decision_record.adaptation_applied is True
    assert len(db.list_agent_decisions(student.id)) >= 2


def test_missed_deadline_and_availability_adaptation(seeded_context):
    db = seeded_context["db"]
    agent = seeded_context["agent"]
    task_service = seeded_context["task_service"]
    subject_service = seeded_context["subject_service"]
    student = seeded_context["student"]
    subj_ai = seeded_context["subj_ai"]
    subj_dbms = seeded_context["subj_dbms"]

    now = datetime.now()
    t_future, _ = task_service.add_task(
        student_id=student.id,
        subject_id=subj_dbms.id,
        title="ER Modeling Task",
        deadline=(now + timedelta(days=4)).isoformat(timespec="minutes"),
        estimated_hours=3.0,
        difficulty=2,
        importance=3,
        trigger_adaptation=False,
    )
    agent.execute_action(student_id=student.id)

    # Simulate missed deadline feedback
    updated_t, adapt_missed = task_service.update_task_progress(
        t_future.id,
        deadline=(now - timedelta(hours=4)).isoformat(timespec="minutes"),
        status="Missed",
        trigger_adaptation=True,
    )
    assert updated_t.priority_category == "Critical"
    assert adapt_missed is not None
    assert "deadline_missed" in adapt_missed.decision_record.trigger_event

    # Simulate student reducing daily study hours from 3.0 to 1.5
    prefs = db.get_preferences(student.id)
    prefs.daily_study_hours = 1.5
    prefs.session_duration_minutes = 45
    _, adapt_avail = subject_service.update_preferences(prefs, trigger_adaptation=True)
    assert adapt_avail is not None
    assert adapt_avail.adaptation_report is not None
    assert "1.5h" in adapt_avail.adaptation_report.explanation

    # Verify daily cap respected after adaptation
    sessions = db.list_study_sessions(student.id, status="Planned")
    assert all(s.duration_minutes <= 90 for s in sessions)
    assert subj_ai.id is not None
