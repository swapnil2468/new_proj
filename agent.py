"""
Medical Appointment Scheduling Agent
Simplified implementation for reliable functionality
"""

from datetime import datetime, timedelta
import json
import os
from typing import Dict, Any, List

from utils.db_utils import DatabaseUtils
from utils.communication import CommunicationService
from utils.scheduler import SchedulerService


class MedicalAppointmentAgent:
    """Medical appointment scheduling agent with workflow orchestration"""
    
    def __init__(self):
        # Initialize services
        self.db_utils = DatabaseUtils()
        self.scheduler = SchedulerService()
        self.communication = CommunicationService()
    
    def greet_user(self, user_type: str = "patient") -> str:
        """Step 1: Greet the user"""
        if user_type == "doctor":
            return "Welcome, Doctor! Here's your appointment dashboard where you can view your scheduled patients."
        else:
            return "Welcome to MediCare Allergy & Wellness Center! I'll help you book your appointment today. Let's start by getting your information."
    
    def lookup_patient(self, name: str, dob: str = None) -> Dict[str, Any]:
        """Step 2: Look up patient information"""
        try:
            patient = self.db_utils.lookup_patient(name, dob)
            if patient:
                return {
                    "found": True,
                    "patient": patient,
                    "message": f"Found existing patient: {patient['name']}. You're a returning patient!"
                }
            else:
                return {
                    "found": False,
                    "patient": None,
                    "message": "No existing record found. You'll be registered as a new patient."
                }
        except Exception as e:
            return {
                "found": False,
                "patient": None,
                "message": f"Error looking up patient: {str(e)}"
            }
    
    def get_available_slots(self, doctor: str) -> Dict[str, Any]:
        """Step 3: Get available appointment slots"""
        try:
            # Get available slots for the next 7 days
            available_slots = self.scheduler.get_available_slots(doctor, days_ahead=7)
            
            if not available_slots:
                return {
                    "success": False,
                    "slots": [],
                    "message": f"No available slots found for {doctor} in the next 7 days."
                }
            
            return {
                "success": True,
                "slots": available_slots,
                "message": f"Found {len(available_slots)} available slots for {doctor}"
            }
            
        except Exception as e:
            return {
                "success": False,
                "slots": [],
                "message": f"Error getting available slots: {str(e)}"
            }
    
    def book_appointment(self, appointment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Step 4: Book and confirm appointment"""
        try:
            # Book the appointment
            appointment_id = self.db_utils.book_appointment(appointment_data)
            
            if appointment_id:
                # Send confirmation email simulation
                email_result = self.communication.send_email_confirmation(appointment_data, appointment_id)
                
                # Schedule reminders
                reminder_result = self.communication.schedule_reminders(appointment_data)
                
                return {
                    "success": True,
                    "appointment_id": appointment_id,
                    "email_sent": email_result,
                    "reminders": reminder_result,
                    "message": f"Appointment confirmed! Your appointment ID is {appointment_id}."
                }
            else:
                return {
                    "success": False,
                    "appointment_id": None,
                    "email_sent": False,
                    "reminders": {"success": False},
                    "message": "Failed to book appointment. Please try again."
                }
                
        except Exception as e:
            return {
                "success": False,
                "appointment_id": None,
                "email_sent": False,
                "reminders": {"success": False},
                "message": f"Error confirming appointment: {str(e)}"
            }
    
    def get_patient_appointments(self, patient_name: str) -> List[Dict[str, Any]]:
        """Get appointments for a specific patient"""
        return self.db_utils.get_patient_appointments(patient_name)
    
    def get_doctor_appointments(self, doctor_name: str) -> List[Dict[str, Any]]:
        """Get appointments for a specific doctor"""
        return self.db_utils.get_doctor_appointments(doctor_name)
    
    def run_full_workflow(self, patient_data: Dict[str, Any], appointment_preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Run the complete appointment booking workflow"""
        workflow_results = {
            "step_1_greeting": None,
            "step_2_lookup": None,
            "step_3_scheduling": None,
            "step_4_confirmation": None,
            "step_5_reminders": None,
            "final_result": None
        }
        
        try:
            # Step 1: Greeting
            greeting = self.greet_user("patient")
            workflow_results["step_1_greeting"] = greeting
            
            # Step 2: Patient Lookup
            lookup_result = self.lookup_patient(
                patient_data.get("name", ""),
                patient_data.get("dob", "")
            )
            workflow_results["step_2_lookup"] = lookup_result
            
            # Step 3: Get Available Slots
            slots_result = self.get_available_slots(appointment_preferences.get("doctor", ""))
            workflow_results["step_3_scheduling"] = slots_result
            
            # Step 4 & 5: Book Appointment and Schedule Reminders
            if slots_result["success"]:
                # Combine patient data with appointment preferences
                booking_data = {**patient_data, **appointment_preferences}
                booking_data["is_returning"] = lookup_result["found"]
                
                confirmation_result = self.book_appointment(booking_data)
                workflow_results["step_4_confirmation"] = confirmation_result
                workflow_results["step_5_reminders"] = confirmation_result.get("reminders", {})
                
                workflow_results["final_result"] = {
                    "success": confirmation_result["success"],
                    "appointment_id": confirmation_result.get("appointment_id"),
                    "message": "Appointment booking workflow completed successfully!" if confirmation_result["success"] else confirmation_result["message"]
                }
            else:
                workflow_results["final_result"] = {
                    "success": False,
                    "message": "No available slots found. Please try a different doctor or date."
                }
                
        except Exception as e:
            workflow_results["final_result"] = {
                "success": False,
                "message": f"Workflow error: {str(e)}"
            }
        
        return workflow_results


# Global agent instance
medical_agent = MedicalAppointmentAgent()


def get_agent():
    """Get the global medical appointment agent instance"""
    return medical_agent