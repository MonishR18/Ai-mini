# StudyPilot — Viva Questions & Project Demonstration Script

## Part A: Live Project Demonstration Script (8-Step Viva Flow)

Follow this sequence during the CIA-3 viva to demonstrate autonomous intelligent agent behavior:

1. **Launch & Initial Inspection (`AI Study Planner` / `Dashboard`)**
   - Run `streamlit run app.py`.
   - Point out that StudyPilot loads real persisted data from SQLite (`data/studypilot.db`) and shows the live **Agent Status**, **Today's Study Target**, and **Next Recommended Task**.
2. **Inspect Subjects & Constraints (`My Subjects` & `Settings`)**
   - Show subjects (`Artificial Intelligence`, `Machine Learning`, `Computer Vision`, `Distributed Systems`, `Database Management Systems`) with difficulty ratings (1–5), performance scores, weak-subject flags, and exam dates.
   - Show configurable daily study hours (`4.5h`), session length (`50m`), break length (`10m`), and normalized priority weights in `Settings`.
3. **Add Three New Tasks (`Academic Tasks`)**
   - Add three tasks with distinct deadlines, difficulties, and importance (or reset demo data and add a new urgent assignment).
   - Observe how `TaskService` immediately notifies `StudyPilotAgent.receive_feedback("task_added", ...)`.
4. **Explain Priority Calculation (`AI Recommendations` -> Priority Factor Breakdown)**
   - Show how each task is scored on a `0–100` scale using six normalized factors (`urgency`, `importance`, `difficulty`, `effort`, `weakness`, `completion_gap`) and categorized as `Critical`, `High`, `Medium`, or `Low`.
   - Point out the human-readable `AI Reason` and `Recommended Action`.
5. **Inspect the Generated Schedule (`AI Study Planner`)**
   - Show the 6-stage agent cycle banner (**Perception -> State Analysis -> Decision -> Action -> Feedback -> Adaptation**).
   - Show daily time-boxed sessions (with `10m` breaks), verifying that completed tasks are excluded, daily hour caps are respected, and difficult subjects are balanced across days.
6. **Trigger Feedback by Completing a Task (`Academic Tasks` or `Dashboard`)**
   - Click **Mark Completed** on the top-priority task.
7. **Observe Autonomous Adaptation (`AI Study Planner` & Banner)**
   - Show the adaptation banner explaining **what changed and why** (completed task removed from upcoming sessions, freed capacity reallocated, new top task promoted).
8. **Audit Explainability (`Agent Decision History`)**
   - Open `Agent Decision History`, toggle **Show Feedback & Adaptation Cycles Only**, and walk through the logged fields: *Observed*, *State Analysis*, *Decision Made*, *Reasoning*, *Action Performed*, and *Adaptation Outcome*.

---

## Part B: Viva Questions and Answers

### Q1. Why is StudyPilot classified as an Intelligent AI Agent rather than a standard CRUD or chatbot application?
**Answer:** A CRUD app passively stores and displays records, and a chatbot only generates text responses. StudyPilot implements a closed-loop rational agent architecture (`StudyPilotAgent`) with explicit **Perception** (`observe`), **State Analysis** (`analyse_state`), **Decision-Making** (`calculate_priorities`, `recommend_next_action`), **Action** (`generate_study_plan`), **Feedback** (`receive_feedback`), and **Adaptation** (`adapt_plan`). It maintains internal state, optimizes under constraints, and autonomously replans when the environment changes—all locally without external LLM APIs.

### Q2. What type of AI agent architecture does StudyPilot implement?
**Answer:** StudyPilot combines a **Utility-Based Agent** and a **Goal-Based Agent** with feedback adaptation:
- It evaluates candidate tasks using a multi-attribute utility function (`PriorityEngine`) to maximize academic preparedness and deadline compliance.
- It operates toward explicit goals (completing pending tasks before deadlines within daily capacity) and adapts when environment feedback alters state.

