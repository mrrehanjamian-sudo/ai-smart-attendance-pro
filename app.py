

import streamlit as st
import pandas as pd
from datetime import datetime, date
from supabase import create_client
import hmac

st.set_page_config(
    page_title="AI Smart Attendance Pro",
    page_icon="🎓",
    layout="wide"
)

# ---------------- DATABASE CONNECTION ----------------

@st.cache_resource
def get_supabase():
    return create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_KEY"]
    )

try:
    supabase = get_supabase()
except Exception as e:
    st.error(f"Database connection failed: {e}")
    st.stop()


# ---------------- ADMIN LOGIN ----------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    st.title("🎓 AI Smart Attendance Pro")
    st.subheader("Admin Login")

    password = st.text_input(
        "Enter Admin Password",
        type="password"
    )

    if st.button("Login", use_container_width=True):
        correct_password = st.secrets["ADMIN_PASSWORD"]

        if hmac.compare_digest(password, correct_password):
            st.session_state.logged_in = True
            st.rerun()
        else:
            st.error("Incorrect password!")

    st.stop()


# ---------------- SIDEBAR ----------------

st.sidebar.title("🎓 AI Smart Attendance")
st.sidebar.success("Admin Logged In")

menu = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Groups",
        "Students",
        "Mark Attendance",
        "Attendance Records"
    ]
)

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.rerun()


# ---------------- DATA FUNCTIONS ----------------

def get_students():
    return (
        supabase.table("students")
        .select("*")
        .order("id")
        .execute()
        .data
    )


def get_groups():
    return (
        supabase.table("groups")
        .select("*")
        .order("id")
        .execute()
        .data
    )


def get_attendance():
    return (
        supabase.table("attendance_records")
        .select("*")
        .order("attendance_date", desc=True)
        .execute()
        .data
    )


# ---------------- DASHBOARD ----------------

