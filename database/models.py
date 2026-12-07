"""Domain data models for StudyPilot.

Defines typed dataclasses representing the persistent academic entities and
agent artifacts stored in SQLite.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Optional


DEFAULT_PRIORITY_WEIGHTS: Dict[str, float] = {
    "urgency": 0.30,
    "importance": 0.20,
    "difficulty": 0.15,
    "effort": 0.10,
    "weakness": 0.15,
    "completion_gap": 0.10,
}


def current_timestamp() -> str:
    """Return the current local timestamp formatted as an ISO-8601 string."""
    return datetime.now().replace(microsecond=0).isoformat()


@dataclass
class Student:
    """Represents a student profile."""

    name: str
    course: str
    semester: str
    id: Optional[int] = None
    created_at: str = field(default_factory=current_timestamp)
    updated_at: str = field(default_factory=current_timestamp)


@dataclass
class StudyPreference:
    """Represents a student's scheduling and scoring preferences."""

    student_id: int
    daily_study_hours: float = 4.0
    session_duration_minutes: int = 50
    break_duration_minutes: int = 10
    preferred_start_hour: int = 9
    planning_horizon_days: int = 7
    priority_weights: Dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_PRIORITY_WEIGHTS)
    )
    id: Optional[int] = None
    updated_at: str = field(default_factory=current_timestamp)


@dataclass
class Subject:
    """Represents an academic subject with difficulty, exam date, and performance."""

    student_id: int
    name: str
    difficulty: int  # 1 (Very Easy) to 5 (Very Hard)
    performance_score: float = 70.0  # 0 to 100
    code: str = ""
    is_weak: bool = False
    exam_date: Optional[str] = None  # YYYY-MM-DD
    target_hours_per_week: float = 4.0
    id: Optional[int] = None
    created_at: str = field(default_factory=current_timestamp)
    updated_at: str = field(default_factory=current_timestamp)

    def __post_init__(self) -> None:
        if not 1 <= int(self.difficulty) <= 5:
            raise ValueError("Subject difficulty must be between 1 and 5.")
        if not 0.0 <= float(self.performance_score) <= 100.0:
            raise ValueError("Performance score must be between 0 and 100.")
        self.difficulty = int(self.difficulty)
        self.performance_score = float(self.performance_score)
        # Automatically mark as weak if performance is below 60% or explicitly flagged
        self.is_weak = bool(self.is_weak or self.performance_score < 60.0)


@dataclass
class AcademicTask:
    """Represents a study task, assignment, or exam preparation item."""

    student_id: int
    subject_id: int
    title: str
    deadline: str  # ISO date or datetime string
    estimated_hours: float
    difficulty: int  # 1 to 5
    importance: int  # 1 to 5
    topic: str = ""
    task_type: str = "Study"  # Study | Assignment | Exam Prep
    completed_hours: float = 0.0
    status: str = "Pending"  # Pending | In Progress | Completed | Missed
    priority_score: float = 0.0
    priority_category: str = "Medium"  # Critical | High | Medium | Low
    priority_reason: str = ""
    recommended_action: str = ""
    completed_at: Optional[str] = None
    id: Optional[int] = None
    created_at: str = field(default_factory=current_timestamp)
    updated_at: str = field(default_factory=current_timestamp)

    VALID_TYPES = ("Study", "Assignment", "Exam Prep")
    VALID_STATUSES = ("Pending", "In Progress", "Completed", "Missed")

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("Task title cannot be empty.")
        if float(self.estimated_hours) <= 0:
            raise ValueError("Estimated hours must be greater than 0.")
        if float(self.completed_hours) < 0:
            raise ValueError("Completed hours cannot be negative.")
        if not 1 <= int(self.difficulty) <= 5:
            raise ValueError("Task difficulty must be between 1 and 5.")
        if not 1 <= int(self.importance) <= 5:
            raise ValueError("Task importance must be between 1 and 5.")
        if self.task_type not in self.VALID_TYPES:
            raise ValueError(f"Task type must be one of {self.VALID_TYPES}.")
        if self.status not in self.VALID_STATUSES:
            raise ValueError(f"Task status must be one of {self.VALID_STATUSES}.")
        self.estimated_hours = float(self.estimated_hours)
        self.completed_hours = min(float(self.completed_hours), self.estimated_hours)
        self.difficulty = int(self.difficulty)
        self.importance = int(self.importance)

    @property
    def remaining_hours(self) -> float:
        """Return remaining effort in hours, bounded below by zero."""
        if self.status == "Completed":
            return 0.0
        return round(max(0.0, self.estimated_hours - self.completed_hours), 2)

    @property
    def completion_ratio(self) -> float:
        """Return completion ratio in [0.0, 1.0]."""
        if self.status == "Completed":
            return 1.0
        if self.estimated_hours <= 0:
            return 0.0
        return min(1.0, max(0.0, self.completed_hours / self.estimated_hours))


@dataclass
class StudySession:
    """Represents a scheduled study block generated by the AI planner."""

    student_id: int
    task_id: int
    subject_id: int
    scheduled_date: str  # YYYY-MM-DD
    start_time: str  # HH:MM
    end_time: str  # HH:MM
    duration_minutes: int
    break_minutes: int = 10
    session_status: str = "Planned"  # Planned | Completed | Skipped | Rescheduled
    rationale: str = ""
    id: Optional[int] = None
    created_at: str = field(default_factory=current_timestamp)
    updated_at: str = field(default_factory=current_timestamp)


@dataclass
class AgentDecisionRecord:
    """Represents one explainable perception-analysis-decision-action log entry."""

    student_id: int
    cycle_id: str
    trigger_event: str
    observation_summary: str
    state_analysis: str
    decision_made: str
    reasoning: str
    action_taken: str
    feedback_received: str = ""
    adaptation_applied: bool = False
    adaptation_details: str = ""
    id: Optional[int] = None
    created_at: str = field(default_factory=current_timestamp)
