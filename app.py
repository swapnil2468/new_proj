"""
Medical Appointment Scheduling System with LangChain Integration
Features: Login system, Patient/Doctor dashboards, Email simulation
"""
from dotenv import load_dotenv
import streamlit as st
import pandas as pd
import json
import os
from datetime import datetime, timedelta

# Import LangChain agent and utilities
from agent import get_agent
from utils.db_utils import DatabaseUtils
from utils.communication import CommunicationService
from utils.scheduler import SchedulerService
from utils.data_generator import DataGenerator
load_dotenv()   
# Page configuration
st.set_page_config(
    page_title="MediCare Appointment System",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize services
@st.cache_resource
def initialize_services():
    """Initialize all services"""
    db_utils = DatabaseUtils()
    communication = CommunicationService()
    scheduler = SchedulerService()
    data_generator = DataGenerator()
    agent = get_agent()

    # Create a single service context (dict) and store it in session_state for easy access
    services = {
        "db_utils": db_utils,
        "communication": communication,
        "scheduler": scheduler,
        "data_generator": data_generator,
        "agent": agent
    }

    # Store services in session_state for other functions to use (dependency injection style)
    # We wrap this in a try/except because session_state may be unavailable during some tests
    try:
        st.session_state["services"] = services
    except Exception:
        # If session_state isn't available, we still return the tuple so callers that unpack still work.
        pass

    # Return the original tuple so existing unpacking in the code keeps working
    return db_utils, communication, scheduler, data_generator, agent

def load_users():
    """Load user credentials from users.json"""
    try:
        with open('users.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        st.error("users.json file not found. Please contact administrator.")
        return {"patients": {}, "doctors": {}}

def authenticate_user(username: str, password: str, user_type: str) -> bool:
    """Authenticate user credentials"""
    users = load_users()
    user_group = users.get(user_type + 's', {})  # 'patients' or 'doctors'
    return user_group.get(username) == password

def login_page():
    """Display login page"""
    st.title("🏥 MediCare Appointment System")
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.subheader("🔐 Login")
        
        # User type selection
        user_type = st.selectbox(
            "Login as:",
            ["patient", "doctor"],
            format_func=lambda x: "Patient" if x == "patient" else "Doctor"
        )
        
        # Login form
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            login_button = st.form_submit_button("Login")
            
            if login_button:
                if authenticate_user(username, password, user_type):
                    st.session_state.logged_in = True
                    st.session_state.username = username
                    st.session_state.user_type = user_type
                    st.success(f"Welcome, {username}!")
                    st.rerun()
                else:
                    st.error("Invalid username or password")
        
        # Demo credentials
        st.markdown("---")
        st.info("**Demo Credentials:**")
        st.markdown("""
        **Patients:**
        - patient1 / pass123
        - patient2 / pass456
        
        **Doctors:**
        - doctor1 / docpass123
        - doctor2 / docpass456
        """)

def ensure_data_files():
    """Ensure all required data files exist"""
    db_utils, communication, scheduler, data_generator, agent = initialize_services()
    
    with st.spinner("Initializing system data..."):
        # Generate patients.csv if it doesn't exist
        if not os.path.exists('patients.csv'):
            st.info("Generating synthetic patient data...")
            data_generator.generate_patients_csv()
        
        # Generate doctor schedules if it doesn't exist
        if not os.path.exists('doctor_schedule.xlsx'):
            st.info("Generating doctor schedules...")
            scheduler.generate_doctor_schedules(days_ahead=7)
        
        # Create appointments.xlsx if it doesn't exist
        if not os.path.exists('appointments.xlsx'):
            db_utils._create_appointments_file()
        
        # Create admin_report.xlsx if it doesn't exist
        if not os.path.exists('admin_report.xlsx'):
            db_utils.create_admin_report()

def patient_dashboard():
    """Patient dashboard with appointment booking and viewing"""
    st.title(f"👤 Patient Dashboard - {st.session_state.username}")
    
    # Sidebar navigation
    with st.sidebar:
        st.header("Patient Menu")
        page = st.radio(
            "Select an option:",
            ["📋 Book Appointment", "📅 My Appointments", "📧 Email Simulation"]
        )
    
    if page == "📋 Book Appointment":
        appointment_booking_form()
    elif page == "📅 My Appointments":
        patient_appointments_view()
    elif page == "📧 Email Simulation":
        email_simulation_page()

def doctor_dashboard():
    """Doctor dashboard with appointment viewing"""
    st.title(f"👨‍⚕️ Doctor Dashboard - {st.session_state.username}")
    
    # Map username to doctor name
    doctor_mapping = {
        "doctor1": "Dr. Smith",
        "doctor2": "Dr. Wilson", 
        "dr_smith": "Dr. Smith",
        "dr_wilson": "Dr. Wilson",
        "dr_brown": "Dr. Brown"
    }
    
    doctor_name = doctor_mapping.get(st.session_state.username, st.session_state.username)
    
    with st.sidebar:
        st.header("Doctor Menu")
        st.info(f"Logged in as: {doctor_name}")
    
    doctor_appointments_view(doctor_name)

def appointment_booking_form():
    """Appointment booking form using LangChain agent"""
    st.header("📋 Book Your Appointment")
    
    # Initialize agent and services
    db_utils, communication, scheduler, data_generator, agent = initialize_services()
    
    # Get available doctors
    doctors = ["Dr. Smith", "Dr. Wilson", "Dr. Brown"]
    
    with st.form("appointment_form"):
        st.subheader("Patient Information")
        
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full Name *", placeholder="Enter your full name")
            phone = st.text_input("Phone Number *", placeholder="+1-555-123-4567")
        
        with col2:
            dob = st.date_input("Date of Birth *", 
                                min_value=datetime(1920, 1, 1),
                                max_value=datetime.now(),
                                value=datetime(1990, 1, 1))
            email = st.text_input("Email Address *", placeholder="patient@email.com")
        
        st.subheader("Appointment Details")
        
        col3, col4 = st.columns(2)
        with col3:
            selected_doctor = st.selectbox("Preferred Doctor *", ["Select..."] + doctors)
        
        # Show available slots when doctor is selected
        available_slots = []
        if selected_doctor and selected_doctor != "Select...":
            with st.spinner(f"Loading available slots for {selected_doctor}..."):
                slots_result = agent.get_available_slots(selected_doctor)
                available_slots = slots_result.get("slots", [])
        
        if available_slots:
            slot_options = ["Select time slot..."] + [slot['display'] for slot in available_slots]
            selected_slot_display = st.selectbox("Available Time Slots *", slot_options)
        else:
            selected_slot_display = None
            if selected_doctor != "Select...":
                st.warning(f"No available slots for {selected_doctor} in the next 7 days.")
        
        with col4:
            appointment_reason = st.text_area(
                "Reason for Visit (Optional)",
                placeholder="Brief description of symptoms or reason",
                max_chars=200
            )
        
        st.subheader("Insurance Information")
        
        col5, col6 = st.columns(2)
        with col5:
            insurance_providers = [
                "Blue Cross Blue Shield", "Aetna", "Cigna", "UnitedHealth",
                "Humana", "Kaiser Permanente", "Anthem", "Medicare", "Medicaid"
            ]
            insurance_provider = st.selectbox("Insurance Provider *", ["Select..."] + insurance_providers)
            member_id = st.text_input("Member ID *", placeholder="ABC123456789")
        
        with col6:
            group_number = st.text_input("Group Number (Optional)", placeholder="GRP1234")
        
        # Submit button
        submit_button = st.form_submit_button("📅 Book Appointment", type="primary")
        
        if submit_button:
            # Validate form
            errors = []
            
            if not full_name or len(full_name.strip()) < 2:
                errors.append("Please enter your full name")
            if not phone:
                errors.append("Please enter your phone number")
            if not email or '@' not in email:
                errors.append("Please enter a valid email address")
            if selected_doctor == "Select...":
                errors.append("Please select a doctor")
            if not selected_slot_display or selected_slot_display == "Select time slot...":
                errors.append("Please select an appointment time")
            if insurance_provider == "Select...":
                errors.append("Please select your insurance provider")
            if not member_id:
                errors.append("Please enter your member ID")
            
            if errors:
                for error in errors:
                    st.error(error)
            else:
                # Find selected slot details
                selected_slot = None
                for slot in available_slots:
                    if slot['display'] == selected_slot_display:
                        selected_slot = slot
                        break
                
                if selected_slot:
                    # Process appointment using LangChain agent
                    process_appointment_with_agent(
                        full_name, dob, phone, email, selected_doctor,
                        selected_slot, insurance_provider, member_id, 
                        group_number, appointment_reason, agent
                    )

def process_appointment_with_agent(full_name, dob, phone, email, doctor, 
                                  selected_slot, insurance_provider, member_id, 
                                  group_number, appointment_reason, agent):
    """Process appointment booking using LangChain agent workflow"""
    
    # Ensure services are available (from initialize_services stored in session_state)
    services = st.session_state.get("services")
    if not services:
        # If services aren't in session state for some reason, initialize them now
        db_utils, communication, scheduler, data_generator, agent = initialize_services()
        services = {
            "db_utils": db_utils,
            "communication": communication,
            "scheduler": scheduler,
            "data_generator": data_generator,
            "agent": agent
        }
        st.session_state["services"] = services

    communication = services["communication"]
    db_utils = services["db_utils"]
    scheduler = services["scheduler"]
    data_generator = services["data_generator"]
    # agent variable is passed in as argument; keep using it

    with st.spinner("Processing your appointment with our AI agent..."):
        try:
            # Prepare patient data
            patient_data = {
                'name': full_name.strip(),
                'dob': dob.strftime('%m/%d/%Y'),
                'phone': phone.strip(),
                'email': email.strip().lower()
            }
            
            # Prepare appointment preferences
            appointment_preferences = {
                'doctor': doctor,
                'appointment_date': selected_slot['date'],
                'appointment_time': selected_slot['time'],
                'slot_id': selected_slot['slot_id'],
                'carrier': insurance_provider,
                'member_id': member_id.strip(),
                'group_number': group_number.strip() if group_number else '',
                'appointment_reason': appointment_reason.strip() if appointment_reason else ''
            }
            
            # Run LangChain workflow
            workflow_result = agent.run_full_workflow(patient_data, appointment_preferences)
            
            # Display results
            st.success("🎉 Appointment Processing Complete!")
            
            # Show workflow steps
            with st.expander("🤖 AI Agent Workflow Details"):
                if workflow_result.get("step_1_greeting"):
                    st.info(f"**Step 1 - Greeting:** {workflow_result['step_1_greeting']}")
                
                if workflow_result.get("step_2_lookup"):
                    lookup = workflow_result['step_2_lookup']
                    st.info(f"**Step 2 - Patient Lookup:** {lookup['message']}")
                
                if workflow_result.get("step_3_scheduling"):
                    scheduling = workflow_result['step_3_scheduling']
                    st.info(f"**Step 3 - Scheduling:** {scheduling['message']}")
                
                if workflow_result.get("step_4_confirmation"):
                    confirmation = workflow_result['step_4_confirmation']
                    if confirmation['success']:
                        st.success(f"**Step 4 - Confirmation:** {confirmation['message']}")
                        st.info(f"**Appointment ID:** {confirmation['appointment_id']}")
                        
                        # Send immediate confirmations with new enhanced system
                        with st.spinner("Sending confirmations..."):
                            # Prepare combined appointment data for enhanced communication
                            appointment_data = {**patient_data, **appointment_preferences}
                            appointment_data['is_returning'] = workflow_result.get('step_2_lookup', {}).get('found', False)
                            
                            # Send real email confirmation
                            email_success = communication.send_email_confirmation(
                                appointment_data, confirmation['appointment_id']
                            )
                            
                            # Send real SMS confirmation
                            sms_success = communication.send_sms_confirmation(
                                appointment_data, confirmation['appointment_id']
                            )
                            
                            # Enhanced status display
                            if email_success and sms_success:
                                st.success("📧📱 Email and SMS confirmations sent successfully!")
                            elif email_success:
                                st.success("📧 Email confirmation sent!")
                                st.warning("📱 SMS fallback - check reminders.log")
                            elif sms_success:
                                st.success("📱 SMS confirmation sent!")
                                st.warning("📧 Email fallback - check emails/ folder")
                            else:
                                st.warning("📧📱 Confirmations saved to local files (credentials not configured)")
                    else:
                        st.error(f"**Step 4 - Confirmation:** {confirmation['message']}")
                
                if workflow_result.get("step_5_reminders"):
                    reminders = workflow_result['step_5_reminders']
                    if reminders.get('success'):
                        st.success(f"**Step 5 - Reminders:** {reminders['message']}")
            
            # Show final result
            final_result = workflow_result.get("final_result", {})
            if final_result.get("success"):
                st.balloons()
                st.success(f"✅ {final_result['message']}")
                
                # Display appointment details
                col1, col2 = st.columns(2)
                with col1:
                    st.info(f"""
                    **📅 Appointment Confirmed**
                    
                    **Patient:** {full_name}
                    **Doctor:** {doctor}
                    **Date:** {selected_slot['date']}
                    **Time:** {selected_slot['time']}
                    **Duration:** 60 minutes
                    **Appointment ID:** {final_result.get('appointment_id', 'N/A')}
                    """)
                
                with col2:
                    # Display enhanced communication status
                    email_status = "✅ Real email sent" if communication.email_available else "📁 Saved to emails/"
                    sms_status = "✅ Real SMS sent" if communication.sms_available else "📝 Logged to reminders.log"
                    
                    st.info(f"""
                    **📧 Enhanced Communication System**
                    
                    **Email Status:** {email_status}
                    **SMS Status:** {sms_status}
                    **Email:** {email}
                    **Phone:** {phone}
                    
                    **🔧 Setup Instructions:**
                    • EMAIL_USER and EMAIL_PASS for Gmail
                    • TWILIO_SID, TWILIO_AUTH, TWILIO_PHONE for SMS
                    
                    **⏰ Smart Reminders:**
                    • Demo: 30 seconds after booking
                    • Production: 24h, 12h, 2h before appointment
                    """)
            else:
                st.error(f"❌ {final_result.get('message', 'Appointment booking failed')}")
                
        except Exception as e:
            st.error(f"❌ Error processing appointment: {str(e)}")

def patient_appointments_view():
    """View patient's own appointments"""
    st.header("📅 My Appointments")
    
    db_utils, _, _, _, agent = initialize_services()
    
    # Get patient's appointments (filtered by username)
    patient_appointments = agent.get_patient_appointments(st.session_state.username)
    
    if patient_appointments:
        st.success(f"Found {len(patient_appointments)} appointment(s)")
        
        # Display appointments in a nice format
        for i, appointment in enumerate(patient_appointments):
            with st.expander(f"Appointment {i+1}: {appointment.get('Date', 'TBD')} at {appointment.get('Time', 'TBD')}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write(f"**Appointment ID:** {appointment.get('Appointment_ID', 'N/A')}")
                    st.write(f"**Doctor:** {appointment.get('Doctor', 'TBD')}")
                    st.write(f"**Date:** {appointment.get('Date', 'TBD')}")
                    st.write(f"**Time:** {appointment.get('Time', 'TBD')}")
                    st.write(f"**Duration:** {appointment.get('Duration_Minutes', 60)} minutes")
                
                with col2:
                    st.write(f"**Status:** {appointment.get('Status', 'Unknown')}")
                    st.write(f"**Patient Type:** {appointment.get('Patient_Type', 'Unknown')}")
                    st.write(f"**Insurance:** {appointment.get('Insurance_Carrier', 'N/A')}")
                    st.write(f"**Waiting Period:** {appointment.get('Waiting_Period', 60)} minutes")
                    if appointment.get('Notes'):
                        st.write(f"**Notes:** {appointment.get('Notes')}")
    else:
        st.info("No appointments found. Book your first appointment!")

def doctor_appointments_view(doctor_name: str):
    """View doctor's appointments"""
    st.header(f"📅 Appointments for {doctor_name}")
    
    db_utils, _, _, _, agent = initialize_services()
    
    # Get doctor's appointments
    doctor_appointments = agent.get_doctor_appointments(doctor_name)
    
    if doctor_appointments:
        st.success(f"Found {len(doctor_appointments)} appointment(s)")
        
        # Filter and sort options
        col1, col2 = st.columns(2)
        with col1:
            date_filter = st.date_input("Filter by Date (Optional)")
        with col2:
            status_filter = st.selectbox("Filter by Status", ["All", "Confirmed", "Cancelled", "Completed"])
        
        # Apply filters
        filtered_appointments = doctor_appointments.copy()
        
        if date_filter:
            filtered_appointments = [
                apt for apt in filtered_appointments 
                if apt.get('Date') == date_filter.strftime('%m/%d/%Y')
            ]
        
        if status_filter != "All":
            filtered_appointments = [
                apt for apt in filtered_appointments 
                if apt.get('Status') == status_filter
            ]
        
        # Display appointments
        if filtered_appointments:
            for i, appointment in enumerate(filtered_appointments):
                with st.expander(f"Patient: {appointment.get('Patient_Name', 'Unknown')} - {appointment.get('Date', 'TBD')} at {appointment.get('Time', 'TBD')}"):
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.write(f"**Appointment ID:** {appointment.get('Appointment_ID', 'N/A')}")
                        st.write(f"**Patient:** {appointment.get('Patient_Name', 'Unknown')}")
                        st.write(f"**DOB:** {appointment.get('DOB', 'N/A')}")
                        st.write(f"**Phone:** {appointment.get('Phone', 'N/A')}")
                        st.write(f"**Email:** {appointment.get('Email', 'N/A')}")
                    
                    with col2:
                        st.write(f"**Date:** {appointment.get('Date', 'TBD')}")
                        st.write(f"**Time:** {appointment.get('Time', 'TBD')}")
                        st.write(f"**Duration:** {appointment.get('Duration_Minutes', 60)} minutes")
                        st.write(f"**Patient Type:** {appointment.get('Patient_Type', 'Unknown')}")
                        st.write(f"**Status:** {appointment.get('Status', 'Unknown')}")
                        st.write(f"**Waiting Period:** {appointment.get('Waiting_Period', 60)} minutes")
                        if appointment.get('Notes'):
                            st.write(f"**Notes:** {appointment.get('Notes')}")
        else:
            st.info("No appointments match the selected filters.")
    else:
        st.info("No appointments scheduled yet.")

def email_simulation_page():
    """Email simulation page showing sent emails"""
    st.header("📧 Email Simulation")
    
    st.info("This page shows simulated emails saved to the `/emails/` directory.")
    
    # List email files
    emails_dir = 'emails'
    if os.path.exists(emails_dir):
        email_files = [f for f in os.listdir(emails_dir) if f.endswith('.txt')]
        
        if email_files:
            st.success(f"Found {len(email_files)} email(s)")
            
            selected_email = st.selectbox("Select an email to view:", email_files)
            
            if selected_email:
                email_path = os.path.join(emails_dir, selected_email)
                
                with open(email_path, 'r', encoding='utf-8') as f:
                    email_content = f.read()
                
                st.text_area("Email Content:", email_content, height=400)
                
                # Show PDF attachments
                pdf_files = [f for f in os.listdir(emails_dir) if f.endswith('.pdf')]
                if pdf_files:
                    st.subheader("📎 PDF Attachments")
                    for pdf_file in pdf_files:
                        st.write(f"• {pdf_file}")
        else:
            st.info("No emails found. Book an appointment to generate email confirmations.")
    else:
        st.warning("Emails directory not found.")

def logout():
    """Logout function"""
    for key in ['logged_in', 'username', 'user_type']:
        if key in st.session_state:
            del st.session_state[key]
    st.rerun()

def main():
    """Main application"""
    
    # Initialize session state
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
    
    # Ensure services are initialized and stored in session_state early
    # initialize_services will also set st.session_state['services']
    initialize_services()
    
    # Check login status
    if not st.session_state.logged_in:
        login_page()
        return
    
    # Ensure data files exist
    ensure_data_files()
    
    # Show logout button in sidebar
    with st.sidebar:
        st.markdown("---")
        if st.button("🚪 Logout"):
            logout()
    
    # Route to appropriate dashboard
    if st.session_state.user_type == "patient":
        patient_dashboard()
    elif st.session_state.user_type == "doctor":
        doctor_dashboard()
    else:
        st.error("Invalid user type")
        logout()

if __name__ == "__main__":
    main()
