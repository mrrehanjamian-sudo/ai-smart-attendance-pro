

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
except Exception:
    st.error("Database connection failed. Please check Secrets.")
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
        "Attendance Records",
        "Student Reports"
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


# ---------------- PROFESSIONAL DASHBOARD ----------------

if menu == "Dashboard":

    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Attendance Management Dashboard")

    try:
        students = get_students()
        groups = get_groups()
        records = get_attendance()

        active_students = [
            s for s in students
            if s.get("is_active", True)
        ]

        today = date.today().isoformat()

        today_records = [
            r for r in records
            if str(r["attendance_date"]) == today
        ]

        present_count = sum(
            1 for r in today_records
            if r["status"] == "Present"
        )

        absent_count = sum(
            1 for r in today_records
            if r["status"] == "Absent"
        )

        total_marked = present_count + absent_count

        attendance_percentage = (
            (present_count / total_marked) * 100
            if total_marked > 0
            else 0
        )

        st.subheader("Today's Overview")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Students",
            len(active_students)
        )

        col2.metric(
            "Total Classes",
            len(groups)
        )

        col3.metric(
            "Present Today",
            present_count
        )

        col4.metric(
            "Absent Today",
            absent_count
        )

        st.divider()

        col1, col2 = st.columns([1, 1])

        with col1:
            st.subheader("Attendance Percentage")

            st.metric(
                "Today's Attendance",
                f"{attendance_percentage:.1f}%"
            )

            st.progress(
                int(round(attendance_percentage))
            )

            if total_marked == 0:
                st.info("Today's attendance has not been marked yet.")

        with col2:
            st.subheader("Attendance Summary")

            summary_df = pd.DataFrame({
                "Status": ["Present", "Absent"],
                "Students": [present_count, absent_count]
            })

            if total_marked > 0:
                st.bar_chart(
                    summary_df.set_index("Status")
                )
            else:
                st.info("No attendance data available today.")

        st.divider()

        st.subheader("Recent Attendance")

        if records:

            recent_records = []

            for r in records[:10]:
                recent_records.append({
                    "Student Name": r["name"],
                    "Status": r["status"],
                    "Date": r["attendance_date"],
                    "Time": r.get("attendance_time", "")
                })

            st.dataframe(
                pd.DataFrame(recent_records),
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No attendance records available.")

    except Exception as e:
        st.error(f"Dashboard Error: {e}")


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
            display_groups = [
                {
                    "Group Name": g["group_name"],
                    "Group Type": g["group_type"]
                }
                for g in groups
            ]

            st.dataframe(
                pd.DataFrame(display_groups),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No groups created yet.")

    except Exception as e:
        st.error(f"Unable to load groups: {e}")


# ---------------- PROFESSIONAL STUDENTS MANAGEMENT ----------------

elif menu == "Students":

    st.title("👨‍🎓 Students Management")
    st.caption("Register and manage student information.")

    # REGISTER NEW STUDENT

    with st.expander("➕ Register New Student", expanded=True):

        try:
            groups = get_groups()

            group_options = {"Select Class / Group": None}

            for g in groups:
                label = f'{g["group_name"]} ({g["group_type"]})'
                group_options[label] = g["id"]

            with st.form("add_student"):

                student_id = st.text_input(
                    "Student ID / Enrollment No.",
                    placeholder="Example: JM-2026-001"
                )

                name = st.text_input(
                    "Student Name",
                    placeholder="Enter full name"
                )

                roll = st.text_input(
                    "Roll Number",
                    placeholder="Enter roll number"
                )

                selected_group = st.selectbox(
                    "Class / Group",
                    list(group_options.keys())
                )

                submitted = st.form_submit_button(
                    "Register Student",
                    use_container_width=True
                )

                if submitted:

                    if not student_id.strip():
                        st.warning("Please enter Student ID / Enrollment No.")

                    elif not name.strip():
                        st.warning("Please enter Student Name.")

                    elif not roll.strip():
                        st.warning("Please enter Roll Number.")

                    elif group_options[selected_group] is None:
                        st.warning("Please select a Class / Group.")

                    else:
                        try:
                            supabase.table("students").insert({
                                "office_student_id": student_id.strip(),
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
                                    "This Student ID is already registered."
                                )
                            else:
                                st.error(f"Registration Error: {e}")

        except Exception as e:
            st.error(f"Student form error: {e}")

    st.divider()

    # STUDENT LIST

    st.subheader("Registered Students")

    try:
        students = get_students()
        groups = get_groups()

        group_names = {
            g["id"]: g["group_name"]
            for g in groups
        }

        if students:

            search = st.text_input(
                "🔍 Search Student",
                placeholder="Search by Student ID, Name or Roll Number"
            )

            filtered_students = []

            for s in students:

                search_text = search.strip().lower()

                searchable = " ".join([
                    str(s.get("office_student_id", "")),
                    str(s.get("name", "")),
                    str(s.get("roll_number", ""))
                ]).lower()

                if search_text in searchable:
                    filtered_students.append(s)

            display_students = []

            for s in filtered_students:
                display_students.append({
                    "Student ID / Enrollment No.": s.get(
                        "office_student_id", ""
                    ),
                    "Student Name": s["name"],
                    "Roll Number": s["roll_number"],
                    "Class / Group": group_names.get(
                        s.get("group_id"),
                        "No Group"
                    ),
                    "Status": (
                        "Active"
                        if s.get("is_active", True)
                        else "Inactive"
                    )
                })

            st.caption(
                f"Showing {len(filtered_students)} of {len(students)} students"
            )

            if display_students:
                st.dataframe(
                    pd.DataFrame(display_students),
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("No matching students found.")

            # MANAGE STUDENT STATUS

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

                if st.button(
                    "Deactivate / Dropout Student",
                    use_container_width=True
                ):

                    try:
                        supabase.table("students").update({
                            "is_active": False
                        }).eq(
                            "id", selected_record["id"]
                        ).execute()

                        st.success("Student deactivated successfully!")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Update Error: {e}")

            else:

                if st.button(
                    "Reactivate Student",
                    use_container_width=True
                ):

                    try:
                        supabase.table("students").update({
                            "is_active": True
                        }).eq(
                            "id", selected_record["id"]
                        ).execute()

                        st.success("Student reactivated successfully!")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Update Error: {e}")

        else:
            st.info("No students registered yet. Register your first student above.")

    except Exception as e:
        st.error(f"Unable to load students: {e}")



# ---------------- CLASS-WISE BULK ATTENDANCE ----------------

elif menu == "Mark Attendance":

    st.title("📝 Class-wise Attendance")
    st.caption("Mark attendance for the entire class in one place.")

    try:
        students = get_students()
        groups = get_groups()

        active_students = [
            s for s in students
            if s.get("is_active", True)
        ]

        if not groups:
            st.warning("Please create a Class / Group first.")

        elif not active_students:
            st.warning("Please register students first.")

        else:

            group_options = {
                f'{g["group_name"]} ({g["group_type"]})': g["id"]
                for g in groups
            }

            selected_group = st.selectbox(
                "Select Class / Group",
                list(group_options.keys())
            )

            selected_group_id = group_options[selected_group]

            class_students = [
                s for s in active_students
                if s.get("group_id") == selected_group_id
            ]

            if not class_students:
                st.info("No active students registered in this class.")

            else:

                today = date.today().isoformat()

                # Load today's existing attendance
                all_records = get_attendance()

                today_records = {
                    r["student_id"]: r
                    for r in all_records
                    if str(r["attendance_date"]) == today
                }

                st.divider()
                st.subheader("Daily Attendance Register")
                st.caption("Select attendance status for each student.")

                # Store attendance selections in session state
                attendance_data = []

                for s in class_students:

                    student_id = s["id"]
                    existing = today_records.get(student_id)

                    default_status = (
                        existing["status"] if existing else "Present"
                    )

                    state_key = (
                        f"attendance_{selected_group_id}_{today}_{student_id}"
                    )

                    if state_key not in st.session_state:
                        st.session_state[state_key] = default_status

                    current_status = st.session_state[state_key]

                    st.markdown(
                        f"**{s.get('office_student_id') or 'N/A'} — {s['name']}**"
                    )

                    st.caption(f"Roll No.: {s['roll_number']}")

                    present_col, absent_col = st.columns(2)

                    with present_col:
                        if st.button(
                            "✓  PRESENT",
                            key=f"present_{selected_group_id}_{today}_{student_id}",
                            type=(
                                "primary"
                                if current_status == "Present"
                                else "secondary"
                            ),
                            use_container_width=True
                        ):
                            st.session_state[state_key] = "Present"
                            st.rerun()

                    with absent_col:
                        if st.button(
                            "✕  ABSENT",
                            key=f"absent_{selected_group_id}_{today}_{student_id}",
                            type=(
                                "primary"
                                if current_status == "Absent"
                                else "secondary"
                            ),
                            use_container_width=True
                        ):
                            st.session_state[state_key] = "Absent"
                            st.rerun()

                    attendance_data.append({
                        "Student ID / Enrollment No.": (
                            s.get("office_student_id") or ""
                        ),
                        "Student Name": s["name"],
                        "Roll Number": s["roll_number"],
                        "Status": st.session_state[state_key],
                        "student_db_id": student_id
                    })

                    st.divider()

                # Prepare attendance data for saving
                edited_df = pd.DataFrame(attendance_data)

                present_total = (
                    edited_df["Status"] == "Present"
                ).sum()

                absent_total = (
                    edited_df["Status"] == "Absent"
                ).sum()

                col1, col2, col3 = st.columns(3)

                col1.metric("Total Students", len(edited_df))
                col2.metric("Present", int(present_total))
                col3.metric("Absent", int(absent_total))


                if st.button(
                    "💾 Save Class Attendance",
                    use_container_width=True
                ):

                    try:
                        current_time = datetime.now().astimezone().isoformat()

                        attendance_rows = []

                        for _, row in edited_df.iterrows():

                            attendance_rows.append({
                                "student_id": int(row["student_db_id"]),
                                "office_student_id": row[
                                    "Student ID / Enrollment No."
                                ],
                                "name": row["Student Name"],
                                "roll_number": row["Roll Number"],
                                "attendance_date": today,
                                "attendance_time": current_time,
                                "status": row["Status"]
                            })

                        supabase.table(
                            "attendance_records"
                        ).upsert(
                            attendance_rows,
                            on_conflict="student_id,attendance_date"
                        ).execute()

                        st.success(
                            "Class attendance saved successfully!"
                        )

                        st.rerun()

                    except Exception as e:
                        st.error(
                            f"Could not save class attendance: {e}"
                        )

    except Exception as e:
        st.error(f"Attendance Error: {e}")


# ---------------- ATTENDANCE RECORDS ----------------

elif menu == "Attendance Records":

    st.title("📋 Attendance Records")
    st.caption("View, filter and download student attendance reports.")

    try:
        records = get_attendance()
        students = get_students()
        groups = get_groups()

        if records:

            df = pd.DataFrame(records)

            # Add class/group information
            student_group_map = {
                s["id"]: s.get("group_id")
                for s in students
            }

            group_name_map = {
                g["id"]: f'{g["group_name"]} ({g["group_type"]})'
                for g in groups
            }

            df["Group"] = df["student_id"].map(
                student_group_map
            ).map(group_name_map).fillna("Unknown")

            # Format dates
            df["attendance_date"] = pd.to_datetime(
                df["attendance_date"]
            ).dt.date

            st.divider()

            # ---------------- FILTERS ----------------

            st.subheader("Filter Attendance")

            filter_col1, filter_col2 = st.columns(2)

            with filter_col1:
                selected_group = st.selectbox(
                    "Class / Group",
                    ["All Groups"] + sorted(
                        df["Group"].dropna().unique().tolist()
                    )
                )

            with filter_col2:
                search_student = st.text_input(
                    "Search Student",
                    placeholder="Name, Student ID or Roll Number"
                )

            min_date = min(df["attendance_date"])
            max_date = max(df["attendance_date"])

            date_range = st.date_input(
                "Attendance Date Range",
                value=(min_date, max_date),
                min_value=min_date,
                max_value=max_date
            )

            # ---------------- APPLY FILTERS ----------------

            filtered_df = df.copy()

            if selected_group != "All Groups":
                filtered_df = filtered_df[
                    filtered_df["Group"] == selected_group
                ]

            if len(date_range) == 2:
                start_date, end_date = date_range

                filtered_df = filtered_df[
                    (filtered_df["attendance_date"] >= start_date)
                    & (filtered_df["attendance_date"] <= end_date)
                ]

            if search_student.strip():
                search_text = search_student.strip().lower()

                searchable_columns = [
                    "name",
                    "office_student_id",
                    "roll_number"
                ]

                search_mask = pd.Series(
                    False,
                    index=filtered_df.index
                )

                for column in searchable_columns:
                    if column in filtered_df.columns:
                        search_mask |= (
                            filtered_df[column]
                            .fillna("")
                            .astype(str)
                            .str.lower()
                            .str.contains(search_text, regex=False)
                        )

                filtered_df = filtered_df[search_mask]

            st.divider()

            # ---------------- SUMMARY ----------------

            st.subheader("Attendance Summary")

            total_records = len(filtered_df)

            present_count = (
                filtered_df["status"] == "Present"
            ).sum()

            absent_count = (
                filtered_df["status"] == "Absent"
            ).sum()

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Records", total_records)
            col2.metric("Present", int(present_count))
            col3.metric("Absent", int(absent_count))

            if total_records > 0:
                attendance_percentage = (
                    present_count / total_records
                ) * 100

                st.progress(
                    float(attendance_percentage / 100)
                )

                st.caption(
                    f"Attendance Percentage: "
                    f"{attendance_percentage:.1f}%"
                )

            st.divider()

            # ---------------- RECORDS TABLE ----------------

            st.subheader("Detailed Attendance Report")

            if not filtered_df.empty:

                display_columns = [
                    "office_student_id",
                    "name",
                    "roll_number",
                    "Group",
                    "attendance_date",
                    "attendance_time",
                    "status"
                ]

                display_columns = [
                    c for c in display_columns
                    if c in filtered_df.columns
                ]

                display_df = filtered_df[display_columns].copy()

                display_df = display_df.rename(columns={
                    "office_student_id": "Student ID",
                    "name": "Student Name",
                    "roll_number": "Roll Number",
                    "attendance_date": "Date",
                    "attendance_time": "Time",
                    "status": "Status"
                })

                st.dataframe(
                    display_df,
                    use_container_width=True,
                    hide_index=True
                )

                # ---------------- CSV DOWNLOAD ----------------

                csv = display_df.to_csv(
                    index=False
                ).encode("utf-8-sig")

                st.download_button(
                    label="⬇️ Download Filtered Report (CSV)",
                    data=csv,
                    file_name="attendance_report.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            else:
                st.info("No records match the selected filters.")

        else:
            st.info("No attendance records available yet.")

    except Exception as e:
        st.error(f"Unable to load attendance records: {e}")

# ---------------- FOOTER ----------------

st.sidebar.divider()
st.sidebar.caption("AI Smart Attendance Pro | Version 2.0")
