"""Intelligent Recommendation Engine for StudyPilot.

Computes deterministic, data-backed answers to key student planning questions
using live tasks, subjects, study sessions, and agent state analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Optional

from database.models import AcademicTask, StudyPreference, StudySession, Subject
from utils.helpers import days_until, hours_until


@dataclass
class RecommendationItem:
    """Structured recommendation answering a specific academic question."""

    key: str
    question: str
    headline: str
    explanation: str
    action_step: str
    severity: str  # info | warning | critical | success


class RecommendationEngine:
    """Generates data-driven academic recommendations from student state."""

    def generate_recommendations(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        sessions: List[StudySession],
        preferences: StudyPreference,
        reference_time: Optional[datetime] = None,
    ) -> List[RecommendationItem]:
        """Answer all six core student decision questions."""
        ref_dt = reference_time or datetime.now()
        return [
            self.what_to_study_next(tasks, subjects_by_id, ref_dt),
            self.which_subject_needs_attention(tasks, subjects_by_id, ref_dt),
            self.most_urgent_deadline(tasks, subjects_by_id, ref_dt),
            self.am_i_falling_behind(tasks, preferences, ref_dt),
            self.what_to_complete_today(tasks, sessions, subjects_by_id, ref_dt),
            self.how_to_reorganise_schedule(tasks, subjects_by_id, preferences, ref_dt),
        ]

    def what_to_study_next(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        reference_time: datetime,
    ) -> RecommendationItem:
        active = [t for t in tasks if t.status != "Completed" and t.remaining_hours > 0]
        if not active:
            return RecommendationItem(
                key="next_task",
                question="What should I study next?",
                headline="All pending tasks are complete!",
                explanation="There are no unfinished tasks in your academic queue.",
                action_step="Review upcoming exam notes or add new study goals.",
                severity="success",
            )

        top = sorted(
            active,
            key=lambda t: (-t.priority_score, hours_until(t.deadline, reference_time)),
        )[0]
        subj = subjects_by_id.get(top.subject_id)
        subj_name = subj.name if subj else "General"
        hrs = hours_until(top.deadline, reference_time)
        due_text = f"overdue by {abs(hrs):.1f}h" if hrs <= 0 else f"due in {hrs / 24.0:.1f} days"
        return RecommendationItem(
            key="next_task",
            question="What should I study next?",
            headline=f"{top.title} ({subj_name}) — Priority {top.priority_score:.1f}/100",
            explanation=(
                f"Ranked #1 ({top.priority_category}) because it is {due_text} with "
                f"{top.remaining_hours:.1f}h remaining. {top.priority_reason}"
            ),
            action_step=top.recommended_action or f"Start a {min(50, int(top.remaining_hours * 60))}m focus session now.",
            severity="critical" if top.priority_category == "Critical" else "info",
        )

    def which_subject_needs_attention(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        reference_time: datetime,
    ) -> RecommendationItem:
        if not subjects_by_id:
            return RecommendationItem(
                key="weak_subject",
                question="Which subject requires more attention?",
                headline="No subjects configured yet.",
                explanation="Add subjects with difficulty, performance scores, and exam dates.",
                action_step="Visit 'My Subjects' to register your current courses.",
                severity="info",
            )

        attention_scores: List[tuple[float, Subject, float, int]] = []
        ref_date = reference_time.date()
        for subj in subjects_by_id.values():
            subj_tasks = [t for t in tasks if t.subject_id == subj.id and t.status != "Completed"]
            pending_hrs = sum(t.remaining_hours for t in subj_tasks)
            weakness = (100.0 - subj.performance_score) / 100.0
            diff_norm = subj.difficulty / 5.0
            exam_days = days_until(subj.exam_date, reference_date=ref_date)
            exam_pressure = 0.0
            if exam_days is not None and exam_days >= 0:
                exam_pressure = max(0.0, 1.0 - min(exam_days, 30) / 30.0)
            attention_index = (
                weakness * 45.0
                + diff_norm * 20.0
                + min(pending_hrs / 10.0, 1.0) * 20.0
                + exam_pressure * 15.0
            )
            attention_scores.append((attention_index, subj, pending_hrs, len(subj_tasks)))

        attention_scores.sort(key=lambda item: item[0], reverse=True)
        score, top_subj, pending_hrs, open_count = attention_scores[0]
        exam_note = (
            f" Exam scheduled on {top_subj.exam_date}."
            if top_subj.exam_date
            else ""
        )
        return RecommendationItem(
            key="weak_subject",
            question="Which subject requires more attention?",
            headline=f"{top_subj.name} (Performance: {top_subj.performance_score:.0f}%, Difficulty: {top_subj.difficulty}/5)",
            explanation=(
                f"Attention index {score:.1f}/100 due to {open_count} open task(s) "
                f"totaling {pending_hrs:.1f}h remaining.{exam_note}"
            ),
            action_step=(
                f"Dedicate extra weekly review blocks to {top_subj.name} and break complex topics "
                f"into shorter focused sessions."
            ),
            severity="warning" if top_subj.is_weak or score >= 50 else "info",
        )

    def most_urgent_deadline(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        reference_time: datetime,
    ) -> RecommendationItem:
        active = [t for t in tasks if t.status != "Completed"]
        if not active:
            return RecommendationItem(
                key="urgent_deadline",
                question="Which deadline is most urgent?",
                headline="No pending deadlines.",
                explanation="All recorded tasks have been completed.",
                action_step="Keep your task list updated as new coursework arrives.",
                severity="success",
            )

        soonest = sorted(active, key=lambda t: hours_until(t.deadline, reference_time))[0]
        hrs = hours_until(soonest.deadline, reference_time)
        subj = subjects_by_id.get(soonest.subject_id)
        subj_name = subj.name if subj else "General"
        if hrs <= 0:
            timing = f"Overdue by {abs(hrs):.1f} hours"
            severity = "critical"
        elif hrs <= 48:
            timing = f"Due in {hrs:.1f} hours ({soonest.deadline[:10]})"
            severity = "critical"
        else:
            timing = f"Due in {hrs / 24.0:.1f} days ({soonest.deadline[:10]})"
            severity = "warning" if hrs <= 96 else "info"

        return RecommendationItem(
            key="urgent_deadline",
            question="Which deadline is most urgent?",
            headline=f"{soonest.title} ({subj_name}) — {timing}",
            explanation=(
                f"Estimated remaining effort: {soonest.remaining_hours:.1f}h "
                f"(Importance: {soonest.importance}/5, Status: {soonest.status})."
            ),
            action_step=f"Prioritize finishing '{soonest.title}' before taking on lower-urgency work.",
            severity=severity,
        )

    def am_i_falling_behind(
        self,
        tasks: List[AcademicTask],
        preferences: StudyPreference,
        reference_time: datetime,
    ) -> RecommendationItem:
        active = [t for t in tasks if t.status != "Completed"]
        overdue = [t for t in active if hours_until(t.deadline, reference_time) <= 0 or t.status == "Missed"]
        due_soon = [
            t
            for t in active
            if 0 < hours_until(t.deadline, reference_time) <= 72
        ]
        hours_needed_72h = sum(t.remaining_hours for t in due_soon) + sum(t.remaining_hours for t in overdue)
        capacity_72h = preferences.daily_study_hours * 3.0

        if overdue:
            return RecommendationItem(
                key="falling_behind",
                question="Am I falling behind?",
                headline=f"Yes — {len(overdue)} overdue task(s) detected.",
                explanation=(
                    f"You have {len(overdue)} overdue/missed task(s) and {hours_needed_72h:.1f}h of "
                    f"urgent work against {capacity_72h:.1f}h of 3-day capacity."
                ),
                action_step=(
                    "Clear overdue tasks first and temporarily raise daily study hours by 1-2h "
                    "until backlog drops below capacity."
                ),
                severity="critical",
            )

        if hours_needed_72h > capacity_72h and capacity_72h > 0:
            deficit = hours_needed_72h - capacity_72h
            return RecommendationItem(
                key="falling_behind",
                question="Am I falling behind?",
                headline=f"At risk — 72h workload exceeds capacity by {deficit:.1f}h.",
                explanation=(
                    f"Upcoming 3-day tasks require {hours_needed_72h:.1f}h, while your configured "
                    f"daily target ({preferences.daily_study_hours:.1f}h/day) provides {capacity_72h:.1f}h."
                ),
                action_step="Start early today and add at least one extra study session over the next 3 days.",
                severity="warning",
            )

        return RecommendationItem(
            key="falling_behind",
            question="Am I falling behind?",
            headline="On track — no overdue tasks and capacity is sufficient.",
            explanation=(
                f"72h urgent workload ({hours_needed_72h:.1f}h) fits comfortably within your "
                f"3-day capacity ({capacity_72h:.1f}h)."
            ),
            action_step="Follow today's AI-scheduled sessions to maintain momentum.",
            severity="success",
        )

    def what_to_complete_today(
        self,
        tasks: List[AcademicTask],
        sessions: List[StudySession],
        subjects_by_id: Dict[int, Subject],
        reference_time: datetime,
    ) -> RecommendationItem:
        today_str = reference_time.date().isoformat()
        today_sessions = [
            s for s in sessions if s.scheduled_date == today_str and s.session_status == "Planned"
        ]
        tasks_by_id = {t.id: t for t in tasks if t.id is not None}

        if today_sessions:
            total_mins = sum(s.duration_minutes for s in today_sessions)
            task_names: List[str] = []
            for s in today_sessions:
                t = tasks_by_id.get(s.task_id)
                subj = subjects_by_id.get(s.subject_id)
                label = f"{t.title if t else 'Task'} ({s.start_time}-{s.end_time}, {subj.name if subj else ''})"
                if label not in task_names:
                    task_names.append(label)
            return RecommendationItem(
                key="today_plan",
                question="What should I complete today?",
                headline=f"{len(today_sessions)} planned session(s) today ({total_mins / 60.0:.1f}h total).",
                explanation="Today's sequence: " + " -> ".join(task_names[:4]) + ("..." if len(task_names) > 4 else ""),
                action_step="Complete the first scheduled block now and mark progress as you finish.",
                severity="info",
            )

        active = [t for t in tasks if t.status != "Completed" and t.remaining_hours > 0]
        if not active:
            return RecommendationItem(
                key="today_plan",
                question="What should I complete today?",
                headline="No tasks pending for today.",
                explanation="All tasks are completed.",
                action_step="Use today for light revision or rest.",
                severity="success",
            )

        top_two = sorted(active, key=lambda t: -t.priority_score)[:2]
        names = ", ".join(f"'{t.title}' ({t.priority_category})" for t in top_two)
        return RecommendationItem(
            key="today_plan",
            question="What should I complete today?",
            headline=f"Focus on top-priority work: {names}",
            explanation="No active sessions are currently persisted for today; run the AI Study Planner to lock in time slots.",
            action_step="Click 'Generate / Refresh AI Study Plan' to allocate today's sessions.",
            severity="warning",
        )

    def how_to_reorganise_schedule(
        self,
        tasks: List[AcademicTask],
        subjects_by_id: Dict[int, Subject],
        preferences: StudyPreference,
        reference_time: datetime,
    ) -> RecommendationItem:
        active = [t for t in tasks if t.status != "Completed" and t.remaining_hours > 0]
        if not active:
            return RecommendationItem(
                key="reorganise",
                question="How should I reorganise my schedule?",
                headline="No reorganisation needed.",
                explanation="Your active queue is clear.",
                action_step="Add new tasks whenever assigned.",
                severity="success",
            )

        total_rem = sum(t.remaining_hours for t in active)
        horizon_cap = preferences.daily_study_hours * preferences.planning_horizon_days
        hard_tasks = [
            t for t in active
            if t.difficulty >= 4 or (t.subject_id in subjects_by_id and subjects_by_id[t.subject_id].difficulty >= 4)
        ]

        if total_rem > horizon_cap:
            extra_per_day = (total_rem - horizon_cap) / max(1, preferences.planning_horizon_days)
            return RecommendationItem(
                key="reorganise",
                question="How should I reorganise my schedule?",
                headline=f"Increase daily hours by ~{extra_per_day:.1f}h or extend horizon.",
                explanation=(
                    f"Total remaining effort ({total_rem:.1f}h) exceeds your {preferences.planning_horizon_days}-day "
                    f"capacity ({horizon_cap:.1f}h). Front-load Critical tasks and defer Low-priority study."
                ),
                action_step=(
                    f"Adjust Daily Study Hours from {preferences.daily_study_hours:.1f}h to "
                    f"{min(12.0, preferences.daily_study_hours + extra_per_day):.1f}h in Settings."
                ),
                severity="warning",
            )

        if len(hard_tasks) >= 3:
            return RecommendationItem(
                key="reorganise",
                question="How should I reorganise my schedule?",
                headline="Interleave difficult subjects across separate days.",
                explanation=(
                    f"You have {len(hard_tasks)} high-difficulty tasks pending. Mixing them with "
                    f"medium/easy tasks prevents burnout while meeting deadlines."
                ),
                action_step="Use the AI Planner's balanced schedule to cap consecutive hard sessions.",
                severity="info",
            )

        return RecommendationItem(
            key="reorganise",
            question="How should I reorganise my schedule?",
            headline="Current allocation is well balanced.",
            explanation=(
                f"Remaining workload ({total_rem:.1f}h) fits within your {horizon_cap:.1f}h planning window."
            ),
            action_step="Keep 10-minute breaks between 50-minute focus blocks and update task progress daily.",
            severity="success",
        )
