"""Academic Tasks management page for StudyPilot."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import streamlit as st

from database.models import AcademicTask, Student
from services.subject_service import SubjectService
from services.task_service import TaskService
from ui.styles import priority_badge_html
from utils.helpers import parse_deadline


def render_tasks_page(
    student: Student,
    task_service: TaskService,
    subject_service: SubjectService,
) -> None:
    """Render full academic task CRUD and intelligent priority breakdown."""
    assert student.id is not None
    st.title("Academic Tasks")
    st.caption(
        "Manage study tasks, assignments, and exam preparation. Adding, completing, "
        "or updating tasks triggers automatic AI re-prioritization and rescheduling."
    )

    if st.session_state.get("last_adaptation_banner"):
        st.info(st.session_state["last_adaptation_banner"])

    subjects = subject_service.list_subjects(student.id)
    subjects_by_id = {s.id: s for s in subjects if s.id is not None}

    if not subjects:
        st.warning("Please add at least one subject in 'My Subjects' before creating tasks.")
        return

    with st.expander("Add New Academic Task / Assignment / Exam Prep", expanded=False):
        with st.form("add_task_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                subj_options = {f"{s.name} ({s.code})" if s.code else s.name: s.id for s in subjects if s.id}
                selected_subj_label = st.selectbox("Subject *", list(subj_options.keys()))
                title = st.text_input("Task Title *", placeholder="e.g., Implement Minimax Alpha-Beta Pruning")
                topic = st.text_input("Topic", placeholder="e.g., Adversarial Search")
                task_type = st.selectbox("Task Type", AcademicTask.VALID_TYPES)
            with c2:
                d_date = st.date_input("Deadline Date", value=date.today() + timedelta(days=3))
                d_time = st.time_input("Deadline Time", value=time(23, 59))
                est_hours = st.number_input("Estimated Hours *", min_value=0.5, max_value=40.0, value=2.5, step=0.5)
                difficulty = st.slider("Task Difficulty (1-5)", 1, 5, 3)
                importance = st.slider("Task Importance (1-5)", 1, 5, 4)

            if st.form_submit_button("Add Task & Run AI Agent", type="primary"):
                if not title.strip():
                    st.error("Task title cannot be empty.")
                else:
                    deadline_iso = datetime.combine(d_date, d_time).isoformat(timespec="minutes")
                    _, adapt_res = task_service.add_task(
                        student_id=student.id,
                        subject_id=subj_options[selected_subj_label],
                        title=title.strip(),
                        topic=topic.strip(),
                        task_type=task_type,
                        deadline=deadline_iso,
                        estimated_hours=float(est_hours),
                        difficulty=difficulty,
                        importance=importance,
                        trigger_adaptation=True,
                    )
                    if adapt_res and adapt_res.adaptation_report:
                        st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                    st.success(f"Added task '{title.strip()}'.")
                    st.rerun()

    # Filters
    f1, f2, f3 = st.columns(3)
    with f1:
        status_filter = st.selectbox("Filter by Status", ["All", "Active Only", "Pending", "In Progress", "Completed", "Missed"])
    with f2:
        cat_filter = st.selectbox("Filter by Priority", ["All", "Critical", "High", "Medium", "Low"])
    with f3:
        subj_filter_names = ["All"] + [s.name for s in subjects]
        subj_filter = st.selectbox("Filter by Subject", subj_filter_names)

    tasks = task_service.list_tasks(student.id)
    filtered = []
    for t in tasks:
        if status_filter == "Active Only" and t.status == "Completed":
            continue
        elif status_filter not in ("All", "Active Only") and t.status != status_filter:
            continue
        if cat_filter != "All" and t.priority_category != cat_filter:
            continue
        subj_name = subjects_by_id[t.subject_id].name if t.subject_id in subjects_by_id else "General"
        if subj_filter != "All" and subj_name != subj_filter:
            continue
        filtered.append(t)

    st.subheader(f"Tasks ({len(filtered)})")
    if not filtered:
        st.info("No tasks match the selected filters.")
        return

    for task in filtered:
        assert task.id is not None
        subj = subjects_by_id.get(task.subject_id)
        subj_name = subj.name if subj else "General"
        badge = priority_badge_html(task.priority_category)
        progress_pct = int(round(task.completion_ratio * 100))

        st.markdown(
            f"""
            <div class="sp-card">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                    <div>
                        <strong style="font-size:1.05rem;color:#F8FAFC;">{task.title}</strong>
                        <span style="color:#94A3B8;margin-left:0.5rem;">• {subj_name} • {task.task_type}</span>
                    </div>
                    <div>
                        {badge}
                        <span style="margin-left:0.4rem;color:#CBD5E1;font-weight:600;">
                            Score: {task.priority_score:.1f}/100
                        </span>
                    </div>
                </div>
                <div class="sp-card-sub">
                    <strong>Status:</strong> {task.status} ({progress_pct}% done: {task.completed_hours:.1f}/{task.estimated_hours:.1f}h) &nbsp;|&nbsp;
                    <strong>Deadline:</strong> {task.deadline[:16].replace('T', ' ')} &nbsp;|&nbsp;
                    <strong>Diff:</strong> {task.difficulty}/5 &nbsp;|&nbsp;
                    <strong>Imp:</strong> {task.importance}/5
                </div>
                <div class="sp-card-sub"><strong>AI Reason:</strong> {task.priority_reason}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        a1, a2, a3 = st.columns([1.2, 1.5, 1])
        with a1:
            if task.status != "Completed":
                if st.button("Mark Completed", key=f"complete_{task.id}", width="stretch"):
                    _, adapt_res = task_service.complete_task(task.id, trigger_adaptation=True)
                    if adapt_res and adapt_res.adaptation_report:
                        st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                    st.rerun()
        with a2:
            with st.expander("Update Progress / Deadline"):
                with st.form(f"upd_task_{task.id}"):
                    new_comp = st.number_input(
                        "Completed Hours",
                        min_value=0.0,
                        max_value=float(task.estimated_hours),
                        value=float(task.completed_hours),
                        step=0.5,
                        key=f"comp_{task.id}",
                    )
                    new_status = st.selectbox(
                        "Status",
                        AcademicTask.VALID_STATUSES,
                        index=AcademicTask.VALID_STATUSES.index(task.status),
                        key=f"stat_{task.id}",
                    )
                    dl_dt = parse_deadline(task.deadline)
                    new_dl_date = st.date_input("Deadline Date", value=dl_dt.date(), key=f"dld_{task.id}")
                    new_dl_time = st.time_input("Deadline Time", value=dl_dt.time(), key=f"dlt_{task.id}")
                    if st.form_submit_button("Save & Adapt"):
                        dl_iso = datetime.combine(new_dl_date, new_dl_time).isoformat(timespec="minutes")
                        _, adapt_res = task_service.update_task_progress(
                            task.id,
                            completed_hours=float(new_comp),
                            status=new_status,
                            deadline=dl_iso,
                            trigger_adaptation=True,
                        )
                        if adapt_res and adapt_res.adaptation_report:
                            st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                        st.rerun()
        with a3:
            if st.button("Delete Task", key=f"del_{task.id}", width="stretch"):
                adapt_res = task_service.delete_task(student.id, task.id, trigger_adaptation=True)
                if adapt_res and adapt_res.adaptation_report:
                    st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                st.rerun()
