# Academic Project Report: StudyPilot

---

## 1. Title Page

- **Project Title:** StudyPilot — Intelligent AI-Based Student Study Planner Agent
- **Course:** Artificial Intelligence (`BTAM531`)
- **Assignment:** CIA-3 – Design and Development of an Intelligent AI Agent
- **Academic Level:** BTech
- **Submitted By:** `[Student Name]` (`[Roll Number / USN]`)
- **Programme & Semester:** `[Programme, e.g., BTech CSE (AI & ML)]`, `[Semester]`
- **Submitted To:** `[Faculty / Guide Name]`, `[Designation]`
- **Department:** `[Department Name]`
- **Institution:** `[College / University Name]`
- **Academic Year:** `[Academic Year]`

---

## 2. Abstract

Students in technical programmes regularly juggle overlapping assignments, laboratory deliverables, and approaching examinations across subjects of varying difficulty. Conventional calendar apps and static to-do lists passively store tasks without evaluating academic urgency, subject weakness, or cognitive fatigue, leaving planning decisions entirely to the student.

**StudyPilot** addresses this challenge by implementing a closed-loop, autonomous, explainable Intelligent AI Agent in Python. Built around the `StudyPilotAgent` class, the system executes a six-stage intelligent cycle—**Perception, State Analysis, Decision-Making, Action, Feedback, and Adaptation**—backed by SQLite persistence and a multi-page Streamlit + Plotly interface. Tasks are scored on a normalized `0–100` scale using six weighted criteria (deadline urgency, task importance, difficulty, remaining effort, subject weakness, and completion gap) and scheduled into daily time-boxed study blocks with short breaks and cognitive difficulty balancing. Whenever tasks are completed, deadlines are missed, or study hours change, StudyPilot automatically re-evaluates state, regenerates the study schedule, and logs an auditable explanation of what changed and why.

---

## 3. Introduction

Time management and prioritized study planning are decisive factors in undergraduate engineering performance. While digital task managers exist, most operate as passive CRUD (Create, Read, Update, Delete) utilities: they neither compute relative task criticality nor adapt schedules when unexpected disruptions occur.

In Artificial Intelligence (`BTAM531`), an intelligent agent is defined as an autonomous entity that perceives its environment, reasons over internal state, selects rational actions to maximize a utility or goal measure, and adapts to environmental feedback. StudyPilot applies these principles directly to academic planning. Running 100% locally without external paid LLM APIs, it combines deterministic utility scoring, constraint-aware scheduling, real-time analytics, and explainable decision logging into a cohesive desktop web application.

---

## 4. Problem Statement

Engineering students often struggle with:
1. Identifying which task or subject deserves immediate focus among competing deadlines.
2. Underestimating preparation time for high-difficulty or weak subjects.
3. Experiencing cognitive overload by clustering multiple difficult subjects on the same day.
4. Failing to reorganize schedules effectively after completing tasks early, missing deadlines, or experiencing changes in daily availability.

Therefore, there is a need for an autonomous, explainable, locally executable AI study-planning agent that continuously monitors academic state, ranks priorities mathematically, builds balanced schedules, and adapts dynamically to feedback.

---

## 5. Objectives

1. Design and implement `StudyPilotAgent` following the **Perception → State Analysis → Decision-Making → Action → Feedback → Adaptation** cycle.
2. Build a normalized, configurable, weighted **Priority Engine** (`0–100` score and `Critical / High / Medium / Low` categories) with transparent reasoning.
3. Build a constraint-aware **Scheduling Engine** that allocates pending effort into daily sessions with breaks while respecting daily study hours and balancing difficult subjects.
4. Implement an **Adaptive Rescheduling Engine** that detects changes and explains exactly what changed and why.
5. Implement a **Recommendation Engine** capable of answering six key student planning questions from live persisted data.
6. Persist all student profiles, subjects, tasks, sessions, and agent decision logs in **SQLite**.
7. Provide an 8-page interactive **Streamlit** dashboard with **Plotly** visualizations and verify system behavior through automated **Pytest** unit, integration, and UI tests.

---

## 6. Existing System

Existing student planning tools fall into three broad categories:
- **Static To-Do Lists (e.g., checklists, notes):** Store task titles and due dates without prioritizing or allocating study blocks.
- **Manual Calendars:** Require manual time-blocking and break completely when one deadline shifts or a task takes longer than estimated.
- **Cloud LLM Chatbots:** Generate generic text advice that lacks persistent state, deterministic constraint enforcement, or local offline reliability, and often rely on paid APIs.

