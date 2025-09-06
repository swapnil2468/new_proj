"""
Scheduler service for managing doctor availability and time slots
Generates random available slots for the next 7 days
"""

import pandas as pd
import os
import uuid
import random
from datetime import datetime, timedelta
from typing import Dict, Any, List


class SchedulerService:
    """Service for managing doctor schedules and availability"""
    
    def __init__(self):
        self.doctor_schedule_file = 'doctor_schedule.xlsx'
        self.doctors = ['Dr. Smith', 'Dr. Wilson', 'Dr. Brown']
        self.time_slots = ['09:00', '10:00', '11:00', '14:00', '15:00', '16:00', '17:00']
    
    def generate_doctor_schedules(self, days_ahead: int = 7):
        """Generate random available slots for doctors for the next N days"""
        try:
            schedules = []
            
            for day_offset in range(days_ahead):
                current_date = datetime.now().date() + timedelta(days=day_offset)
                
                # Skip weekends for medical appointments
                if current_date.weekday() >= 5:  # Saturday=5, Sunday=6
                    continue
                
                for doctor in self.doctors:
                    # Each doctor gets 3-5 random slots per day
                    num_slots = random.randint(3, 5)
                    available_slots = random.sample(self.time_slots, num_slots)
                    
                    for time_slot in available_slots:
                        schedule_entry = {
                            'Slot_ID': str(uuid.uuid4())[:8].upper(),
                            'Doctor': doctor,
                            'Date': current_date.strftime('%m/%d/%Y'),
                            'Time': time_slot,
                            'Duration_Minutes': 60,  # Fixed 1 hour slots
                            'Available': True,
                            'Patient_Name': '',
                            'Notes': ''
                        }
                        schedules.append(schedule_entry)
            
            # Create DataFrame and save
            df = pd.DataFrame(schedules)
            df = df.sort_values(['Date', 'Doctor', 'Time'])
            df.to_excel(self.doctor_schedule_file, index=False, engine='openpyxl')
            
            print(f"Generated {len(schedules)} time slots for {len(self.doctors)} doctors over {days_ahead} days")
            return True
            
        except Exception as e:
            print(f"Error generating doctor schedules: {e}")
            return False
    
    def get_available_slots(self, doctor: str = None, days_ahead: int = 7) -> List[Dict[str, Any]]:
        """Get available slots for a specific doctor or all doctors"""
        try:
            # Generate schedules if file doesn't exist
            if not os.path.exists(self.doctor_schedule_file):
                self.generate_doctor_schedules(days_ahead)
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Filter by available slots
            available_df = df[df['Available'] == True]
            
            # Filter by doctor if specified
            if doctor:
                available_df = available_df[available_df['Doctor'] == doctor]
            
            # Filter by date range (today to days_ahead)
            today = datetime.now().date()
            end_date = today + timedelta(days=days_ahead)
            
            # Convert dates for comparison
            available_df = available_df.copy()
            available_df['Date_Parsed'] = pd.to_datetime(available_df['Date'], errors='coerce').dt.date
            
            # Filter by date range
            filtered_df = available_df[
                (available_df['Date_Parsed'] >= today) &
                (available_df['Date_Parsed'] <= end_date)
            ]
            
            # Convert to list of dictionaries
            slots = []
            for _, row in filtered_df.iterrows():
                slots.append({
                    'slot_id': row['Slot_ID'],
                    'doctor': row['Doctor'],
                    'date': row['Date'],
                    'time': row['Time'],
                    'duration': row['Duration_Minutes'],
                    'display': f"{row['Date']} at {row['Time']}"
                })
            
            # Sort by date and time
            slots.sort(key=lambda x: (
                datetime.strptime(x['date'], '%m/%d/%Y').date(),
                datetime.strptime(x['time'], '%H:%M').time()
            ))
            
            return slots
            
        except Exception as e:
            print(f"Error getting available slots: {e}")
            return []
    
    def get_doctor_availability(self, doctor: str, date: str) -> List[str]:
        """Get available time slots for a specific doctor on a specific date"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return []
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Filter by doctor, date, and availability
            doctor_day_slots = df[
                (df['Doctor'] == doctor) &
                (df['Date'].astype(str) == date) &
                (df['Available'] == True)
            ]
            
            return doctor_day_slots['Time'].tolist()
            
        except Exception as e:
            print(f"Error getting doctor availability: {e}")
            return []
    
    def book_time_slot(self, slot_id: str, patient_name: str) -> bool:
        """Mark a time slot as booked"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return False
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Find the slot and mark as unavailable
            mask = df['Slot_ID'] == slot_id
            
            if mask.any():
                df.loc[mask, 'Available'] = False
                df.loc[mask, 'Patient_Name'] = patient_name
                df.loc[mask, 'Notes'] = 'Booked via LangChain Agent'
                
                df.to_excel(self.doctor_schedule_file, index=False, engine='openpyxl')
                print(f"Time slot {slot_id} booked for {patient_name}")
                return True
            
            return False
            
        except Exception as e:
            print(f"Error booking time slot: {e}")
            return False
    
    def get_schedule_summary(self) -> Dict[str, Any]:
        """Get a summary of the current schedule"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return {}
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            summary = {
                'total_slots': len(df),
                'available_slots': len(df[df['Available'] == True]),
                'booked_slots': len(df[df['Available'] == False]),
                'doctors': df['Doctor'].unique().tolist(),
                'date_range': {
                    'start': df['Date'].min(),
                    'end': df['Date'].max()
                },
                'slots_by_doctor': df.groupby('Doctor')['Available'].agg(['count', 'sum']).to_dict('index')
            }
            
            return summary
            
        except Exception as e:
            print(f"Error getting schedule summary: {e}")
            return {}
    
    def refresh_schedules(self, days_ahead: int = 7):
        """Refresh and regenerate doctor schedules"""
        try:
            # Backup existing file if it exists
            if os.path.exists(self.doctor_schedule_file):
                backup_name = f"doctor_schedule_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
                os.rename(self.doctor_schedule_file, backup_name)
                print(f"Existing schedule backed up as: {backup_name}")
            
            # Generate new schedules
            return self.generate_doctor_schedules(days_ahead)
            
        except Exception as e:
            print(f"Error refreshing schedules: {e}")
            return False
    
    def get_next_available_slot(self, doctor: str) -> Dict[str, Any]:
        """Get the next available slot for a specific doctor"""
        try:
            available_slots = self.get_available_slots(doctor, days_ahead=7)
            
            if not available_slots:
                return {}
            
            # Return the earliest available slot
            return available_slots[0]
            
        except Exception as e:
            print(f"Error getting next available slot: {e}")
            return {}
    
    def validate_appointment_time(self, doctor: str, date: str, time: str) -> bool:
        """Validate if an appointment time is available"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return False
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Check if slot exists and is available
            slot_exists = df[
                (df['Doctor'] == doctor) &
                (df['Date'].astype(str) == date) &
                (df['Time'] == time) &
                (df['Available'] == True)
            ]
            
            return len(slot_exists) > 0
            
        except Exception as e:
            print(f"Error validating appointment time: {e}")
            return False