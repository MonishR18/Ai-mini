"""Constraint-aware AI Study Scheduling Engine for StudyPilot.

Allocates pending academic tasks into time-boxed study sessions with breaks
while respecting daily study hour limits, remaining task effort, approaching
deadlines, and cognitive difficulty balancing across days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

from database.models import AcademicTask, StudyPreference, StudySession, Subject
from utils.helpers import format_time_from_minutes, hours_until, parse_deadline


@dataclass
class ScheduleResult:
    """Output of the study scheduling engine with full explainability."""

    sessions: List[StudySession]
    explanation: str
    daily_summaries: List[Dict[str, object]]
    unallocated_tasks: List[Dict[str, object]]
    total_planned_hours: float


class SchedulingEngine:
    """Generates balanced, deadline-aware multi-day study schedules."""

    def generate_schedule(
        self,
        student_id: int,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        preferences: StudyPreference,
        start_date: Optional[date] = None,
        reference_time: Optional[datetime] = None,
    ) -> ScheduleResult:
        """Build a multi-day study schedule respecting all academic constraints."""
        ref_dt = reference_time or datetime.now()
        plan_start = start_date or ref_dt.date()
        horizon = max(1, int(preferences.planning_horizon_days))
        daily_cap_mins = max(30, int(round(preferences.daily_study_hours * 60)))
        pref_session_mins = max(20, int(preferences.session_duration_minutes))
        break_mins = max(0, int(preferences.break_duration_minutes))
        start_minute_of_day = max(5, min(21, int(preferences.preferred_start_hour))) * 60

        # Filter out completed or zero-effort tasks
        active_tasks = [
            t
            for t in tasks
            if t.status != "Completed" and t.remaining_hours > 0 and t.id is not None
        ]

        if not active_tasks:
            return ScheduleResult(
                sessions=[],
                explanation="No pending academic tasks require scheduling. All tasks are completed.",
                daily_summaries=[],
                unallocated_tasks=[],
                total_planned_hours=0.0,
            )

        # Track remaining minutes per task without mutating persisted task objects
        remaining_mins_by_task: Dict[int, int] = {
            t.id: max(1, int(round(t.remaining_hours * 60)))
            for t in active_tasks
            if t.id is not None
        }

        sessions: List[StudySession] = []
        daily_summaries: List[Dict[str, object]] = []
        max_hard_sessions_per_day = max(1, (daily_cap_mins // pref_session_mins) // 2)

        for day_offset in range(horizon):
            current_day = plan_start + timedelta(days=day_offset)
            day_str = current_day.isoformat()
            used_study_mins = 0
            cursor_minute = start_minute_of_day
            hard_count_today = 0
            task_blocks_today: Dict[int, int] = {}
            subjects_today: List[str] = []
            day_sessions_count = 0
            day_break_mins = 0

            while used_study_mins < daily_cap_mins:
                available_today = daily_cap_mins - used_study_mins
                if available_today < 15:
                    break

                # Select best candidate task for the current slot
                candidate = self._select_next_task(
                    active_tasks=active_tasks,
                    remaining_mins_by_task=remaining_mins_by_task,
                    subjects_by_id=subjects_by_id,
                    current_day=current_day,
                    hard_count_today=hard_count_today,
                    max_hard_sessions_per_day=max_hard_sessions_per_day,
                    task_blocks_today=task_blocks_today,
                    reference_time=ref_dt,
                )
                if candidate is None or candidate.id is None:
                    break

                task_rem = remaining_mins_by_task[candidate.id]
                block_mins = min(pref_session_mins, task_rem, available_today)
                if block_mins <= 0:
                    break

                # Apply break after previous session if another block follows
                has_more_capacity = (used_study_mins + block_mins) < daily_cap_mins
                actual_break = break_mins if has_more_capacity else 0

                start_str = format_time_from_minutes(cursor_minute)
                end_str = format_time_from_minutes(cursor_minute + block_mins)

                subj = subjects_by_id.get(candidate.subject_id)
                subj_name = subj.name if subj else "General"
                is_hard = self._is_hard_task(candidate, subj)
                rationale = self._build_session_rationale(
                    candidate, subj_name, current_day, is_hard, hard_count_today, ref_dt
                )

                sessions.append(
                    StudySession(
                        student_id=student_id,
                        task_id=candidate.id,
                        subject_id=candidate.subject_id,
                        scheduled_date=day_str,
                        start_time=start_str,
                        end_time=end_str,
                        duration_minutes=block_mins,
                        break_minutes=actual_break,
                        session_status="Planned",
                        rationale=rationale,
                    )
                )

                remaining_mins_by_task[candidate.id] -= block_mins
                used_study_mins += block_mins
                cursor_minute += block_mins + actual_break
                day_sessions_count += 1
                day_break_mins += actual_break
                task_blocks_today[candidate.id] = task_blocks_today.get(candidate.id, 0) + 1
                if is_hard:
                    hard_count_today += 1
                if subj_name not in subjects_today:
                    subjects_today.append(subj_name)

            if day_sessions_count > 0:
                daily_summaries.append(
                    {
                        "date": day_str,
                        "sessions": day_sessions_count,
                        "study_hours": round(used_study_mins / 60.0, 2),
                        "break_minutes": day_break_mins,
                        "hard_sessions": hard_count_today,
                        "subjects": subjects_today,
                    }
                )

        unallocated_tasks: List[Dict[str, object]] = []
        for task in active_tasks:
            if task.id is not None and remaining_mins_by_task.get(task.id, 0) > 0:
                rem_hrs = round(remaining_mins_by_task[task.id] / 60.0, 2)
                unallocated_tasks.append(
                    {
                        "task_id": task.id,
                        "title": task.title,
                        "unscheduled_hours": rem_hrs,
                        "deadline": task.deadline,
                        "priority_category": task.priority_category,
                    }
                )

        total_planned_hours = round(sum(s.duration_minutes for s in sessions) / 60.0, 2)
        explanation = self._build_overall_explanation(
            sessions=sessions,
            daily_summaries=daily_summaries,
            unallocated_tasks=unallocated_tasks,
            preferences=preferences,
            total_planned_hours=total_planned_hours,
        )

        return ScheduleResult(
            sessions=sessions,
            explanation=explanation,
            daily_summaries=daily_summaries,
            unallocated_tasks=unallocated_tasks,
            total_planned_hours=total_planned_hours,
        )

    @staticmethod
    def _is_hard_task(task: AcademicTask, subject: Optional[Subject]) -> bool:
        subj_diff = subject.difficulty if subject else task.difficulty
        return task.difficulty >= 4 or subj_diff >= 4

    def _select_next_task(
        self,
        active_tasks: List[AcademicTask],
        remaining_mins_by_task: Dict[int, int],
        subjects_by_id: Dict[int, Subject],
        current_day: date,
        hard_count_today: int,
        max_hard_sessions_per_day: int,
        task_blocks_today: Dict[int, int],
        reference_time: datetime,
    ) -> Optional[AcademicTask]:
        """Select the highest-utility task for the next slot on current_day."""
        candidates = [
            t for t in active_tasks if t.id is not None and remaining_mins_by_task.get(t.id, 0) > 0
        ]
        if not candidates:
            return None

        def score_for_slot(task: AcademicTask) -> tuple[float, float, int]:
            subj = subjects_by_id.get(task.subject_id)
            is_hard = self._is_hard_task(task, subj)
            deadline_dt = parse_deadline(task.deadline)
            hrs_from_ref = hours_until(task.deadline, reference_time=reference_time)
            days_from_plan_day = (deadline_dt.date() - current_day).days

            utility = float(task.priority_score)

            # Strongly prioritize tasks due on or before current_day
            if days_from_plan_day <= 0:
                utility += 35.0
            elif days_from_plan_day == 1:
                utility += 20.0
            elif days_from_plan_day <= 3:
                utility += 8.0

            # Cognitive load balancing: penalize stacking too many hard sessions in one day
            # unless the task is critically urgent (<= 48 hours to deadline)
            if is_hard and hard_count_today >= max_hard_sessions_per_day and hrs_from_ref > 48:
                utility -= 30.0

            # Encourage interleaving across tasks within a day
            blocks_already = task_blocks_today.get(task.id or -1, 0)
            if blocks_already >= 2:
                utility -= 15.0 * blocks_already

            # Tie-break by earliest deadline, then smaller task id
            return (utility, -hrs_from_ref, -(task.id or 0))

        # Check if avoiding hard overload leaves a viable non-hard or urgent option
        ranked = sorted(candidates, key=score_for_slot, reverse=True)
        return ranked[0] if ranked else None

    @staticmethod
    def _build_session_rationale(
        task: AcademicTask,
        subject_name: str,
        scheduled_day: date,
        is_hard: bool,
        hard_count_today: int,
        reference_time: datetime,
    ) -> str:
        hrs_left = hours_until(task.deadline, reference_time=reference_time)
        urgency_note = (
            "overdue recovery"
            if hrs_left <= 0
            else f"deadline in {hrs_left / 24.0:.1f}d"
        )
        balance_note = (
            "balanced cognitive load"
            if is_hard and hard_count_today == 0
            else "priority-ordered allocation"
        )
        return (
            f"{task.priority_category} priority ({task.priority_score:.1f}/100) for {subject_name}; "
            f"{urgency_note}; {balance_note} on {scheduled_day.isoformat()}."
        )

    @staticmethod
    def _build_overall_explanation(
        sessions: List[StudySession],
        daily_summaries: List[Dict[str, object]],
        unallocated_tasks: List[Dict[str, object]],
        preferences: StudyPreference,
        total_planned_hours: float,
    ) -> str:
        lines = [
            f"Generated {len(sessions)} study sessions totaling {total_planned_hours:.1f}h "
            f"across {len(daily_summaries)} active days (daily cap: {preferences.daily_study_hours:.1f}h, "
            f"{preferences.session_duration_minutes}m focus + {preferences.break_duration_minutes}m breaks).",
            "Sessions are ordered by normalized priority score and deadline proximity while "
            "capping hard-subject stacking per day to prevent cognitive fatigue.",
        ]
        if unallocated_tasks:
            overflow_hours = sum(float(u["unscheduled_hours"]) for u in unallocated_tasks)
            lines.append(
                f"Capacity alert: {len(unallocated_tasks)} task(s) have {overflow_hours:.1f}h "
                f"remaining beyond the {preferences.planning_horizon_days}-day horizon; consider increasing daily hours."
            )
        return " ".join(lines)
