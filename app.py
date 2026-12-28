
import streamlit as st
import pandas as pd
from datetime import datetime, date
from supabase import create_client
import hmac

# ---------------- PAGE CONFIG ----------------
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
    st.error("Database connection failed. Please check Streamlit Secrets.")
    st.stop()


# ---------------- AUTHENTICATION CONNECTION ----------------
def get_auth_client():
    if "auth_client" not in st.session_state:
        st.session_state.auth_client = create_client(
            st.secrets["SUPABASE_URL"],
            st.secrets["SUPABASE_ANON_KEY"]
        )
    return st.session_state.auth_client


auth_client = get_auth_client()


# ---------------- SESSION INITIALIZATION ----------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False


# ---------------- ORGANIZATION LOGIN ----------------
if not st.session_state.logged_in:

    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Professional Attendance Management Platform")

    login_tab, register_tab = st.tabs([
        "Login",
        "Register Organization"
    ])

    # ---------------- LOGIN ----------------
    with login_tab:
        st.subheader("Organization Login")

        with st.form("organization_login_form"):
            login_email = st.text_input("Email Address")
            login_password = st.text_input(
                "Password",
                type="password"
            )

            login_submitted = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_submitted:
            try:
                response = auth_client.auth.sign_in_with_password({
                    "email": login_email.strip(),
                    "password": login_password
                })

                user = response.user

                if not user or not response.session:
                    st.error("Please verify your email before logging in.")
                else:
                    membership_result = (
                        supabase.table("organization_members")
                        .select("organization_id, role")
                        .eq("user_id", user.id)
                        .eq("is_active", True)
                        .limit(1)
                        .execute()
                    )

                    memberships = membership_result.data or []

                    if memberships:
                        membership = memberships[0]

                        st.session_state.logged_in = True
                        st.session_state.user_id = user.id
                        st.session_state.user_email = user.email
                        st.session_state.organization_id = membership["organization_id"]
                        st.session_state.user_role = membership["role"]

                        st.rerun()

                    else:
                        metadata = user.user_metadata or {}

                        organization_name = metadata.get("organization_name")
                        organization_type = metadata.get("organization_type")
                        admin_name = metadata.get("admin_name")

                        if not all([
                            organization_name,
                            organization_type,
                            admin_name
                        ]):
                            st.error(
                                "No organization account is linked to this user."
                            )
                        else:
                            organization_result = (
                                supabase.table("organizations")
                                .insert({
                                    "organization_name": organization_name,
                                    "organization_type": organization_type,
                                    "admin_name": admin_name,
                                    "email": user.email
                                })
                                .execute()
                            )

                            organization = organization_result.data[0]

                            supabase.table("organization_members").insert({
                                "organization_id": organization["id"],
                                "user_id": user.id,
                                "role": "admin"
                            }).execute()

                            st.session_state.logged_in = True
                            st.session_state.user_id = user.id
                            st.session_state.user_email = user.email
                            st.session_state.organization_id = organization["id"]
                            st.session_state.user_role = "admin"

                            st.success("Organization account created successfully!")
                            st.rerun()

            except Exception as e:
                st.error(f"Login Error: {str(e)}")
    # ---------------- ORGANIZATION REGISTRATION ----------------
    with register_tab:
        st.subheader("Register Your Organization")

        organization_type = st.selectbox(
            "Organization Type",
            [
                "School",
                "College",
                "Tuition / Coaching",
                "Other"
            ],
            key="registration_org_type"
        )

        custom_organization_type = ""

        if organization_type == "Other":
            custom_organization_type = st.text_input(
                "Custom Organization Type",
                placeholder="Enter your organization type"
            )

        with st.form("organization_registration_form"):

            organization_name = st.text_input(
                "Organization Name",
                placeholder="Enter organization name"
            )

            admin_name = st.text_input(
                "Admin / Owner Name",
                placeholder="Enter administrator name"
            )

            registration_email = st.text_input(
                "Email Address",
                placeholder="Enter official email address"
            )

            registration_password = st.text_input(
                "Create Password",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            register_submitted = st.form_submit_button(
                "Create Organization Account",
                use_container_width=True
            )

        if register_submitted:

            final_organization_type = (
                custom_organization_type.strip()
                if organization_type == "Other"
                else organization_type
            )

            if not all([
                organization_name.strip(),
                admin_name.strip(),
                registration_email.strip(),
                registration_password,
                confirm_password,
                final_organization_type
            ]):
                st.warning("Please complete all required fields.")

            elif len(registration_password) < 8:
                st.warning("Password must contain at least 8 characters.")

            elif registration_password != confirm_password:
                st.error("Passwords do not match.")

            else:
                try:
                    signup_response = auth_client.auth.sign_up({
                        "email": registration_email.strip(),
                        "password": registration_password,
                        "options": {
                            "data": {
                                "organization_name": organization_name.strip(),
                                "organization_type": final_organization_type,
                                "admin_name": admin_name.strip()
                            }
                        }
                    })

                    st.success(
                        "Registration submitted! Please verify your email "
                        "using the confirmation link sent to your inbox. "
                        "After verification, return here and log in."
                    )

                except Exception:
                    st.error(
                        "Registration failed. The email may already be registered "
                        "or the details may be invalid."
                    )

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

if st.sidebar.button("Logout", use_container_width=True):

    try:
        auth_client.auth.sign_out()

    except Exception:
        pass

    session_keys = [
        "logged_in",
        "user_id",
        "user_email",
        "organization_id",
        "user_role"
    ]

    for key in session_keys:
        if key in st.session_state:
            del st.session_state[key]

    st.rerun()

# ---------------- DATA FUNCTIONS ----------------

def get_students():
    organization_id = st.session_state.organization_id

    return (
        supabase.table("students")
        .select("*")
        .eq("organization_id", organization_id)
        .order("id")
        .execute()
        .data
    )


def get_groups():
    organization_id = st.session_state.organization_id

    return (
        supabase.table("groups")
        .select("*")
        .eq("organization_id", organization_id)
        .order("id")
        .execute()
        .data
    )


def get_attendance():
    organization_id = st.session_state.organization_id

    return (
        supabase.table("attendance_records")
        .select("*")
        .eq("organization_id", organization_id)
        .order("attendance_date", desc=True)
        .execute()
        .data
    )


def group_label(group):
    return f'{group["group_name"]} ({group["group_type"]})'
    
# ---------------- DASHBOARD ----------------
if menu == "Dashboard":
    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Attendance Management Dashboard")

    try:
        students = get_students()
        groups = get_groups()
        records = get_attendance()

        active_students = [s for s in students if s.get("is_active", True)]
        today = date.today().isoformat()
        today_records = [
            r for r in records
            if str(r["attendance_date"]) == today
        ]
        present_count = sum(r["status"] == "Present" for r in today_records)
        absent_count = sum(r["status"] == "Absent" for r in today_records)
        total_marked = present_count + absent_count
        attendance_percentage = (
            present_count / total_marked * 100 if total_marked else 0
        )

        st.subheader("Today's Overview")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Students", len(active_students))
        c2.metric("Total Classes", len(groups))
        c3.metric("Present Today", present_count)
        c4.metric("Absent Today", absent_count)

        st.divider()
        left, right = st.columns(2)
        with left:
            st.subheader("Attendance Percentage")
            st.metric("Today's Attendance", f"{attendance_percentage:.1f}%")
            st.progress(int(round(attendance_percentage)))
            if not total_marked:
                st.info("Today's attendance has not been marked yet.")
        with right:
            st.subheader("Attendance Summary")
            if total_marked:
                chart_df = pd.DataFrame({
                    "Status": ["Present", "Absent"],
                    "Students": [present_count, absent_count]
                })
                st.bar_chart(chart_df.set_index("Status"))
            else:
                st.info("No attendance data available today.")

        st.divider()
        st.subheader("Recent Attendance")
        if records:
            recent = [{
                "Student Name": r.get("name", ""),
                "Status": r.get("status", ""),
                "Date": r.get("attendance_date", ""),
                "Time": r.get("attendance_time", "")
            } for r in records[:10]]
            st.dataframe(pd.DataFrame(recent), use_container_width=True, hide_index=True)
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
        ["School Class", "College Department", "Tuition / Coaching", "Other"]
    )
    custom_group_type = ""
    if group_type == "Other":
        custom_group_type = st.text_input(
            "Enter Custom Group Type",
            placeholder="Example: AI & ML Centre"
        )

    if st.button("Create Group", use_container_width=True):
        if not group_name.strip():
            st.warning("Please enter a Group Name.")
        elif group_type == "Other" and not custom_group_type.strip():
            st.warning("Please enter your Custom Group Type.")
        else:
            final_type = custom_group_type.strip() if group_type == "Other" else group_type
            try:
                supabase.table("groups").insert({
                    "group_name": group_name.strip(),
                    "group_type": final_type,
                    "organization_id": st.session_state.organization_id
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
            group_df = pd.DataFrame([{
                "Group Name": g["group_name"],
                "Group Type": g["group_type"]
            } for g in groups])
            st.dataframe(group_df, use_container_width=True, hide_index=True)
        else:
            st.info("No groups created yet.")
    except Exception as e:
        st.error(f"Unable to load groups: {e}")

# ---------------- STUDENTS MANAGEMENT ----------------
elif menu == "Students":
    st.title("👨‍🎓 Students Management")
    st.caption("Register and manage student information.")

    with st.expander("➕ Register New Student", expanded=True):
        try:
            groups = get_groups()
            group_options = {"Select Class / Group": None}
            for g in groups:
                group_options[group_label(g)] = g["id"]

            with st.form("add_student"):
                office_id = st.text_input(
                    "Student ID / Enrollment No.",
                    placeholder="Example: JM-2026-001"
                )
                name = st.text_input("Student Name", placeholder="Enter full name")
                roll = st.text_input("Roll Number", placeholder="Enter roll number")
                selected_group = st.selectbox("Class / Group", list(group_options.keys()))
                submitted = st.form_submit_button(
                    "Register Student",
                    use_container_width=True
                )

                if submitted:
                    if not office_id.strip():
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
                                "office_student_id": office_id.strip(),
                                "name": name.strip(),
                                "roll_number": roll.strip(),
                                "group_id": group_options[selected_group]
                            }).execute()
                            st.success("Student registered successfully!")
                            st.rerun()
                        except Exception as e:
                            error_text = str(e).lower()
                            if "unique" in error_text or "duplicate" in error_text or "23505" in error_text:
                                st.error("This Student ID is already registered.")
                            else:
                                st.error(f"Registration Error: {e}")
        except Exception as e:
            st.error(f"Student form error: {e}")

    st.divider()
    st.subheader("Registered Students")
    try:
        students = get_students()
        groups = get_groups()
        group_names = {g["id"]: g["group_name"] for g in groups}

        if students:
            search = st.text_input(
                "🔍 Search Student",
                placeholder="Search by Student ID, Name or Roll Number"
            )
            filtered_students = []
            for s in students:
                searchable = " ".join([
                    str(s.get("office_student_id") or ""),
                    str(s.get("name") or ""),
                    str(s.get("roll_number") or "")
                ]).lower()
                if search.strip().lower() in searchable:
                    filtered_students.append(s)

            display_students = [{
                "Student ID / Enrollment No.": s.get("office_student_id") or "",
                "Student Name": s["name"],
                "Roll Number": s["roll_number"],
                "Class / Group": group_names.get(s.get("group_id"), "No Group"),
                "Status": "Active" if s.get("is_active", True) else "Inactive"
            } for s in filtered_students]

            st.caption(f"Showing {len(filtered_students)} of {len(students)} students")
            if display_students:
                st.dataframe(pd.DataFrame(display_students), use_container_width=True, hide_index=True)
            else:
                st.info("No matching students found.")

            st.divider()
            st.subheader("Manage Student Status")
            student_actions = {
                f'{s.get("office_student_id") or ""} - {s["name"]} ({s["roll_number"]})': s
                for s in students
            }
            selected_action = st.selectbox(
                "Select Student",
                list(student_actions.keys()),
                key="manage_student"
            )
            selected_record = student_actions[selected_action]

            if selected_record.get("is_active", True):
                if st.button("Deactivate / Dropout Student", use_container_width=True):
                    try:
                        supabase.table("students").update({
                            "is_active": False
                        }).eq("id", selected_record["id"]).execute()
                        st.success("Student deactivated successfully!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Update Error: {e}")
            else:
                if st.button("Reactivate Student", use_container_width=True):
                    try:
                        supabase.table("students").update({
                            "is_active": True
                        }).eq("id", selected_record["id"]).execute()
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
        active_students = [s for s in students if s.get("is_active", True)]

        if not groups:
            st.warning("Please create a Class / Group first.")
        elif not active_students:
            st.warning("Please register students first.")
        else:
            group_options = {group_label(g): g["id"] for g in groups}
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
                all_records = get_attendance()

                today_records = {
                    r["student_id"]: r
                    for r in all_records
                    if str(r["attendance_date"]) == today
                }

                st.divider()
                st.subheader("Daily Attendance Register")
                st.caption("Select attendance status for each student.")

                attendance_data = []

                for s in class_students:
                    db_student_id = s["id"]
                    existing = today_records.get(db_student_id)
                    default_status = existing["status"] if existing else "Present"

                    state_key = f"attendance_{selected_group_id}_{today}_{db_student_id}"

                    if state_key not in st.session_state:
                        st.session_state[state_key] = default_status

                    current_status = st.session_state[state_key]

                    st.markdown(
                        f'**{s.get("office_student_id") or "N/A"} — {s["name"]}**'
                    )
                    st.caption(f'Roll No.: {s["roll_number"]}')

                    present_col, absent_col, _ = st.columns(
                        [1, 1, 6],
                        gap="small"
                    )

                    with present_col:
                        if st.button(
                            "✓ Present",
                            key=f"present_{selected_group_id}_{today}_{db_student_id}",
                            type="primary" if current_status == "Present" else "secondary",
                            use_container_width=True
                        ):
                            st.session_state[state_key] = "Present"
                            st.rerun()

                    with absent_col:
                        if st.button(
                            "✕ Absent",
                            key=f"absent_{selected_group_id}_{today}_{db_student_id}",
                            type="primary" if current_status == "Absent" else "secondary",
                            use_container_width=True
                        ):
                            st.session_state[state_key] = "Absent"
                            st.rerun()

                    attendance_data.append({
                        "Student ID / Enrollment No.": s.get("office_student_id") or "",
                        "Student Name": s["name"],
                        "Roll Number": s["roll_number"],
                        "Status": st.session_state[state_key],
                        "student_db_id": db_student_id
                    })

                    st.divider()

                edited_df = pd.DataFrame(attendance_data)

                present_total = (edited_df["Status"] == "Present").sum()
                absent_total = (edited_df["Status"] == "Absent").sum()

                c1, c2, c3 = st.columns(3)
                c1.metric("Total Students", len(edited_df))
                c2.metric("Present", int(present_total))
                c3.metric("Absent", int(absent_total))

                if st.button("💾 Save Class Attendance", use_container_width=True):
                    try:
                        current_time = datetime.now().astimezone().isoformat()
                        attendance_rows = []

                        for _, row in edited_df.iterrows():
                            attendance_rows.append({
                                "student_id": int(row["student_db_id"]),
                                "office_student_id": row["Student ID / Enrollment No."],
                                "name": row["Student Name"],
                                "roll_number": row["Roll Number"],
                                "attendance_date": today,
                                "attendance_time": current_time,
                                "status": row["Status"]
                            })

                        supabase.table("attendance_records").upsert(
                            attendance_rows,
                            on_conflict="student_id,attendance_date"
                        ).execute()

                        st.success("Class attendance saved successfully!")
                        st.rerun()

                    except Exception as e:
                        st.error(f"Could not save class attendance: {e}")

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

            student_group_map = {
                s["id"]: s.get("group_id") for s in students
            }
            group_name_map = {
                g["id"]: group_label(g) for g in groups
            }

            df["Group"] = (
                df["student_id"]
                .map(student_group_map)
                .map(group_name_map)
                .fillna("Unknown")
            )
            df["attendance_date"] = pd.to_datetime(
                df["attendance_date"]
            ).dt.date

            st.divider()
            st.subheader("Filter Attendance")
            filter_col1, filter_col2 = st.columns(2)

            with filter_col1:
                selected_group = st.selectbox(
                    "Class / Group",
                    ["All Groups"] + sorted(df["Group"].dropna().unique().tolist())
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

            filtered_df = df.copy()
            if selected_group != "All Groups":
                filtered_df = filtered_df[filtered_df["Group"] == selected_group]

            if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
                start_date, end_date = date_range
                filtered_df = filtered_df[
                    (filtered_df["attendance_date"] >= start_date)
                    & (filtered_df["attendance_date"] <= end_date)
                ]

            if search_student.strip():
                search_text = search_student.strip().lower()
                searchable_columns = ["name", "office_student_id", "roll_number"]
                search_mask = pd.Series(False, index=filtered_df.index)
                for column in searchable_columns:
                    if column in filtered_df.columns:
                        search_mask |= (
                            filtered_df[column].fillna("").astype(str)
                            .str.lower().str.contains(search_text, regex=False)
                        )
                filtered_df = filtered_df[search_mask]

            st.divider()
            st.subheader("Attendance Summary")
            total_records = len(filtered_df)
            present_count = (filtered_df["status"] == "Present").sum()
            absent_count = (filtered_df["status"] == "Absent").sum()

            c1, c2, c3 = st.columns(3)
            c1.metric("Total Records", total_records)
            c2.metric("Present", int(present_count))
            c3.metric("Absent", int(absent_count))

            if total_records:
                percentage = present_count / total_records * 100
                st.progress(float(percentage / 100))
                st.caption(f"Attendance Percentage: {percentage:.1f}%")

            st.divider()
            st.subheader("Detailed Attendance Report")
            if not filtered_df.empty:
                display_columns = [
                    "office_student_id", "name", "roll_number", "Group",
                    "attendance_date", "attendance_time", "status"
                ]
                display_columns = [
                    col for col in display_columns if col in filtered_df.columns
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
                st.dataframe(display_df, use_container_width=True, hide_index=True)
                csv = display_df.to_csv(index=False).encode("utf-8-sig")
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

# ---------------- STUDENT REPORTS ----------------
elif menu == "Student Reports":
    st.title("📊 Student Attendance Reports")
    st.caption("Individual student attendance performance and history.")

    try:
        students = get_students()
        records = get_attendance()
        groups = get_groups()
        active_students = [s for s in students if s.get("is_active", True)]

        if not active_students:
            st.info("No active students available.")
        else:
            group_map = {g["id"]: group_label(g) for g in groups}
            student_options = {
                f'{s.get("office_student_id") or "N/A"} - {s["name"]} ({s["roll_number"]})': s["id"]
                for s in active_students
            }

            selected_label = st.selectbox(
                "Select Student",
                list(student_options.keys())
            )
            selected_student_id = student_options[selected_label]
            selected_student = next(
                s for s in active_students if s["id"] == selected_student_id
            )
            student_records = [
                r for r in records
                if r["student_id"] == selected_student_id
            ]

            st.divider()
            st.subheader("Student Information")
            info1, info2, info3 = st.columns(3)
            info1.metric(
                "Student ID",
                selected_student.get("office_student_id") or "N/A"
            )
            info2.metric("Roll Number", selected_student["roll_number"])
            info3.metric(
                "Class / Group",
                group_map.get(selected_student.get("group_id"), "Unknown")
            )

            st.divider()
            total_days = len(student_records)
            present_days = sum(r["status"] == "Present" for r in student_records)
            absent_days = sum(r["status"] == "Absent" for r in student_records)
            attendance_percentage = (
                present_days / total_days * 100 if total_days else 0
            )

            st.subheader("Attendance Overview")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Records", total_days)
            c2.metric("Present Days", present_days)
            c3.metric("Absent Days", absent_days)
            c4.metric("Attendance", f"{attendance_percentage:.1f}%")
            st.progress(float(attendance_percentage / 100))

            st.divider()
            st.subheader("Monthly Attendance History")
            if student_records:
                report_df = pd.DataFrame(student_records)
                report_df["attendance_date"] = pd.to_datetime(
                    report_df["attendance_date"]
                )
                report_df["Month"] = report_df["attendance_date"].dt.strftime("%Y-%m")

                monthly_df = (
                    report_df.groupby("Month")
                    .agg(
                        Total_Days=("status", "count"),
                        Present=("status", lambda x: (x == "Present").sum()),
                        Absent=("status", lambda x: (x == "Absent").sum())
                    )
                    .reset_index()
                )
                monthly_df["Attendance %"] = (
                    monthly_df["Present"] / monthly_df["Total_Days"] * 100
                ).round(1)

                st.dataframe(monthly_df, use_container_width=True, hide_index=True)
                st.divider()
                st.subheader("Detailed Attendance History")

                history_df = report_df[
                    ["attendance_date", "attendance_time", "status"]
                ].copy()
                history_df = history_df.rename(columns={
                    "attendance_date": "Date",
                    "attendance_time": "Time",
                    "status": "Status"
                })
                st.dataframe(history_df, use_container_width=True, hide_index=True)

                csv = history_df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    "⬇️ Download Student Report",
                    data=csv,
                    file_name="student_attendance_report.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            else:
                st.info("No attendance history available for this student.")
    except Exception as e:
        st.error(f"Unable to generate student report: {e}")

# ---------------- FOOTER ----------------
st.sidebar.divider()
st.sidebar.caption("AI Smart Attendance Pro | Version 2.0")
