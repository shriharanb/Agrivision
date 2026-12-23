"""
Twilio SMS & OTP Verification Service
---------------------------------------
Sends real SMS and handles OTP verification via Twilio:
  - Uses Twilio Verify API (which delivers international SMS even on trial accounts
    without needing DLT registrations or personal SIM gateways).
  - Uses Twilio Programmable Messaging when a Twilio phone number is provisioned.
  - Falls back to terminal dev-mode logging if Twilio is not reachable.
"""

import os
import logging
from django.conf import settings

logger = logging.getLogger(__name__)


class TwilioService:
    def __init__(self):
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.verify_sid = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")
        self.phone_number = os.getenv("TWILIO_PHONE_NUMBER", "")
        self.client = None
        self._init_client()

    def _init_client(self):
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.verify_sid = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")
        self.phone_number = os.getenv("TWILIO_PHONE_NUMBER", "")
        if self.account_sid and self.auth_token:
            try:
                from twilio.rest import Client
                self.client = Client(self.account_sid, self.auth_token)
            except Exception as e:
                logger.error(f"[Twilio] Client init error: {e}")
                self.client = None
        else:
            self.client = None

    def is_configured(self) -> bool:
        return bool(self.account_sid and self.auth_token)

    def normalize_phone(self, phone: str) -> str:
        """Ensures phone number has E.164 country code format (+91 for India)."""
        clean = "".join([c for c in phone if c.isdigit() or c == "+"])
        if not clean.startswith("+"):
            digits = "".join([c for c in phone if c.isdigit()])
            if len(digits) == 10:
                return f"+91{digits}"
            elif len(digits) == 12 and digits.startswith("91"):
                return f"+{digits}"
            elif len(digits) == 11 and digits.startswith("0"):
                return f"+91{digits[1:]}"
            return f"+{digits}"
        return clean

    def send_verification_otp(self, to_phone: str) -> bool:
        """
        Sends a real OTP code via Twilio Verify API.
        Twilio generates the OTP and delivers it directly to the user's phone via SMS.
        """
        if not self.client:
            self._init_client()

        if not self.client:
            self._dev_fallback(to_phone, "Twilio credentials not configured in .env")
            return False

        e164_phone = self.normalize_phone(to_phone)

        # 1. Try Twilio Verify API (best for trial accounts and international deliverability)
        if self.verify_sid:
            try:
                verification = self.client.verify.v2.services(self.verify_sid).verifications.create(
                    to=e164_phone,
                    channel="sms"
                )
                print(f"📱 [Twilio] Real SMS OTP dispatched to {e164_phone} (Status: {verification.status})")
                return True
            except Exception as e:
                logger.warning(f"[Twilio Verify] Failed: {e}")
                print(f"⚠️ [Twilio Verify] Error: {e}")

        # 2. Try Standard Programmable SMS if phone number configured
        if self.phone_number:
            try:
                msg = self.client.messages.create(
                    body=f"Your GreenLensAI verification code is sent.",
                    from_=self.phone_number,
                    to=e164_phone
                )
                print(f"📱 [Twilio SMS] Message sent to {e164_phone} (SID: {msg.sid})")
                return True
            except Exception as e:
                logger.warning(f"[Twilio SMS] Failed: {e}")
                print(f"⚠️ [Twilio SMS] Error: {e}")

        self._dev_fallback(e164_phone, "Twilio delivery attempt failed")
        return False

    def verify_otp_code(self, to_phone: str, code: str) -> bool:
        """
        Verifies the OTP code entered by the user using Twilio Verify API.
        """
        if not self.client:
            self._init_client()

        if not self.client or not self.verify_sid:
            return False

        e164_phone = self.normalize_phone(to_phone)
        try:
            check = self.client.verify.v2.services(self.verify_sid).verification_checks.create(
                to=e164_phone,
                code=code
            )
            print(f"[Twilio] Verification check status for {e164_phone}: {check.status}")
            return check.status == "approved"
        except Exception as e:
            logger.warning(f"[Twilio Verify Check] Failed: {e}")
            print(f"⚠️ [Twilio Verify Check] Error: {e}")
            return False

    def send_sms(self, to_phone: str, message: str) -> bool:
        """
        Sends an SMS message (e.g. Agentic AI crop updates).
        """
        if not self.client:
            self._init_client()

        if not self.client:
            self._dev_fallback(to_phone, message)
            return False

        e164_phone = self.normalize_phone(to_phone)

        # Standard Programmable SMS if Twilio phone number is set
        if self.phone_number:
            try:
                msg = self.client.messages.create(
                    body=message,
                    from_=self.phone_number,
                    to=e164_phone
                )
                print(f"📱 [Twilio SMS] SMS sent to {e164_phone}")
                return True
            except Exception as e:
                logger.error(f"[Twilio SMS] Send failed: {e}")
                print(f"⚠️ [Twilio SMS] Send failed: {e}")

        self._dev_fallback(e164_phone, message)
        return False

    @staticmethod
    def _dev_fallback(to_phone: str, message: str):
        print("\n" + "=" * 60)
        print("📨 [SMS DISPATCH]")
        print(f"To     : {to_phone}")
        print(f"Message:\n{message}")
        print("=" * 60 + "\n")


twilio_service = TwilioService()
# Also expose as sms_service for backward compatibility
sms_service = twilio_service
