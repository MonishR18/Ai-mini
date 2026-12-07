"""SQLite persistence layer for StudyPilot.

Provides schema initialization, foreign-key enforcement, and clean CRUD
repositories for students, preferences, subjects, tasks, study sessions, and
agent decision logs.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional

from database.models import (
    DEFAULT_PRIORITY_WEIGHTS,
    AcademicTask,
    AgentDecisionRecord,
    Student,
    StudyPreference,
    StudySession,
    Subject,
    current_timestamp,
)


DEFAULT_DB_PATH = Path("data/studypilot.db")


class DatabaseManager:
    """Manages SQLite connections, schema setup, and entity persistence."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        resolved = db_path or os.environ.get("STUDYPILOT_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = str(resolved)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._persistent_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._persistent_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._persistent_conn.row_factory = sqlite3.Row
            self._persistent_conn.execute("PRAGMA foreign_keys = ON;")
        self.initialize_schema()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured SQLite connection and commit/rollback cleanly."""
        if self._persistent_conn is not None:
            conn = self._persistent_conn
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            return

        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def close(self) -> None:
        """Close persistent in-memory connection if open."""
        if self._persistent_conn is not None:
            self._persistent_conn.close()
            self._persistent_conn = None

    def initialize_schema(self) -> None:
        """Create all required tables and indexes if they do not exist."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            course TEXT NOT NULL,
            semester TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS study_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL UNIQUE,
            daily_study_hours REAL NOT NULL DEFAULT 4.0,
            session_duration_minutes INTEGER NOT NULL DEFAULT 50,
            break_duration_minutes INTEGER NOT NULL DEFAULT 10,
            preferred_start_hour INTEGER NOT NULL DEFAULT 9,
            planning_horizon_days INTEGER NOT NULL DEFAULT 7,
            priority_weights_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL DEFAULT '',
            difficulty INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
            performance_score REAL NOT NULL DEFAULT 70.0 CHECK (performance_score BETWEEN 0 AND 100),
            is_weak INTEGER NOT NULL DEFAULT 0,
            exam_date TEXT,
            target_hours_per_week REAL NOT NULL DEFAULT 4.0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            topic TEXT NOT NULL DEFAULT '',
            task_type TEXT NOT NULL DEFAULT 'Study',
            deadline TEXT NOT NULL,
            estimated_hours REAL NOT NULL CHECK (estimated_hours > 0),
            completed_hours REAL NOT NULL DEFAULT 0.0 CHECK (completed_hours >= 0),
            difficulty INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
            importance INTEGER NOT NULL CHECK (importance BETWEEN 1 AND 5),
            status TEXT NOT NULL DEFAULT 'Pending',
            priority_score REAL NOT NULL DEFAULT 0.0,
            priority_category TEXT NOT NULL DEFAULT 'Medium',
            priority_reason TEXT NOT NULL DEFAULT '',
            recommended_action TEXT NOT NULL DEFAULT '',
            completed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS study_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            task_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            scheduled_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL,
            break_minutes INTEGER NOT NULL DEFAULT 10,
            session_status TEXT NOT NULL DEFAULT 'Planned',
            rationale TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS agent_decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            cycle_id TEXT NOT NULL,
            trigger_event TEXT NOT NULL,
            observation_summary TEXT NOT NULL,
            state_analysis TEXT NOT NULL,
            decision_made TEXT NOT NULL,
            reasoning TEXT NOT NULL,
            action_taken TEXT NOT NULL,
            feedback_received TEXT NOT NULL DEFAULT '',
            adaptation_applied INTEGER NOT NULL DEFAULT 0,
            adaptation_details TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_subjects_student ON subjects(student_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_student ON tasks(student_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_subject ON tasks(subject_id);
        CREATE INDEX IF NOT EXISTS idx_sessions_student_date ON study_sessions(student_id, scheduled_date);
        CREATE INDEX IF NOT EXISTS idx_decisions_student ON agent_decisions(student_id, id DESC);
        """
        with self.connection() as conn:
            conn.executescript(schema_sql)

    def clear_all_data(self) -> None:
        """Delete all records from every table while preserving the schema."""
        with self.connection() as conn:
            conn.execute("DELETE FROM agent_decisions;")
            conn.execute("DELETE FROM study_sessions;")
            conn.execute("DELETE FROM tasks;")
            conn.execute("DELETE FROM subjects;")
            conn.execute("DELETE FROM study_preferences;")
            conn.execute("DELETE FROM students;")

    # ------------------------------------------------------------------
    # Student & Preferences CRUD
    # ------------------------------------------------------------------
    def create_student(self, student: Student) -> Student:
        now = current_timestamp()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO students (name, course, semester, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (student.name.strip(), student.course.strip(), student.semester.strip(), now, now),
            )
            student.id = cur.lastrowid
            student.created_at = now
            student.updated_at = now
        return student

    def get_primary_student(self) -> Optional[Student]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM students ORDER BY id ASC LIMIT 1").fetchone()
        if not row:
            return None
        return Student(
            id=row["id"],
            name=row["name"],
            course=row["course"],
            semester=row["semester"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def update_student(self, student: Student) -> Student:
        if student.id is None:
            raise ValueError("Cannot update student without an id.")
        now = current_timestamp()
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE students
                SET name = ?, course = ?, semester = ?, updated_at = ?
                WHERE id = ?
                """,
                (student.name.strip(), student.course.strip(), student.semester.strip(), now, student.id),
            )
        student.updated_at = now
        return student

    def upsert_preferences(self, pref: StudyPreference) -> StudyPreference:
        now = current_timestamp()
        weights_json = json.dumps(pref.priority_weights or DEFAULT_PRIORITY_WEIGHTS)
        with self.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM study_preferences WHERE student_id = ?",
                (pref.student_id,),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE study_preferences
                    SET daily_study_hours = ?,
                        session_duration_minutes = ?,
                        break_duration_minutes = ?,
                        preferred_start_hour = ?,
                        planning_horizon_days = ?,
                        priority_weights_json = ?,
                        updated_at = ?
                    WHERE student_id = ?
                    """,
                    (
                        float(pref.daily_study_hours),
                        int(pref.session_duration_minutes),
                        int(pref.break_duration_minutes),
                        int(pref.preferred_start_hour),
                        int(pref.planning_horizon_days),
                        weights_json,
                        now,
                        pref.student_id,
                    ),
                )
                pref.id = existing["id"]
            else:
                cur = conn.execute(
                    """
                    INSERT INTO study_preferences (
                        student_id, daily_study_hours, session_duration_minutes,
                        break_duration_minutes, preferred_start_hour,
                        planning_horizon_days, priority_weights_json, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pref.student_id,
                        float(pref.daily_study_hours),
                        int(pref.session_duration_minutes),
                        int(pref.break_duration_minutes),
                        int(pref.preferred_start_hour),
                        int(pref.planning_horizon_days),
                        weights_json,
                        now,
                    ),
                )
                pref.id = cur.lastrowid
        pref.updated_at = now
        return pref

    def get_preferences(self, student_id: int) -> StudyPreference:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM study_preferences WHERE student_id = ?",
                (student_id,),
            ).fetchone()
        if not row:
            default_pref = StudyPreference(student_id=student_id)
            return self.upsert_preferences(default_pref)
        try:
            weights = json.loads(row["priority_weights_json"])
        except json.JSONDecodeError:
            weights = dict(DEFAULT_PRIORITY_WEIGHTS)
        return StudyPreference(
            id=row["id"],
            student_id=row["student_id"],
            daily_study_hours=float(row["daily_study_hours"]),
            session_duration_minutes=int(row["session_duration_minutes"]),
            break_duration_minutes=int(row["break_duration_minutes"]),
            preferred_start_hour=int(row["preferred_start_hour"]),
            planning_horizon_days=int(row["planning_horizon_days"]),
            priority_weights=weights,
            updated_at=row["updated_at"],
        )

    # ------------------------------------------------------------------
    # Subjects CRUD
    # ------------------------------------------------------------------
    def create_subject(self, subject: Subject) -> Subject:
        now = current_timestamp()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO subjects (
                    student_id, name, code, difficulty, performance_score,
                    is_weak, exam_date, target_hours_per_week, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    subject.student_id,
                    subject.name.strip(),
                    subject.code.strip(),
                    subject.difficulty,
                    subject.performance_score,
                    int(subject.is_weak),
                    subject.exam_date,
                    float(subject.target_hours_per_week),
                    now,
                    now,
                ),
            )
            subject.id = cur.lastrowid
            subject.created_at = now
            subject.updated_at = now
        return subject

    def list_subjects(self, student_id: int) -> List[Subject]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM subjects WHERE student_id = ? ORDER BY name ASC",
                (student_id,),
            ).fetchall()
        return [self._row_to_subject(r) for r in rows]

    def get_subject(self, subject_id: int) -> Optional[Subject]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        return self._row_to_subject(row) if row else None

    def update_subject(self, subject: Subject) -> Subject:
        if subject.id is None:
            raise ValueError("Cannot update subject without an id.")
        now = current_timestamp()
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE subjects
                SET name = ?, code = ?, difficulty = ?, performance_score = ?,
                    is_weak = ?, exam_date = ?, target_hours_per_week = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    subject.name.strip(),
                    subject.code.strip(),
                    subject.difficulty,
                    subject.performance_score,
                    int(subject.is_weak),
                    subject.exam_date,
                    float(subject.target_hours_per_week),
                    now,
                    subject.id,
                ),
            )
        subject.updated_at = now
        return subject

    def delete_subject(self, subject_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))

    @staticmethod
    def _row_to_subject(row: sqlite3.Row) -> Subject:
        return Subject(
            id=row["id"],
            student_id=row["student_id"],
            name=row["name"],
            code=row["code"],
            difficulty=row["difficulty"],
            performance_score=float(row["performance_score"]),
            is_weak=bool(row["is_weak"]),
            exam_date=row["exam_date"],
            target_hours_per_week=float(row["target_hours_per_week"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # ------------------------------------------------------------------
    # Tasks CRUD
    # ------------------------------------------------------------------
    def create_task(self, task: AcademicTask) -> AcademicTask:
        now = current_timestamp()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO tasks (
                    student_id, subject_id, title, topic, task_type, deadline,
                    estimated_hours, completed_hours, difficulty, importance,
                    status, priority_score, priority_category, priority_reason,
                    recommended_action, completed_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.student_id,
                    task.subject_id,
                    task.title.strip(),
                    task.topic.strip(),
                    task.task_type,
                    task.deadline,
                    task.estimated_hours,
                    task.completed_hours,
                    task.difficulty,
                    task.importance,
                    task.status,
                    task.priority_score,
                    task.priority_category,
                    task.priority_reason,
                    task.recommended_action,
                    task.completed_at,
                    now,
                    now,
                ),
            )
            task.id = cur.lastrowid
            task.created_at = now
            task.updated_at = now
        return task

    def list_tasks(self, student_id: int, status: Optional[str] = None) -> List[AcademicTask]:
        with self.connection() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM tasks WHERE student_id = ? AND status = ? ORDER BY priority_score DESC, deadline ASC",
                    (student_id, status),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM tasks WHERE student_id = ? ORDER BY priority_score DESC, deadline ASC",
                    (student_id,),
                ).fetchall()
        return [self._row_to_task(r) for r in rows]

    def get_task(self, task_id: int) -> Optional[AcademicTask]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row) if row else None

    def update_task(self, task: AcademicTask) -> AcademicTask:
        if task.id is None:
            raise ValueError("Cannot update task without an id.")
        now = current_timestamp()
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET subject_id = ?, title = ?, topic = ?, task_type = ?, deadline = ?,
                    estimated_hours = ?, completed_hours = ?, difficulty = ?, importance = ?,
                    status = ?, priority_score = ?, priority_category = ?,
                    priority_reason = ?, recommended_action = ?, completed_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    task.subject_id,
                    task.title.strip(),
                    task.topic.strip(),
                    task.task_type,
                    task.deadline,
                    task.estimated_hours,
                    task.completed_hours,
                    task.difficulty,
                    task.importance,
                    task.status,
                    task.priority_score,
                    task.priority_category,
                    task.priority_reason,
                    task.recommended_action,
                    task.completed_at,
                    now,
                    task.id,
                ),
            )
        task.updated_at = now
        return task

    def delete_task(self, task_id: int) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> AcademicTask:
        return AcademicTask(
            id=row["id"],
            student_id=row["student_id"],
            subject_id=row["subject_id"],
            title=row["title"],
            topic=row["topic"],
            task_type=row["task_type"],
            deadline=row["deadline"],
            estimated_hours=float(row["estimated_hours"]),
            completed_hours=float(row["completed_hours"]),
            difficulty=row["difficulty"],
            importance=row["importance"],
            status=row["status"],
            priority_score=float(row["priority_score"]),
            priority_category=row["priority_category"],
            priority_reason=row["priority_reason"],
            recommended_action=row["recommended_action"],
            completed_at=row["completed_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # ------------------------------------------------------------------
    # Study Sessions CRUD
    # ------------------------------------------------------------------
    def replace_planned_sessions(self, student_id: int, sessions: List[StudySession]) -> List[StudySession]:
        """Remove uncompleted future/planned sessions and store newly generated sessions."""
        now = current_timestamp()
        with self.connection() as conn:
            conn.execute(
                "DELETE FROM study_sessions WHERE student_id = ? AND session_status IN ('Planned', 'Rescheduled')",
                (student_id,),
            )
            saved: List[StudySession] = []
            for session in sessions:
                cur = conn.execute(
                    """
                    INSERT INTO study_sessions (
                        student_id, task_id, subject_id, scheduled_date,
                        start_time, end_time, duration_minutes, break_minutes,
                        session_status, rationale, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session.student_id,
                        session.task_id,
                        session.subject_id,
                        session.scheduled_date,
                        session.start_time,
                        session.end_time,
                        session.duration_minutes,
                        session.break_minutes,
                        session.session_status,
                        session.rationale,
                        now,
                        now,
                    ),
                )
                session.id = cur.lastrowid
                session.created_at = now
                session.updated_at = now
                saved.append(session)
        return saved

    def list_study_sessions(
        self,
        student_id: int,
        status: Optional[str] = None,
    ) -> List[StudySession]:
        with self.connection() as conn:
            if status:
                rows = conn.execute(
                    """
                    SELECT * FROM study_sessions
                    WHERE student_id = ? AND session_status = ?
                    ORDER BY scheduled_date ASC, start_time ASC
                    """,
                    (student_id, status),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM study_sessions
                    WHERE student_id = ?
                    ORDER BY scheduled_date ASC, start_time ASC
                    """,
                    (student_id,),
                ).fetchall()
        return [self._row_to_session(r) for r in rows]

    def update_session_status(self, session_id: int, status: str) -> None:
        now = current_timestamp()
        with self.connection() as conn:
            conn.execute(
                "UPDATE study_sessions SET session_status = ?, updated_at = ? WHERE id = ?",
                (status, now, session_id),
            )

    @staticmethod
    def _row_to_session(row: sqlite3.Row) -> StudySession:
        return StudySession(
            id=row["id"],
            student_id=row["student_id"],
            task_id=row["task_id"],
            subject_id=row["subject_id"],
            scheduled_date=row["scheduled_date"],
            start_time=row["start_time"],
            end_time=row["end_time"],
            duration_minutes=int(row["duration_minutes"]),
            break_minutes=int(row["break_minutes"]),
            session_status=row["session_status"],
            rationale=row["rationale"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    # ------------------------------------------------------------------
    # Agent Decision Logs CRUD
    # ------------------------------------------------------------------
    def log_agent_decision(self, record: AgentDecisionRecord) -> AgentDecisionRecord:
        now = current_timestamp()
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO agent_decisions (
                    student_id, cycle_id, trigger_event, observation_summary,
                    state_analysis, decision_made, reasoning, action_taken,
                    feedback_received, adaptation_applied, adaptation_details, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.student_id,
                    record.cycle_id,
                    record.trigger_event,
                    record.observation_summary,
                    record.state_analysis,
                    record.decision_made,
                    record.reasoning,
                    record.action_taken,
                    record.feedback_received,
                    int(record.adaptation_applied),
                    record.adaptation_details,
                    now,
                ),
            )
            record.id = cur.lastrowid
            record.created_at = now
        return record

    def list_agent_decisions(self, student_id: int, limit: int = 100) -> List[AgentDecisionRecord]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM agent_decisions
                WHERE student_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (student_id, limit),
            ).fetchall()
        return [
            AgentDecisionRecord(
                id=r["id"],
                student_id=r["student_id"],
                cycle_id=r["cycle_id"],
                trigger_event=r["trigger_event"],
                observation_summary=r["observation_summary"],
                state_analysis=r["state_analysis"],
                decision_made=r["decision_made"],
                reasoning=r["reasoning"],
                action_taken=r["action_taken"],
                feedback_received=r["feedback_received"],
                adaptation_applied=bool(r["adaptation_applied"]),
                adaptation_details=r["adaptation_details"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
