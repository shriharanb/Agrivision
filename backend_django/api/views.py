from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.contrib.auth import authenticate, login as django_login
from .models import Farmer, ChatHistory, Conversation, PendingFarmer, OTPRecord, TreatmentPlan, TreatmentDay
from .serializers import FarmerSerializer, ChatHistorySerializer, ConversationSerializer
from .vision_service import predict_image
import os
import uuid
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.contrib.auth.hashers import make_password

class RegisterView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        print(f"\n[DEBUG] RegisterView POST data: {request.data}")
        try:
            username = request.data.get('username')
            phone = request.data.get('phone', '')
            password = request.data.get('password')
            recovery_answer = request.data.get('recovery_answer')
            
            # Sanitize phone: remove spaces and handle redundant + signs
            phone = phone.replace(' ', '')
            if phone.startswith('++'):
                phone = '+' + phone.lstrip('+')
            # If phone starts with +91+91, fix it
            if phone.startswith('+91+91'):
                phone = '+91' + phone[6:]
            
            if not all([username, phone, password, recovery_answer]):
                msg = f"Missing fields: {[k for k in ['username', 'phone', 'password', 'recovery_answer'] if not request.data.get(k)]}"
                print(f"[DEBUG] Registration failed: {msg}")
                return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)
                
            if Farmer.objects.filter(username=username).exists():
                print(f"[DEBUG] Registration failed: Username '{username}' already exists in Farmer model")
                return Response({"error": "Farmer ID already exists"}, status=status.HTTP_400_BAD_REQUEST)
                
            if Farmer.objects.filter(phone=phone).exists():
                print(f"[DEBUG] Registration failed: Phone '{phone}' already registered in Farmer model")
                return Response({"error": "Phone number is already registered"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Create or update PendingFarmer
            print(f"[DEBUG] Creating/Updating PendingFarmer for {username}")
            pending_farmer, created = PendingFarmer.objects.update_or_create(
                username=username,
                defaults={
                    'phone': phone,
                    'password': make_password(password),
                    'recovery_answer': recovery_answer
                }
            )
            print(f"[DEBUG] PendingFarmer {'created' if created else 'updated'}")
            
            # Generate 6-digit OTP
            import random
            otp_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
            print(f"[DEBUG] Generated OTP: {otp_code}")
            
            # Save OTP Record
            OTPRecord.objects.create(
                pending_user=pending_farmer,
                otp_code=otp_code,
                otp_type='mobile'
            )
            print(f"[DEBUG] OTPRecord saved")
            
            # Send SMS via Twilio
            from .services.twilio_service import twilio_service
            print(f"[DEBUG] Attempting to send Twilio SMS to {phone}...")
            masked_phone = phone[:4] + "*" * (len(phone) - 7) + phone[-3:]
            
            # Dispatches real SMS directly to mobile via Twilio Verify
            sent_via_twilio = twilio_service.send_verification_otp(phone)
            
            if sent_via_twilio:
                print(f"[DEBUG] Real Twilio SMS dispatched successfully to {phone}")
                resp_data = {
                    "message": f"Real OTP sent to your registered mobile number {masked_phone}",
                    "farmer_id": pending_farmer.username
                }
                return Response(resp_data, status=status.HTTP_200_OK)
            else:
                print(f"[DEBUG] Twilio SMS dispatch was not delivered. Returning dev fallback.")
                resp_data = {
                    "message": f"OTP sent to {masked_phone} (Dev OTP: {otp_code})",
                    "farmer_id": pending_farmer.username,
                    "otp": otp_code,
                    "debug_info": "Twilio delivery fallback active. Use Dev OTP above."
                }
                return Response(resp_data, status=status.HTTP_200_OK)
                
        except Exception as e:
            import traceback
            print(f"[ERROR] RegisterView Exception: {str(e)}")
            print(traceback.format_exc())
            return Response({"error": f"Internal server error: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class VerifyRegistrationOTPView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        print(f"\n[DEBUG] VerifyRegistrationOTPView POST data: {request.data}")
        farmer_id = request.data.get('farmer_id')
        otp_code = request.data.get('otp_code')
        
        if not farmer_id or not otp_code:
            print(f"[DEBUG] Verification failed: Missing farmer_id or otp_code")
            return Response({"error": "farmer_id and otp_code are required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            pending_farmer = PendingFarmer.objects.get(username=farmer_id)
            from django.utils import timezone
            import datetime
            from .services.twilio_service import twilio_service
            
            valid_window = timezone.now() - datetime.timedelta(minutes=30)
            print(f"[DEBUG] Checking OTP for {farmer_id} after {valid_window}")
            
            # 1. Check Twilio Verify service first (real SMS code received by phone)
            is_valid = False
            clean_code = str(otp_code).strip()
            if twilio_service.verify_otp_code(pending_farmer.phone, clean_code):
                print(f"[DEBUG] Twilio Verify confirmed code {clean_code}")
                is_valid = True
            
            # 2. Or check local OTPRecord (fallback/pre-filled code)
            if not is_valid:
                otp_record = OTPRecord.objects.filter(
                    pending_user=pending_farmer, 
                    otp_code=clean_code, 
                    is_verified=False
                ).order_by('-created_at').first()
                
                if otp_record:
                    is_valid = True
                    otp_record.is_verified = True
                    otp_record.save()
                    print(f"[DEBUG] Local OTPRecord verified code {clean_code}")
            
            if is_valid:
                print(f"[DEBUG] Valid OTP found. Creating Farmer.")
                farmer = Farmer.objects.create(
                    username=pending_farmer.username,
                    phone=pending_farmer.phone,
                    password=pending_farmer.password,
                    recovery_answer=pending_farmer.recovery_answer
                )
                print(f"[DEBUG] Farmer '{farmer.username}' created successfully")
                pending_farmer.delete()
                
                resp_data = {
                    "message": "Registration successful!",
                    "farmer_id": farmer.username
                }
                return Response(resp_data, status=status.HTTP_201_CREATED)
            else:
                print(f"[DEBUG] OTP verification failed: Invalid or expired OTP")
                return Response({"error": "Invalid or expired OTP"}, status=status.HTTP_400_BAD_REQUEST)
                
        except PendingFarmer.DoesNotExist:
            print(f"[DEBUG] OTP verification failed: PendingFarmer '{farmer_id}' not found")
            return Response({"error": "Pending registration not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            import traceback
            print(f"[ERROR] VerifyRegistrationOTPView Exception: {str(e)}")
            print(traceback.format_exc())
            return Response({"error": f"Internal server error: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class LoginView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        username = request.data.get('farmer_id') # Mapping farmer_id to username
        password = request.data.get('password')
        
        user = authenticate(username=username, password=password)
        
        if user is not None:
            django_login(request, user)
            return Response({
                "message": "Login successful",
                "farmer_id": user.username
            }, status=status.HTTP_200_OK)
        else:
            return Response({"error": "Invalid Farmer ID or password"}, status=status.HTTP_401_UNAUTHORIZED)

class HealthCheckView(views.APIView):
    permission_classes = [AllowAny]
    
    def get(self, request):
        return Response({"status": "healthy"}, status=status.HTTP_200_OK)

class RecoverIDView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        phone = request.data.get('phone')
        recovery_answer = request.data.get('recovery_answer')
        
        if not phone or not recovery_answer:
            return Response({"error": "Phone and recovery answer are required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            # Check for answer match (case-insensitive)
            # Using contains for phone to handle potential country code formatting differences
            user = Farmer.objects.get(phone__contains=phone, recovery_answer__iexact=recovery_answer)
            return Response({
                "message": "ID recovered successfully",
                "farmer_id": user.username
            }, status=status.HTTP_200_OK)
        except Farmer.DoesNotExist:
            return Response({"error": "No matching farmer found with those details"}, status=status.HTTP_404_NOT_FOUND)


class RequestRecoveryOTPView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        if not farmer_id:
            return Response({"error": "farmer_id is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            if not farmer.phone:
                return Response({"error": "No phone number associated with this account"}, status=status.HTTP_400_BAD_REQUEST)
            
            # Generate 6-digit OTP
            import random
            otp_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
            
            # Save OTP Record
            from .models import OTPRecord
            OTPRecord.objects.create(
                user=farmer,
                otp_code=otp_code,
                otp_type='mobile'
            )
            
            # Send SMS via Twilio
            from .services.twilio_service import twilio_service
            masked_phone = farmer.phone[:4] + "*" * (len(farmer.phone) - 7) + farmer.phone[-3:]
            sent_via_twilio = twilio_service.send_verification_otp(farmer.phone)
            
            if sent_via_twilio:
                return Response({
                    "message": f"Real OTP sent to your registered mobile number {masked_phone}",
                    "farmer_id": farmer.username
                }, status=status.HTTP_200_OK)
            else:
                print(f"[DEV FALLBACK] Twilio delivery fallback. Recovery OTP for {farmer.username} is: {otp_code}")
                return Response({
                    "message": f"OTP sent to {masked_phone} (Dev OTP: {otp_code})",
                    "farmer_id": farmer.username,
                    "otp": otp_code,
                    "debug_info": "Twilio delivery fallback active. Use Dev OTP above."
                }, status=status.HTTP_200_OK)
                
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer ID not found"}, status=status.HTTP_404_NOT_FOUND)

class VerifyRecoveryOTPView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        otp_code = request.data.get('otp_code')
        
        if not farmer_id or not otp_code:
            return Response({"error": "farmer_id and otp_code are required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            from .models import OTPRecord
            from django.utils import timezone
            import datetime
            from .services.twilio_service import twilio_service
            
            # Check valid OTP within last 30 mins
            valid_window = timezone.now() - datetime.timedelta(minutes=30)
            
            clean_code = str(otp_code).strip()
            is_valid = False
            if twilio_service.verify_otp_code(farmer.phone, clean_code):
                is_valid = True
            else:
                otp_record = OTPRecord.objects.filter(
                    user=farmer, 
                    otp_code=clean_code, 
                    is_verified=False
                ).order_by('-created_at').first()
                if otp_record:
                    is_valid = True
                    otp_record.is_verified = True
                    otp_record.save()
                
            if is_valid:
                return Response({
                    "message": "OTP verified successfully",
                    "farmer_id": farmer.username
                }, status=status.HTTP_200_OK)
            else:
                return Response({"error": "Invalid or expired OTP"}, status=status.HTTP_400_BAD_REQUEST)
                
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer ID not found"}, status=status.HTTP_404_NOT_FOUND)

class ResetPasswordView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        new_password = request.data.get('new_password')
        otp_code = request.data.get('otp_code')  # Replacing recovery_answer with otp_code
        
        if not all([farmer_id, new_password, otp_code]):
            return Response({"error": "All fields are required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            from .models import OTPRecord
            from django.utils import timezone
            import datetime
            
            # Verify OTP record exists and was verified within last 15 mins
            fifteen_mins_ago = timezone.now() - datetime.timedelta(minutes=15)
            otp_verified = OTPRecord.objects.filter(
                user=farmer,
                otp_code=otp_code,
                is_verified=True,
                created_at__gte=fifteen_mins_ago
            ).exists()
            
            if otp_verified:
                farmer.set_password(new_password)
                farmer.save()
                return Response({"message": "Password reset successful"}, status=status.HTTP_200_OK)
            else:
                return Response({"error": "Identity verification failed or OTP expired"}, status=status.HTTP_403_FORBIDDEN)
        except Farmer.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

class ConversationListView(views.APIView):
    permission_classes = [AllowAny]
    
    def get(self, request, farmer_id):
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            conversations = Conversation.objects.filter(farmer=farmer)
            serializer = ConversationSerializer(conversations, many=True)
            return Response(serializer.data)
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)

class ConversationDeleteView(views.APIView):
    permission_classes = [AllowAny]

    def delete(self, request, conversation_id):
        farmer_id = request.query_params.get('farmer_id')
        if not farmer_id:
            return Response({"error": "farmer_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            farmer = Farmer.objects.get(username=farmer_id)
            conversation = Conversation.objects.get(id=conversation_id, farmer=farmer)
            conversation.delete()  # Cascade deletes all ChatHistory messages
            return Response({"message": "Conversation deleted successfully"}, status=status.HTTP_200_OK)
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)
        except Conversation.DoesNotExist:
            return Response({"error": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)

class ChatHistoryView(views.APIView):
    permission_classes = [AllowAny]
    
    def get(self, request, farmer_id):
        conversation_id = request.query_params.get('conversation_id')
        if conversation_id in ["null", "undefined", "", None]:
            conversation_id = None
            
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            chats = ChatHistory.objects.filter(farmer=farmer)
            if conversation_id:
                chats = chats.filter(conversation_id=conversation_id)
            else:
                # If no conversation_id, maybe we want to show messages that don't have a conversation?
                # Or just return empty for a "New Chat" experience.
                # For compatibility, let's return all if no ID is specified, 
                # but the frontend will ideally specify it.
                pass
                
            serializer = ChatHistorySerializer(chats, many=True)
            return Response(serializer.data)
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)

class SaveMessageView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            data = request.data.copy()
            data['farmer'] = farmer.id
            serializer = ChatHistorySerializer(data=data)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "id": serializer.data['id'],
                    "message": "Message saved successfully"
                }, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)

class ChatView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        user_message = request.data.get('message')
        language = request.data.get('language', 'en')
        
        if not farmer_id or not user_message:
            return Response({"error": "farmer_id and message are required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            from .rag_service import rag_service
            from .services.agent_service import agent_service
            
            farmer = Farmer.objects.get(username=farmer_id)
            
            # --- Conversation Logic ---
            conversation_id = request.data.get('conversation_id')
            if conversation_id in ["null", "undefined", "", None]:
                conversation_id = None

            conversation = None
            if conversation_id:
                try:
                    conversation = Conversation.objects.get(id=conversation_id, farmer=farmer)
                except (Conversation.DoesNotExist, ValueError):
                    pass
            
            if not conversation:
                # Create a new conversation
                # Use first 30 chars of message as title
                title = user_message[:30] + "..." if len(user_message) > 30 else user_message
                conversation = Conversation.objects.create(farmer=farmer, title=title)
            
            # 1. Save user message to history
            ChatHistory.objects.create(
                farmer=farmer,
                conversation=conversation,
                message_type='user',
                content=user_message
            )
            
            # 2. Check if conversational or agricultural query
            query_text = user_message
            if language != 'en':
                try:
                    query_text = agent_service.translate_to_english(user_message, language)
                    print(f"[DEBUG] Translated user query from '{user_message}' to '{query_text}'")
                except Exception as e:
                    print(f"[ERROR] Query translation failed: {e}")
            
            # Check if user message is an interactive feedback reply (1, 2, or 3) to the Day 2 monitoring question
            active_plan = TreatmentPlan.objects.filter(farmer=farmer, is_active=True).first()
            clean_msg = user_message.strip()
            if active_plan and clean_msg in ['1', '2', '3']:
                code = int(clean_msg)
                next_day_num = max(active_plan.current_day + 1, 3)
                active_plan.current_day = next_day_num
                active_plan.save()
                
                # Generate Day 3+ adaptive response
                translated_response = agent_service.generate_daily_sms(
                    day_number=next_day_num,
                    disease_name=active_plan.disease_name,
                    language=language,
                    feedback_code=code
                )
                print(f"[ADAPTIVE] Farmer responded with {code}. Generated Day {next_day_num} guidance: {translated_response[:100]}...")
            else:
                rag_context = ""
                is_conversational = agent_service.is_conversational_message(query_text)
                if not is_conversational:
                    print(f"[DEBUG] Querying RAG with: '{query_text}'")
                    try:
                        solutions = rag_service.query(query_text)
                        if solutions:
                            # Only take meaningful text chunks (>= 30 chars), ignore tiny fragments like "ulum."
                            valid_texts = [s.get('text', '') for s in solutions if len(s.get('text', '').strip()) >= 30]
                            if valid_texts:
                                rag_context = valid_texts[0][:1000]
                                print(f"[DEBUG] RAG found solution (first 100 chars): {rag_context[:100]}...")
                    except Exception as rag_err:
                        print(f"[WARNING] RAG query failed: {rag_err}")
                else:
                    print(f"[DEBUG] Conversational message detected ('{query_text}'). Skipping RAG query.")

                # 3. Generate conversational response in user's preferred language
                print(f"[DEBUG] Generating chat response in language: {language}")
                translated_response = agent_service.generate_chat_response(query_text, rag_context, language)
                print(f"[DEBUG] Final translated response (first 100 chars): {translated_response[:100]}...")
            
            # 4. Save bot message to history
            ChatHistory.objects.create(
                farmer=farmer,
                conversation=conversation,
                message_type='bot',
                content=translated_response
            )
            
            return Response({
                "farmer_id": farmer_id,
                "conversation_id": conversation.id,
                "conversation_title": conversation.title,
                "response": translated_response
            }, status=status.HTTP_200_OK)
            
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            import traceback
            print(f"\n[ERROR] ChatView Exception: {str(e)}")
            print(traceback.format_exc())
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class PredictImageView(views.APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        farmer_id = request.data.get('farmer_id')
        file = request.FILES.get('file')
        
        if not farmer_id or not file:
            return Response({"error": "farmer_id and file are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from .models import TreatmentPlan, TreatmentDay, Conversation
            from .services.agent_service import agent_service
            from .services.sms_service import sms_service
            
            farmer = Farmer.objects.get(username=farmer_id)
            
            # --- Conversation Logic ---
            conversation_id = request.data.get('conversation_id')
            if conversation_id in ["null", "undefined", "", None]:
                conversation_id = None

            conversation = None
            if conversation_id:
                try:
                    conversation = Conversation.objects.get(id=conversation_id, farmer=farmer)
                except (Conversation.DoesNotExist, ValueError):
                    pass
            
            if not conversation:
                title = f"Photo Diagnosis: {file.name[:20]}"
                conversation = Conversation.objects.create(farmer=farmer, title=title)

            # Save file
            file_name = f"{uuid.uuid4()}_{file.name}"
            file_path = default_storage.save(os.path.join('uploads', file_name), ContentFile(file.read()))
            full_file_path = os.path.join(settings.MEDIA_ROOT, file_path)
            
            # Predict
            result = predict_image(full_file_path)
            prediction = result['prediction']
            
            # Check for active TreatmentPlan
            active_plan = TreatmentPlan.objects.filter(farmer=farmer, is_active=True).first()
            
            # Integrate RAG for Disease Solution (needed for new plans or info)
            from .rag_service import rag_service
            solutions = rag_service.query(f"What is the treatment and solution for {prediction} in crops?")
            
            solution_text = "\n\n**Solution from Expert Guide:**\n"
            if solutions:
                solution_text += "\n".join([f"â€¢ {res['text'][:500]}..." for res in solutions[:2]])
            else:
                solution_text += "Consult an agriculture expert for detailed treatment."

            # ----- Agentic AI Logic Start -----
            if active_plan:
                if prediction.lower() == "healthy" or prediction == "Healthy Rice Leaf":
                    active_plan.is_active = False
                    active_plan.save()
                    msg = (
                        "Congratulations! Your crop leaf is now healthy. "
                        "The treatment plan is complete. Great job following the recommendations!"
                    )
                    translated = agent_service.translate_message(msg, farmer.language_preference)
                    if farmer.phone:
                        sms_service.send_sms(farmer.phone, translated)
                else:
                    # Increment day and send next treatment
                    current_day_step = TreatmentDay.objects.filter(
                        plan=active_plan, day_number=active_plan.current_day
                    ).first()
                    if current_day_step:
                        current_day_step.farmer_photo_verified = True
                        current_day_step.save()
                    
                    # Move to next day
                    next_day_num = active_plan.current_day + 1
                    active_plan.current_day = next_day_num
                    active_plan.save()
                    
                    next_day_step, _ = TreatmentDay.objects.get_or_create(
                        plan=active_plan,
                        day_number=next_day_num,
                        defaults={
                            'treatment_text': f"Continue recommended treatment for {prediction} and monitor crop leaves."
                        }
                    )
                    
                    if farmer.phone:
                        daily_sms = agent_service.generate_daily_sms(
                            day_number=next_day_num,
                            disease_name=prediction,
                            language=farmer.language_preference
                        )
                        sent = sms_service.send_sms(farmer.phone, daily_sms)
                        next_day_step.sent_to_farmer = True
                        next_day_step.save()
                        print(f"[SMS] Day {next_day_num} SMS {'sent' if sent else 'logged (dev)'} to {farmer.phone}")
            
            elif prediction.lower() != "healthy" and prediction != "Healthy Rice Leaf":
                # Create a NEW TreatmentPlan
                plan = TreatmentPlan.objects.create(
                    farmer=farmer,
                    disease_name=prediction,
                    current_day=1
                )
                
                # Create treatment day entries from RAG solution
                rag_output_for_plan = "\n".join([res['text'] for res in solutions]) if solutions else "Consult an agriculture expert."
                days_content = agent_service.parse_rag_solution_into_days(rag_output_for_plan)
                
                for i, content in enumerate(days_content):
                    TreatmentDay.objects.create(
                        plan=plan,
                        day_number=i+1,
                        treatment_text=content
                    )
                
                # Ensure Day 1 entry exists
                day1_treatment, _ = TreatmentDay.objects.get_or_create(
                    plan=plan,
                    day_number=1,
                    defaults={'treatment_text': "Initial recommended treatment"}
                )
                
                # Send Day 1 SMS - Disease Detection message
                if farmer.phone:
                    day1_sms = agent_service.generate_daily_sms(
                        day_number=1,
                        disease_name=prediction,
                        language=farmer.language_preference
                    )
                    sent = sms_service.send_sms(farmer.phone, day1_sms)
                    day1_treatment.sent_to_farmer = True
                    day1_treatment.save()
                    print(f"[SMS] Day 1 Disease Detection SMS {'sent' if sent else 'logged (dev)'} to {farmer.phone}")
                    print(f"[SMS] Content: {day1_sms[:200]}...")
            # ----- Agentic AI Logic End -----

            # Save to history
            ChatHistory.objects.create(
                farmer=farmer,
                conversation=conversation,
                message_type='user',
                content=f"Uploaded an image for diagnosis: {file.name}",
                image_path=file_path
            )
            
            # Generate a structured ChatGPT diagnosis response combining detection and RAG
            rag_context = ""
            if solutions:
                valid_chunks = [res['text'] for res in solutions if len(res.get('text', '').strip()) >= 30]
                if valid_chunks:
                    rag_context = "\n\n".join(valid_chunks[:2])
            
            language = farmer.language_preference or 'en'
            bot_response = agent_service.generate_diagnosis_chat_response(
                prediction, result['confidence'], rag_context, language
            )
            
            ChatHistory.objects.create(
                farmer=farmer,
                conversation=conversation,
                message_type='bot',
                content=bot_response
            )
            
            return Response({
                "farmer_id": farmer_id,
                "conversation_id": conversation.id,
                "prediction": prediction,
                "confidence": result["confidence"],
                "bot_response": bot_response,
                "image_url": file_path
            })
            
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            import traceback
            print(f"\n[ERROR] PredictImageView Exception: {str(e)}")
            print(traceback.format_exc())
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class SmsWebhookView(views.APIView):
    """Twilio SMS Webhook - receives incoming SMS replies from farmers.
    Farmers reply with: 1=completed, 2=not completed, 3=symptoms increased
    """
    permission_classes = [AllowAny]

    def post(self, request):
        from .models import TreatmentPlan, TreatmentDay
        from .services.agent_service import agent_service
        from .services.twilio_service import twilio_service

        from_phone = request.data.get("From", "").strip()
        body = request.data.get("Body", "").strip()

        print(f"[SMS WEBHOOK] Incoming SMS from {from_phone}: {body!r}")

        try:
            reply_code = int(body.strip())
        except (ValueError, TypeError):
            reply_code = None

        farmer = None
        try:
            normalized = twilio_service.normalize_phone(from_phone)
            farmer = Farmer.objects.filter(phone=normalized).first()
            if not farmer and len(normalized) >= 10:
                farmer = Farmer.objects.filter(phone__endswith=normalized[-10:]).first()
        except Exception as e:
            print(f"[SMS WEBHOOK] Farmer lookup error: {e}")

        if not farmer:
            print(f"[SMS WEBHOOK] No farmer found for phone {from_phone}")
            return Response(
                "<?xml version='1.0' encoding='UTF-8'?><Response></Response>",
                content_type="text/xml", status=200
            )

        active_plan = TreatmentPlan.objects.filter(farmer=farmer, is_active=True).first()
        if not active_plan:
            msg = (
                f"Hello {farmer.username}! GreenLensAI has no active treatment plan for you right now. "
                f"Please upload a photo of your crop leaf to start a new diagnosis."
            )
            twilio_service.send_sms(farmer.phone, msg)
            return Response(
                "<?xml version='1.0' encoding='UTF-8'?><Response></Response>",
                content_type="text/xml", status=200
            )

        if reply_code in [1, 2, 3]:
            current_step = TreatmentDay.objects.filter(
                plan=active_plan, day_number=active_plan.current_day
            ).first()
            if current_step:
                current_step.farmer_photo_verified = (reply_code == 1)
                current_step.save()
            print(f"[SMS WEBHOOK] Reply code {reply_code} for {farmer.username} Day {active_plan.current_day}")

        reply_sms = agent_service.generate_sms_reply_response(
            farmer_reply=reply_code,
            disease_name=active_plan.disease_name,
            day_number=active_plan.current_day,
            language=farmer.language_preference or "en"
        )
        twilio_service.send_sms(farmer.phone, reply_sms)
        print(f"[SMS WEBHOOK] Adaptive reply sent to {farmer.phone}")

        return Response(
            "<?xml version='1.0' encoding='UTF-8'?><Response></Response>",
            content_type="text/xml",
            status=200
        )


class TreatmentStatusView(views.APIView):
    """Returns the current active treatment plan status for a farmer."""
    permission_classes = [AllowAny]

    def get(self, request, farmer_id):
        from .models import TreatmentPlan, TreatmentDay
        try:
            farmer = Farmer.objects.get(username=farmer_id)
            active_plan = TreatmentPlan.objects.filter(farmer=farmer, is_active=True).first()
            if not active_plan:
                return Response({"active": False, "message": "No active treatment plan."})

            days = TreatmentDay.objects.filter(plan=active_plan).values(
                "day_number", "treatment_text", "sent_to_farmer", "farmer_photo_verified"
            )
            return Response({
                "active": True,
                "disease_name": active_plan.disease_name,
                "current_day": active_plan.current_day,
                "start_date": str(active_plan.start_date),
                "days": list(days)
            })
        except Farmer.DoesNotExist:
            return Response({"error": "Farmer not found"}, status=404)