if menu == "Dashboard":

    st.title("🎓 AI Smart Attendance Dashboard")
    st.write("Welcome to AI Smart Attendance Pro!")

    try:
        students = get_students()
        groups = get_groups()
        records = get_attendance()

        present_count = sum(
            1 for r in records if r["status"] == "Present"
        )

        absent_count = sum(
            1 for r in records if r["status"] == "Absent"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Students", len(students))
        col2.metric("Total Groups", len(groups))
        col3.metric("Present Records", present_count)
        col4.metric("Absent Records", absent_count)

        st.subheader("Recent Attendance")

        if records:
            st.dataframe(
                pd.DataFrame(records).head(10),
                use_container_width=True
            )
        else:
            st.info("No attendance records available.")

    except Exception as e:
        st.error(f"Dashboard Error: {e}")


# ---------------- GROUPS MANAGEMENT ----------------


# ---------------- GROUPS MANAGEMENT ----------------

elif menu == "Groups":

    st.title("🏫 Class / Group Management")

    st.subheader("Create New Group")

    group_name = st.text_input(
        "Group Name",
        placeholder="Example: Class 10, BCA, AI & ML"
    )

    group_type = st.selectbox(
        "Group Type",
        [
            "School Class",
            "College Department",
            "Tuition / Coaching",
            "Other"
        ]
    )

    # Show custom field when Other is selected
    if group_type == "Other":
        custom_group_type = st.text_input(
            "Enter Custom Group Type",
            placeholder="Example: AI & ML Centre"
        )
    else:
        custom_group_type = ""

    if st.button("Create Group", use_container_width=True):

        if not group_name.strip():
            st.warning("Please enter a Group Name.")

        elif group_type == "Other" and not custom_group_type.strip():
            st.warning("Please enter your Custom Group Type.")

        else:

            final_group_type = (
                custom_group_type.strip()
                if group_type == "Other"
                else group_type
            )

            try:
                supabase.table("groups").insert({
                    "group_name": group_name.strip(),
                    "group_type": final_group_type
                }).execute()

                st.success("Group created successfully!")
                st.rerun()

            except Exception as e:
                st.error(f"Group Error: {e}")

    st.divider()

    st.subheader("Registered Groups")

    try:
        groups = get_groups()

        if groups:

            display_groups = []

            for g in groups:
                display_groups.append({
                    "Group Name": g["group_name"],
                    "Group Type": g["group_type"]
                })

            st.dataframe(
                pd.DataFrame(display_groups),
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No groups created yet.")

    except Exception as e:
        st.error(f"Unable to load groups: {e}")

# ---------------- STUDENTS MANAGEMENT ----------------

elif menu == "Students":

    st.title("👨‍🎓 Students Management")

    st.subheader("Register New Student")

    try:
        groups = get_groups()

        group_options = {"No Group": None}

        for g in groups:
            label = f'{g["group_name"]} ({g["group_type"]})'
            group_options[label] = g["id"]

        with st.form("add_student"):

            office_student_id = st.text_input(
                 "Student ID / Enrollment No.",
                placeholder="Example: SCH-2026-001"
            )

            name = st.text_input("Student Name")
            roll = st.text_input("Roll Number")

            selected_group = st.selectbox(
                "Select Class / Group",
                list(group_options.keys())
            )

            submitted = st.form_submit_button("Register Student")

            if submitted:

                if not office_student_id.strip():
                    st.warning("Please enter the Office Student ID.")

                elif not name.strip():
                    st.warning("Please enter the student name.")

                elif not roll.strip():
                    st.warning("Please enter the roll number.")

                else:
                    try:
                        supabase.table("students").insert({
                            "office_student_id": office_student_id.strip(),
                            "name": name.strip(),
                            "roll_number": roll.strip(),
                            "group_id": group_options[selected_group]
                        }).execute()

                        st.success("Student registered successfully!")
                        st.rerun()

                    except Exception as e:
                        error_message = str(e).lower()

                        if (
                            "unique" in error_message
                            or "duplicate" in error_message
                            or "23505" in error_message
                        ):
                            st.error(
                                "This Student ID is already registered. "
                                "Please enter a different ID."
                            )
                        else:
                            st.error(f"Student Error: {e}")

    except Exception as e:
        st.error(f"Student form error: {e}")

    st.divider()
    st.subheader("Registered Students")

    try:
        students = get_students()
        groups = get_groups()

        group_names = {
            g["id"]: g["group_name"]
            for g in groups
        }

        if students:

            display_students = []

            for s in students:
                display_students.append({
                    "Student ID": s.get("office_student_id", ""),
                    "Name": s["name"],
                    "Roll Number": s["roll_number"],
                    "Group": group_names.get(
                        s.get("group_id"),
                        "No Group"
                    ),
                    "Status": (
                        "Active"
                        if s.get("is_active", True)
                        else "Inactive"
                    )
                })

            st.dataframe(
                pd.DataFrame(display_students),
                use_container_width=True
            )

            st.divider()
            st.subheader("Manage Student Status")

            student_actions = {
                f'{s.get("office_student_id", "")} - {s["name"]} ({s["roll_number"]})': s
                for s in students
            }

            selected_action = st.selectbox(
                "Select Student",
                list(student_actions.keys()),
                key="manage_student"
            )

            selected_record = student_actions[selected_action]

            if selected_record.get("is_active", True):

                if st.button("Deactivate / Dropout Student"):

                    supabase.table("students").update({
                        "is_active": False
                    }).eq(
                        "id", selected_record["id"]
                    ).execute()

                    st.success("Student deactivated successfully!")
                    st.rerun()

            else:

                if st.button("Reactivate Student"):

                    supabase.table("students").update({
                        "is_active": True
                    }).eq(
                        "id", selected_record["id"]
                    ).execute()

                    st.success("Student reactivated successfully!")
                    st.rerun()

        else:
            st.info("No students registered yet.")

    except Exception as e:
        st.error(f"Unable to load students: {e}")


# ---------------- MARK ATTENDANCE ----------------

elif menu == "Mark Attendance":

    st.title("📝 Mark Student Attendance")

    try:
        students = get_students()

        students = [
            s for s in students
            if s.get("is_active", True)
        ]

        groups = get_groups()

        if not students:
            st.warning("Please add students first.")

        else:

            group_filter_options = {
                "All Groups": None
            }

            for g in groups:
                group_filter_options[g["group_name"]] = g["id"]

            selected_group = st.selectbox(
                "Filter by Class / Group",
                list(group_filter_options.keys())
            )

            selected_group_id = group_filter_options[selected_group]

            if selected_group_id is not None:
                filtered_students = [
                    s for s in students
                    if s.get("group_id") == selected_group_id
                ]
            else:
                filtered_students = students

            if not filtered_students:
                st.warning("No students found in this group.")

            else:

                student_options = {
                    f'{s.get("office_student_id", "")} - {s["name"]} ({s["roll_number"]})': s
                    for s in filtered_students
                }

                selected_student = st.selectbox(
                    "Select Student",
                    list(student_options.keys())
                )

                attendance_status = st.radio(
                    "Attendance Status",
                    ["Present", "Absent"],
                    horizontal=True
                )

                if st.button(
                    "Save Attendance",
                    use_container_width=True
                ):

                    student = student_options[selected_student]

                    try:
                        supabase.table(
                            "attendance_records"
                        ).insert({
                            "student_id": student["id"],
                            "name": student["name"],
                            "attendance_date": str(date.today()),
                            "attendance_time": datetime.now().astimezone().isoformat(),
                            "status": attendance_status
                        }).execute()

                        st.success(
                            f'{student["name"]} marked {attendance_status}!'
                        )

                    except Exception as e:
                        st.warning(
                            "Attendance could not be saved. "
                            "It may already be marked for today."
                        )
                        st.caption(str(e))

    except Exception as e:
        st.error(f"Attendance Error: {e}")


# ---------------- ATTENDANCE RECORDS ----------------

elif menu == "Attendance Records":

    st.title("📋 Attendance Records")

    try:
        records = get_attendance()

        if records:

            df = pd.DataFrame(records)

            st.dataframe(
                df,
                use_container_width=True
            )

            csv = df.to_csv(index=False).encode("utf-8")

            st.download_button(
                "⬇️ Download Attendance CSV",
                csv,
                "attendance_records.csv",
                "text/csv"
            )

        else:
            st.info("No attendance records available.")

    except Exception as e:
        st.error(f"Unable to load attendance records: {e}")


# ---------------- FOOTER ----------------

st.sidebar.caption(
    "AI Smart Attendance Pro | Version 2.1"
)