### Q3. How does the Priority Engine prevent one variable from dominating the score?
**Answer:** Every input factor (`urgency`, `importance`, `difficulty`, `effort`, `weakness`, `completion_gap`) is first **normalized into `[0.0, 1.0]`** using bounded scaling functions (min-max scaling `(x - 1)/4` for 1–5 ratings, piecewise hyperbolic/linear curve for deadline hours remaining, and ratio scaling against maximum active effort). Next, user-configured weights are normalized so their sum equals `1.0` (`w_i / sum(w)`). The final score is a convex combination scaled to `0–100`.

### Q4. How does the Scheduling Engine handle cognitive load and difficult subjects?
**Answer:** During daily slot selection (`SchedulingEngine._select_next_task`), the scheduler tracks `hard_count_today` (tasks with difficulty `>= 4` or belonging to subjects with difficulty `>= 4`). Once `hard_count_today` reaches the daily cap (`max(1, slots_per_day // 2)`), additional hard tasks receive a utility penalty (`-30.0`) unless their deadline is within 48 hours. It also penalizes repeating the exact same task more than twice in one day to encourage interleaving.

### Q5. How does StudyPilot guarantee constraint satisfaction?
**Answer:**
1. **Completed-task exclusion:** Tasks with `status == "Completed"` or `remaining_hours <= 0` are filtered out before scheduling.
2. **Effort cap:** Each task tracks `remaining_mins_by_task[task_id]`; allocated block minutes are bounded by `min(preferred_session_mins, remaining_task_mins, remaining_daily_capacity)`.
3. **Daily capacity cap:** The inner loop stops once `used_study_mins >= daily_cap_mins` or less than 15 minutes remain.
4. **Breaks:** A configurable `break_duration_minutes` gap is inserted between consecutive blocks on the same day.

### Q6. What happens when a student misses a deadline?
**Answer:** `PriorityEngine.compute_urgency_factor` sets `urgency = 1.0` and `is_overdue = True` whenever `hours_until(deadline) <= 0` or `status == "Missed"`. An escalation floor (`score >= 78.0`) forces the task into the `Critical` category, `analyse_state` classifies workload as `Overloaded`, `RecommendationEngine` flags the student as falling behind, and `SchedulingEngine` front-loads recovery sessions onto the earliest available day.

### Q7. How is Explainable AI (XAI) achieved in StudyPilot?
**Answer:** Every decision has a human-readable trace:
- Each task stores `priority_reason`, `recommended_action`, and per-factor `weighted_contributions`.
- Each scheduled session stores a `rationale` string explaining why it was placed on that day.
- Every execution and adaptation cycle writes a structured `AgentDecisionRecord` to SQLite via `DecisionLogger`, capturing Observation, State Analysis, Decision, Reasoning, Action, and Adaptation Diff.

### Q8. Why was SQLite chosen for persistence?
**Answer:** SQLite is serverless, zero-configuration, ACID-compliant, supports foreign keys (`PRAGMA foreign_keys = ON`) with cascading deletes, and persists all student profiles, subjects, tasks, sessions, and agent decision logs locally across application restarts.

### Q9. Does StudyPilot require an internet connection or external paid APIs?
**Answer:** No. All scoring, scheduling, recommendation, adaptation, analytics, and visualization run 100% locally in Python using deterministic algorithms, Pandas, Plotly, Streamlit, and SQLite.

### Q10. How did you verify the correctness of the agent?
**Answer:** Through an automated Pytest suite (`tests/test_priority.py`, `tests/test_scheduler.py`, `tests/test_agent.py`, `tests/test_adaptation.py`, `tests/test_ui_smoke.py`) covering weight normalization, urgency ordering, overdue escalation, completed-task exclusion, daily hour caps, hard-subject balancing, SQLite restart persistence, 6-question recommendations, the 8-step viva adaptation flow, and rendering of all 8 Streamlit pages.
