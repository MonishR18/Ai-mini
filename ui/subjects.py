"""My Subjects page for StudyPilot."""

from __future__ import annotations

from datetime import date, timedelta
import streamlit as st

from database.models import Student
from services.subject_service import SubjectService
from ui.styles import priority_badge_html
from utils.helpers import days_until, parse_optional_date


def render_subjects_page(student: Student, subject_service: SubjectService) -> None:
    """Render subject management UI (create, inspect, update difficulty/exam, delete)."""
    assert student.id is not None
    st.title("My Subjects")
    st.caption("Configure subjects, difficulty levels, academic performance scores, and exam dates. Updates trigger adaptive agent re-planning.")

    if st.session_state.get("last_adaptation_banner"):
        st.info(st.session_state["last_adaptation_banner"])

    with st.expander("Add New Subject", expanded=False):
        with st.form("add_subject_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                name = st.text_input("Subject Name *", placeholder="e.g., Natural Language Processing")
                code = st.text_input("Course Code", placeholder="e.g., BTAI601")
                difficulty = st.slider("Difficulty (1 = Easy, 5 = Very Hard)", 1, 5, 3)
            with c2:
                performance = st.slider("Current Performance (%)", 0, 100, 70)
                has_exam = st.checkbox("Set Upcoming Exam Date", value=True)
                exam_date_val = st.date_input(
                    "Exam Date",
                    value=date.today() + timedelta(days=14),
                    disabled=not has_exam,
                )
                target_hours = st.number_input("Weekly Target Hours", min_value=1.0, max_value=25.0, value=4.0, step=0.5)
            is_weak = st.checkbox("Flag as Weak Subject (needs extra attention)", value=False)

            submitted = st.form_submit_button("Add Subject & Adapt Plan", type="primary")
            if submitted:
                if not name.strip():
                    st.error("Subject name is required.")
                else:
                    _, adapt_res = subject_service.add_subject(
                        student_id=student.id,
                        name=name.strip(),
                        code=code.strip(),
                        difficulty=difficulty,
                        performance_score=float(performance),
                        is_weak=is_weak,
                        exam_date=exam_date_val.isoformat() if has_exam else None,
                        target_hours_per_week=float(target_hours),
                        trigger_adaptation=True,
                    )
                    if adapt_res and adapt_res.adaptation_report:
                        st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                    st.success(f"Added '{name.strip()}'.")
                    st.rerun()

    subjects = subject_service.list_subjects(student.id)
    if not subjects:
        st.info("No subjects added yet. Use 'Add New Subject' above to get started.")
        return

    st.subheader(f"Enrolled Subjects ({len(subjects)})")
    for subj in subjects:
        assert subj.id is not None
        exam_days = days_until(subj.exam_date)
        exam_info = (
            f"{subj.exam_date} ({exam_days}d left)"
            if subj.exam_date and exam_days is not None
            else "Not set"
        )
        weak_badge = priority_badge_html("Critical" if subj.is_weak else "Low")
        weak_label = "Weak Subject" if subj.is_weak else "On Track"

        with st.container():
            st.markdown(
                f"""
                <div class="sp-card">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <div>
                            <strong style="font-size:1.08rem;color:#F8FAFC;">{subj.name}</strong>
                            <span style="color:#94A3B8;margin-left:0.5rem;">{subj.code}</span>
                        </div>
                        <span class="sp-badge {'sp-badge-critical' if subj.is_weak else 'sp-badge-low'}">{weak_label}</span>
                    </div>
                    <div class="sp-card-sub">
                        Difficulty: <strong>{subj.difficulty}/5</strong> &nbsp;|&nbsp;
                        Performance: <strong>{subj.performance_score:.0f}%</strong> &nbsp;|&nbsp;
                        Exam: <strong>{exam_info}</strong> &nbsp;|&nbsp;
                        Weekly Target: <strong>{subj.target_hours_per_week:.1f}h</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.expander(f"Edit or Remove: {subj.name}", expanded=False):
                with st.form(f"edit_subj_{subj.id}"):
                    ec1, ec2, ec3 = st.columns(3)
                    with ec1:
                        new_diff = st.slider("Difficulty", 1, 5, subj.difficulty, key=f"s_diff_{subj.id}")
                        new_perf = st.slider(
                            "Performance (%)",
                            0,
                            100,
                            int(subj.performance_score),
                            key=f"s_perf_{subj.id}",
                        )
                    with ec2:
                        parsed_exam = parse_optional_date(subj.exam_date) or (date.today() + timedelta(days=14))
                        keep_exam = st.checkbox(
                            "Exam Date Active",
                            value=subj.exam_date is not None,
                            key=f"s_has_exam_{subj.id}",
                        )
                        new_exam = st.date_input("Exam Date", value=parsed_exam, key=f"s_exam_{subj.id}")
                    with ec3:
                        new_target = st.number_input(
                            "Target Hrs/Week",
                            min_value=1.0,
                            max_value=25.0,
                            value=float(subj.target_hours_per_week),
                            step=0.5,
                            key=f"s_tgt_{subj.id}",
                        )
                        new_weak = st.checkbox("Weak Subject Flag", value=subj.is_weak, key=f"s_weak_{subj.id}")

                    b_save, b_del = st.columns([3, 1])
                    with b_save:
                        save_btn = st.form_submit_button("Save & Adapt Schedule", type="primary")
                    with b_del:
                        del_btn = st.form_submit_button("Delete Subject")

                    if save_btn:
                        subj.difficulty = new_diff
                        subj.performance_score = float(new_perf)
                        subj.exam_date = new_exam.isoformat() if keep_exam else None
                        subj.target_hours_per_week = float(new_target)
                        subj.is_weak = new_weak or (new_perf < 60)
                        _, adapt_res = subject_service.update_subject(subj, trigger_adaptation=True)
                        if adapt_res and adapt_res.adaptation_report:
                            st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                        st.rerun()

                    if del_btn:
                        adapt_res = subject_service.delete_subject(student.id, subj.id, trigger_adaptation=True)
                        if adapt_res and adapt_res.adaptation_report:
                            st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                        st.rerun()
