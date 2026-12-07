"""Adaptive Rescheduling & Feedback Engine for StudyPilot.

Compares agent state before and after academic feedback events (task completion,
missed deadlines, new assignments, availability changes, subject difficulty
updates) and explains precisely what changed and why.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from database.models import AcademicTask, StudySession


@dataclass
class AgentStateSnapshot:
    """Lightweight snapshot of priorities and schedule used for adaptation diffs."""

    task_priorities: Dict[int, tuple[str, float, str]]  # task_id -> (title, score, category)
    session_count: int
    total_planned_hours: float
    top_task_id: Optional[int]
    top_task_title: Optional[str]
    daily_study_hours: float


@dataclass
class AdaptationReport:
    """Human-readable explanation of how the agent adapted to feedback."""

    event_type: str
    feedback_summary: str
    changes_detected: List[str] = field(default_factory=list)
    explanation: str = ""
    adapted: bool = False


class AdaptiveEngine:
    """Computes state diffs and builds explainable adaptation summaries."""

    @staticmethod
    def capture_snapshot(
        tasks: List[AcademicTask],
        sessions: List[StudySession],
        daily_study_hours: float,
    ) -> AgentStateSnapshot:
        """Capture current task rankings and schedule footprint."""
        priorities: Dict[int, tuple[str, float, str]] = {}
        active_sorted = sorted(
            [t for t in tasks if t.status != "Completed"],
            key=lambda t: -t.priority_score,
        )
        for t in tasks:
            if t.id is not None:
                priorities[t.id] = (t.title, t.priority_score, t.priority_category)

        planned = [s for s in sessions if s.session_status in ("Planned", "Rescheduled")]
        total_hrs = round(sum(s.duration_minutes for s in planned) / 60.0, 2)
        top = active_sorted[0] if active_sorted else None

        return AgentStateSnapshot(
            task_priorities=priorities,
            session_count=len(planned),
            total_planned_hours=total_hrs,
            top_task_id=top.id if top else None,
            top_task_title=top.title if top else None,
            daily_study_hours=daily_study_hours,
        )

    def compare_and_explain(
        self,
        event_type: str,
        feedback_summary: str,
        before: AgentStateSnapshot,
        after: AgentStateSnapshot,
    ) -> AdaptationReport:
        """Analyze differences between before/after snapshots and explain why."""
        changes: List[str] = []

        if before.top_task_id != after.top_task_id:
            old_top = before.top_task_title or "None"
            new_top = after.top_task_title or "None"
            changes.append(f"Top recommended task shifted from '{old_top}' to '{new_top}'.")

        if abs(before.daily_study_hours - after.daily_study_hours) >= 0.1:
            changes.append(
                f"Daily capacity changed from {before.daily_study_hours:.1f}h to {after.daily_study_hours:.1f}h."
            )

        if before.session_count != after.session_count or abs(before.total_planned_hours - after.total_planned_hours) >= 0.05:
            changes.append(
                f"Schedule updated from {before.session_count} sessions ({before.total_planned_hours:.1f}h) "
                f"to {after.session_count} sessions ({after.total_planned_hours:.1f}h)."
            )

        # Detect notable priority shifts (>= 3 points) or newly added tasks
        priority_shifts: List[str] = []
        for task_id, (title, new_score, new_cat) in after.task_priorities.items():
            if task_id not in before.task_priorities:
                priority_shifts.append(
                    f"Added '{title}' with priority {new_score:.1f}/100 ({new_cat})."
                )
            else:
                _, old_score, old_cat = before.task_priorities[task_id]
                delta = new_score - old_score
                if abs(delta) >= 3.0 or old_cat != new_cat:
                    direction = "increased" if delta > 0 else "decreased"
                    priority_shifts.append(
                        f"'{title}' priority {direction} from {old_score:.1f} ({old_cat}) "
                        f"to {new_score:.1f} ({new_cat})."
                    )

        changes.extend(priority_shifts[:5])

        if not changes:
            changes.append("Schedule and task priorities were re-verified with no structural shifts needed.")

        reason_by_event = {
            "task_completed": "Freed study capacity was reallocated to the next highest-priority pending tasks.",
            "deadline_missed": "Overdue/missed work triggered priority escalation and front-loaded recovery sessions.",
            "task_added": "New academic commitment triggered full priority re-scoring and slot re-balancing.",
            "task_updated": "Updated task deadline, effort, or progress altered priority weights and session allocation.",
            "availability_changed": "Updated daily study hours or session length required recalculating daily session blocks.",
            "subject_updated": "Changed subject difficulty, performance score, or exam date updated weakness and urgency factors.",
            "manual_replan": "Agent performed a full observation-analysis-planning cycle on current state.",
        }
        why = reason_by_event.get(
            event_type,
            "State changes triggered priority recalculation and schedule regeneration.",
        )

        explanation = f"Feedback: {feedback_summary} Why adapted: {why} Changes: " + " ".join(changes)
        return AdaptationReport(
            event_type=event_type,
            feedback_summary=feedback_summary,
            changes_detected=changes,
            explanation=explanation,
            adapted=True,
        )
