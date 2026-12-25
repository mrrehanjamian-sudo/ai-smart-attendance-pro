
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="AI Smart Attendance Pro",
    page_icon="🎓",
    layout="wide"
)

# Session data
if "attendance" not in st.session_state:
    st.session_state.attendance = []

if "students" not in st.session_state:
    st.session_state.students = ["REHAN"]

# Custom design
st.markdown("""
<style>
.stApp {
    background-color: #0f172a;
    color: white;
}
[data-testid="stSidebar"] {
    background-color: #111827;
}
h1, h2, h3, p, label {
    color: white !important;
}
[data-testid="stMetric"] {
    background: #1e293b;
    padding: 20px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

# Sidebar
st.sidebar.title("🎓 AI Attendance Pro")
st.sidebar.caption("Face Recognition System")

page = st.sidebar.radio(
    "MAIN MENU",
    [
        "Dashboard",
        "Live Attendance",
        "Students",
        "Attendance Records"
    ]
)

st.sidebar.divider()
st.sidebar.success("System Online")

# Dashboard
if page == "Dashboard":

    st.title("🎓 AI Smart Attendance Pro")
    st.caption("Intelligent Face Recognition Attendance Management")

    today = datetime.now().strftime("%Y-%m-%d")

    today_records = [
        x for x in st.session_state.attendance
        if x["Date"] == today
    ]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Students", len(st.session_state.students))
    col2.metric("Present Today", len(today_records))
    col3.metric("Absent Today", max(0, len(st.session_state.students) - len(today_records)))
    col4.metric("Total Records", len(st.session_state.attendance))

    st.divider()

    st.subheader("Welcome to AI Attendance System")

    st.info(
        "This platform will recognize registered faces "
        "and automatically manage attendance."
    )

    left, right = st.columns(2)

    with left:
        st.subheader("🚀 System Features")
        st.write("✅ AI Face Recognition")
        st.write("✅ Live Camera Attendance")
        st.write("✅ Student Management")
        st.write("✅ Automatic Attendance")
        st.write("✅ Attendance Reports")

    with right:
        st.subheader("📊 Recent Attendance")

        if st.session_state.attendance:
            st.dataframe(
                pd.DataFrame(st.session_state.attendance),
                use_container_width=True
            )
        else:
            st.info("No attendance records yet.")

# Live Attendance
elif page == "Live Attendance":

    st.title("📷 Live Face Recognition")
    st.info("Camera and AI recognition will be connected in the next development step.")

    st.write("Registered student:", ", ".join(st.session_state.students))

# Students
elif page == "Students":

    st.title("👨‍🎓 Student Management")

    student_name = st.text_input("Enter Student Name")

    if st.button("Add Student"):
        name = student_name.strip().upper()

        if name and name not in st.session_state.students:
            st.session_state.students.append(name)
            st.success(f"{name} added successfully!")
        elif name in st.session_state.students:
            st.warning("Student already exists.")
        else:
            st.warning("Please enter a name.")

    st.subheader("Registered Students")

    for student in st.session_state.students:
        st.write("👤", student)

# Attendance Records
elif page == "Attendance Records":

    st.title("📋 Attendance Records")

    if st.session_state.attendance:

        df = pd.DataFrame(st.session_state.attendance)

        st.dataframe(df, use_container_width=True)

        csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Attendance CSV",
            csv,
            "attendance.csv",
            "text/csv"
        )

    else:
        st.info("No attendance records available.")

st.sidebar.divider()
st.sidebar.caption("AI Smart Attendance Pro | Version 1.0")