**Limitations of Existing Systems:** No normalized multi-factor prioritization, no automatic cognitive load balancing, no closed-loop feedback adaptation, and poor explainability.

---

## 7. Proposed System

StudyPilot replaces passive tracking with an active **Utility- and Goal-Based Intelligent Agent**:
- **Local & Deterministic:** Executes offline with zero external API keys or subscription costs.
- **Explainable AI (XAI):** Every priority score exposes normalized factor contributions (`urgency`, `importance`, `difficulty`, `effort`, `weakness`, `completion_gap`), every session carries a rationale, and every cycle writes an audit record to `agent_decisions`.
- **Automatic Adaptation:** Completing a task, missing a deadline, adding coursework, updating subject difficulty, or modifying daily study hours immediately triggers `StudyPilotAgent.receive_feedback()`, which recomputes priorities, regenerates sessions, and displays a state-change diff.

---

## 8. System Requirements

### Hardware Requirements
- Processor: Dual-core CPU (x86_64 or ARM64), 2.0 GHz or higher
- RAM: Minimum 4 GB (8 GB recommended)
- Storage: 500 MB free disk space for Python virtual environment and SQLite database

### Software Requirements
- Operating System: Linux, macOS, or Windows 10/11
- Python: Version 3.11 or higher (tested on Python 3.14.8)
- Libraries: `streamlit`, `plotly`, `pandas`, `pytest`
- Database: SQLite 3 (bundled with Python standard library `sqlite3`)
- Development Tools: VS Code, Git, Python `venv`

---

## 9. Technology Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| Language | Python 3.11+ | Core OOP agent, services, and models |
| Agent & Logic | Custom Python Modules | Priority, scheduling, recommendation, and adaptation engines |
| Data Processing | Pandas | Tabular aggregations for subject and weekly analytics |
| Persistence | SQLite (`sqlite3`) | Local relational storage with foreign keys |
| Frontend UI | Streamlit + Custom CSS | 8-page interactive dark-navy dashboard |
| Visualizations | Plotly | Interactive bar, stacked, and donut charts |
| Testing | Pytest + Streamlit `AppTest` | Unit, integration, adaptation, and UI smoke tests |

---

## 10. System Architecture

StudyPilot uses a four-layer modular architecture separating UI, service coordination, agent intelligence, and database persistence:

```mermaid
flowchart TD
    UI["Streamlit UI (8 Pages + Custom CSS + Plotly)"] --> Services["Service Layer (TaskService, SubjectService, AnalyticsService)"]
    Services --> Agent["StudyPilotAgent (Autonomous Loop)"]
    Agent --> PE["PriorityEngine"]
    Agent --> SE["SchedulingEngine"]
    Agent --> RE["RecommendationEngine"]
    Agent --> AE["AdaptiveEngine"]
    Agent --> DL["DecisionLogger"]
    Services --> DB["DatabaseManager (SQLite)"]
    DL --> DB
```

---

## 11. Agent Working Methodology

`StudyPilotAgent` executes six formal phases:

1. **Perception (`observe`)**: Reads student profile, preferences, priority weights, subjects, tasks, and planned sessions from SQLite.
2. **State Analysis (`analyse_state`)**: Computes pending vs completed counts, identifies overdue tasks (`hours_until(deadline) <= 0` or `status == "Missed"`), 48-hour urgent tasks, weak subjects (`is_weak` or `performance_score < 60%`), upcoming exams, and workload ratio (`total_remaining_hours / horizon_capacity_hours`), classifying workload as `Clear`, `Balanced`, `Tight`, or `Overloaded`.
3. **Decision-Making (`calculate_priorities`, `recommend_next_action`)**: Computes normalized task priorities and answers six core planning questions.
4. **Action (`generate_study_plan`, `execute_action`)**: Generates daily time-boxed study sessions with breaks, persists updated task priorities and sessions, and logs the cycle.
5. **Feedback (`receive_feedback`)**: Captures event notifications (`task_completed`, `deadline_missed`, `task_added`, `task_updated`, `availability_changed`, `subject_updated`).
6. **Adaptation (`adapt_plan`)**: Compares `before` and `after` `AgentStateSnapshot`s via `AdaptiveEngine`, recalculates priorities, regenerates the schedule, and records an explicit adaptation diff in `agent_decisions`.

---

## 12. Algorithms and Priority Calculation

### 12.1 Normalized Priority Scoring Algorithm (`PriorityEngine`)

