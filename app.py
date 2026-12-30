import streamlit as st
import pandas as pd
from datetime import datetime, date
from supabase import create_client

# ============================================================
# AI SMART ATTENDANCE PRO - MULTI ROLE MANUAL ATTENDANCE
# Roles: Admin, Teacher, Student
# ============================================================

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
    st.error("Database connection failed. Please check Streamlit Secrets.")
    st.stop()


def get_auth_client():
    if "auth_client" not in st.session_state:
        st.session_state.auth_client = create_client(
            st.secrets["SUPABASE_URL"],
            st.secrets["SUPABASE_ANON_KEY"]
        )
    return st.session_state.auth_client


auth_client = get_auth_client()

# ---------------- SESSION ----------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False


def logout():
    try:
        auth_client.auth.sign_out()
    except Exception:
        pass
    for key in [
        "logged_in", "user_id", "user_email", "organization_id",
        "user_role", "student_db_id", "member_id"
    ]:
        st.session_state.pop(key, None)
    st.rerun()


def set_session(user, organization_id, role, member_id=None, student_id=None):
    st.session_state.logged_in = True
    st.session_state.user_id = user.id
    st.session_state.user_email = user.email
    st.session_state.organization_id = organization_id
    st.session_state.user_role = role
    st.session_state.member_id = member_id
    st.session_state.student_db_id = student_id


