"""Agent Decision Logger for StudyPilot.

Records structured, explainable AI agent reasoning cycles (Perception, State
Analysis, Decision, Action, Feedback, Adaptation) into SQLite for transparency
and viva demonstration.
"""

from __future__ import annotations

import uuid
from typing import List

from database.db import DatabaseManager
from database.models import AgentDecisionRecord


class DecisionLogger:
    """Persists and retrieves explainable agent decision records."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def new_cycle_id() -> str:
        """Create a readable unique identifier for an agent reasoning cycle."""
        return f"CYC-{uuid.uuid4().hex[:8].upper()}"

    def record_cycle(
        self,
        student_id: int,
        trigger_event: str,
        observation_summary: str,
        state_analysis: str,
        decision_made: str,
        reasoning: str,
        action_taken: str,
        feedback_received: str = "",
        adaptation_applied: bool = False,
        adaptation_details: str = "",
        cycle_id: str | None = None,
    ) -> AgentDecisionRecord:
        """Persist a single agent decision log entry."""
        record = AgentDecisionRecord(
            student_id=student_id,
            cycle_id=cycle_id or self.new_cycle_id(),
            trigger_event=trigger_event,
            observation_summary=observation_summary,
            state_analysis=state_analysis,
            decision_made=decision_made,
            reasoning=reasoning,
            action_taken=action_taken,
            feedback_received=feedback_received,
            adaptation_applied=adaptation_applied,
            adaptation_details=adaptation_details,
        )
        return self.db.log_agent_decision(record)

    def get_history(self, student_id: int, limit: int = 100) -> List[AgentDecisionRecord]:
        """Return recent decision logs for a student, newest first."""
        return self.db.list_agent_decisions(student_id, limit=limit)
