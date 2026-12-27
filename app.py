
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
    st.error("Database connection failed. Please check Secrets.")
    st.stop()

# ---------------- ADMIN LOGIN ----------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if not st.session_state.logged_in:
    st.title("🎓 AI Smart Attendance Pro")
    st.subheader("Admin Login")

    password = st.text_input("Enter Admin Password", type="password")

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
    ["Dashboard", "Groups", "Students", "Mark Attendance", "Attendance Records"]
)

if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.rerun()

# ---------------- DATA FUNCTIONS ----------------

def get_students():
    return supabase.table("students").select("*").order("id").execute().data

def get_attendance():
    return supabase.table("attendance_records").select("*").order(
        "attendance_date", desc=True
    ).execute().data


# ---------------- GROUPS MANAGEMENT ----------------

if menu == "Groups":
    st.title("🏫 Class / Department Management")

    st.subheader("Create New Group")

    with st.form("add_group"):
        group_name = st.text_input(
            "Class / Department / Site Name"
        )

        group_type = st.selectbox(
    "Group Type",
    [
        "School Class",
        "College Department",
        "Tuition Class",
        "Other"
    ]
)
        custom_group_type = ""

if group_type == "Other":
    custom_group_type = st.text_input("Enter Custom Group Type")

        description = st.text_area("Description")

        submitted = st.form_submit_button("Create Group")

        if submitted:
            if group_name.strip():
                try:
                    supabase.table("groups").insert({
                        "group_name": group_name.strip(),
                        "group_type": custom_group_type.strip() if group_type == "Other" else group_type,
                        "description": description.strip()
                    }).execute()

                    st.success("Group created successfully!")
                    st.rerun()

                except Exception as e:
                    st.error(f"Group Error: {e}")
            else:
                st.warning("Please enter a group name.")

    st.divider()
    st.subheader("Registered Groups")

    try:
        groups = supabase.table("groups").select("*").order("id").execute().data

        if groups:
            st.dataframe(
                pd.DataFrame(groups),
                use_container_width=True
            )
        else:
            st.info("No groups created yet.")

    except Exception as e:
        st.error(f"Unable to load groups: {e}")


# ---------------- STUDENTS ----------------

elif menu == "Students":
    st.title("👨‍🎓 Students Management")

    with st.form("add_student"):
        name = st.text_input("Student Name")
        roll = st.text_input("Roll Number")
        submitted = st.form_submit_button("Add Student")

        if submitted:
            if name.strip() and roll.strip():
                try:
                    supabase.table("students").insert({
                        "name": name.strip(),
                        "roll_number": roll.strip()
                    }).execute()

                    st.success("Student added successfully!")
                    st.rerun()

                except Exception:
                    st.error("Could not add student. Check if roll number already exists.")
            else:
                st.warning("Please enter both name and roll number.")

    st.subheader("Registered Students")

    try:
        students = get_students()

        if students:
            st.dataframe(
                pd.DataFrame(students),
                use_container_width=True
            )
        else:
            st.info("No students registered yet.")

    except Exception:
        st.error("Could not load students.")

# ---------------- MARK ATTENDANCE ----------------

elif menu == "Mark Attendance":
    st.title("📝 Mark Attendance")

    try:
        students = get_students()

        if not students:
            st.warning("Please add students first.")
        else:
            student_options = {
                f'{s["name"]} ({s["roll_number"]})': s
                for s in students
            }

            selected = st.selectbox(
                "Select Student",
                list(student_options.keys())
            )

            if st.button("Mark Present", use_container_width=True):
                student = student_options[selected]

                try:
                    supabase.table("attendance_records").insert({
                        "student_id": student["id"],
                        "name": student["name"],
                        "attendance_date": str(date.today()),
                        "attendance_time": datetime.now().astimezone().isoformat(),
                        "status": "Present"
                    }).execute()

                    st.success(f'Attendance marked for {student["name"]}!')

                except Exception:
                    st.warning("Attendance may already be marked for today.")

    except Exception:
        st.error("Unable to load student list.")

# ---------------- ATTENDANCE RECORDS ----------------

elif menu == "Attendance Records":
    st.title("📋 Attendance Records")

    try:
        records = get_attendance()

        if records:
            df = pd.DataFrame(records)

            st.dataframe(df, use_container_width=True)

            csv = df.to_csv(index=False).encode("utf-8")

            st.download_button(
                "⬇️ Download Attendance CSV",
                csv,
                "attendance_records.csv",
                "text/csv"
            )
        else:
            st.info("No attendance records available.")

    except Exception:
        st.error("Unable to load attendance records.")

st.sidebar.caption("AI Smart Attendance Pro | Version 1.0")
