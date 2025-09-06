from datetime import datetime, timedelta
import pandas as pd
import os
from utils.excel_manager import ExcelManager

class SchedulingAgent:
    """AI Agent for managing appointment scheduling"""
    
    def __init__(self):
        self.excel_manager = ExcelManager()
    
    def get_available_slots(self, doctor):
        """Get available appointment slots for a specific doctor"""
        try:
            # Get available slots from ExcelManager
            slots = self.excel_manager.get_available_slots(doctor=doctor)
            
            # Format slots for display in Streamlit
            formatted_slots = []
            for slot in slots:
                # Parse the date and time for better formatting
                try:
                    if isinstance(slot['date'], str):
                        date_obj = pd.to_datetime(slot['date']).date()
                    else:
                        date_obj = slot['date']
                    
                    formatted_date = date_obj.strftime('%m/%d/%Y')
                    formatted_display = f"{formatted_date} at {slot['time']}"
                    
                    formatted_slots.append({
                        'slot_id': slot['slot_id'],
                        'doctor': slot['doctor'],
                        'date': formatted_date,
                        'time': slot['time'],
                        'duration': slot['duration'],
                        'display': formatted_display
                    })
                except Exception as e:
                    print(f"Error formatting slot: {e}")
                    continue
            
            # Sort by date and time
            formatted_slots.sort(key=lambda x: (x['date'], x['time']))
            
            return formatted_slots
            
        except Exception as e:
            print(f"Error getting available slots for {doctor}: {e}")
            return []
    
    def parse_patient_request(self, request_text):
        """Parse natural language request for appointment preferences"""
        # This is a simplified NLP parser
        # In a full implementation, you would use more sophisticated NLP
        
        parsed_info = {
            'preferred_time': None,
            'preferred_date': None,
            'urgency': 'normal',
            'symptoms': []
        }
        
        request_lower = request_text.lower()
        
        # Look for time preferences
        if 'morning' in request_lower:
            parsed_info['preferred_time'] = 'morning'
        elif 'afternoon' in request_lower:
            parsed_info['preferred_time'] = 'afternoon'
        elif 'evening' in request_lower:
            parsed_info['preferred_time'] = 'evening'
        
        # Look for urgency indicators
        if any(word in request_lower for word in ['urgent', 'emergency', 'asap', 'immediately']):
            parsed_info['urgency'] = 'urgent'
        elif any(word in request_lower for word in ['routine', 'checkup', 'regular']):
            parsed_info['urgency'] = 'routine'
        
        return parsed_info
    
    def suggest_best_slots(self, doctor, patient_preferences=None, num_suggestions=3):
        """Suggest the best available slots based on patient preferences"""
        try:
            all_slots = self.get_available_slots(doctor)
            
            if not all_slots:
                return []
            
            # If no preferences, return first few slots
            if not patient_preferences:
                return all_slots[:num_suggestions]
            
            # Filter based on preferences
            filtered_slots = []
            
            for slot in all_slots:
                slot_time = slot['time']
                
                # Filter by time preference
                if patient_preferences.get('preferred_time'):
                    time_hour = int(slot_time.split(':')[0])
                    
                    if patient_preferences['preferred_time'] == 'morning' and time_hour >= 12:
                        continue
                    elif patient_preferences['preferred_time'] == 'afternoon' and (time_hour < 12 or time_hour >= 17):
                        continue
                    elif patient_preferences['preferred_time'] == 'evening' and time_hour < 17:
                        continue
                
                filtered_slots.append(slot)
            
            # If no slots match preferences, return all available slots
            if not filtered_slots:
                filtered_slots = all_slots
            
            return filtered_slots[:num_suggestions]
            
        except Exception as e:
            print(f"Error suggesting best slots: {e}")
            return []
    
    def validate_appointment_request(self, patient_data):
        """Validate appointment request data"""
        errors = []
        
        # Check required fields
        if not patient_data.get('name'):
            errors.append("Patient name is required")
        
        if not patient_data.get('doctor'):
            errors.append("Doctor selection is required")
        
        if not patient_data.get('appointment'):
            errors.append("Appointment time slot is required")
        
        # Validate appointment slot availability
        if patient_data.get('appointment') and patient_data.get('doctor'):
            available_slots = self.get_available_slots(patient_data['doctor'])
            slot_available = any(
                slot['date'] == patient_data['appointment']['date'] and
                slot['time'] == patient_data['appointment']['time']
                for slot in available_slots
            )
            
            if not slot_available:
                errors.append("Selected time slot is no longer available")
        
        return errors