# StudyPilot — System Architecture

## 1. Architectural Pattern

StudyPilot follows a **layered, modular object-oriented architecture** separating presentation (UI), domain orchestration (services), autonomous reasoning (AI agent), and persistence (SQLite).

```mermaid
flowchart TD
    UI["Streamlit Frontend (8 Pages + Plotly)"] --> Services["Service Layer (TaskService, SubjectService, AnalyticsService)"]
    Services --> Agent["StudyPilotAgent (Core Intelligent Agent)"]
    Agent --> PE["PriorityEngine (Weighted Normalized Scoring)"]
    Agent --> SE["SchedulingEngine (Constraint-Aware Allocator)"]
    Agent --> RE["RecommendationEngine (6-Question Advisory)"]
    Agent --> AE["AdaptiveEngine (Snapshot Diff & Rescheduling)"]
    Agent --> DL["DecisionLogger (Explainable Cycle Audit)"]
    Services --> DB["DatabaseManager (SQLite + Dataclass Models)"]
    DL --> DB
```

## 2. Layer Responsibilities

### 2.1 Presentation Layer (`ui/` & `app.py`)
- `app.py`: Initializes `DatabaseManager`, `StudyPilotAgent`, and services in `st.session_state`, seeds initial demonstration data when empty, and renders sidebar navigation.
- `ui/styles.py`: Dark navy theme CSS, KPI cards, and priority badge helpers.
- `ui/dashboard.py`: Academic overview, top recommended task, upcoming exams, and weekly progress chart.
- `ui/subjects.py`: Subject CRUD, difficulty/performance configuration, weak-subject flagging, and exam dates.
- `ui/tasks.py`: Academic task CRUD (Study, Assignment, Exam Prep), filtering, progress updates, and completion triggers.
- `ui/planner.py`: Central AI Study Planner showing the 6-stage agent cycle, schedule rationale, daily session blocks, breaks, and session-level feedback buttons.
- `ui/recommendations.py`: Answers the six core student questions and visualizes priority factor contributions.
- `ui/analytics.py`: Real-time Plotly analytics computed via Pandas from SQLite.
- `ui/decisions.py`: Auditable AI decision history log for explainability and viva demonstration.
- `ui/settings.py`: Student profile, availability constraints, normalized priority weights, and demo data reset.

### 2.2 Service Layer (`services/`)
- `SubjectService`: Manages student profile, preferences, and subjects; invokes `agent.receive_feedback(...)` on availability or subject updates.
- `TaskService`: Manages academic tasks and session completion state; invokes `agent.receive_feedback(...)` on task creation, progress updates, missed deadlines, or completion.
- `AnalyticsService`: Aggregates live SQLite rows using Pandas to produce dashboard KPIs, subject progress tables, weekly planned-vs-completed hours, and deadline monitors.

### 2.3 Intelligent Agent Layer (`agent/`)
- `StudyPilotAgent` (`agent/study_agent.py`): Coordinates the 6-stage intelligent cycle:
  1. `observe()` — Perception from SQLite state.
  2. `analyse_state()` — Identifies overdue tasks, 48h urgent tasks, weak subjects, exam proximity, and workload balance (`Clear`, `Balanced`, `Tight`, `Overloaded`).
  3. `calculate_priorities()` — Executes `PriorityEngine.evaluate_all(...)` and persists scores/reasons.
  4. `recommend_next_action()` — Executes `RecommendationEngine.generate_recommendations(...)`.
  5. `generate_study_plan()` — Executes `SchedulingEngine.generate_schedule(...)` and persists `StudySession` records.
  6. `receive_feedback()` / `adapt_plan()` — Captures pre/post `AgentStateSnapshot`, regenerates priorities and schedule, computes an `AdaptationReport`, and records an explainable `AgentDecisionRecord`.

### 2.4 Persistence Layer (`database/`)
- `database/models.py`: Typed dataclasses (`Student`, `StudyPreference`, `Subject`, `AcademicTask`, `StudySession`, `AgentDecisionRecord`) with validation in `__post_init__`.
- `database/db.py`: `DatabaseManager` managing SQLite connections, `PRAGMA foreign_keys = ON`, schema initialization, and CRUD methods.

## 3. Data Flow During Adaptive Rescheduling

1. The student performs an environment event (e.g., marks a task completed, misses a deadline, adds an assignment, or reduces daily study hours).
2. The corresponding service persists the change in SQLite and calls `agent.receive_feedback(event_type, feedback_summary)`.
3. `StudyPilotAgent.adapt_plan()` retrieves the previous `AgentStateSnapshot`, re-observes SQLite, re-analyses academic state, recalculates normalized priorities, and regenerates daily study sessions.
4. `AdaptiveEngine.compare_and_explain()` generates a human-readable diff detailing what shifted (top task, session counts, priority deltas) and why.
5. `DecisionLogger` persists the entire reasoning cycle to `agent_decisions`.
