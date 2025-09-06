import os
from twilio.rest import Client

# new dependency
import phonenumbers
from phonenumbers.phonenumberutil import NumberParseException, PhoneNumberFormat

class SMSService:
    """Service for sending SMS messages via Twilio, with robust Indian number normalization."""
    
    def __init__(self):
        # Twilio configuration from environment variables
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        self.twilio_phone_number = os.getenv("TWILIO_PHONE_NUMBER")
        
        # For development/testing, we'll use mock sending if credentials not provided
        self.mock_mode = not all([self.account_sid, self.auth_token, self.twilio_phone_number])
        
        if not self.mock_mode:
            self.client = Client(self.account_sid, self.auth_token)
    
    def _normalize_indian_number(self, raw_number: str):
        """
        Normalize and validate a phone number for India.
        Returns (e164_number, None) if valid, else (None, error_message).
        """
        if not raw_number:
            return None, "No phone number provided."
        raw = raw_number.strip()
        # Reject masked numbers early
        if 'X' in raw.upper():
            return None, "Phone number appears masked/incomplete."

        # Remove common separators but keep leading +
        cleaned = raw.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
        try:
            # Parse with default region IN; supports inputs like 9876543210, 919876543210, +919876543210
            pn = phonenumbers.parse(cleaned, "IN")
        except NumberParseException as e:
            return None, f"Number parsing error: {e}"

        if not phonenumbers.is_valid_number(pn):
            return None, "Parsed number is not a valid phone number."

        # Enforce Indian country code +91
        if pn.country_code != 91:
            return None, f"Number parsed as country code +{pn.country_code}. Expected India (+91)."

        e164 = phonenumbers.format_number(pn, PhoneNumberFormat.E164)
        return e164, None

    def send_sms(self, phone_number, message):
        """Send SMS message to the specified phone number (expects any readable input; will normalize)."""
        try:
            # Mock path
            if self.mock_mode:
                normalized, err = self._normalize_indian_number(str(phone_number))
                if not normalized:
                    return {"success": False, "message": f"Invalid phone: {phone_number} — {err}"}
                return {"success": True, "message": f"[MOCK SMS] To {normalized}: {message}"}

            # Normalize & validate
            normalized, err = self._normalize_indian_number(str(phone_number))
            if not normalized:
                return {"success": False, "message": f"Invalid phone number: {phone_number} — {err}"}

            # Send SMS via Twilio
            msg = self.client.messages.create(
                body=message,
                from_=self.twilio_phone_number,
                to=normalized
            )
            return {"success": True, "message": f"SMS sent to {normalized}. SID: {msg.sid}"}

        except Exception as e:
            return {"success": False, "message": f"Error sending SMS: {e}"}

    
    def send_bulk_sms(self, phone_numbers, message):
        """Send SMS to multiple phone numbers"""
        results = []
        for phone_number in phone_numbers:
            results.append(self.send_sms(phone_number, message))
        return results

    
    def validate_phone_number(self, phone_number):
        """Public validator: returns normalized +91 number or None"""
        normalized, err = self._normalize_indian_number(str(phone_number))
        if normalized:
            return normalized
        return None
    
    def format_phone_for_display(self, phone_number):
        """Format phone number for display in Indian format (best effort)"""
        try:
            pn = phonenumbers.parse(str(phone_number), "IN")
            if phonenumbers.is_valid_number(pn) and pn.country_code == 91:
                e164 = phonenumbers.format_number(pn, PhoneNumberFormat.E164)
                # simple human friendly format: +91 XXXXX XXXXX
                num = e164.replace("+91", "")
                return f"+91 - {num[:5]} {num[5:]}"
        except Exception:
            pass
        # Fallback: original string
        return phone_number