# ---------------- LOGIN / REGISTRATION ----------------
if not st.session_state.logged_in:
    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Professional Attendance Management Platform")

    login_tab, register_tab, student_signup_tab, teacher_signup_tab = st.tabs(["Login", "Register Organization", "Student Sign Up", "Teacher Sign Up"])

    with login_tab:
        st.subheader("Login")
        with st.form("login_form"):
            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")
            login_clicked = st.form_submit_button("Login", use_container_width=True)

        if login_clicked:
            try:
                response = auth_client.auth.sign_in_with_password({
                    "email": email.strip(),
                    "password": password
                })
                user = response.user
                if not user or not response.session:
                    st.error("Login could not be completed. Please verify your email.")
                else:
                    member_result = (
                        supabase.table("organization_members")
                        .select("id, organization_id, role")
                        .eq("user_id", user.id)
                        .eq("is_active", True)
                        .limit(1)
                        .execute()
                    )
                    members = member_result.data or []

                    # Link a student account only after Supabase email verification
                    # has allowed the student to sign in successfully.
                    metadata = user.user_metadata or {}
                    pending_student_id = metadata.get("pending_student_id")
                    if pending_student_id and not members:
                        pending_result = (
                            supabase.table("students")
                            .select("id, organization_id, is_active, auth_user_id")
                            .eq("id", pending_student_id)
                            .limit(1)
                            .execute()
                        )
                        pending_rows = pending_result.data or []
                        if pending_rows:
                            pending_student = pending_rows[0]
                            if pending_student.get("is_active", True) and not pending_student.get("auth_user_id"):
                                supabase.table("students").update({
                                    "auth_user_id": user.id
                                }).eq("id", pending_student_id).eq(
                                    "organization_id", pending_student["organization_id"]
                                ).is_("auth_user_id", "null").execute()

                    # Activate a pre-registered teacher only after email verification.
                    pending_teacher_id = metadata.get("pending_teacher_id")
                    if pending_teacher_id and not members:
                        teacher_result = (
                            supabase.table("teacher_registry")
                            .select("id, organization_id, teacher_name, assigned_group_ids, auth_user_id, is_active")
                            .eq("id", pending_teacher_id)
                            .limit(1)
                            .execute()
                        )
                        teacher_rows = teacher_result.data or []
                        if teacher_rows:
                            pending_teacher = teacher_rows[0]
                            if pending_teacher.get("is_active", True) and not pending_teacher.get("auth_user_id"):
                                new_member = supabase.table("organization_members").insert({
                                    "organization_id": pending_teacher["organization_id"],
                                    "user_id": user.id,
                                    "role": "teacher",
                                    "is_active": True
                                }).execute()
                                teacher_member = new_member.data[0]
                                assigned_ids = pending_teacher.get("assigned_group_ids") or []
                                if assigned_ids:
                                    supabase.table("teacher_group_assignments").insert([{
                                        "organization_id": pending_teacher["organization_id"],
                                        "teacher_member_id": teacher_member["id"],
                                        "group_id": int(group_id)
                                    } for group_id in assigned_ids]).execute()
                                supabase.table("teacher_registry").update({
                                    "auth_user_id": user.id,
                                    "email": user.email
                                }).eq("id", pending_teacher_id).eq(
                                    "organization_id", pending_teacher["organization_id"]
                                ).is_("auth_user_id", "null").execute()
                                members = [teacher_member]

                    if members:
                        member = members[0]
                        set_session(
                            user,
                            member["organization_id"],
                            member["role"],
                            member_id=member["id"]
                        )
                        st.rerun()
                    else:
                        # Student accounts are linked directly to students.auth_user_id.
                        student_result = (
                            supabase.table("students")
                            .select("id, organization_id, is_active")
                            .eq("auth_user_id", user.id)
                            .limit(1)
                            .execute()
                        )
                        student_rows = student_result.data or []
                        if student_rows and student_rows[0].get("is_active", True):
                            student = student_rows[0]
                            set_session(
                                user,
                                student["organization_id"],
                                "student",
                                student_id=student["id"]
                            )
                            st.rerun()
                        else:
                            # First login after organization registration:
                            # create the organization and its first admin membership.
                            metadata = user.user_metadata or {}
                            org_name = metadata.get("organization_name")
                            org_type = metadata.get("organization_type")
                            admin_name = metadata.get("admin_name")

                            if not all([org_name, org_type, admin_name]):
                                st.error("No active Admin, Teacher or Student account is linked to this login.")
                            else:
                                org_response = supabase.table("organizations").insert({
                                    "organization_name": org_name,
                                    "organization_type": org_type,
                                    "admin_name": admin_name,
                                    "email": user.email
                                }).execute()
                                org = org_response.data[0]
                                member_response = supabase.table("organization_members").insert({
                                    "organization_id": org["id"],
                                    "user_id": user.id,
                                    "role": "admin",
                                    "is_active": True
                                }).execute()
                                member_id = member_response.data[0]["id"] if member_response.data else None
                                set_session(user, org["id"], "admin", member_id=member_id)
                                st.success("Organization account created successfully.")
                                st.rerun()
            except Exception as e:
                st.error(f"Login Error: {e}")

    with register_tab:
        st.subheader("Register Your Organization")
        org_type = st.selectbox(
            "Organization Type",
            ["School", "College", "Tuition / Coaching", "Other"],
            key="reg_org_type"
        )
        custom_type = ""
        if org_type == "Other":
            custom_type = st.text_input("Custom Organization Type")

        with st.form("organization_registration_form"):
            org_name = st.text_input("Organization Name")
            admin_name = st.text_input("Admin / Owner Name")
            reg_email = st.text_input("Email Address")
            reg_password = st.text_input("Create Password", type="password")
            confirm_password = st.text_input("Confirm Password", type="password")
            register_clicked = st.form_submit_button(
                "Create Organization Account",
                use_container_width=True
            )

        if register_clicked:
            final_type = custom_type.strip() if org_type == "Other" else org_type
            if not all([org_name.strip(), admin_name.strip(), reg_email.strip(),
                        reg_password, confirm_password, final_type]):
                st.warning("Please complete all required fields.")
            elif len(reg_password) < 8:
                st.warning("Password must contain at least 8 characters.")
            elif reg_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                try:
                    auth_client.auth.sign_up({
                        "email": reg_email.strip(),
                        "password": reg_password,
                        "options": {
                            "data": {
                                "organization_name": org_name.strip(),
                                "organization_type": final_type,
                                "admin_name": admin_name.strip()
                            }
                        }
                    })
                    st.success("Registration submitted. Verify your email, then log in.")
                except Exception as e:
                    st.error(f"Registration failed: {e}")

    with student_signup_tab:
        st.subheader("Student Sign Up")
        st.caption("Use the Student ID and name already registered by your school / organization.")
        with st.form("student_self_signup_form"):
            signup_student_id = st.text_input("Student ID / Enrollment No.")
            signup_student_name = st.text_input("Registered Student Name")
            signup_student_email = st.text_input("Email Address")
            signup_student_password = st.text_input("Create Password (minimum 8 characters)", type="password")
            signup_student_confirm = st.text_input("Confirm Password", type="password")
            student_signup_clicked = st.form_submit_button("Verify Details & Sign Up", use_container_width=True)

        if student_signup_clicked:
            if not all([signup_student_id.strip(), signup_student_name.strip(), signup_student_email.strip(), signup_student_password, signup_student_confirm]):
                st.warning("Please complete all fields.")
            elif len(signup_student_password) < 8:
                st.warning("Password must contain at least 8 characters.")
            elif signup_student_password != signup_student_confirm:
                st.error("Passwords do not match.")
            else:
                try:
                    matching_result = (
                        supabase.table("students")
                        .select("id, organization_id, name, office_student_id, auth_user_id, is_active")
                        .eq("office_student_id", signup_student_id.strip())
                        .execute()
                    )
                    matching_rows = [
                        row for row in (matching_result.data or [])
                        if str(row.get("name") or "").strip().casefold() == signup_student_name.strip().casefold()
                    ]
                    if not matching_rows:
                        st.error("Student ID and Name did not match a registered student. Please contact your organization admin.")
                    elif len(matching_rows) > 1:
                        st.error("More than one matching student was found. Please contact your organization admin to verify your Student ID.")
                    else:
                        matched_student = matching_rows[0]
                        if not matched_student.get("is_active", True):
                            st.error("This student account is inactive. Please contact your organization admin.")
                        elif matched_student.get("auth_user_id"):
                            st.warning("A login account is already linked to this student. Please use Login or contact your admin.")
                        else:
                            auth_client.auth.sign_up({
                                "email": signup_student_email.strip(),
                                "password": signup_student_password,
                                "options": {
                                    "data": {
                                        "pending_student_id": matched_student["id"],
                                        "pending_organization_id": matched_student["organization_id"]
                                    }
                                }
                            })
                            st.success("Sign-up submitted! Check your email and verify it. After verification, log in with your email and password to activate your student account.")
                except Exception as e:
                    st.error(f"Student sign-up failed: {e}")

    with teacher_signup_tab:
        st.subheader("Teacher Sign Up")
        st.caption("Only teachers registered by their organization admin can create an account.")
        with st.form("teacher_self_signup_form"):
            signup_teacher_name = st.text_input("Registered Teacher Name")
            signup_teacher_code = st.text_input("Unique Teacher Code")
            signup_teacher_email = st.text_input("Email Address")
            signup_teacher_password = st.text_input("Create Password (minimum 8 characters)", type="password")
            signup_teacher_confirm = st.text_input("Confirm Password", type="password")
            teacher_signup_clicked = st.form_submit_button("Verify Details & Sign Up", use_container_width=True)

        if teacher_signup_clicked:
            if not all([signup_teacher_name.strip(), signup_teacher_code.strip(), signup_teacher_email.strip(), signup_teacher_password, signup_teacher_confirm]):
                st.warning("Please complete all fields.")
            elif len(signup_teacher_password) < 8:
                st.warning("Password must contain at least 8 characters.")
            elif signup_teacher_password != signup_teacher_confirm:
                st.error("Passwords do not match.")
            else:
                try:
                    code_result = (
                        supabase.table("teacher_registry")
                        .select("id, organization_id, teacher_name, assigned_group_ids, auth_user_id, is_active")
                        .eq("teacher_code", signup_teacher_code.strip())
                        .execute()
                    )
                    matching_teachers = [row for row in (code_result.data or [])
                        if str(row.get("teacher_name") or "").strip().casefold() == signup_teacher_name.strip().casefold()]
                    if len(matching_teachers) != 1:
                        st.error("Teacher Name and Code do not match a registered teacher. Please contact your Admin.")
                    else:
                        matched_teacher = matching_teachers[0]
                        if not matched_teacher.get("is_active", True):
                            st.error("This teacher registration is inactive. Please contact your Admin.")
                        elif matched_teacher.get("auth_user_id"):
                            st.warning("This teacher registration is already linked to an account. Please log in.")
                        elif not (matched_teacher.get("assigned_group_ids") or []):
                            st.error("No class/group has been assigned yet. Please contact your Admin.")
                        else:
                            auth_client.auth.sign_up({
                                "email": signup_teacher_email.strip(),
                                "password": signup_teacher_password,
                                "options": {"data": {"pending_teacher_id": matched_teacher["id"]}}
                            })
                            st.success("Sign-up submitted! Verify your email, then log in to activate your Teacher account.")
                except Exception as e:
                    st.error(f"Teacher sign-up failed: {e}")

    st.stop()


