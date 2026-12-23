from django.core.management.base import BaseCommand
from api.models import TreatmentPlan, TreatmentDay
from api.services.agent_service import agent_service
from api.services.twilio_service import twilio_service
from django.utils import timezone
import datetime

class Command(BaseCommand):
    help = 'Sends daily progress check SMS to farmers engaged in an active treatment plan'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Checking active Treatment Plans..."))
        
        active_plans = TreatmentPlan.objects.filter(is_active=True)
        count = 0
        
        for plan in active_plans:
            # Calculate days since plan started
            next_day_num = plan.current_day + 1
            
            # Check if plan has been running too long (max 14 days)
            if next_day_num > 14:
                plan.is_active = False
                plan.save()
                if plan.farmer.phone:
                    completion_msg = (
                        "Your 14-day crop treatment plan from GreenLensAI is complete. "
                        "Please upload a new leaf photo in the GreenLensAI app to check "
                        "if your crop has recovered. We are always here to help!"
                    )
                    translated = agent_service.translate_message(completion_msg, plan.farmer.language_preference)
                    twilio_service.send_sms(plan.farmer.phone, translated)
                continue
            
            # Get or create treatment day entry
            treatment_day, created = TreatmentDay.objects.get_or_create(
                plan=plan,
                day_number=next_day_num,
                defaults={'treatment_text': f"Day {next_day_num} monitoring for {plan.disease_name}"}
            )
            
            # Update plan to next day
            plan.current_day = next_day_num
            plan.save()
            
            if plan.farmer.phone:
                # Generate the appropriate daily SMS based on day number
                daily_sms = agent_service.generate_daily_sms(
                    day_number=next_day_num,
                    disease_name=plan.disease_name,
                    language=plan.farmer.language_preference
                )
                
                # Send SMS
                sent = twilio_service.send_sms(plan.farmer.phone, daily_sms)
                
                treatment_day.sent_to_farmer = True
                treatment_day.save()
                
                status = "SENT" if sent else "LOGGED (dev fallback)"
                self.stdout.write(
                    f"  [{status}] {plan.farmer.username} - {plan.disease_name} Day {next_day_num}"
                )
                
            count += 1
            
        self.stdout.write(self.style.SUCCESS(f"Finished processing {count} active plans."))
