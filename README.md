# StudyPilot — Intelligent AI-Based Student Study Planner Agent

**Course:** Artificial Intelligence (`BTAM531`) • **Assignment:** CIA-3 – Design and Development of an Intelligent AI Agent

StudyPilot is an autonomous, explainable, 100% local AI study-planning agent built in Python, SQLite, Pandas, Plotly, and Streamlit. Rather than acting as a passive to-do list or external LLM wrapper, StudyPilot implements a full intelligent agent loop:

**Perception → State Analysis → Decision-Making → Action → Feedback → Adaptation**

---

## Core Capabilities

- **Autonomous `StudyPilotAgent`**: Exposes `observe()`, `analyse_state()`, `calculate_priorities()`, `recommend_next_action()`, `generate_study_plan()`, `execute_action()`, `receive_feedback()`, `adapt_plan()`, and `explain_decision()`.
- **Normalized Multi-Factor Priority Engine**: Scores tasks (`0–100`) across six normalized factors (*urgency, importance, difficulty, remaining effort, subject weakness, completion gap*) with configurable weights and human-readable explanations.
- **Constraint-Aware AI Study Scheduler**: Allocates pending effort into daily time-boxed focus blocks with short breaks, excludes completed tasks, enforces daily study-hour caps, prioritizes approaching/overdue deadlines, and balances difficult subjects across days.
- **Adaptive Rescheduling**: Automatically reassesses state, recalculates priorities, regenerates the schedule, and explains **what changed and why** whenever tasks are completed, deadlines are missed, assignments are added, or availability/difficulty changes.
- **Data-Backed AI Recommendations**: Answers *What should I study next?*, *Which subject requires more attention?*, *Which deadline is most urgent?*, *Am I falling behind?*, *What should I complete today?*, and *How should I reorganise my schedule?*.
- **Progress Analytics & Explainable Decision History**: Interactive Plotly charts and an auditable log of every agent cycle for viva demonstration.

---

## Project Structure

```text
studypilot/
├── app.py                        # Streamlit entrypoint & 8-page navigation
├── requirements.txt              # Pinned Python dependencies
├── .gitignore
├── .streamlit/
│   └── config.toml               # Dark navy academic theme configuration
├── agent/
│   ├── __init__.py
│   ├── study_agent.py            # Core StudyPilotAgent (6-stage intelligent loop)
│   ├── priority_engine.py        # Normalized weighted priority scoring engine
│   ├── scheduling_engine.py      # Constraint-aware study session allocator
│   ├── recommendation_engine.py  # 6-question deterministic advisory engine
│   ├── adaptive_engine.py        # Snapshot diffing & adaptive explanation engine
│   └── decision_logger.py        # SQLite agent decision audit logger
├── database/
│   ├── __init__.py
│   ├── db.py                     # SQLite schema & CRUD repositories
│   └── models.py                 # Typed domain dataclasses & validation
├── services/
│   ├── __init__.py
│   ├── task_service.py           # Task CRUD + automatic feedback triggers
│   ├── subject_service.py        # Profile, preferences & subject management
│   └── analytics_service.py      # Pandas-based live progress metrics
├── ui/
│   ├── __init__.py
│   ├── styles.py                 # Custom CSS cards & priority badges
│   ├── dashboard.py              # Page 1: Dashboard
│   ├── subjects.py               # Page 2: My Subjects
│   ├── tasks.py                  # Page 3: Academic Tasks
│   ├── planner.py                # Page 4: AI Study Planner (central hub)
│   ├── recommendations.py        # Page 5: AI Recommendations
│   ├── analytics.py              # Page 6: Progress Analytics
│   ├── decisions.py              # Page 7: Agent Decision History
│   └── settings.py               # Page 8: Settings & Demo Reset
├── utils/
│   ├── __init__.py
│   ├── helpers.py                # Date/time parsing & formatting utilities
│   └── sample_data.py            # Realistic 5-subject BTech AI demo dataset
├── tests/
│   ├── conftest.py
│   ├── test_priority.py
│   ├── test_scheduler.py
│   ├── test_agent.py
│   ├── test_adaptation.py
│   └── test_ui_smoke.py
├── docs/
│   ├── project_report.md         # Complete 21-section academic report
│   ├── architecture.md           # System architecture & data flow
│   └── viva_questions.md         # Viva Q&A and 8-step live demo script
└── screenshots/
    └── README.md
```

---

## Installation & Setup

1. **Create and activate a Python virtual environment** (Python 3.11+):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

---

## Running the Application

```bash
.venv/bin/streamlit run app.py
```

On first launch, StudyPilot automatically initializes `data/studypilot.db` with a realistic 5-subject BTech AI demonstration dataset (`Artificial Intelligence`, `Machine Learning`, `Computer Vision`, `Distributed Systems`, `Database Management Systems`) and runs an initial planning cycle. You can reset this dataset anytime from **Settings → Reset Demo Data**.

---

## Running Tests

```bash
.venv/bin/pytest -v
```

---

## Documentation & Viva Preparation

- Academic Project Report (21 sections): [`docs/project_report.md`](docs/project_report.md)
- System Architecture: [`docs/architecture.md`](docs/architecture.md)
- Viva Questions & 8-Step Demo Script: [`docs/viva_questions.md`](docs/viva_questions.md)
- Screenshots Checklist: [`screenshots/README.md`](screenshots/README.md)
