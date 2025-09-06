"""
Enhanced Communication service with real Gmail SMTP and Twilio SMS integration
Handles real email confirmations, SMS, and reminder scheduling
"""

import os
import json
import shutil
import smtplib
import schedule
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

try:
    from twilio.rest import Client
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    print("Twilio not available - SMS will fallback to logging")

# Optional phone parsing library (recommended)
try:
    import phonenumbers
    from phonenumbers.phonenumberutil import NumberParseException, PhoneNumberFormat
    PHONENUM_AVAILABLE = True
except Exception:
    PHONENUM_AVAILABLE = False
    print("phonenumbers not available - falling back to simple phone heuristics")

class CommunicationService:
    """Enhanced service for handling real email and SMS communications"""
    
    def __init__(self):
        self.emails_dir = 'emails'
        self.reminders_log = 'reminders.log'
        self.assets_dir = 'assets'
        
        # Ensure directories exist
        os.makedirs(self.emails_dir, exist_ok=True)
        
        # Load configuration
        self.config = self._load_config()
        
        # Initialize email and SMS clients
        self._init_email_client()
        self._init_sms_client()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from config.json"""
        try:
            with open('config.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            # Default configuration
            return {
                "demo_mode": True,
                "reminder_settings": {
                    "demo": {"enabled": True, "reminders": []},
                    "production": {"enabled": True, "reminders": []}
                },
                "email_settings": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 587,
                    "use_tls": True
                },
                "sms_settings": {"fallback_to_log": True}
            }

    # -----------------------
    # Initialization helpers
    # -----------------------
    def _init_email_client(self):
        """Initialize Gmail SMTP client"""
        self.email_user = os.getenv('EMAIL_USER')
        self.email_pass = os.getenv('EMAIL_PASS')
        self.email_available = bool(self.email_user and self.email_pass)
        
        if not self.email_available:
            print("Gmail credentials not found - emails will be saved to files only")
    
    def _init_sms_client(self):
        """Initialize Twilio SMS client"""
        # Note: your environment variable names here are TWILIO_SID, TWILIO_AUTH, TWILIO_PHONE
        self.twilio_sid = os.getenv('TWILIO_SID')
        self.twilio_auth = os.getenv('TWILIO_AUTH')
        self.twilio_phone = os.getenv('TWILIO_PHONE')
        
        self.sms_available = (
            TWILIO_AVAILABLE and 
            self.twilio_sid and 
            self.twilio_auth and 
            self.twilio_phone
        )
        
        if self.sms_available:
            try:
                self.twilio_client = Client(self.twilio_sid, self.twilio_auth)
                print("Twilio SMS client initialized successfully")
            except Exception as e:
                print(f"Failed to initialize Twilio client: {e}")
                self.sms_available = False
        else:
            print("Twilio credentials not found - SMS will fallback to logging")

    # -----------------------
    # Phone normalization
    # -----------------------
    def _normalize_indian_number(self, raw_number: str):
        """
        Normalize and validate phone number as an Indian E.164 number (+91XXXXXXXXXX).
        Returns (e164_number, None) if successful, else (None, error_message).
        Uses phonenumbers when available, otherwise falls back to simple heuristics.
        """
        if not raw_number:
            return None, "No phone number provided."
        raw = str(raw_number).strip()

        # Reject obviously masked numbers
        if 'X' in raw.upper():
            return None, "Phone number appears masked/incomplete."

        # Quick cleanup
        cleaned = raw.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")

        # If phonenumbers is available, use it
        if PHONENUM_AVAILABLE:
            try:
                pn = phonenumbers.parse(cleaned, "IN")  # default region IN
            except NumberParseException as e:
                return None, f"Number parsing error: {e}"

            if not phonenumbers.is_valid_number(pn):
                return None, "Parsed number is not a valid phone number."

            # Enforce Indian country code +91
            if pn.country_code != 91:
                return None, f"Number parsed as country code +{pn.country_code}. Expected India (+91)."

            e164 = phonenumbers.format_number(pn, PhoneNumberFormat.E164)
            return e164, None

        # Fallback simple heuristics (if phonenumbers not installed)
        # Remove non-digits
        digits = ''.join(ch for ch in cleaned if ch.isdigit())

        # if already starts with 91 and 12 digits -> +91xxxxxxxxxx
        if len(digits) == 12 and digits.startswith('91'):
            return f"+{digits}", None
        # if 10 digits -> assume local India number
        if len(digits) == 10:
            return f"+91{digits}", None
        # if already includes +91
        if cleaned.startswith('+91') and len(digits) >= 10:
            return f"+{digits[-12:]}", None

        return None, "Could not normalize phone number to Indian E.164 format."

    # -----------------------
    # Public API
    # -----------------------
    def send_email_confirmation(self, appointment_data: Dict[str, Any], appointment_id: str) -> bool:
        """Send real email confirmation with PDF attachment"""
        try:
            patient_name = appointment_data.get('name', 'Patient')
            patient_email = appointment_data.get('email', 'patient@example.com')
            
            # Create email content
            email_content = self._create_confirmation_email_content(appointment_data, appointment_id)
            
            # Send real email if credentials available
            email_sent = False
            if self.email_available:
                email_sent = self._send_real_email(
                    to_email=patient_email,
                    subject=f"Appointment Confirmed - {appointment_data.get('appointment_date', 'TBD')}",
                    body=email_content,
                    attachment_path="assets/intake_form.pdf" if os.path.exists("assets/intake_form.pdf") else None
                )
            
            # Always save email to file as backup/log
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            email_filename = f"confirmation_{patient_name.replace(' ', '_')}_{timestamp}.txt"
            email_path = os.path.join(self.emails_dir, email_filename)
            
            with open(email_path, 'w', encoding='utf-8') as f:
                f.write(email_content)
                if email_sent:
                    f.write(f"\n\n[REAL EMAIL SENT TO: {patient_email}]")
                else:
                    f.write(f"\n\n[EMAIL SIMULATION - Real credentials not available]")
            
            # Copy intake form as attachment simulation
            self._attach_intake_form(email_path, appointment_data)
            
            print(f"Email confirmation {'sent and' if email_sent else 'simulated -'} saved to: {email_path}")
            return True
            
        except Exception as e:
            print(f"Error sending email confirmation: {e}")
            return False
    
    def send_sms_confirmation(self, appointment_data: Dict[str, Any], appointment_id: str) -> bool:
        """Send real SMS confirmation"""
        try:
            patient_phone = appointment_data.get('phone', '')
            patient_name = appointment_data.get('name', 'Patient')
            doctor = appointment_data.get('doctor', 'TBD')
            appointment_date = appointment_data.get('appointment_date', 'TBD')
            appointment_time = appointment_data.get('appointment_time', 'TBD')
            
            sms_message = (
                f"Hi {patient_name}! Your appointment with {doctor} on "
                f"{appointment_date} at {appointment_time} is confirmed. "
                f"Appointment ID: {appointment_id}. MediCare Wellness Center"
            )
            
            normalized, err = self._normalize_indian_number(patient_phone)
            if not normalized:
                print(f"Invalid or non-Indian phone number: {patient_phone} — {err}")
                self._log_sms("confirmation", patient_name, patient_phone, sms_message, sent=False)
                return False

            appointment_data['phone'] = normalized

            sms_result = {"success": False, "message": "SMS not sent."}
            if self.sms_available:
                sms_result = self._send_real_sms(normalized, sms_message)  # should return dict
            
            # Log SMS
            self._log_sms("confirmation", patient_name, normalized, sms_message, sent=sms_result["success"])
            print(sms_result["message"])
            return sms_result["success"]
        
        except Exception as e:
            print(f"Error sending SMS confirmation: {e}")
            return False


    # -----------------------
    # Real sending implementations
    # -----------------------
    def _send_real_email(self, to_email: str, subject: str, body: str, attachment_path: str = None) -> bool:
        """Send real email using Gmail SMTP"""
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.email_user
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Add body
            msg.attach(MIMEText(body, 'plain'))
            
            # Add attachment if provided
            if attachment_path and os.path.exists(attachment_path):
                with open(attachment_path, "rb") as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(attachment_path)}'
                )
                msg.attach(part)
            
            # Send email
            server = smtplib.SMTP(
                self.config['email_settings']['smtp_server'],
                self.config['email_settings']['smtp_port']
            )
            
            if self.config['email_settings']['use_tls']:
                server.starttls()
            
            server.login(self.email_user, self.email_pass)
            server.send_message(msg)
            server.quit()
            
            print(f"Real email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            print(f"Failed to send real email: {e}")
            return False
    
    def _send_real_sms(self, phone_number: str, message: str) -> Dict[str, str]:
        """Send real SMS using Twilio. Always returns a dict with success + message."""
        try:
            if not self.sms_available:
                msg = "SMS not available (Twilio not configured)."
                print(msg)
                return {"success": False, "message": msg}

            # Ensure phone_number is in E.164 format; attempt normalization as a safety net
            normalized, err = self._normalize_indian_number(phone_number)
            if not normalized:
                msg = f"Attempt to send SMS failed due to invalid phone: {phone_number} — {err}"
                print(msg)
                return {"success": False, "message": msg}

            # Send SMS via Twilio
            message_obj = self.twilio_client.messages.create(
                body=message,
                from_=self.twilio_phone,
                to=normalized
            )

            msg = f"Real SMS sent successfully to {normalized}. SID: {message_obj.sid}"
            print(msg)
            return {"success": True, "message": msg}

        except Exception as e:
            msg = f"Failed to send real SMS: {e}"
            print(msg)
            return {"success": False, "message": msg}

    # -----------------------
    # Logging & reminders
    # -----------------------
    def _log_sms(self, sms_type: str, patient_name: str, phone: str, message: str, sent: bool = False):
        """Log SMS to reminders.log file"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        status = "SENT" if sent else "LOGGED"
        
        log_entry = f"[{timestamp}] {status} {sms_type.upper()} SMS to {patient_name} ({phone}): {message}\n"
        
        with open(self.reminders_log, 'a', encoding='utf-8') as f:
            f.write(log_entry)
    
    def schedule_reminders(self, appointment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule appointment reminders based on config mode"""
        try:
            mode = "demo" if self.config.get("demo_mode", True) else "production"
            reminders_config = self.config["reminder_settings"][mode]
            
            if not reminders_config.get("enabled", False):
                return {"success": False, "message": "Reminders disabled in config"}
            
            scheduled_reminders = []
            
            for reminder in reminders_config.get("reminders", []):
                if mode == "demo":
                    # Schedule demo reminder for 30 seconds later
                    reminder_time = datetime.now() + timedelta(seconds=reminder.get("delay_seconds", 30))
                    scheduled_reminders.append({
                        "type": reminder["name"],
                        "scheduled_time": reminder_time.strftime('%Y-%m-%d %H:%M:%S'),
                        "mode": "demo"
                    })
                else:
                    # Schedule production reminders
                    appointment_date = datetime.strptime(
                        f"{appointment_data.get('appointment_date')} {appointment_data.get('appointment_time')}",
                        '%Y-%m-%d %H:%M'
                    )
                    reminder_time = appointment_date - timedelta(hours=reminder.get("delay_hours", 24))
                    
                    if reminder_time > datetime.now():
                        scheduled_reminders.append({
                            "type": reminder["name"],
                            "scheduled_time": reminder_time.strftime('%Y-%m-%d %H:%M:%S'),
                            "mode": "production"
                        })
            
            # Log scheduled reminders
            patient_name = appointment_data.get('name', 'Patient')
            for reminder in scheduled_reminders:
                self._log_sms(
                    reminder["type"], 
                    patient_name, 
                    appointment_data.get('phone', ''), 
                    f"Reminder scheduled for {reminder['scheduled_time']}"
                )
            
            return {
                "success": True,
                "reminders_scheduled": len(scheduled_reminders),
                "reminders": scheduled_reminders
            }
            
        except Exception as e:
            print(f"Error scheduling reminders: {e}")
            return {"success": False, "message": str(e)}
    
    def send_reminder_email(self, appointment_data: Dict[str, Any], reminder_type: str) -> bool:
        """Send reminder email with specific content based on reminder type"""
        try:
            patient_email = appointment_data.get('email', 'patient@example.com')
            patient_name = appointment_data.get('name', 'Patient')
            doctor = appointment_data.get('doctor', 'TBD')
            appointment_date = appointment_data.get('appointment_date', 'TBD')
            appointment_time = appointment_data.get('appointment_time', 'TBD')
            
            # Create reminder-specific content
            if reminder_type == "24_hour":
                subject = f"Reminder: Appointment Tomorrow with {doctor}"
                body = f"""Dear {patient_name},

This is a friendly reminder that you have an appointment scheduled for tomorrow:

📅 Date: {appointment_date}
⏰ Time: {appointment_time}
👨‍⚕️ Doctor: {doctor}

Please arrive 30-60 minutes early for check-in.

Best regards,
MediCare Allergy & Wellness Center"""
            
            elif reminder_type == "12_hour":
                subject = f"Reminder: Appointment in 12 Hours - Intake Form"
                body = f"""Dear {patient_name},

Your appointment with {doctor} is in 12 hours ({appointment_date} at {appointment_time}).

📋 IMPORTANT: Have you completed your intake form?
If not, please fill it out before your appointment to save time.

Best regards,
MediCare Allergy & Wellness Center"""
            
            elif reminder_type == "2_hour":
                subject = f"Final Reminder: Appointment in 2 Hours - Please Confirm"
                body = f"""Dear {patient_name},

FINAL REMINDER: Your appointment with {doctor} is in 2 hours ({appointment_time} today).

Please reply to confirm your attendance or if you need to cancel.

Best regards,
MediCare Allergy & Wellness Center"""
            
            else:
                subject = f"Appointment Reminder - {doctor}"
                body = f"Reminder: Your appointment with {doctor} is on {appointment_date} at {appointment_time}."
            
            # Send email
            if self.email_available:
                self._send_real_email(patient_email, subject, body)
            
            # Log reminder
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            log_file = os.path.join(self.emails_dir, f"reminder_{reminder_type}_{patient_name.replace(' ', '_')}_{timestamp}.txt")
            
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"From: {self.email_user or 'noreply@medicare-wellness.com'}\n")
                f.write(f"To: {patient_email}\n")
                f.write(f"Subject: {subject}\n")
                f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                f.write(body)
            
            return True
            
        except Exception as e:
            print(f"Error sending reminder email: {e}")
            return False
    
    def send_reminder_sms(self, appointment_data: Dict[str, Any], reminder_type: str) -> bool:
        try:
            patient_phone = appointment_data.get('phone', '')
            patient_name = appointment_data.get('name', 'Patient')
            doctor = appointment_data.get('doctor', 'TBD')
            appointment_time = appointment_data.get('appointment_time', 'TBD')
            
            if reminder_type == "24_hour":
                message = f"Reminder: You have an appointment tomorrow at {appointment_time} with {doctor}. Please arrive early. - MediCare"
            elif reminder_type == "12_hour":
                message = f"Reminder: Your appointment is in 12 hours. Have you filled out your intake form? - MediCare"
            elif reminder_type == "2_hour":
                message = f"Final reminder: Your appointment is in 2 hours. Please confirm or cancel by replying. - MediCare"
            else:
                message = f"Reminder: Your appointment with {doctor} is at {appointment_time}. - MediCare"
            
            sms_result = {"success": False, "message": "SMS not sent."}
            if self.sms_available and patient_phone:
                sms_result = self._send_real_sms(patient_phone, message)
            
            self._log_sms(f"reminder_{reminder_type}", patient_name, patient_phone, message, sent=sms_result["success"])
            print(sms_result["message"])
            return sms_result["success"]
        
        except Exception as e:
            print(f"Error sending reminder SMS: {e}")
            return False

    
    def _create_confirmation_email_content(self, appointment_data: Dict[str, Any], appointment_id: str) -> str:
        """Create the email confirmation content"""
        patient_name = appointment_data.get('name', 'Patient')
        doctor = appointment_data.get('doctor', 'TBD')
        appointment_date = appointment_data.get('appointment_date', 'TBD')
        appointment_time = appointment_data.get('appointment_time', 'TBD')
        patient_email = appointment_data.get('email', 'patient@example.com')
        patient_phone = appointment_data.get('phone', '')
        is_new_patient = not appointment_data.get('is_returning', False)
        waiting_period = 60 if is_new_patient else 30
        
        email_content = f"""From: {self.email_user or 'noreply@medicare-wellness.com'}
To: {patient_email}
Subject: Appointment Confirmed - {appointment_date} at {appointment_time}
Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

===============================================================================
MediCare Allergy & Wellness Center
Appointment Confirmation
===============================================================================

Dear {patient_name},

Your medical appointment has been successfully scheduled!

APPOINTMENT DETAILS:
📅 Date: {appointment_date}
⏰ Time: {appointment_time}
👨‍⚕️ Doctor: {doctor}
⏱️ Duration: 60 minutes
🆔 Appointment ID: {appointment_id}
👤 Patient Type: {'New Patient' if is_new_patient else 'Returning Patient'}
⏳ Please arrive {waiting_period} minutes early

LOCATION:
MediCare Allergy & Wellness Center
456 Healthcare Boulevard, Suite 300
Medical City, MC 12345
Phone: (555) 123-4567

WHAT TO BRING:
✓ Valid photo ID
✓ Insurance card
✓ Completed intake form (attached)
✓ List of current medications
✓ Previous medical records (if applicable)

REMINDERS:
• You will receive reminder notifications
• Please confirm or cancel 24 hours in advance if needed
• Arrive early for check-in process

If you need to reschedule or cancel, please call us at (555) 123-4567 or reply to this email.

Thank you for choosing MediCare Allergy & Wellness Center!

Best regards,
The MediCare Team

===============================================================================
This confirmation email was generated by our automated booking system.
For support, contact: support@medicare-wellness.com
==============================================================================="""
        
        return email_content
    
    def _attach_intake_form(self, email_path: str, appointment_data: Dict[str, Any]):
        """Simulate PDF attachment by copying intake form"""
        try:
            patient_name = appointment_data.get('name', 'Patient')
            timestamp = datetime.now().strftime('%Y%m%d')
            
            # Create attachment filename
            attachment_name = f"intake_form_for_{patient_name.replace(' ', '_')}_{timestamp}.pdf"
            attachment_path = os.path.join(self.emails_dir, attachment_name)
            
            # Copy intake form if it exists
            source_form = os.path.join(self.assets_dir, 'intake_form.pdf')
            if os.path.exists(source_form):
                shutil.copy2(source_form, attachment_path)
                print(f"Intake form attached (simulated): {attachment_path}")
            else:
                # Create a placeholder if original doesn't exist
                with open(attachment_path.replace('.pdf', '_placeholder.txt'), 'w') as f:
                    f.write(f"Intake form placeholder for {patient_name}\n")
                    f.write(f"Generated: {datetime.now()}\n")
                print(f"Intake form placeholder created: {attachment_path}")
                
        except Exception as e:
            print(f"Error attaching intake form: {e}")
