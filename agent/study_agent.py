"""Core Intelligent AI Agent for StudyPilot.

Implements the complete autonomous agent loop:
Perception -> State Analysis -> Decision-Making -> Action -> Feedback -> Adaptation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from agent.adaptive_engine import AdaptationReport, AdaptiveEngine, AgentStateSnapshot
from agent.decision_logger import DecisionLogger
from agent.priority_engine import PriorityEngine, PriorityEvaluation
from agent.recommendation_engine import RecommendationEngine, RecommendationItem
from agent.scheduling_engine import ScheduleResult, SchedulingEngine
from database.db import DatabaseManager
from database.models import (
    AcademicTask,
    AgentDecisionRecord,
    Student,
    StudyPreference,
    StudySession,
    Subject,
    current_timestamp,
)
from utils.helpers import days_until, hours_until


@dataclass
class AgentObservation:
    """Snapshot of raw academic data perceived from the environment (SQLite)."""

    student: Student
    preferences: StudyPreference
    subjects: List[Subject]
    subjects_by_id: Dict[int, Subject]
    tasks: List[AcademicTask]
    sessions: List[StudySession]
    observed_at: datetime


@dataclass
class StateAnalysis:
    """Structured diagnostic assessment of the student's academic situation."""

    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    overdue_tasks: List[AcademicTask]
    urgent_48h_tasks: List[AcademicTask]
    weak_subjects: List[Subject]
    upcoming_exams: List[Dict[str, Any]]
    total_remaining_hours: float
    horizon_capacity_hours: float
    workload_ratio: float
    workload_status: str  # Balanced | Tight | Overloaded | Clear
    summary_text: str


@dataclass
class AgentInternalState:
    """Tracks the agent's live internal beliefs, status, and latest outputs."""

    status: str = "Idle"  # Idle | Observing | Analysing | Planning | Adapting | Ready
    last_cycle_id: Optional[str] = None
    last_run_at: Optional[str] = None
    last_observation: Optional[AgentObservation] = None
    last_analysis: Optional[StateAnalysis] = None
    last_priorities: Dict[int, PriorityEvaluation] = field(default_factory=dict)
    last_schedule: Optional[ScheduleResult] = None
    last_recommendations: List[RecommendationItem] = field(default_factory=list)
    last_adaptation: Optional[AdaptationReport] = None
    last_snapshot: Optional[AgentStateSnapshot] = None
    pending_feedback_queue: List[Dict[str, str]] = field(default_factory=list)


@dataclass
class AgentExecutionResult:
    """Complete result returned after an autonomous planning or adaptation cycle."""

    cycle_id: str
    observation: AgentObservation
    analysis: StateAnalysis
    priorities: Dict[int, PriorityEvaluation]
    schedule: ScheduleResult
    recommendations: List[RecommendationItem]
    decision_record: AgentDecisionRecord
    adaptation_report: Optional[AdaptationReport] = None