# ---------------- COMMON HELPERS ----------------
ORG_ID = st.session_state.organization_id
ROLE = st.session_state.user_role


def get_students(active_only=False):
    q = (
        supabase.table("students")
        .select("*")
        .eq("organization_id", ORG_ID)
        .order("id")
    )
    rows = q.execute().data or []
    if active_only:
        rows = [s for s in rows if s.get("is_active", True)]
    return rows


def get_groups():
    return (
        supabase.table("groups")
        .select("*")
        .eq("organization_id", ORG_ID)
        .order("id")
        .execute()
        .data or []
    )


def get_attendance():
    return (
        supabase.table("attendance_records")
        .select("*")
        .eq("organization_id", ORG_ID)
        .order("attendance_date", desc=True)
        .execute()
        .data or []
    )


def get_assignments():
    return (
        supabase.table("teacher_group_assignments")
        .select("*")
        .eq("organization_id", ORG_ID)
        .execute()
        .data or []
    )


def group_label(group):
    return f'{group["group_name"]} ({group["group_type"]})'


def teacher_group_ids():
    if ROLE != "teacher":
        return {g["id"] for g in get_groups()}
    assignments = get_assignments()
    return {
        a["group_id"] for a in assignments
        if a.get("teacher_member_id") == st.session_state.get("member_id")
    }


def visible_groups():
    allowed = teacher_group_ids()
    return [g for g in get_groups() if g["id"] in allowed]


def visible_students():
    allowed = teacher_group_ids()
    return [s for s in get_students() if s.get("group_id") in allowed]


def admin_only():
    if ROLE != "admin":
        st.error("This section is available to Admin only.")
        st.stop()


# ---------------- SIDEBAR ----------------
st.sidebar.title("🎓 AI Smart Attendance")
st.sidebar.success(f"{ROLE.title()} Logged In")
st.sidebar.caption(st.session_state.get("user_email", ""))

if ROLE == "admin":
    menu_items = [
        "Dashboard", "Groups", "Students", "Teachers",
        "Mark Attendance", "Attendance Records", "Student Reports"
    ]
elif ROLE == "teacher":
    menu_items = [
        "Dashboard", "Mark Attendance", "Attendance Records", "Student Reports"
    ]
else:
    menu_items = ["My Dashboard", "My Attendance"]

menu = st.sidebar.radio("Navigation", menu_items)
if st.sidebar.button("Logout", use_container_width=True):
    logout()


