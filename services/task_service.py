"""Academic Task service layer for StudyPilot."""

from __future__ import annotations

from typing import List, Optional

from agent.study_agent import AgentExecutionResult, StudyPilotAgent
from database.db import DatabaseManager
from database.models import AcademicTask, current_timestamp


class TaskService:
    """Coordinates task CRUD operations and automatic AI agent adaptation."""

    def __init__(self, db: DatabaseManager, agent: StudyPilotAgent) -> None:
        self.db = db
        self.agent = agent

    def list_tasks(self, student_id: int, status: Optional[str] = None) -> List[AcademicTask]:
        return self.db.list_tasks(student_id, status=status)

    def add_task(
        self,
        student_id: int,
        subject_id: int,
        title: str,
        deadline: str,
        estimated_hours: float,
        difficulty: int,
        importance: int,
        topic: str = "",
        task_type: str = "Study",
        completed_hours: float = 0.0,
        status: str = "Pending",
        trigger_adaptation: bool = True,
    ) -> tuple[AcademicTask, Optional[AgentExecutionResult]]:
        task = AcademicTask(
            student_id=student_id,
            subject_id=subject_id,
            title=title,
            topic=topic,
            task_type=task_type,
            deadline=deadline,
            estimated_hours=estimated_hours,
            completed_hours=completed_hours,
            difficulty=difficulty,
            importance=importance,
            status=status,
            completed_at=current_timestamp() if status == "Completed" else None,
        )
        created = self.db.create_task(task)
        if not trigger_adaptation:
            return created, None
        result = self.agent.receive_feedback(
            event_type="task_added",
            feedback_summary=(
                f"Added {created.task_type} task '{created.title}' "
                f"(deadline {created.deadline[:10]}, effort {created.estimated_hours:.1f}h)."
            ),
            student_id=student_id,
        )
        refreshed = self.db.get_task(created.id) if created.id else created
        return refreshed or created, result

    def complete_task(
        self,
        task_id: int,
        trigger_adaptation: bool = True,
    ) -> tuple[AcademicTask, Optional[AgentExecutionResult]]:
        task = self.db.get_task(task_id)
        if task is None:
            raise ValueError(f"Task #{task_id} not found.")
        task.status = "Completed"
        task.completed_hours = task.estimated_hours
        task.completed_at = current_timestamp()
        saved = self.db.update_task(task)

        # Also mark planned sessions for this task as completed or skip remaining
        for sess in self.db.list_study_sessions(task.student_id):
            if sess.task_id == task_id and sess.session_status == "Planned":
                self.db.update_session_status(sess.id, "Completed")

        if not trigger_adaptation:
            return saved, None
        result = self.agent.receive_feedback(
            event_type="task_completed",
            feedback_summary=f"Completed task '{saved.title}' ({saved.estimated_hours:.1f}h).",
            student_id=saved.student_id,
        )
        refreshed = self.db.get_task(task_id) or saved
        return refreshed, result

    def update_task_progress(
        self,
        task_id: int,
        completed_hours: Optional[float] = None,
        status: Optional[str] = None,
        deadline: Optional[str] = None,
        estimated_hours: Optional[float] = None,
        difficulty: Optional[int] = None,
        importance: Optional[int] = None,
        trigger_adaptation: bool = True,
    ) -> tuple[AcademicTask, Optional[AgentExecutionResult]]:
        task = self.db.get_task(task_id)
        if task is None:
            raise ValueError(f"Task #{task_id} not found.")

        if estimated_hours is not None:
            task.estimated_hours = float(estimated_hours)
        if completed_hours is not None:
            task.completed_hours = min(max(0.0, float(completed_hours)), task.estimated_hours)
        if deadline is not None:
            task.deadline = deadline
        if difficulty is not None:
            task.difficulty = int(difficulty)
        if importance is not None:
            task.importance = int(importance)
        if status is not None:
            task.status = status
        elif task.completed_hours >= task.estimated_hours:
            task.status = "Completed"
        elif task.completed_hours > 0 and task.status == "Pending":
            task.status = "In Progress"

        if task.status == "Completed":
            task.completed_hours = task.estimated_hours
            task.completed_at = task.completed_at or current_timestamp()
            event_type = "task_completed"
        elif task.status == "Missed":
            event_type = "deadline_missed"
        else:
            task.completed_at = None
            event_type = "task_updated"

        # Validate via model constructor constraints
        validated = AcademicTask(
            id=task.id,
            student_id=task.student_id,
            subject_id=task.subject_id,
            title=task.title,
            topic=task.topic,
            task_type=task.task_type,
            deadline=task.deadline,
            estimated_hours=task.estimated_hours,
            completed_hours=task.completed_hours,
            difficulty=task.difficulty,
            importance=task.importance,
            status=task.status,
            priority_score=task.priority_score,
            priority_category=task.priority_category,
            priority_reason=task.priority_reason,
            recommended_action=task.recommended_action,
            completed_at=task.completed_at,
            created_at=task.created_at,
        )
        saved = self.db.update_task(validated)
        if not trigger_adaptation:
            return saved, None

        result = self.agent.receive_feedback(
            event_type=event_type,
            feedback_summary=(
                f"Updated '{saved.title}': status={saved.status}, "
                f"progress={saved.completed_hours:.1f}/{saved.estimated_hours:.1f}h, "
                f"deadline={saved.deadline[:10]}."
            ),
            student_id=saved.student_id,
        )
        refreshed = self.db.get_task(task_id) or saved
        return refreshed, result

    def delete_task(
        self,
        student_id: int,
        task_id: int,
        trigger_adaptation: bool = True,
    ) -> Optional[AgentExecutionResult]:
        task = self.db.get_task(task_id)
        title = task.title if task else f"#{task_id}"
        self.db.delete_task(task_id)
        if not trigger_adaptation:
            return None
        return self.agent.receive_feedback(
            event_type="task_updated",
            feedback_summary=f"Deleted task '{title}'.",
            student_id=student_id,
        )