class StudyPilotAgent:
    """Autonomous, explainable academic study-planning AI agent."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.priority_engine = PriorityEngine()
        self.scheduling_engine = SchedulingEngine()
        self.recommendation_engine = RecommendationEngine()
        self.adaptive_engine = AdaptiveEngine()
        self.decision_logger = DecisionLogger(db)
        self.state = AgentInternalState()

    # ------------------------------------------------------------------
    # 1. PERCEPTION
    # ------------------------------------------------------------------
    def observe(
        self,
        student_id: Optional[int] = None,
        reference_time: Optional[datetime] = None,
    ) -> AgentObservation:
        """Perceive current student profile, preferences, subjects, tasks, and sessions."""
        self.state.status = "Observing"
        student = self.db.get_primary_student() if student_id is None else self._get_student_or_primary(student_id)
        if student is None or student.id is None:
            raise ValueError("No student profile found in database.")

        preferences = self.db.get_preferences(student.id)
        self.priority_engine.update_weights(preferences.priority_weights)

        subjects = self.db.list_subjects(student.id)
        subjects_by_id = {s.id: s for s in subjects if s.id is not None}
        tasks = self.db.list_tasks(student.id)
        sessions = self.db.list_study_sessions(student.id)

        obs = AgentObservation(
            student=student,
            preferences=preferences,
            subjects=subjects,
            subjects_by_id=subjects_by_id,
            tasks=tasks,
            sessions=sessions,
            observed_at=reference_time or datetime.now(),
        )
        self.state.last_observation = obs
        return obs

    def _get_student_or_primary(self, student_id: int) -> Optional[Student]:
        student = self.db.get_primary_student()
        if student and student.id == student_id:
            return student
        return student

    # ------------------------------------------------------------------
    # 2. STATE ANALYSIS
    # ------------------------------------------------------------------
    def analyse_state(self, observation: Optional[AgentObservation] = None) -> StateAnalysis:
        """Evaluate urgent tasks, weak subjects, exam proximity, and workload balance."""
        self.state.status = "Analysing"
        obs = observation or self.observe()
        ref_dt = obs.observed_at

        completed = [t for t in obs.tasks if t.status == "Completed"]
        pending = [t for t in obs.tasks if t.status != "Completed"]
        overdue = [
            t
            for t in pending
            if hours_until(t.deadline, ref_dt) <= 0 or t.status == "Missed"
        ]
        urgent_48h = [
            t
            for t in pending
            if 0 < hours_until(t.deadline, ref_dt) <= 48
        ]
        weak_subjects = [s for s in obs.subjects if s.is_weak]

        upcoming_exams: List[Dict[str, Any]] = []
        for subj in obs.subjects:
            if subj.exam_date:
                d_left = days_until(subj.exam_date, reference_date=ref_dt.date())
                if d_left is not None and d_left >= 0:
                    upcoming_exams.append(
                        {
                            "subject": subj.name,
                            "exam_date": subj.exam_date,
                            "days_remaining": d_left,
                            "difficulty": subj.difficulty,
                            "performance_score": subj.performance_score,
                        }
                    )
        upcoming_exams.sort(key=lambda e: e["days_remaining"])

        total_rem_hrs = round(sum(t.remaining_hours for t in pending), 2)
        horizon_cap_hrs = round(
            obs.preferences.daily_study_hours * obs.preferences.planning_horizon_days,
            2,
        )
        workload_ratio = round(total_rem_hrs / horizon_cap_hrs, 2) if horizon_cap_hrs > 0 else 0.0

        if not pending:
            workload_status = "Clear"
        elif workload_ratio > 1.0 or overdue:
            workload_status = "Overloaded"
        elif workload_ratio >= 0.75 or urgent_48h:
            workload_status = "Tight"
        else:
            workload_status = "Balanced"

        weak_names = ", ".join(s.name for s in weak_subjects) if weak_subjects else "None"
        summary_text = (
            f"Workload status: {workload_status} ({total_rem_hrs:.1f}h pending vs "
            f"{horizon_cap_hrs:.1f}h capacity over {obs.preferences.planning_horizon_days}d). "
            f"Overdue tasks: {len(overdue)}, Due <=48h: {len(urgent_48h)}, "
            f"Weak subjects: {weak_names}."
        )

        analysis = StateAnalysis(
            total_tasks=len(obs.tasks),
            completed_tasks=len(completed),
            pending_tasks=len(pending),
            overdue_tasks=overdue,
            urgent_48h_tasks=urgent_48h,
            weak_subjects=weak_subjects,
            upcoming_exams=upcoming_exams,
            total_remaining_hours=total_rem_hrs,
            horizon_capacity_hours=horizon_cap_hrs,
            workload_ratio=workload_ratio,
            workload_status=workload_status,
            summary_text=summary_text,
        )
        self.state.last_analysis = analysis
        return analysis

    # ------------------------------------------------------------------
    # 3. DECISION-MAKING (PRIORITIES & RECOMMENDATIONS)
    # ------------------------------------------------------------------
    def calculate_priorities(
        self,
        observation: Optional[AgentObservation] = None,
        persist: bool = True,
    ) -> Dict[int, PriorityEvaluation]:
        """Compute normalized weighted priority scores for all tasks."""
        obs = observation or self.state.last_observation or self.observe()
        evaluations = self.priority_engine.evaluate_all(
            tasks=obs.tasks,
            subjects_by_id=obs.subjects_by_id,
            reference_time=obs.observed_at,
        )
        if persist:
            for task in obs.tasks:
                self.db.update_task(task)
        self.state.last_priorities = evaluations
        return evaluations

    def recommend_next_action(
        self,
        observation: Optional[AgentObservation] = None,
        sessions: Optional[List[StudySession]] = None,
    ) -> List[RecommendationItem]:
        """Determine the best next task and generate all 6 core recommendations."""
        obs = observation or self.state.last_observation or self.observe()
        active_sessions = sessions if sessions is not None else obs.sessions
        recs = self.recommendation_engine.generate_recommendations(
            tasks=obs.tasks,
            subjects_by_id=obs.subjects_by_id,
            sessions=active_sessions,
            preferences=obs.preferences,
            reference_time=obs.observed_at,
        )
        self.state.last_recommendations = recs
        return recs

    # ------------------------------------------------------------------
    # 4. ACTION (STUDY PLAN GENERATION & FULL CYCLE EXECUTION)
    # ------------------------------------------------------------------
    def generate_study_plan(
        self,
        observation: Optional[AgentObservation] = None,
        start_date: Optional[date] = None,
        persist: bool = True,
    ) -> ScheduleResult:
        """Generate a personalized study schedule and optionally persist sessions."""
        self.state.status = "Planning"
        obs = observation or self.state.last_observation or self.observe()
        if obs.student.id is None:
            raise ValueError("Student must have an id to generate a plan.")

        schedule_result = self.scheduling_engine.generate_schedule(
            student_id=obs.student.id,
            tasks=obs.tasks,
            subjects_by_id=obs.subjects_by_id,
            preferences=obs.preferences,
            start_date=start_date or obs.observed_at.date(),
            reference_time=obs.observed_at,
        )
        if persist:
            saved_sessions = self.db.replace_planned_sessions(
                obs.student.id, schedule_result.sessions
            )
            schedule_result.sessions = saved_sessions
            obs.sessions = self.db.list_study_sessions(obs.student.id)

        self.state.last_schedule = schedule_result
        return schedule_result

    def execute_action(
        self,
        trigger_event: str = "manual_planning_cycle",
        student_id: Optional[int] = None,
        reference_time: Optional[datetime] = None,
    ) -> AgentExecutionResult:
        """Run a full Perception -> Analysis -> Decision -> Action -> Log cycle."""
        obs = self.observe(student_id=student_id, reference_time=reference_time)
        analysis = self.analyse_state(obs)
        priorities = self.calculate_priorities(obs, persist=True)
        schedule = self.generate_study_plan(obs, persist=True)
        recommendations = self.recommend_next_action(obs, sessions=obs.sessions)

        cycle_id = self.decision_logger.new_cycle_id()
        next_rec = recommendations[0] if recommendations else None
        decision_made = (
            next_rec.headline
            if next_rec
            else "No active tasks to schedule."
        )
        obs_summary = (
            f"Observed {len(obs.subjects)} subjects, {len(obs.tasks)} tasks "
            f"({analysis.pending_tasks} pending, {analysis.completed_tasks} completed), "
            f"daily capacity {obs.preferences.daily_study_hours:.1f}h."
        )
        reasoning = (
            f"Scored tasks via weighted factors {self.priority_engine.weights}. "
            f"{schedule.explanation}"
        )
        action_taken = (
            f"Updated {len(priorities)} task priority scores and generated "
            f"{len(schedule.sessions)} study sessions ({schedule.total_planned_hours:.1f}h)."
        )

        record = self.decision_logger.record_cycle(
            student_id=obs.student.id or 1,
            cycle_id=cycle_id,
            trigger_event=trigger_event,
            observation_summary=obs_summary,
            state_analysis=analysis.summary_text,
            decision_made=decision_made,
            reasoning=reasoning,
            action_taken=action_taken,
        )

        self.state.last_cycle_id = cycle_id
        self.state.last_run_at = current_timestamp()
        self.state.last_snapshot = self.adaptive_engine.capture_snapshot(
            tasks=obs.tasks,
            sessions=obs.sessions,
            daily_study_hours=obs.preferences.daily_study_hours,
        )
        self.state.status = "Ready"

        return AgentExecutionResult(
            cycle_id=cycle_id,
            observation=obs,
            analysis=analysis,
            priorities=priorities,
            schedule=schedule,
            recommendations=recommendations,
            decision_record=record,
        )

    # ------------------------------------------------------------------
    # 5 & 6. FEEDBACK & ADAPTATION
    # ------------------------------------------------------------------
    def receive_feedback(
        self,
        event_type: str,
        feedback_summary: str,
        student_id: Optional[int] = None,
        reference_time: Optional[datetime] = None,
    ) -> AgentExecutionResult:
        """Ingest environment feedback and autonomously adapt priorities and schedule."""
        self.state.pending_feedback_queue.append(
            {"event_type": event_type, "summary": feedback_summary}
        )
        return self.adapt_plan(
            event_type=event_type,
            feedback_summary=feedback_summary,
            student_id=student_id,
            reference_time=reference_time,
        )

    def adapt_plan(
        self,
        event_type: str,
        feedback_summary: str,
        student_id: Optional[int] = None,
        reference_time: Optional[datetime] = None,
    ) -> AgentExecutionResult:
        """Reassess state after feedback, recalculate priorities, reschedule, and explain diff."""
        self.state.status = "Adapting"
        # Capture previous snapshot from stored DB / previous state before re-planning
        pre_obs = self.observe(student_id=student_id, reference_time=reference_time)
        before_snapshot = self.state.last_snapshot or self.adaptive_engine.capture_snapshot(
            tasks=pre_obs.tasks,
            sessions=pre_obs.sessions,
            daily_study_hours=pre_obs.preferences.daily_study_hours,
        )

        # Re-run full analysis, priority recalculation, and schedule regeneration
        analysis = self.analyse_state(pre_obs)
        priorities = self.calculate_priorities(pre_obs, persist=True)
        schedule = self.generate_study_plan(pre_obs, persist=True)
        recommendations = self.recommend_next_action(pre_obs, sessions=pre_obs.sessions)

        after_snapshot = self.adaptive_engine.capture_snapshot(
            tasks=pre_obs.tasks,
            sessions=pre_obs.sessions,
            daily_study_hours=pre_obs.preferences.daily_study_hours,
        )

        adaptation_report = self.adaptive_engine.compare_and_explain(
            event_type=event_type,
            feedback_summary=feedback_summary,
            before=before_snapshot,
            after=after_snapshot,
        )

        cycle_id = self.decision_logger.new_cycle_id()
        next_rec = recommendations[0] if recommendations else None
        decision_made = next_rec.headline if next_rec else "All tasks complete."
        obs_summary = (
            f"Feedback event '{event_type}': {feedback_summary}. "
            f"Observed {analysis.pending_tasks} pending tasks and {analysis.completed_tasks} completed."
        )
        action_taken = (
            f"Adapted plan: recalculated {len(priorities)} priorities and regenerated "
            f"{len(schedule.sessions)} sessions ({schedule.total_planned_hours:.1f}h)."
        )

        record = self.decision_logger.record_cycle(
            student_id=pre_obs.student.id or 1,
            cycle_id=cycle_id,
            trigger_event=f"feedback:{event_type}",
            observation_summary=obs_summary,
            state_analysis=analysis.summary_text,
            decision_made=decision_made,
            reasoning=schedule.explanation,
            action_taken=action_taken,
            feedback_received=feedback_summary,
            adaptation_applied=True,
            adaptation_details=adaptation_report.explanation,
        )

        self.state.last_adaptation = adaptation_report
        self.state.last_cycle_id = cycle_id
        self.state.last_run_at = current_timestamp()
        self.state.last_snapshot = after_snapshot
        self.state.status = "Ready"
        self.state.pending_feedback_queue.clear()

        return AgentExecutionResult(
            cycle_id=cycle_id,
            observation=pre_obs,
            analysis=analysis,
            priorities=priorities,
            schedule=schedule,
            recommendations=recommendations,
            decision_record=record,
            adaptation_report=adaptation_report,
        )

    def explain_decision(self, student_id: Optional[int] = None) -> Dict[str, Any]:
        """Return an explainable summary of the agent's latest reasoning cycle."""
        student = self.db.get_primary_student() if student_id is None else self._get_student_or_primary(student_id)
        if student is None or student.id is None:
            return {"status": self.state.status, "message": "No student profile configured."}

        history = self.decision_logger.get_history(student.id, limit=1)
        latest = history[0] if history else None
        return {
            "agent_status": self.state.status,
            "last_cycle_id": latest.cycle_id if latest else self.state.last_cycle_id,
            "trigger_event": latest.trigger_event if latest else "None",
            "observation": latest.observation_summary if latest else "No observations logged yet.",
            "state_analysis": latest.state_analysis if latest else "Run agent to analyze state.",
            "decision_made": latest.decision_made if latest else "None",
            "reasoning": latest.reasoning if latest else "None",
            "action_taken": latest.action_taken if latest else "None",
            "adaptation_applied": latest.adaptation_applied if latest else False,
            "adaptation_details": latest.adaptation_details if latest else "",
            "created_at": latest.created_at if latest else None,
        }