# ---------------- STUDENT PORTAL ----------------
if ROLE == "student":
    own_student_id = st.session_state.student_db_id
    own_rows = [
        s for s in get_students()
        if s["id"] == own_student_id and s.get("is_active", True)
    ]
    if not own_rows:
        st.error("Your student profile is inactive or unavailable. Contact the Admin.")
        st.stop()
    own = own_rows[0]
    own_records = [r for r in get_attendance() if r.get("student_id") == own_student_id]

    if menu == "My Dashboard":
        st.title("Student Dashboard")
        st.caption("Your personal attendance overview.")
        present = sum(r.get("status") == "Present" for r in own_records)
        absent = sum(r.get("status") == "Absent" for r in own_records)
        total = len(own_records)
        pct = present / total * 100 if total else 0
        a, b, c, d = st.columns(4)
        a.metric("Student Name", own["name"])
        b.metric("Roll Number", own.get("roll_number", "—"))
        c.metric("Present Days", present)
        d.metric("Attendance", f"{pct:.1f}%")
        st.progress(pct / 100)
        st.subheader("Profile")
        st.write(f'**Student ID:** {own.get("office_student_id") or "—"}')
        group = next((g for g in get_groups() if g["id"] == own.get("group_id")), None)
        st.write(f'**Class / Group:** {group_label(group) if group else "—"}')
        st.subheader("Recent Attendance")
        if own_records:
            df = pd.DataFrame(own_records)[
                ["attendance_date", "attendance_time", "status"]
            ].rename(columns={
                "attendance_date": "Date",
                "attendance_time": "Time",
                "status": "Status"
            })
            st.dataframe(df.head(10), use_container_width=True, hide_index=True)
        else:
            st.info("No attendance records available yet.")

    elif menu == "My Attendance":
        st.title("My Attendance History")
        if own_records:
            df = pd.DataFrame(own_records)
            df["attendance_date"] = pd.to_datetime(df["attendance_date"]).dt.date
            st.metric("Total Attendance Records", len(df))
            st.dataframe(
                df[["attendance_date", "attendance_time", "status"]].rename(columns={
                    "attendance_date": "Date",
                    "attendance_time": "Time",
                    "status": "Status"
                }),
                use_container_width=True,
                hide_index=True
            )
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button("Download My Attendance (CSV)", csv,
                               "my_attendance.csv", "text/csv")
        else:
            st.info("No attendance history available.")
    st.sidebar.divider()
    st.sidebar.caption("AI Smart Attendance Pro | Student Portal")
    st.stop()


# ---------------- ROLE-SCOPED DATA ----------------
groups = visible_groups()
students = visible_students()
records = get_attendance()

# ---------------- DASHBOARD ----------------
if menu == "Dashboard":
    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Attendance Management Dashboard")
    all_students = get_students(active_only=True) if ROLE == "admin" else students
    all_groups = get_groups() if ROLE == "admin" else groups
    visible_ids = {s["id"] for s in all_students}
    scoped_records = [
        r for r in records
        if ROLE == "admin" or r.get("student_id") in visible_ids
    ]
    today = date.today().isoformat()
    todays = [r for r in scoped_records if str(r.get("attendance_date")) == today]
    present = sum(r.get("status") == "Present" for r in todays)
    absent = sum(r.get("status") == "Absent" for r in todays)
    marked = present + absent
    pct = present / marked * 100 if marked else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active Students", len(all_students))
    c2.metric("Classes / Groups", len(all_groups))
    c3.metric("Present Today", present)
    c4.metric("Absent Today", absent)
    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Today's Attendance")
        st.metric("Attendance Percentage", f"{pct:.1f}%")
        st.progress(pct / 100)
        if not marked:
            st.info("Today's attendance has not been marked yet.")
    with right:
        st.subheader("Attendance Summary")
        if marked:
            st.bar_chart(pd.DataFrame({
                "Students": [present, absent]
            }, index=["Present", "Absent"]))
        else:
            st.info("No attendance data available today.")
    st.subheader("Recent Attendance")
    if scoped_records:
        recent = pd.DataFrame(scoped_records[:10])
        cols = [c for c in [
            "office_student_id", "name", "roll_number",
            "attendance_date", "attendance_time", "status"
        ] if c in recent.columns]
        st.dataframe(recent[cols], use_container_width=True, hide_index=True)
    else:
        st.info("No attendance records available.")


# ---------------- GROUPS ----------------
elif menu == "Groups":
    admin_only()
    st.title("🏫 Class / Group Management")
    with st.form("create_group_form"):
        group_name = st.text_input("Group Name", placeholder="Example: Class 10, BCA")
        group_type = st.selectbox(
            "Group Type",
            ["School Class", "College Department", "Tuition / Coaching", "Other"]
        )
        custom_type = ""
        if group_type == "Other":
            custom_type = st.text_input("Custom Group Type")
        create_group = st.form_submit_button("Create Group", use_container_width=True)
    if create_group:
        final_type = custom_type.strip() if group_type == "Other" else group_type
        if not group_name.strip() or not final_type:
            st.warning("Please enter all required details.")
        else:
            try:
                supabase.table("groups").insert({
                    "group_name": group_name.strip(),
                    "group_type": final_type,
                    "organization_id": ORG_ID
                }).execute()
                st.success("Group created successfully.")
                st.rerun()
            except Exception as e:
                st.error(f"Group Error: {e}")
    st.subheader("Registered Groups")
    current_groups = get_groups()
    if current_groups:
        st.dataframe(pd.DataFrame([{
            "Group Name": g["group_name"],
            "Group Type": g["group_type"]
        } for g in current_groups]), use_container_width=True, hide_index=True)
    else:
        st.info("No groups created yet.")


