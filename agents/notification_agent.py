import os
import threading
from datetime import datetime, timedelta
from utils.email_service import EmailService
from utils.sms_service import SMSService
from utils.pdf_generator import PDFGenerator

class NotificationAgent:
    """AI Agent for managing all patient notifications and communications"""
    
    def __init__(self):
        self.email_service = EmailService()
        self.sms_service = SMSService()
        self.pdf_generator = PDFGenerator()
    
    def send_email_confirmation(self, patient_data):
        """Send email confirmation for appointment booking"""
        try:
            appointment = patient_data.get('appointment', {})
            patient_type = 'new' if not patient_data.get('is_returning') else 'returning'
            
            subject = f"Appointment Confirmed - {appointment.get('date', 'TBD')} at {appointment.get('time', 'TBD')}"
            
            body = f"""
Dear {patient_data.get('name', 'Patient')},

Your medical appointment has been successfully scheduled!

APPOINTMENT DETAILS:
📅 Date: {appointment.get('date', 'TBD')}
⏰ Time: {appointment.get('time', 'TBD')}
👨‍⚕️ Doctor: {patient_data.get('doctor', 'TBD')}
⏱️ Duration: {appointment.get('duration', 60)} minutes
🆔 Appointment ID: {patient_data.get('appointment_id', 'N/A')}
👤 Patient Type: {'New Patient' if patient_type == 'new' else 'Returning Patient'}

LOCATION:
MediCare Allergy & Wellness Center
123 Healthcare Drive
Medical City, MC 12345
Phone: (555) 123-4567

IMPORTANT REMINDERS:
• Arrive 15 minutes early for check-in
• Bring a valid photo ID
• Bring your insurance card (Carrier: {patient_data.get('carrier', 'TBD')})
{'• Please complete the attached New Patient Intake Form before your appointment' if patient_type == 'new' else ''}

AUTOMATED REMINDERS:
You will receive automated reminders:
• 24 hours before your appointment
• 2 hours before your appointment  
• 30 minutes before your appointment

NEED TO MAKE CHANGES?
• Call us at (555) 123-4567
• Email us at appointments@medicalcenter.com
• Please cancel/reschedule at least 24 hours in advance

Thank you for choosing MediCare Allergy & Wellness Center!

Best regards,
The MediCare Team
            """.strip()
            
            email_sent = self.email_service.send_email(
                to_email=patient_data.get('email', ''),
                subject=subject,
                body=body
            )
            
            # For new patients, also send intake form
            if patient_type == 'new' and email_sent:
                self.send_intake_form(patient_data)
            
            return email_sent
            
        except Exception as e:
            print(f"Error sending email confirmation: {e}")
            return False
    
    def send_sms_confirmation(self, patient_data):
        """Send SMS confirmation for appointment booking"""
        try:
            appointment = patient_data.get('appointment', {})
            
            message = f"""
MediCare Appointment Confirmed!

Date: {appointment.get('date', 'TBD')}
Time: {appointment.get('time', 'TBD')}
Doctor: {patient_data.get('doctor', 'TBD')}
ID: {patient_data.get('appointment_id', 'N/A')}

Location: 123 Healthcare Drive, Medical City
Phone: (555) 123-4567

Arrive 15 min early. Bring ID & insurance card.

You'll receive automated reminders. 
To cancel/reschedule: (555) 123-4567
            """.strip()
            
            return self.sms_service.send_sms(
                phone_number=patient_data.get('phone', ''),
                message=message
            )
            
        except Exception as e:
            print(f"Error sending SMS confirmation: {e}")
            return False
    
    def send_intake_form(self, patient_data):
        """Send new patient intake form via email"""
        try:
            # Generate intake form PDF
            pdf_path = self.pdf_generator.generate_intake_form(patient_data)
            
            if not pdf_path or not os.path.exists(pdf_path):
                print("Failed to generate intake form PDF")
                return False
            
            subject = f"New Patient Intake Form - {patient_data.get('name', 'Patient')}"
            
            body = f"""
Dear {patient_data.get('name', 'Patient')},

Welcome to MediCare Allergy & Wellness Center!

As a new patient, please complete the attached New Patient Intake Form and bring it with you to your appointment, or complete it when you arrive (please plan for extra time).

Your upcoming appointment:
📅 Date: {patient_data.get('appointment', {}).get('date', 'TBD')}
⏰ Time: {patient_data.get('appointment', {}).get('time', 'TBD')}
👨‍⚕️ Doctor: {patient_data.get('doctor', 'TBD')}

The intake form helps us:
• Understand your medical history
• Prepare for your appointment
• Provide the best possible care

If you have any questions about the form, please call us at (555) 123-4567.

We look forward to seeing you!

Best regards,
The MediCare Team
            """.strip()
            
            return self.email_service.send_email_with_attachment(
                to_email=patient_data.get('email', ''),
                subject=subject,
                body=body,
                attachment_path=pdf_path
            )
            
        except Exception as e:
            print(f"Error sending intake form: {e}")
            return False
    
    def schedule_reminders(self, patient_data):
        """Schedule automated appointment reminders"""
        try:
            appointment = patient_data.get('appointment', {})
            appointment_date_str = appointment.get('date', '')
            appointment_time_str = appointment.get('time', '')
            
            if not appointment_date_str or not appointment_time_str:
                print("Missing appointment date/time for reminder scheduling")
                return False
            
            # Parse appointment datetime
            appointment_datetime = datetime.strptime(
                f"{appointment_date_str} {appointment_time_str}",
                "%m/%d/%Y %H:%M"
            )
            
            current_time = datetime.now()
            
            # Schedule reminders at different intervals
            reminder_intervals = [
                {'hours': 24, 'label': '24 hours'},
                {'hours': 2, 'label': '2 hours'},
                {'minutes': 30, 'label': '30 minutes'}
            ]
            
            for interval in reminder_intervals:
                if 'hours' in interval:
                    reminder_time = appointment_datetime - timedelta(hours=interval['hours'])
                else:
                    reminder_time = appointment_datetime - timedelta(minutes=interval['minutes'])
                
                # Only schedule if reminder time is in the future
                if reminder_time > current_time:
                    delay_seconds = (reminder_time - current_time).total_seconds()
                    
                    # Schedule the reminder in a background thread
                    reminder_thread = threading.Timer(
                        delay_seconds,
                        self._send_reminder,
                        args=[patient_data, interval['label']]
                    )
                    reminder_thread.daemon = True
                    reminder_thread.start()
                    
                    print(f"Scheduled {interval['label']} reminder for {reminder_time}")
            
            return True
            
        except Exception as e:
            print(f"Error scheduling reminders: {e}")
            return False
    
    def _send_reminder(self, patient_data, reminder_type):
        """Send appointment reminder (internal method)"""
        try:
            appointment = patient_data.get('appointment', {})
            
            # SMS reminder
            sms_message = f"""
MediCare Reminder ({reminder_type} before):

Your appointment is coming up!
Date: {appointment.get('date', 'TBD')}
Time: {appointment.get('time', 'TBD')}
Doctor: {patient_data.get('doctor', 'TBD')}

Location: 123 Healthcare Drive, Medical City
Arrive 15 min early. Bring ID & insurance.

To cancel/reschedule: (555) 123-4567
            """.strip()
            
            self.sms_service.send_sms(
                phone_number=patient_data.get('phone', ''),
                message=sms_message
            )
            
            # Email reminder
            email_subject = f"Appointment Reminder ({reminder_type} before) - {appointment.get('date', '')}"
            
            email_body = f"""
Dear {patient_data.get('name', 'Patient')},

This is a reminder about your upcoming appointment:

📅 Date: {appointment.get('date', 'TBD')}
⏰ Time: {appointment.get('time', 'TBD')}
👨‍⚕️ Doctor: {patient_data.get('doctor', 'TBD')}
🆔 Appointment ID: {patient_data.get('appointment_id', 'N/A')}

LOCATION:
MediCare Allergy & Wellness Center
123 Healthcare Drive
Medical City, MC 12345

REMINDERS:
• Arrive 15 minutes early
• Bring valid photo ID
• Bring insurance card

If you need to cancel or reschedule, please call us at (555) 123-4567 at least 24 hours in advance.

See you soon!

Best regards,
The MediCare Team
            """.strip()
            
            self.email_service.send_email(
                to_email=patient_data.get('email', ''),
                subject=email_subject,
                body=email_body
            )
            
            print(f"Sent {reminder_type} reminder to {patient_data.get('name', 'Patient')}")
            
        except Exception as e:
            print(f"Error sending {reminder_type} reminder: {e}")
    
    def send_cancellation_notification(self, patient_data, reason=""):
        """Send cancellation notification"""
        try:
            appointment = patient_data.get('appointment', {})
            
            # SMS notification
            sms_message = f"""
MediCare Appointment Cancelled

Your appointment has been cancelled:
Date: {appointment.get('date', 'TBD')}
Time: {appointment.get('time', 'TBD')}
Doctor: {patient_data.get('doctor', 'TBD')}

To reschedule: (555) 123-4567
            """.strip()
            
            self.sms_service.send_sms(
                phone_number=patient_data.get('phone', ''),
                message=sms_message
            )
            
            # Email notification
            subject = f"Appointment Cancelled - {appointment.get('date', '')}"
            
            body = f"""
Dear {patient_data.get('name', 'Patient')},

Your appointment has been cancelled:

📅 Date: {appointment.get('date', 'TBD')}
⏰ Time: {appointment.get('time', 'TBD')}
👨‍⚕️ Doctor: {patient_data.get('doctor', 'TBD')}
🆔 Appointment ID: {patient_data.get('appointment_id', 'N/A')}

{f'Reason: {reason}' if reason else ''}

To schedule a new appointment, please call us at (555) 123-4567 or use our online booking system.

We apologize for any inconvenience.

Best regards,
The MediCare Team
            """.strip()
            
            return self.email_service.send_email(
                to_email=patient_data.get('email', ''),
                subject=subject,
                body=body
            )
            
        except Exception as e:
            print(f"Error sending cancellation notification: {e}")
            return False