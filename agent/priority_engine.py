"""Explainable weighted priority scoring engine for StudyPilot.

Normalizes heterogeneous academic factors into [0.0, 1.0], applies configurable
weights, and produces an interpretable priority score (0-100), category,
reason, and recommended action for each academic task.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from database.models import DEFAULT_PRIORITY_WEIGHTS, AcademicTask, Subject
from utils.helpers import clamp, days_until, hours_until


@dataclass
class PriorityEvaluation:
    """Detailed priority calculation result for a single task."""

    task_id: Optional[int]
    score: float
    category: str
    reason: str
    recommended_action: str
    normalized_factors: Dict[str, float]
    weighted_contributions: Dict[str, float]
    hours_remaining_to_deadline: float
    is_overdue: bool


class PriorityEngine:
    """Computes normalized, explainable multi-factor task priorities."""

    def __init__(self, weights: Optional[Dict[str, float]] = None) -> None:
        self.weights = self._normalize_weights(weights or DEFAULT_PRIORITY_WEIGHTS)

    @staticmethod
    def _normalize_weights(raw_weights: Dict[str, float]) -> Dict[str, float]:
        merged = {k: max(0.0, float(raw_weights.get(k, v))) for k, v in DEFAULT_PRIORITY_WEIGHTS.items()}
        total = sum(merged.values())
        if total <= 0:
            return dict(DEFAULT_PRIORITY_WEIGHTS)
        return {k: v / total for k, v in merged.items()}

    def update_weights(self, new_weights: Dict[str, float]) -> None:
        """Update and re-normalize scoring weights."""
        self.weights = self._normalize_weights(new_weights)

    @staticmethod
    def compute_urgency_factor(
        task: AcademicTask,
        subject: Optional[Subject],
        reference_time: Optional[datetime] = None,
    ) -> tuple[float, float, bool]:
        """Compute normalized deadline urgency in [0.0, 1.0].

        Returns (urgency_score, hours_to_deadline, is_overdue).
        """
        hrs_left = hours_until(task.deadline, reference_time=reference_time)
        is_overdue = hrs_left <= 0 and task.status != "Completed"

        if hrs_left <= 0:
            urgency = 1.0
        elif hrs_left <= 24:
            urgency = 0.90 + 0.10 * (1.0 - hrs_left / 24.0)
        elif hrs_left <= 72:
            urgency = 0.70 + 0.20 * (1.0 - (hrs_left - 24.0) / 48.0)
        elif hrs_left <= 168:
            urgency = 0.45 + 0.25 * (1.0 - (hrs_left - 72.0) / 96.0)
        elif hrs_left <= 336:
            urgency = 0.25 + 0.20 * (1.0 - (hrs_left - 168.0) / 168.0)
        else:
            # Smooth decay beyond 14 days down to 0.05
            urgency = max(0.05, 0.25 * (336.0 / hrs_left))

        # Exam proximity boost if subject has an imminent exam
        if subject and subject.exam_date:
            ref_date = (reference_time or datetime.now()).date()
            exam_days = days_until(subject.exam_date, reference_date=ref_date)
            if exam_days is not None and 0 <= exam_days <= 7:
                exam_boost = 0.15 if task.task_type == "Exam Prep" else 0.08
                urgency = clamp(urgency + exam_boost * (1.0 - exam_days / 8.0), 0.0, 1.0)

        return round(clamp(urgency), 4), round(hrs_left, 2), is_overdue

    def evaluate_task(
        self,
        task: AcademicTask,
        subject: Optional[Subject] = None,
        max_effort_reference: float = 8.0,
        reference_time: Optional[datetime] = None,
    ) -> PriorityEvaluation:
        """Evaluate and score a single academic task."""
        if task.status == "Completed":
            zero_factors = {k: 0.0 for k in DEFAULT_PRIORITY_WEIGHTS}
            return PriorityEvaluation(
                task_id=task.id,
                score=0.0,
                category="Low",
                reason="Task is already completed.",
                recommended_action="No action required; review notes only if needed before exams.",
                normalized_factors=zero_factors,
                weighted_contributions=zero_factors,
                hours_remaining_to_deadline=hours_until(task.deadline, reference_time),
                is_overdue=False,
            )

        urgency, hrs_left, is_overdue = self.compute_urgency_factor(
            task, subject, reference_time=reference_time
        )
        importance = clamp((task.importance - 1.0) / 4.0)

        task_diff_norm = clamp((task.difficulty - 1.0) / 4.0)
        subj_diff_norm = clamp((subject.difficulty - 1.0) / 4.0) if subject else task_diff_norm
        difficulty = round(0.6 * task_diff_norm + 0.4 * subj_diff_norm, 4)

        effort_ref = max(8.0, max_effort_reference)
        effort = clamp(task.remaining_hours / effort_ref)

        if subject:
            weakness = clamp((100.0 - subject.performance_score) / 100.0)
            if subject.is_weak:
                weakness = clamp(weakness + 0.15)
        else:
            weakness = 0.30

        completion_gap = clamp(1.0 - task.completion_ratio)

        factors = {
            "urgency": round(urgency, 4),
            "importance": round(importance, 4),
            "difficulty": round(difficulty, 4),
            "effort": round(effort, 4),
            "weakness": round(weakness, 4),
            "completion_gap": round(completion_gap, 4),
        }

        contributions = {
            k: round(factors[k] * self.weights[k] * 100.0, 2)
            for k in DEFAULT_PRIORITY_WEIGHTS
        }
        raw_score = sum(contributions.values())
        # Overdue or missed tasks receive an escalation floor so they surface immediately
        if is_overdue or task.status == "Missed":
            raw_score = max(raw_score, 78.0)

        score = round(clamp(raw_score, 0.0, 100.0), 2)
        category = self._categorize(score, is_overdue)
        reason = self._build_reason(task, subject, factors, hrs_left, is_overdue)
        action = self._build_recommended_action(task, category, hrs_left, is_overdue)

        return PriorityEvaluation(
            task_id=task.id,
            score=score,
            category=category,
            reason=reason,
            recommended_action=action,
            normalized_factors=factors,
            weighted_contributions=contributions,
            hours_remaining_to_deadline=hrs_left,
            is_overdue=is_overdue,
        )

    def evaluate_all(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        reference_time: Optional[datetime] = None,
    ) -> Dict[int, PriorityEvaluation]:
        """Score all tasks and mutate their priority fields consistently."""
        active_efforts = [t.remaining_hours for t in tasks if t.status != "Completed"]
        max_effort_ref = max(active_efforts) if active_efforts else 8.0

        results: Dict[int, PriorityEvaluation] = {}
        for task in tasks:
            subj = subjects_by_id.get(task.subject_id)
            evaluation = self.evaluate_task(
                task,
                subject=subj,
                max_effort_reference=max_effort_ref,
                reference_time=reference_time,
            )
            task.priority_score = evaluation.score
            task.priority_category = evaluation.category
            task.priority_reason = evaluation.reason
            task.recommended_action = evaluation.recommended_action
            if task.id is not None:
                results[task.id] = evaluation
        return results

    @staticmethod
    def _categorize(score: float, is_overdue: bool) -> str:
        if is_overdue or score >= 75.0:
            return "Critical"
        if score >= 55.0:
            return "High"
        if score >= 35.0:
            return "Medium"
        return "Low"

    @staticmethod
    def _build_reason(
        task: AcademicTask,
        subject: Optional[Subject],
        factors: Dict[str, float],
        hrs_left: float,
        is_overdue: bool,
    ) -> str:
        parts: List[str] = []
        if is_overdue:
            parts.append(f"Overdue by {abs(hrs_left):.1f}h (maximum urgency)")
        elif hrs_left <= 24:
            parts.append(f"Due within {hrs_left:.1f}h (critical deadline)")
        elif hrs_left <= 72:
            parts.append(f"Due in {hrs_left / 24.0:.1f} days")
        else:
            parts.append(f"Deadline in {hrs_left / 24.0:.1f} days")

        if task.importance >= 4:
            parts.append(f"high importance ({task.importance}/5)")
        if factors["difficulty"] >= 0.65:
            parts.append(f"high complexity ({task.difficulty}/5)")
        if subject and subject.is_weak:
            parts.append(f"weak subject ({subject.name}: {subject.performance_score:.0f}%)")
        if task.remaining_hours >= 4.0:
            parts.append(f"{task.remaining_hours:.1f}h remaining effort")

        return "; ".join(parts) + "."

    @staticmethod
    def _build_recommended_action(
        task: AcademicTask,
        category: str,
        hrs_left: float,
        is_overdue: bool,
    ) -> str:
        if is_overdue:
            return (
                f"Recover immediately: dedicate your next study block to '{task.title}' "
                f"({task.remaining_hours:.1f}h left) or renegotiate scope."
            )
        if category == "Critical":
            return (
                f"Prioritise today: complete at least {min(2.0, task.remaining_hours):.1f}h "
                f"on '{task.title}' within the next {max(1.0, hrs_left):.0f}h."
            )
        if category == "High":
            return (
                f"Schedule steady blocks over the next 48h to cover {task.remaining_hours:.1f}h "
                f"for '{task.title}'."
            )
        if category == "Medium":
            return f"Allocate regular sessions this week ({task.remaining_hours:.1f}h remaining)."
        return f"Maintain steady progress ahead of deadline ({task.remaining_hours:.1f}h remaining)."