# ---------------- STUDENTS ----------------
elif menu == "Students":
    admin_only()
    st.title("👨‍🎓 Student Management")
    current_groups = get_groups()
    if not current_groups:
        st.warning("Create a class/group before registering students.")
    else:
        options = {group_label(g): g["id"] for g in current_groups}
        with st.form("add_student_form"):
            office_id = st.text_input("Student ID / Enrollment No.")
            name = st.text_input("Student Name")
            roll = st.text_input("Roll Number")
            selected_group = st.selectbox("Class / Group", list(options.keys()))
            add_student = st.form_submit_button("Register Student", use_container_width=True)
        if add_student:
            if not all([office_id.strip(), name.strip(), roll.strip()]):
                st.warning("Please complete all fields.")
            else:
                try:
                    supabase.table("students").insert({
                        "office_student_id": office_id.strip(),
                        "name": name.strip(),
                        "roll_number": roll.strip(),
                        "group_id": options[selected_group],
                        "organization_id": ORG_ID,
                        "is_active": True
                    }).execute()
                    st.success("Student registered successfully.")
                    st.rerun()
                except Exception as e:
                    if "23505" in str(e) or "duplicate" in str(e).lower():
                        st.error("Student ID or Roll Number already exists in this organization.")
                    else:
                        st.error(f"Registration Error: {e}")

    st.divider()
    st.subheader("Student Accounts (Optional)")
    st.caption("Create a login for a registered student so they can view only their own attendance.")
    current_students = get_students(active_only=True)
    unlinked = [s for s in current_students if not s.get("auth_user_id")]
    if unlinked:
        student_map = {
            f'{s.get("office_student_id") or ""} — {s["name"]} ({s.get("roll_number") or ""})': s
            for s in unlinked
        }
        with st.form("student_account_form"):
            chosen_student_label = st.selectbox("Select Student", list(student_map.keys()))
            student_email = st.text_input("Student Login Email")
            student_password = st.text_input("Temporary Password (minimum 8 characters)", type="password")
            create_student_account = st.form_submit_button("Create Student Login", use_container_width=True)
        if create_student_account:
            chosen_student = student_map[chosen_student_label]
            if not student_email.strip() or len(student_password) < 8:
                st.warning("Enter a valid email and password with at least 8 characters.")
            else:
                try:
                    created = supabase.auth.admin.create_user({
                        "email": student_email.strip(),
                        "password": student_password,
                        "email_confirm": True
                    })
                    auth_user = created.user
                    supabase.table("students").update({
                        "auth_user_id": auth_user.id
                    }).eq("id", chosen_student["id"]).eq("organization_id", ORG_ID).execute()
                    st.success("Student login created and linked. Share the login credentials securely with the student.")
                except Exception as e:
                    st.error(f"Could not create student login: {e}")
    else:
        st.info("All active students already have login accounts, or no active students are registered.")

    st.divider()
    st.subheader("Registered Students")
    current_students = get_students()
    current_groups = get_groups()
    group_map = {g["id"]: group_label(g) for g in current_groups}

    if current_students:
        search_student = st.text_input(
            "Search Student",
            placeholder="Enter student name, Student ID or Roll Number",
            key="registered_student_search"
        )
        filtered_students = current_students
        if search_student.strip():
            query = search_student.strip().casefold()
            filtered_students = [
                student for student in current_students
                if query in str(student.get("name") or "").casefold()
                or query in str(student.get("office_student_id") or "").casefold()
                or query in str(student.get("roll_number") or "").casefold()
            ]
            st.caption(f"Showing {len(filtered_students)} matching student(s).")

        if not filtered_students:
            st.info("No students match your search.")
        else:
            for group in current_groups:
                group_students = [student for student in filtered_students if student.get("group_id") == group["id"]]
                if group_students:
                    st.markdown(f"### {group_label(group)}")
                    header = st.columns([1.2, 1.5, 1, 1, 1, 0.7])
                    for col, label in zip(header, ["Student ID", "Name", "Roll Number", "Login", "Status", "Action"]):
                        col.markdown(f"**{label}**")
                    for student in group_students:
                        sid = student["id"]
                        cols = st.columns([1.2, 1.5, 1, 1, 1, 0.7])
                        cols[0].write(student.get("office_student_id") or "")
                        cols[1].write(student.get("name") or "")
                        cols[2].write(student.get("roll_number") or "")
                        cols[3].write("Linked" if student.get("auth_user_id") else "Not linked")
                        cols[4].write("Active" if student.get("is_active", True) else "Inactive")
                        if cols[5].button("Edit", key=f"edit_student_row_{sid}"):
                            st.session_state["editing_student_id"] = sid
                            st.rerun()
                        if st.session_state.get("editing_student_id") == sid:
                            st.markdown(f"**Edit: {student.get('name') or 'Student'}**")
                            edit_group_options = {group_label(g): g["id"] for g in current_groups}
                            labels = list(edit_group_options.keys())
                            current_label = group_map.get(student.get("group_id"))
                            default_index = labels.index(current_label) if current_label in labels else 0
                            with st.form(f"edit_student_form_{sid}"):
                                edit_office_id = st.text_input("Student ID / Enrollment No.", value=student.get("office_student_id") or "")
                                edit_name = st.text_input("Student Name", value=student.get("name") or "")
                                edit_roll = st.text_input("Roll Number", value=student.get("roll_number") or "")
                                edit_group = st.selectbox("Class / Group", labels, index=default_index)
                                save = st.form_submit_button("Save Changes", use_container_width=True)
                                cancel = st.form_submit_button("Cancel")
                            if save:
                                if not all([edit_office_id.strip(), edit_name.strip(), edit_roll.strip()]):
                                    st.warning("Student ID, name and roll number are required.")
                                else:
                                    try:
                                        supabase.table("students").update({
                                            "office_student_id": edit_office_id.strip(),
                                            "name": edit_name.strip(),
                                            "roll_number": edit_roll.strip(),
                                            "group_id": edit_group_options[edit_group]
                                        }).eq("id", sid).eq("organization_id", ORG_ID).execute()
                                        st.session_state.pop("editing_student_id", None)
                                        st.success("Student details updated successfully.")
                                        st.rerun()
                                    except Exception as e:
                                        if "23505" in str(e) or "duplicate" in str(e).lower():
                                            st.error("Student ID or Roll Number already exists in this organization.")
                                        else:
                                            st.error(f"Student update failed: {e}")
                            if cancel:
                                st.session_state.pop("editing_student_id", None)
                                st.rerun()

        st.markdown("### Student Account Status")
        status_map = {
            f'{student.get("office_student_id") or ""} — {student["name"]} ({student.get("roll_number") or ""}) [{group_map.get(student.get("group_id"), "Unknown")}]': student
            for student in current_students
        }
        status_options = ["Select a student to view account status"] + list(status_map.keys())
        status_label = st.selectbox("Select Student", status_options, index=0, key="student_status_select")
        if status_label != status_options[0]:
            selected = status_map[status_label]
            st.write(f"**Name:** {selected.get('name') or ''}")
            st.write(f"**Student ID:** {selected.get('office_student_id') or ''}")
            st.write(f"**Roll Number:** {selected.get('roll_number') or ''}")
            st.write(f"**Class / Group:** {group_map.get(selected.get('group_id'), 'Unknown')}")
            st.write(f"**Current Status:** {'Active' if selected.get('is_active', True) else 'Inactive'}")
            st.write(f"**Login:** {'Linked' if selected.get('auth_user_id') else 'Not linked'}")
            new_active = not selected.get("is_active", True)
            button_label = "Reactivate Student" if new_active else "Deactivate Student"
            if st.button(button_label, use_container_width=True):
                try:
                    supabase.table("students").update({"is_active": new_active}).eq("id", selected["id"]).eq("organization_id", ORG_ID).execute()
                    st.success("Student status updated.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Update Error: {e}")
    else:
        st.info("No students registered yet.")