Given configurable weights $w_i$ normalized such that $\sum_i w_i = 1$:

- **Urgency ($f_{\text{urgency}} \in [0, 1]$):** Piecewise time-decay based on hours remaining $h$ until deadline:
  - $h \le 0$ (Overdue): $1.0$
  - $0 < h \le 24$: $[0.90, 1.00]$
  - $24 < h \le 72$: $[0.70, 0.90]$
  - $72 < h \le 168$: $[0.45, 0.70]$
  - $168 < h \le 336$: $[0.25, 0.45]$
  - $h > 336$: $\max(0.05, 0.25 \times \frac{336}{h})$
  - Boosted up to $+0.15$ (clamped at $1.0$) when the subject's exam is within 7 days.
- **Importance ($f_{\text{importance}}$):** $\frac{\text{importance} - 1}{4}$
- **Difficulty ($f_{\text{difficulty}}$):** $0.6 \cdot \frac{\text{task\_diff} - 1}{4} + 0.4 \cdot \frac{\text{subj\_diff} - 1}{4}$
- **Effort ($f_{\text{effort}}$):** $\text{clamp}\left(\frac{\text{remaining\_hours}}{\max(8.0, \text{max\_active\_effort})}, 0, 1\right)$
- **Subject Weakness ($f_{\text{weakness}}$):** $\text{clamp}\left(\frac{100 - \text{performance\_score}}{100} + (0.15 \text{ if is\_weak else } 0), 0, 1\right)$
- **Completion Gap ($f_{\text{completion\_gap}}$):** $1.0 - \frac{\text{completed\_hours}}{\text{estimated\_hours}}$

$$\text{Priority Score} = 100 \times \sum_{k} w_k \cdot f_k$$

Overdue or missed tasks receive an escalation floor of `78.0`. Completed tasks receive `0.0`. Categories are assigned as: **Critical** ($\ge 75$ or overdue), **High** ($[55, 75)$), **Medium** ($[35, 55)$), **Low** ($< 35$).

### 12.2 Constraint-Aware Study Scheduling Algorithm (`SchedulingEngine`)

1. Exclude completed or zero-remaining-effort tasks.
2. Iterate day by day across `planning_horizon_days` up to `daily_study_hours * 60` minutes.
3. For each time slot, score candidate tasks using `priority_score`, deadline proximity bonus ($+35$ if due today, $+20$ if due tomorrow), cognitive load balancing penalty ($-30$ if daily hard-session cap reached and deadline $> 48$h), and task repetition penalty ($-15 \times \text{blocks\_today}$ if $\ge 2$ blocks already scheduled today).
4. Allocate `min(preferred_session_minutes, remaining_task_minutes, remaining_daily_minutes)` and insert `break_duration_minutes` when additional daily capacity remains.

---

## 13. Database Design

SQLite schema (`database/db.py`) with `PRAGMA foreign_keys = ON`:

1. **`students`**: `id` (PK), `name`, `course`, `semester`, `created_at`, `updated_at`
2. **`study_preferences`**: `id` (PK), `student_id` (FK UNIQUE), `daily_study_hours`, `session_duration_minutes`, `break_duration_minutes`, `preferred_start_hour`, `planning_horizon_days`, `priority_weights_json`, `updated_at`
3. **`subjects`**: `id` (PK), `student_id` (FK), `name`, `code`, `difficulty`, `performance_score`, `is_weak`, `exam_date`, `target_hours_per_week`, `created_at`, `updated_at`
4. **`tasks`**: `id` (PK), `student_id` (FK), `subject_id` (FK), `title`, `topic`, `task_type`, `deadline`, `estimated_hours`, `completed_hours`, `difficulty`, `importance`, `status`, `priority_score`, `priority_category`, `priority_reason`, `recommended_action`, `completed_at`, `created_at`, `updated_at`
5. **`study_sessions`**: `id` (PK), `student_id` (FK), `task_id` (FK), `subject_id` (FK), `scheduled_date`, `start_time`, `end_time`, `duration_minutes`, `break_minutes`, `session_status`, `rationale`, `created_at`, `updated_at`
6. **`agent_decisions`**: `id` (PK), `student_id` (FK), `cycle_id`, `trigger_event`, `observation_summary`, `state_analysis`, `decision_made`, `reasoning`, `action_taken`, `feedback_received`, `adaptation_applied`, `adaptation_details`, `created_at`

---

## 14. Implementation Details

