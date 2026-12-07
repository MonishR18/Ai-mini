"""Analytics computation service using real SQLite data and Pandas."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd

from database.db import DatabaseManager
from utils.helpers import hours_until


class AnalyticsService:
    """Computes real academic progress, workload, and consistency metrics."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_dashboard_metrics(
        self, student_id: int, reference_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Compute KPI summary metrics directly from persisted student data."""
        ref_dt = reference_time or datetime.now()
        tasks = self.db.list_tasks(student_id)
        subjects = self.db.list_subjects(student_id)
        sessions = self.db.list_study_sessions(student_id)
        prefs = self.db.get_preferences(student_id)

        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.status == "Completed")
        pending_tasks = total_tasks - completed_tasks
        overdue_tasks = [
            t
            for t in tasks
            if t.status != "Completed"
            and (hours_until(t.deadline, ref_dt) <= 0 or t.status == "Missed")
        ]

        total_estimated_hrs = sum(t.estimated_hours for t in tasks)
        total_completed_hrs = sum(
            t.estimated_hours if t.status == "Completed" else t.completed_hours
            for t in tasks
        )
        completion_pct = (
            round((completed_tasks / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0
        )
        effort_pct = (
            round((total_completed_hrs / total_estimated_hrs) * 100.0, 1)
            if total_estimated_hrs > 0
            else 0.0
        )

        today_str = ref_dt.date().isoformat()
        today_planned_mins = sum(
            s.duration_minutes
            for s in sessions
            if s.scheduled_date == today_str and s.session_status in ("Planned", "Completed")
        )
        today_completed_mins = sum(
            s.duration_minutes
            for s in sessions
            if s.scheduled_date == today_str and s.session_status == "Completed"
        )

        # Study consistency: ratio of active days with sessions or completions over planned days
        scheduled_dates = {s.scheduled_date for s in sessions}
        completed_dates = {
            s.scheduled_date for s in sessions if s.session_status == "Completed"
        }
        consistency_pct = (
            round((len(completed_dates) / max(1, len(scheduled_dates))) * 100.0, 1)
            if scheduled_dates
            else 0.0
        )
        # Blend task completion progress if no sessions marked completed yet
        if consistency_pct == 0.0 and completed_tasks > 0:
            consistency_pct = round(min(100.0, effort_pct), 1)

        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "overdue_count": len(overdue_tasks),
            "overdue_tasks": overdue_tasks,
            "total_subjects": len(subjects),
            "completion_pct": completion_pct,
            "effort_completion_pct": effort_pct,
            "total_estimated_hours": round(total_estimated_hrs, 1),
            "total_completed_hours": round(total_completed_hrs, 1),
            "today_target_hours": round(prefs.daily_study_hours, 1),
            "today_planned_hours": round(today_planned_mins / 60.0, 2),
            "today_completed_hours": round(today_completed_mins / 60.0, 2),
            "consistency_pct": consistency_pct,
        }

    def get_subject_progress_df(self, student_id: int) -> pd.DataFrame:
        """Return a DataFrame summarizing task & hour progress per subject."""
        subjects = self.db.list_subjects(student_id)
        tasks = self.db.list_tasks(student_id)
        rows: List[Dict[str, Any]] = []

        for subj in subjects:
            subj_tasks = [t for t in tasks if t.subject_id == subj.id]
            total = len(subj_tasks)
            done = sum(1 for t in subj_tasks if t.status == "Completed")
            est_hrs = sum(t.estimated_hours for t in subj_tasks)
            done_hrs = sum(
                t.estimated_hours if t.status == "Completed" else t.completed_hours
                for t in subj_tasks
            )
            rem_hrs = max(0.0, est_hrs - done_hrs)
            pct = round((done_hrs / est_hrs) * 100.0, 1) if est_hrs > 0 else 0.0
            rows.append(
                {
                    "Subject": subj.name,
                    "Code": subj.code,
                    "Difficulty": subj.difficulty,
                    "Performance (%)": subj.performance_score,
                    "Weak Subject": "Yes" if subj.is_weak else "No",
                    "Total Tasks": total,
                    "Completed": done,
                    "Pending": total - done,
                    "Completed Hours": round(done_hrs, 1),
                    "Remaining Hours": round(rem_hrs, 1),
                    "Progress (%)": pct,
                    "Exam Date": subj.exam_date or "Not Set",
                }
            )
        return pd.DataFrame(rows)

    def get_weekly_study_hours_df(
        self, student_id: int, start_date: Optional[date] = None
    ) -> pd.DataFrame:
        """Return a 7-day DataFrame of planned vs completed study hours."""
        base = start_date or date.today()
        sessions = self.db.list_study_sessions(student_id)
        days = [base + timedelta(days=i) for i in range(7)]
        rows: List[Dict[str, Any]] = []

        for d in days:
            d_str = d.isoformat()
            day_sessions = [s for s in sessions if s.scheduled_date == d_str]
            planned_hrs = sum(
                s.duration_minutes
                for s in day_sessions
                if s.session_status in ("Planned", "Completed")
            ) / 60.0
            completed_hrs = sum(
                s.duration_minutes
                for s in day_sessions
                if s.session_status == "Completed"
            ) / 60.0
            rows.append(
                {
                    "Date": d_str,
                    "Day": d.strftime("%a %d"),
                    "Planned Hours": round(planned_hrs, 2),
                    "Completed Hours": round(completed_hrs, 2),
                    "Sessions": len(day_sessions),
                }
            )
        return pd.DataFrame(rows)

    def get_upcoming_deadlines_df(
        self, student_id: int, reference_time: Optional[datetime] = None
    ) -> pd.DataFrame:
        """Return active tasks sorted by deadline urgency."""
        ref_dt = reference_time or datetime.now()
        tasks = [t for t in self.db.list_tasks(student_id) if t.status != "Completed"]
        subjects_by_id = {s.id: s.name for s in self.db.list_subjects(student_id)}
        rows: List[Dict[str, Any]] = []

        for t in sorted(tasks, key=lambda x: hours_until(x.deadline, ref_dt)):
            hrs = hours_until(t.deadline, ref_dt)
            rows.append(
                {
                    "Task": t.title,
                    "Subject": subjects_by_id.get(t.subject_id, "General"),
                    "Type": t.task_type,
                    "Deadline": t.deadline[:16].replace("T", " "),
                    "Hours Left": round(hrs, 1),
                    "Remaining Effort (h)": t.remaining_hours,
                    "Priority": t.priority_category,
                    "Score": t.priority_score,
                    "Status": "Overdue" if hrs <= 0 else t.status,
                }
            )
        return pd.DataFrame(rows)