# ---------------- TEACHERS ----------------
elif menu == "Teachers":
    admin_only()
    st.title("👩‍🏫 Teacher Management")
    st.caption("Create teacher login accounts and assign classes.")

    current_teacher_groups = get_groups()
    if not current_teacher_groups:
        st.warning("Create a class/group before registering a teacher.")
    else:
        group_choices = {group_label(g): g["id"] for g in current_teacher_groups}
        with st.form("create_teacher_form"):
            teacher_name = st.text_input("Teacher Name")
            teacher_code = st.text_input("Unique Teacher Code", help="Create a unique code and share it privately with this teacher.")
            selected_teacher_groups = st.multiselect("Assign Classes / Groups", list(group_choices.keys()))
            create_teacher = st.form_submit_button("Register Teacher", use_container_width=True)

        if create_teacher:
            if not teacher_name.strip() or not teacher_code.strip() or not selected_teacher_groups:
                st.warning("Enter teacher name, unique code and assign at least one class/group.")
            else:
                try:
                    supabase.table("teacher_registry").insert({
                        "organization_id": ORG_ID,
                        "teacher_name": teacher_name.strip(),
                        "teacher_code": teacher_code.strip(),
                        "assigned_group_ids": [group_choices[label] for label in selected_teacher_groups],
                        "is_active": True
                    }).execute()
                    st.success("Teacher registered. Share the Teacher Name and Unique Code securely with the teacher.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Teacher registration failed: {e}")

    registry_rows = (
        supabase.table("teacher_registry")
        .select("teacher_name, teacher_code, email, assigned_group_ids, auth_user_id, is_active")
        .eq("organization_id", ORG_ID)
        .order("id")
        .execute()
        .data or []
    )
    if registry_rows:
        st.subheader("Teacher Registrations")
        group_lookup = {g["id"]: g["group_name"] for g in get_groups()}
        st.dataframe(pd.DataFrame([{
            "Teacher Name": t.get("teacher_name"),
            "Teacher Code": t.get("teacher_code"),
            "Assigned Classes": ", ".join(group_lookup.get(int(gid), str(gid)) for gid in (t.get("assigned_group_ids") or [])),
            "Email": t.get("email") or "Not signed up",
            "Account Status": "Activated" if t.get("auth_user_id") else ("Inactive" if not t.get("is_active", True) else "Awaiting Sign Up")
        } for t in registry_rows]), use_container_width=True, hide_index=True)

    st.divider()
    member_rows = (
        supabase.table("organization_members")
        .select("id, user_id, role, is_active")
        .eq("organization_id", ORG_ID)
        .eq("role", "teacher")
        .execute()
        .data or []
    )
    assignment_rows = get_assignments()
    group_rows = get_groups()

    if member_rows:
        user_ids = [m["user_id"] for m in member_rows]
        # Resolve email addresses from Auth Admin API where available.
        teacher_display = []
        for m in member_rows:
            email_text = m["user_id"]
            try:
                auth_user_response = supabase.auth.admin.get_user_by_id(m["user_id"])
                if auth_user_response and auth_user_response.user:
                    email_text = auth_user_response.user.email or email_text
            except Exception:
                pass
            assigned_names = [
                g["group_name"] for g in group_rows
                if any(a.get("teacher_member_id") == m["id"] and a.get("group_id") == g["id"]
                       for a in assignment_rows)
            ]
            teacher_display.append({
                "Teacher Email / User ID": email_text,
                "Assigned Groups": ", ".join(assigned_names) or "Not assigned",
                "Status": "Active" if m.get("is_active", True) else "Inactive"
            })
        st.dataframe(pd.DataFrame(teacher_display), use_container_width=True, hide_index=True)

        active_teachers = [m for m in member_rows if m.get("is_active", True)]
        if active_teachers and group_rows:
            teacher_options = {}
            for m in active_teachers:
                label = m["user_id"]
                try:
                    detail = supabase.auth.admin.get_user_by_id(m["user_id"])
                    if detail and detail.user and detail.user.email:
                        label = detail.user.email
                except Exception:
                    pass
                teacher_options[label] = m
            selected_teacher_label = st.selectbox("Select Teacher for Assignment", list(teacher_options.keys()))
            selected_teacher = teacher_options[selected_teacher_label]
            group_options = {group_label(g): g["id"] for g in group_rows}
            selected_group_labels = st.multiselect("Assign Groups", list(group_options.keys()))
            if st.button("Save Teacher Assignments", use_container_width=True):
                try:
                    supabase.table("teacher_group_assignments").delete().eq(
                        "organization_id", ORG_ID
                    ).eq("teacher_member_id", selected_teacher["id"]).execute()
                    rows = [{
                        "organization_id": ORG_ID,
                        "teacher_member_id": selected_teacher["id"],
                        "group_id": group_options[label]
                    } for label in selected_group_labels]
                    if rows:
                        supabase.table("teacher_group_assignments").insert(rows).execute()
                    st.success("Teacher assignments updated.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Assignment Error: {e}")
    else:
        st.info("No teacher accounts have been created yet.")


