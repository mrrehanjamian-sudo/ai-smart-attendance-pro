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
