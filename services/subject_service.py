"""Subject and Student Profile service layer for StudyPilot."""

from __future__ import annotations

from typing import List, Optional

from agent.study_agent import AgentExecutionResult, StudyPilotAgent
from database.db import DatabaseManager
from database.models import Student, StudyPreference, Subject


class SubjectService:
    """Coordinates student profile, study preferences, and subject management."""

    def __init__(self, db: DatabaseManager, agent: StudyPilotAgent) -> None:
        self.db = db
        self.agent = agent

    def get_or_create_default_student(self) -> Student:
        student = self.db.get_primary_student()
        if student is not None:
            return student
        created = self.db.create_student(
            Student(
                name="Alex Sharma",
                course="BTech Computer Science & Engineering",
                semester="Semester 6",
            )
        )
        if created.id is not None:
            self.db.upsert_preferences(StudyPreference(student_id=created.id))
        return created

    def update_student_profile(
        self, student_id: int, name: str, course: str, semester: str
    ) -> Student:
        student = self.db.get_primary_student()
        if student is None or student.id != student_id:
            raise ValueError("Student record not found.")
        student.name = name
        student.course = course
        student.semester = semester
        return self.db.update_student(student)

    def get_preferences(self, student_id: int) -> StudyPreference:
        return self.db.get_preferences(student_id)

    def update_preferences(
        self,
        pref: StudyPreference,
        trigger_adaptation: bool = True,
    ) -> tuple[StudyPreference, Optional[AgentExecutionResult]]:
        saved = self.db.upsert_preferences(pref)
        if not trigger_adaptation:
            return saved, None
        result = self.agent.receive_feedback(
            event_type="availability_changed",
            feedback_summary=(
                f"Preferences updated: {saved.daily_study_hours:.1f}h/day, "
                f"{saved.session_duration_minutes}m sessions, "
                f"{saved.break_duration_minutes}m breaks."
            ),
            student_id=saved.student_id,
        )
        return saved, result

    def list_subjects(self, student_id: int) -> List[Subject]:
        return self.db.list_subjects(student_id)

    def add_subject(
        self,
        student_id: int,
        name: str,
        difficulty: int,
        performance_score: float = 70.0,
        code: str = "",
        is_weak: bool = False,
        exam_date: Optional[str] = None,
        target_hours_per_week: float = 4.0,
        trigger_adaptation: bool = True,
    ) -> tuple[Subject, Optional[AgentExecutionResult]]:
        subj = Subject(
            student_id=student_id,
            name=name,
            code=code,
            difficulty=difficulty,
            performance_score=performance_score,
            is_weak=is_weak,
            exam_date=exam_date or None,
            target_hours_per_week=target_hours_per_week,
        )
        created = self.db.create_subject(subj)
        if not trigger_adaptation:
            return created, None
        result = self.agent.receive_feedback(
            event_type="subject_updated",
            feedback_summary=f"Added subject '{created.name}' (difficulty {created.difficulty}/5).",
            student_id=student_id,
        )
        return created, result

    def update_subject(
        self,
        subject: Subject,
        trigger_adaptation: bool = True,
    ) -> tuple[Subject, Optional[AgentExecutionResult]]:
        # Ensure weak status updates cleanly based on performance or explicit flag
        updated_model = Subject(
            id=subject.id,
            student_id=subject.student_id,
            name=subject.name,
            code=subject.code,
            difficulty=subject.difficulty,
            performance_score=subject.performance_score,
            is_weak=subject.is_weak,
            exam_date=subject.exam_date or None,
            target_hours_per_week=subject.target_hours_per_week,
            created_at=subject.created_at,
        )
        saved = self.db.update_subject(updated_model)
        if not trigger_adaptation:
            return saved, None
        result = self.agent.receive_feedback(
            event_type="subject_updated",
            feedback_summary=(
                f"Updated '{saved.name}': difficulty {saved.difficulty}/5, "
                f"performance {saved.performance_score:.0f}%, exam {saved.exam_date or 'N/A'}."
            ),
            student_id=saved.student_id,
        )
        return saved, result

    def delete_subject(
        self,
        student_id: int,
        subject_id: int,
        trigger_adaptation: bool = True,
    ) -> Optional[AgentExecutionResult]:
        subj = self.db.get_subject(subject_id)
        name = subj.name if subj else f"#{subject_id}"
        self.db.delete_subject(subject_id)
        if not trigger_adaptation:
            return None
        return self.agent.receive_feedback(
            event_type="subject_updated",
            feedback_summary=f"Removed subject '{name}' and its associated tasks.",
            student_id=student_id,
        )