# ---------------- MARK ATTENDANCE ----------------
elif menu == "Mark Attendance":
    st.title("📝 Class-wise Attendance")
    st.caption("Mark attendance for the selected class.")
    if not groups:
        st.warning("No assigned classes are available. Ask the Admin to assign a class.")
    else:
        group_options = {group_label(g): g["id"] for g in groups}
        chosen_group = st.selectbox("Select Class / Group", list(group_options.keys()))
        group_id = group_options[chosen_group]
        class_students = [
            s for s in students
            if s.get("group_id") == group_id and s.get("is_active", True)
        ]
        if not class_students:
            st.info("No active students in this class.")
        else:
            today = date.today().isoformat()
            todays = {
                r["student_id"]: r for r in records
                if str(r.get("attendance_date")) == today
            }
            st.subheader("Daily Attendance Register")
            attendance_rows = []
            for student in class_students:
                sid = student["id"]
                old = todays.get(sid)
                default = old.get("status", "Present") if old else "Present"
                key = f"att_{group_id}_{today}_{sid}"
                if key not in st.session_state:
                    st.session_state[key] = default
                st.markdown(f'**{student.get("office_student_id") or "N/A"} — {student["name"]}**')
                st.caption(f'Roll Number: {student.get("roll_number") or "—"}')
                pcol, acol, _ = st.columns([1, 1, 6], gap="small")
                with pcol:
                    if st.button("✓ Present", key=f"p_{group_id}_{today}_{sid}",
                                 type="primary" if st.session_state[key] == "Present" else "secondary",
                                 use_container_width=True):
                        st.session_state[key] = "Present"
                        st.rerun()
                with acol:
                    if st.button("✕ Absent", key=f"a_{group_id}_{today}_{sid}",
                                 type="primary" if st.session_state[key] == "Absent" else "secondary",
                                 use_container_width=True):
                        st.session_state[key] = "Absent"
                        st.rerun()
                attendance_rows.append({
                    "Student ID": student.get("office_student_id") or "",
                    "Student Name": student["name"],
                    "Roll Number": student.get("roll_number") or "",
                    "Status": st.session_state[key],
                    "student_db_id": sid
                })
                st.divider()

            preview = pd.DataFrame(attendance_rows)
            p_count = int((preview["Status"] == "Present").sum())
            a_count = int((preview["Status"] == "Absent").sum())
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Students", len(preview))
            m2.metric("Present", p_count)
            m3.metric("Absent", a_count)

            if st.button("💾 Save Class Attendance", use_container_width=True):
                try:
                    current_time = datetime.now().astimezone().isoformat()
                    payload = [{
                        "organization_id": ORG_ID,
                        "student_id": int(row["student_db_id"]),
                        "office_student_id": row["Student ID"],
                        "name": row["Student Name"],
                        "roll_number": row["Roll Number"],
                        "attendance_date": today,
                        "attendance_time": current_time,
                        "status": row["Status"]
                    } for _, row in preview.iterrows()]
                    supabase.table("attendance_records").upsert(
                        payload,
                        on_conflict="student_id,attendance_date"
                    ).execute()
                    st.success("Class attendance saved successfully.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not save attendance: {e}")


