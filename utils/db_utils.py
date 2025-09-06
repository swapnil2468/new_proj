"""
Database utilities for medical appointment system
Handles CSV and Excel file operations
"""

import pandas as pd
import os
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional


class DatabaseUtils:
    """Utilities for managing patient and appointment data"""
    
    def __init__(self):
        self.patients_file = 'patients.csv'
        self.appointments_file = 'appointments.xlsx'
        self.doctor_schedule_file = 'doctor_schedule.xlsx'
        self.admin_report_file = 'admin_report.xlsx'
    
    def lookup_patient(self, name: str, dob: str = None) -> Optional[Dict[str, Any]]:
        """Look up patient by name and date of birth"""
        try:
            if not os.path.exists(self.patients_file):
                return None
            
            df = pd.read_csv(self.patients_file)
            if df.empty:
                return None
            
            # Normalize name for comparison
            name_clean = name.strip().lower()
            
            # Look for exact matches first
            for _, patient in df.iterrows():
                patient_name_clean = str(patient['name']).strip().lower()
                if dob:
                    patient_dob = str(patient['DOB'])
                    if patient_name_clean == name_clean and self._compare_dates(patient_dob, dob):
                        return patient.to_dict()
                else:
                    if patient_name_clean == name_clean:
                        return patient.to_dict()
            
            return None
            
        except Exception as e:
            print(f"Error looking up patient: {e}")
            return None
    
    def _compare_dates(self, date1: str, date2: str) -> bool:
        """Compare two date strings in various formats"""
        try:
            # Parse dates in common formats
            formats = ['%m/%d/%Y', '%Y-%m-%d', '%d/%m/%Y', '%m-%d-%Y']
            
            parsed_date1 = None
            parsed_date2 = None
            
            for fmt in formats:
                try:
                    parsed_date1 = datetime.strptime(str(date1).strip(), fmt).date()
                    break
                except ValueError:
                    continue
            
            for fmt in formats:
                try:
                    parsed_date2 = datetime.strptime(str(date2).strip(), fmt).date()
                    break
                except ValueError:
                    continue
            
            return parsed_date1 == parsed_date2 if parsed_date1 and parsed_date2 else False
            
        except Exception:
            return False
    
    def book_appointment(self, appointment_data: Dict[str, Any]) -> Optional[str]:
        """Book an appointment and return appointment ID"""
        try:
            # Generate unique appointment ID
            appointment_id = f"APT{datetime.now().strftime('%Y%m%d')}{str(uuid.uuid4())[:8].upper()}"
            
            # Create appointment record
            appointment_record = {
                'Appointment_ID': appointment_id,
                'Patient_Name': appointment_data['name'],
                'DOB': appointment_data.get('dob', ''),
                'Phone': appointment_data.get('phone', ''),
                'Email': appointment_data.get('email', ''),
                'Doctor': appointment_data['doctor'],
                'Date': appointment_data['appointment_date'],
                'Time': appointment_data['appointment_time'],
                'Duration_Minutes': 60,  # Fixed 1 hour duration
                'Status': 'Confirmed',
                'Insurance_Carrier': appointment_data.get('carrier', ''),
                'Member_ID': appointment_data.get('member_id', ''),
                'Group_Number': appointment_data.get('group_number', ''),
                'Patient_Type': 'Returning' if appointment_data.get('is_returning') else 'New',
                'Created_Date': datetime.now().strftime('%m/%d/%Y %H:%M'),
                'Notes': appointment_data.get('appointment_reason', ''),
                'Waiting_Period': 30 if appointment_data.get('is_returning') else 60
            }
            
            # Add to appointments file
            if os.path.exists(self.appointments_file):
                df = pd.read_excel(self.appointments_file)
            else:
                self._create_appointments_file()
                df = pd.read_excel(self.appointments_file)
            
            df = pd.concat([df, pd.DataFrame([appointment_record])], ignore_index=True)
            df.to_excel(self.appointments_file, index=False, engine='openpyxl')
            
            # Update doctor schedule to mark slot as unavailable
            self._update_doctor_schedule(appointment_data)
            
            print(f"Appointment booked successfully: {appointment_id}")
            return appointment_id
            
        except Exception as e:
            print(f"Error booking appointment: {e}")
            return None
    
    def _create_appointments_file(self):
        """Create appointments.xlsx with proper structure"""
        try:
            columns = [
                'Appointment_ID', 'Patient_Name', 'DOB', 'Phone', 'Email',
                'Doctor', 'Date', 'Time', 'Duration_Minutes', 'Status',
                'Insurance_Carrier', 'Member_ID', 'Group_Number',
                'Patient_Type', 'Created_Date', 'Notes', 'Waiting_Period'
            ]
            
            df = pd.DataFrame(columns=columns)
            df.to_excel(self.appointments_file, index=False, engine='openpyxl')
            print(f"Created {self.appointments_file}")
            
        except Exception as e:
            print(f"Error creating appointments file: {e}")
    
    def _update_doctor_schedule(self, appointment_data: Dict[str, Any]):
        """Update doctor schedule to mark slot as booked"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return False
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Find and update the slot
            appointment_date = appointment_data['appointment_date']
            appointment_time = appointment_data['appointment_time']
            doctor = appointment_data['doctor']
            
            mask = (
                (df['Doctor'] == doctor) &
                (df['Date'].astype(str) == appointment_date) &
                (df['Time'] == appointment_time) &
                (df['Available'] == True)
            )
            
            if mask.any():
                df.loc[mask, 'Available'] = False
                df.loc[mask, 'Patient_Name'] = appointment_data['name']
                df.loc[mask, 'Notes'] = 'Booked via LangChain Agent'
                
                df.to_excel(self.doctor_schedule_file, index=False, engine='openpyxl')
                print("Doctor schedule updated successfully")
                return True
            
            return False
                
        except Exception as e:
            print(f"Error updating doctor schedule: {e}")
            return False
    
    def get_patient_appointments(self, patient_name: str) -> List[Dict[str, Any]]:
        """Get all appointments for a specific patient"""
        try:
            if not os.path.exists(self.appointments_file):
                return []
            
            df = pd.read_excel(self.appointments_file)
            patient_appointments = df[df['Patient_Name'].str.lower() == patient_name.lower()]
            
            return patient_appointments.to_dict('records')
            
        except Exception as e:
            print(f"Error getting patient appointments: {e}")
            return []
    
    def get_doctor_appointments(self, doctor_name: str) -> List[Dict[str, Any]]:
        """Get all appointments for a specific doctor"""
        try:
            if not os.path.exists(self.appointments_file):
                return []
            
            df = pd.read_excel(self.appointments_file)
            doctor_appointments = df[df['Doctor'].str.lower() == doctor_name.lower()]
            
            return doctor_appointments.to_dict('records')
            
        except Exception as e:
            print(f"Error getting doctor appointments: {e}")
            return []
    
    def get_available_slots(self, doctor: str, days_ahead: int = 7) -> List[Dict[str, Any]]:
        """Get available slots for a doctor for the next N days"""
        try:
            if not os.path.exists(self.doctor_schedule_file):
                return []
            
            df = pd.read_excel(self.doctor_schedule_file)
            
            # Filter by doctor and available slots
            available_df = df[
                (df['Doctor'] == doctor) & 
                (df['Available'] == True)
            ]
            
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
            
            slots = []
            for _, row in filtered_df.iterrows():
                slots.append({
                    'slot_id': row.get('Slot_ID', ''),
                    'doctor': row['Doctor'],
                    'date': row['Date'],
                    'time': row['Time'],
                    'duration': 60,  # Fixed 1 hour
                    'display': f"{row['Date']} at {row['Time']}"
                })
            
            return sorted(slots, key=lambda x: (x['date'], x['time']))
            
        except Exception as e:
            print(f"Error getting available slots: {e}")
            return []
    
    def create_admin_report(self, report_date: str = None) -> bool:
        """Generate admin report for appointments"""
        try:
            if report_date is None:
                report_date = datetime.now().date()
            else:
                report_date = datetime.strptime(report_date, '%Y-%m-%d').date()
            
            if not os.path.exists(self.appointments_file):
                return False
            
            appointments_df = pd.read_excel(self.appointments_file)
            
            # Filter appointments for the specified date
            if not appointments_df.empty:
                appointments_df['Date_Parsed'] = pd.to_datetime(appointments_df['Date'], errors='coerce').dt.date
                daily_appointments = appointments_df[
                    appointments_df['Date_Parsed'] == report_date
                ]
            else:
                daily_appointments = appointments_df
            
            # Create report records
            report_records = []
            for _, appointment in daily_appointments.iterrows():
                report_record = {
                    'Report_Date': report_date.strftime('%m/%d/%Y'),
                    'Appointment_ID': appointment['Appointment_ID'],
                    'Patient_Name': appointment['Patient_Name'],
                    'Doctor': appointment['Doctor'],
                    'Appointment_Date': appointment['Date'],
                    'Appointment_Time': appointment['Time'],
                    'Patient_Type': appointment['Patient_Type'],
                    'Insurance_Carrier': appointment['Insurance_Carrier'],
                    'Status': appointment['Status'],
                    'Notes': appointment.get('Notes', ''),
                    'Waiting_Period': appointment.get('Waiting_Period', 60)
                }
                report_records.append(report_record)
            
            # Save report
            if report_records:
                report_df = pd.DataFrame(report_records)
                report_df.to_excel(self.admin_report_file, index=False, engine='openpyxl')
                print(f"Admin report generated for {report_date} - {len(report_records)} appointments")
                return True
            
            return False
            
        except Exception as e:
            print(f"Error generating admin report: {e}")
            return False