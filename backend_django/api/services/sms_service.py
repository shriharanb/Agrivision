"""
SMS Service proxy pointing directly to Twilio Service
"""
from .twilio_service import twilio_service, TwilioService

sms_service = twilio_service