# ---------------- ATTENDANCE RECORDS ----------------
elif menu == "Attendance Records":
    st.title("📋 Attendance Records")
    visible_ids = {s["id"] for s in students}
    scoped = records if ROLE == "admin" else [
        r for r in records if r.get("student_id") in visible_ids
    ]
    if not scoped:
        st.info("No attendance records available.")
    else:
        df = pd.DataFrame(scoped)
        student_group = {s["id"]: s.get("group_id") for s in get_students()}
        group_names = {g["id"]: group_label(g) for g in get_groups()}
        df["Group"] = df["student_id"].map(student_group).map(group_names).fillna("Unknown")
        df["attendance_date"] = pd.to_datetime(df["attendance_date"]).dt.date
        c1, c2 = st.columns(2)
        with c1:
            chosen_group = st.selectbox(
                "Class / Group",
                ["All Groups"] + sorted(df["Group"].unique().tolist())
            )
        with c2:
            search = st.text_input("Search Student", placeholder="Name, ID or Roll Number")
        min_d, max_d = df["attendance_date"].min(), df["attendance_date"].max()
        date_range = st.date_input(
            "Attendance Date Range",
            value=(min_d, max_d),
            min_value=min_d,
            max_value=max_d
        )
        filtered = df.copy()
        if chosen_group != "All Groups":
            filtered = filtered[filtered["Group"] == chosen_group]
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            filtered = filtered[
                (filtered["attendance_date"] >= date_range[0]) &
                (filtered["attendance_date"] <= date_range[1])
            ]
        if search.strip():
            q = search.strip().lower()
            mask = pd.Series(False, index=filtered.index)
            for col in ["name", "office_student_id", "roll_number"]:
                if col in filtered:
                    mask |= filtered[col].fillna("").astype(str).str.lower().str.contains(q, regex=False)
            filtered = filtered[mask]
        present = int((filtered["status"] == "Present").sum())
        absent = int((filtered["status"] == "Absent").sum())
        x, y, z = st.columns(3)
        x.metric("Total Records", len(filtered))
        y.metric("Present", present)
        z.metric("Absent", absent)
        if len(filtered):
            st.progress(present / len(filtered))
            st.caption(f"Attendance Percentage: {present / len(filtered) * 100:.1f}%")
            output = filtered[[
                "office_student_id", "name", "roll_number", "Group",
                "attendance_date", "attendance_time", "status"
            ]].rename(columns={
                "office_student_id": "Student ID",
                "name": "Student Name",
                "roll_number": "Roll Number",
                "attendance_date": "Date",
                "attendance_time": "Time",
                "status": "Status"
            })
            st.dataframe(output, use_container_width=True, hide_index=True)
            st.download_button(
                "Download Attendance Report (CSV)",
                output.to_csv(index=False).encode("utf-8-sig"),
                "attendance_report.csv",
                "text/csv"
            )
        else:
            st.info("No records match the selected filters.")


# ---------------- STUDENT REPORTS ----------------
elif menu == "Student Reports":
    st.title("📊 Student Attendance Reports")
    report_students = get_students(active_only=True) if ROLE == "admin" else students
    visible_ids = {s["id"] for s in report_students}
    report_records = [
        r for r in records if r.get("student_id") in visible_ids
    ]
    if not report_students:
        st.info("No students available in your assigned groups.")
    else:
        options = {
            f'{s.get("office_student_id") or "N/A"} — {s["name"]} ({s.get("roll_number") or ""})': s
            for s in report_students
        }
        selected_label = st.selectbox("Select Student", list(options.keys()))
        selected_student = options[selected_label]
        sid = selected_student["id"]
        history = [r for r in report_records if r.get("student_id") == sid]
        present = sum(r.get("status") == "Present" for r in history)
        absent = sum(r.get("status") == "Absent" for r in history)
        total = len(history)
        pct = present / total * 100 if total else 0
        a, b, c, d = st.columns(4)
        a.metric("Student ID", selected_student.get("office_student_id") or "—")
        b.metric("Roll Number", selected_student.get("roll_number") or "—")
        c.metric("Present Days", present)
        d.metric("Attendance", f"{pct:.1f}%")
        st.progress(pct / 100)
        if history:
            hist_df = pd.DataFrame(history)
            hist_df["attendance_date"] = pd.to_datetime(hist_df["attendance_date"])
            hist_df["Month"] = hist_df["attendance_date"].dt.strftime("%Y-%m")
            monthly = hist_df.groupby("Month").agg(
                Total_Days=("status", "count"),
                Present=("status", lambda x: (x == "Present").sum()),
                Absent=("status", lambda x: (x == "Absent").sum())
            ).reset_index()
            monthly["Attendance %"] = (
                monthly["Present"] / monthly["Total_Days"] * 100
            ).round(1)
            st.subheader("Monthly Attendance")
            st.dataframe(monthly, use_container_width=True, hide_index=True)
            detail = hist_df[[
                "attendance_date", "attendance_time", "status"
            ]].rename(columns={
                "attendance_date": "Date",
                "attendance_time": "Time",
                "status": "Status"
            })
            st.subheader("Detailed Attendance History")
            st.dataframe(detail, use_container_width=True, hide_index=True)
            st.download_button(
                "Download Student Report (CSV)",
                detail.to_csv(index=False).encode("utf-8-sig"),
                "student_attendance_report.csv",
                "text/csv"
            )
        else:
            st.info("No attendance history available for this student.")


# ---------------- FOOTER ----------------
st.sidebar.divider()
st.sidebar.caption("AI Smart Attendance Pro | Version 3.0")