- `agent/study_agent.py`: `StudyPilotAgent` exposing `observe`, `analyse_state`, `calculate_priorities`, `recommend_next_action`, `generate_study_plan`, `execute_action`, `receive_feedback`, `adapt_plan`, and `explain_decision`.
- `agent/priority_engine.py`: `PriorityEngine` and `PriorityEvaluation`.
- `agent/scheduling_engine.py`: `SchedulingEngine` and `ScheduleResult`.
- `agent/recommendation_engine.py`: `RecommendationEngine` answering all six core questions.
- `agent/adaptive_engine.py`: `AdaptiveEngine`, `AgentStateSnapshot`, and `AdaptationReport`.
- `agent/decision_logger.py`: `DecisionLogger` writing auditable cycles to SQLite.
- `services/`: `SubjectService`, `TaskService`, and `AnalyticsService`.
- `ui/`: Eight Streamlit views (`dashboard.py`, `subjects.py`, `tasks.py`, `planner.py`, `recommendations.py`, `analytics.py`, `decisions.py`, `settings.py`) plus `styles.py`.
- `utils/sample_data.py`: Realistic 5-subject BTech AI demonstration dataset and `seed_demo_data(..., reset=True)` helper.

---

## 15. Screenshots

Application screenshots captured during local execution are organized in the `screenshots/` directory (see `screenshots/README.md` for the complete list of views: Dashboard, AI Study Planner, Academic Tasks, AI Recommendations, Progress Analytics, Agent Decision History, and Settings).

---

## 16. Testing and Results

Automated verification was performed using **Pytest** across five test modules:
- `tests/test_priority.py` (5 tests): Weight normalization, deadline urgency ordering, overdue escalation to `Critical`, completed-task zeroing, weak-subject priority boost.
- `tests/test_scheduler.py` (3 tests): Completed-task exclusion and daily study-hour limits, remaining-effort cap enforcement, difficult-subject balancing across days.
- `tests/test_agent.py` (2 tests): Full cycle execution with SQLite restart persistence, six-question recommendation verification.
- `tests/test_adaptation.py` (2 tests): 8-step viva end-to-end demonstration (task completion triggers rescheduling and explanation), missed deadline escalation and reduced availability adaptation.
- `tests/test_ui_smoke.py` (1 test): End-to-end rendering of all 8 Streamlit pages using `streamlit.testing.v1.AppTest`.

**Observed Execution Result:** All **13/13** tests passed (`pytest -v`), and the live Streamlit server (`streamlit run app.py`) responded `200 ok` on `/_stcore/health`.

---

## 17. Advantages

1. Fully autonomous closed-loop planning rather than passive CRUD tracking.
2. 100% offline, deterministic, and zero API cost.
3. Transparent, explainable priority scores and auditable agent decision logs.
4. Enforces realistic constraints (daily capacity, short breaks, remaining effort, difficulty distribution).
5. Persistent SQLite storage with instant demo-reset capability.

---

## 18. Limitations

1. Assumes fixed daily study availability across all days in the planning horizon rather than per-weekday custom calendars.
2. Uses deterministic weighted heuristics rather than learning personalized productivity curves from long-term historical session logs.
3. Designed as a single-user local desktop/web application without multi-user authentication or cloud sync.

---

## 19. Future Enhancements

1. Per-weekday availability profiles (e.g., extra weekend hours, busy lab days).
2. Optional reinforcement learning or regression calibration of estimated vs actual completion times using scikit-learn.
3. Calendar export (`.ics` / iCalendar) for Google Calendar or Outlook integration.
4. Pomodoro timer integration inside the `AI Study Planner` page.

---

## 20. Conclusion

StudyPilot demonstrates how core Artificial Intelligence agent concepts—perception, internal state modeling, multi-criteria utility scoring, constraint-based planning, feedback processing, and adaptive replanning—can solve a real academic problem cleanly and reliably without external API dependencies. The modular architecture, SQLite persistence, interactive Plotly analytics, and comprehensive automated test suite make StudyPilot ready for both academic evaluation and practical student use.

---

## 21. References

1. Russell, S., & Norvig, P. *Artificial Intelligence: A Modern Approach* (4th ed.). Pearson.
2. Streamlit Documentation — Multi-page Apps & `AppTest`: https://docs.streamlit.io
3. Plotly Python Open Source Graphing Library: https://plotly.com/python/
4. Python `sqlite3` Standard Library Documentation: https://docs.python.org/3/library/sqlite3.html
5. Pytest Documentation: https://docs.pytest.org
