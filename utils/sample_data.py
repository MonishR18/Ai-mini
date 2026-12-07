"""Realistic academic demonstration dataset and reset helper for StudyPilot."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict

from agent.study_agent import StudyPilotAgent
from database.db import DatabaseManager
from database.models import (
    AcademicTask,
    Student,
    StudyPreference,
    Subject,
    current_timestamp,
)


def seed_demo_data(
    db: DatabaseManager,
    agent: StudyPilotAgent,
    reset: bool = False,
) -> Student:
    """Populate SQLite with realistic BTech AI subjects and academic tasks.

    If reset=True, wipes existing records before seeding and triggers an initial
    intelligent planning cycle so priorities, schedules, and logs are ready.
    """
    existing = db.get_primary_student()
    if existing is not None and not reset:
        return existing

    if reset:
        db.clear_all_data()

    student = db.create_student(
        Student(
            name="Aarav Verma",
            course="BTech Computer Science & Artificial Intelligence",
            semester="Semester 5",
        )
    )
    assert student.id is not None

    db.upsert_preferences(
        StudyPreference(
            student_id=student.id,
            daily_study_hours=4.5,
            session_duration_minutes=50,
            break_duration_minutes=10,
            preferred_start_hour=9,
            planning_horizon_days=7,
        )
    )

    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    subject_specs = [
        {
            "name": "Artificial Intelligence",
            "code": "BTAM531",
            "difficulty": 5,
            "performance_score": 56.0,
            "is_weak": True,
            "exam_date": (now + timedelta(days=6)).date().isoformat(),
            "target_hours_per_week": 6.0,
        },
        {
            "name": "Machine Learning",
            "code": "BTML502",
            "difficulty": 4,
            "performance_score": 74.0,
            "is_weak": False,
            "exam_date": (now + timedelta(days=10)).date().isoformat(),
            "target_hours_per_week": 5.0,
        },
        {
            "name": "Computer Vision",
            "code": "BTCV504",
            "difficulty": 4,
            "performance_score": 52.0,
            "is_weak": True,
            "exam_date": (now + timedelta(days=13)).date().isoformat(),
            "target_hours_per_week": 5.0,
        },
        {
            "name": "Distributed Systems",
            "code": "BTDS506",
            "difficulty": 5,
            "performance_score": 68.0,
            "is_weak": False,
            "exam_date": (now + timedelta(days=16)).date().isoformat(),
            "target_hours_per_week": 4.0,
        },
        {
            "name": "Database Management Systems",
            "code": "BTDB501",
            "difficulty": 3,
            "performance_score": 85.0,
            "is_weak": False,
            "exam_date": (now + timedelta(days=19)).date().isoformat(),
            "target_hours_per_week": 3.5,
        },
    ]

    subj_map: Dict[str, Subject] = {}
    for spec in subject_specs:
        created_subj = db.create_subject(Subject(student_id=student.id, **spec))
        subj_map[created_subj.name] = created_subj

    task_specs = [
        {
            "subject": "Artificial Intelligence",
            "title": "A* & Heuristic Search Problem Set",
            "topic": "Informed Search & Admissible Heuristics",
            "task_type": "Assignment",
            "deadline": (now + timedelta(hours=18)).isoformat(timespec="minutes"),
            "estimated_hours": 3.0,
            "completed_hours": 1.0,
            "difficulty": 5,
            "importance": 5,
            "status": "In Progress",
        },
        {
            "subject": "Computer Vision",
            "title": "CNN Feature Map & Edge Detection Lab",
            "topic": "Sobel Filters & Convolution Layers",
            "task_type": "Assignment",
            "deadline": (now - timedelta(hours=6)).isoformat(timespec="minutes"),
            "estimated_hours": 2.5,
            "completed_hours": 0.5,
            "difficulty": 4,
            "importance": 5,
            "status": "Pending",
        },
        {
            "subject": "Artificial Intelligence",
            "title": "MDP & Alpha-Beta Pruning Exam Revision",
            "topic": "Adversarial Search & Reinforcement Learning",
            "task_type": "Exam Prep",
            "deadline": (now + timedelta(days=5)).isoformat(timespec="minutes"),
            "estimated_hours": 4.5,
            "completed_hours": 0.0,
            "difficulty": 5,
            "importance": 5,
            "status": "Pending",
        },
        {
            "subject": "Machine Learning",
            "title": "Gradient Descent & Regularization Notes",
            "topic": "L1/L2 Regularization & Bias-Variance",
            "task_type": "Study",
            "deadline": (now + timedelta(days=3)).isoformat(timespec="minutes"),
            "estimated_hours": 3.0,
            "completed_hours": 1.5,
            "difficulty": 3,
            "importance": 4,
            "status": "In Progress",
        },
        {
            "subject": "Distributed Systems",
            "title": "Raft Consensus Protocol Simulation",
            "topic": "Leader Election & Log Replication",
            "task_type": "Assignment",
            "deadline": (now + timedelta(days=4)).isoformat(timespec="minutes"),
            "estimated_hours": 4.0,
            "completed_hours": 0.0,
            "difficulty": 5,
            "importance": 4,
            "status": "Pending",
        },
        {
            "subject": "Database Management Systems",
            "title": "B+ Tree Indexing & Normalization Quiz Prep",
            "topic": "BCNF, 3NF & Query Optimization",
            "task_type": "Exam Prep",
            "deadline": (now + timedelta(days=6)).isoformat(timespec="minutes"),
            "estimated_hours": 2.0,
            "completed_hours": 0.0,
            "difficulty": 2,
            "importance": 3,
            "status": "Pending",
        },
        {
            "subject": "Machine Learning",
            "title": "SVM Kernel Trick Tutorial Sheet",
            "topic": "RBF Kernels & Margin Maximization",
            "task_type": "Assignment",
            "deadline": (now - timedelta(days=1)).isoformat(timespec="minutes"),
            "estimated_hours": 2.0,
            "completed_hours": 2.0,
            "difficulty": 4,
            "importance": 4,
            "status": "Completed",
            "completed_at": current_timestamp(),
        },
        {
            "subject": "Database Management Systems",
            "title": "ER Diagram to Relational Schema Lab",
            "topic": "Schema Mapping & Foreign Keys",
            "task_type": "Assignment",
            "deadline": (now - timedelta(days=2)).isoformat(timespec="minutes"),
            "estimated_hours": 1.5,
            "completed_hours": 1.5,
            "difficulty": 2,
            "importance": 3,
            "status": "Completed",
            "completed_at": current_timestamp(),
        },
        {
            "subject": "Computer Vision",
            "title": "Optical Flow & Object Tracking Reading",
            "topic": "Lucas-Kanade & Kalman Filters",
            "task_type": "Study",
            "deadline": (now + timedelta(days=8)).isoformat(timespec="minutes"),
            "estimated_hours": 2.5,
            "completed_hours": 0.0,
            "difficulty": 4,
            "importance": 3,
            "status": "Pending",
        },
    ]

    for spec in task_specs:
        subj = subj_map[spec["subject"]]
        assert subj.id is not None
        db.create_task(
            AcademicTask(
                student_id=student.id,
                subject_id=subj.id,
                title=spec["title"],
                topic=spec["topic"],
                task_type=spec["task_type"],
                deadline=spec["deadline"],
                estimated_hours=spec["estimated_hours"],
                completed_hours=spec["completed_hours"],
                difficulty=spec["difficulty"],
                importance=spec["importance"],
                status=spec["status"],
                completed_at=spec.get("completed_at"),
            )
        )

    agent.execute_action(
        trigger_event="demo_initialization" if not reset else "demo_data_reset",
        student_id=student.id,
    )
    return student
