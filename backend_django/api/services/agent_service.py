import os
import re
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class AgentService:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.client = None
        self._init_client()
        
        self.lang_map = {
            'en': 'English',
            'ta': 'Tamil',
            'hi': 'Hindi',
            'te': 'Telugu',
            'kn': 'Kannada',
            'ml': 'Malayalam',
            'mr': 'Marathi',
            'bn': 'Bengali',
            'pa': 'Punjabi',
            'gu': 'Gujarati',
            'fr': 'French',
            'es': 'Spanish',
            'it': 'Italian',
            'ru': 'Russian'
        }

        # Comprehensive agricultural knowledge base for rice disease classes
        self.disease_knowledge = {
            "Bacterial Leaf Blight": {
                "overview": "Bacterial Leaf Blight (BLB) is caused by the bacterium *Xanthomonas oryzae pv. oryzae*. It is one of the most destructive diseases in irrigated rice crops, especially during warm and humid weather.",
                "symptoms": [
                    "Water-soaked lesions on leaf margins that quickly turn grayish-white or straw-colored.",
                    "Leaves wilt, roll up, and turn yellow-white (Kresek phase in young seedlings).",
                    "Milky bacterial ooze drops visible on young lesions in the early morning dew."
                ],
                "cultural": "Drain excess water from the field. Avoid high nitrogen fertilizer application during active infection. Remove infected straw and weeds.",
                "organic": "Spray Fresh Cow dung extract (20%) or neem seed kernel extract (NSKE 5%). Apply *Pseudomonas fluorescens* @ 2.5 kg/ha mixed with well-rotted FYM.",
                "chemical": "Spray Streptocycline (100 ppm, approx 1 g per 10 L water) mixed with Copper Oxychloride (25 g per 10 L water). Repeat after 10–12 days if required.",
                "prevention": "Use certified BLB-resistant seed varieties (like IR64, Improved Samba Mahsuri). Treat seeds with hot water (52–54°C) or Streptocycline before sowing."
            },
            "Blast": {
                "overview": "Rice Blast is caused by the fungus *Magnaporthe oryzae* (Pyricularia oryzae). It can affect leaves, nodes, and panicle necks (neck blast), causing severe yield losses.",
                "symptoms": [
                    "Spindle-shaped or eye-shaped lesions with grayish-white centers and dark brown/reddish margins.",
                    "Lesions enlarge and coalesce, causing entire leaves to wither and die.",
                    "Blackened or rotten panicle joints (neck blast), resulting in unfilled, chaffy grains."
                ],
                "cultural": "Avoid excessive nitrogen application; split nitrogen into 3–4 smaller doses. Maintain continuous shallow standing water.",
                "organic": "Foliar spray with *Pseudomonas fluorescens* @ 10 g/L or *Trichoderma viride* @ 5 g/L at early infection stage.",
                "chemical": "Spray Tricyclazole 75% WP @ 0.6 g/L water OR Azoxystrobin 23% SC @ 1 ml/L OR Isoprothiolane 40% EC @ 1.5 ml/L at the first sign of leaf spots.",
                "prevention": "Treat seeds with Tricyclazole 75 WP @ 2 g/kg seed. Maintain optimal plant spacing to allow sunlight penetration and aeration."
            },
            "Brown Spot": {
                "overview": "Brown Spot is caused by the fungus *Bipolaris oryzae* (*Helminthosporium oryzae*). It typically occurs in fields with poor soil fertility or nutrient stress (especially low potassium or zinc).",
                "symptoms": [
                    "Small circular or oval brown spots on leaves with yellow halos around them.",
                    "Fully developed spots have gray centers with dark brown borders resembling sesame seeds.",
                    "Infected grains become discolored, shriveled, and brittle."
                ],
                "cultural": "Apply balanced fertilizers (NPK) and rectify soil micronutrient deficiencies, particularly Zinc and Potassium.",
                "organic": "Apply Panchagavya (3%) or neem cake to the soil. Spray *Pseudomonas fluorescens* @ 10 g/L.",
                "chemical": "Spray Mancozeb 75% WP @ 2 g/L OR Propiconazole 25% EC @ 1 ml/L OR Carbendazim + Mancozeb (Saaf) @ 2 g/L water.",
                "prevention": "Ensure soil testing and balanced fertilization. Treat seeds before sowing with Thiram or Carbendazim (2 g/kg)."
            },
            "Leaf scald": {
                "overview": "Leaf Scald is caused by the fungus *Microdochium oryzae*. It primarily affects mature leaves towards the tillering and heading stages.",
                "symptoms": [
                    "Zonate lesions starting at leaf tips or margins with alternating light brown and dark brown concentric bands.",
                    "Lesions advance into large scalded areas that look scorched by heat.",
                    "Premature drying and withering of flag leaves."
                ],
                "cultural": "Avoid close planting. Clear grassy weed hosts from bunds. Balance fertilizer nitrogen application with adequate potassium.",
                "organic": "Spray bio-agent *Trichoderma harzianum* formulation (5 g/L) or botanical extract of garlic/neem.",
                "chemical": "Foliar spray with Benomyl 50% WP @ 1 g/L or Carbendazim 50% WP @ 1 g/L or Azoxystrobin @ 1 ml/L.",
                "prevention": "Use disease-free seeds and avoid excessive continuous canopy wetness."
            },
            "Narrow Brown Leaf Spot": {
                "overview": "Narrow Brown Leaf Spot is caused by the fungus *Cercospora janseana* (*Cercospora oryzae*). It is common in late growing seasons and nitrogen-depleted soils.",
                "symptoms": [
                    "Short, narrow, linear brown spots running parallel to leaf veins.",
                    "Lesions measure 2–10 mm in length and 1–1.5 mm in width.",
                    "Severe infections cause leaves to dry out prematurely and reduce grain filling."
                ],
                "cultural": "Ensure adequate potassium application. Avoid late nitrogen top-dressing. Clean field borders.",
                "organic": "Foliar spray of 5% Neem Seed Kernel Extract (NSKE) or *Pseudomonas fluorescens* 10 g/L.",
                "chemical": "Spray Propiconazole 25% EC @ 1 ml/L or Mancozeb 75% WP @ 2 g/L at early symptom development.",
                "prevention": "Plant resistant cultivars and maintain balanced crop nutrition throughout the season."
            },
            "Sheath Blight": {
                "overview": "Sheath Blight is caused by the soil-borne fungus *Rhizoctonia solani*. It thrives in warm temperatures (28–32°C), high relative humidity (above 90%), and dense crop canopies.",
                "symptoms": [
                    "Oval, greenish-gray water-soaked lesions on leaf sheaths near the water level.",
                    "Lesions enlarge and merge with irregular borders and distinct dark brown margins (snake-skin appearance).",
                    "In severe cases, lesions spread upward to leaf blades causing lodging and tillers to collapse."
                ],
                "cultural": "Avoid excessively close plant spacing. Drain water intermittently. Apply balanced Potash to strengthen stem cell walls.",
                "organic": "Apply *Trichoderma viride* or *Pseudomonas fluorescens* (2.5 kg/ha) mixed in compost at soil level.",
                "chemical": "Spray Hexaconazole 5% EC @ 2 ml/L OR Validamycin 3% L @ 2.5 ml/L OR Azoxystrobin + Difenoconazole @ 1 ml/L directed toward the crop base.",
                "prevention": "Remove previous crop stubbles and burn or plow deep. Practice crop rotation with non-host crops."
            },
            "Tungro virus": {
                "overview": "Rice Tungro Disease is caused by a combination of two viruses (RTBV and RTSV), transmitted by the Green Leafhopper (Nephotettix virescens). It causes severe crop stunting.",
                "symptoms": [
                    "Stunted plants with significantly reduced tillering.",
                    "Leaves turn yellow to bright orange, starting from leaf tips and margins downward.",
                    "Panicles are delayed, partially emerged, with sterile and discolored grains."
                ],
                "cultural": "Rogue out (uproot and bury) infected viral plants immediately. Synchronize planting in the locality.",
                "organic": "Control the green leafhopper vector using yellow sticky traps and spraying Neem oil 3000 ppm @ 3 ml/L.",
                "chemical": "Target the leafhopper insect vector by spraying Thiamethoxam 25% WG @ 0.2 g/L OR Imidacloprid 17.8% SL @ 0.3 ml/L OR Acephate 75% SP @ 1.5 g/L.",
                "prevention": "Grow Tungro-resistant rice varieties. Practice light traps at night to monitor leafhopper populations."
            },
            "grassy stunt virus": {
                "overview": "Rice Grassy Stunt Virus (RGSV) is transmitted by the Brown Planthopper (Nilaparvata lugens). It causes plants to resemble dense clumps of grass.",
                "symptoms": [
                    "Severe stunting with excessive, narrow, erect tillers resembling wild grass.",
                    "Leaves are pale green or yellowish with numerous dark rust-colored spots.",
                    "Affected plants fail to produce fertile grain panicles."
                ],
                "cultural": "Uproot and destroy infected clumps. Practice alternate wetting and drying to discourage planthoppers.",
                "organic": "Install light traps for planthoppers. Spray neem oil (0.5%) or Metarhizium anisopliae (5 g/L) for vector biocontrol.",
                "chemical": "Manage the Brown Planthopper vector using Pymetrozine 50% WDG @ 0.6 g/L OR Dinotefuran 20% SG @ 0.4 g/L.",
                "prevention": "Avoid unnecessary broad-spectrum insecticide sprays early in the season to protect natural planthopper predators like spiders and mirid bugs."
            },
            "ragged stunt virus": {
                "overview": "Rice Ragged Stunt Virus (RRSV) is also vectored by the Brown Planthopper (Nilaparvata lugens). It causes jagged leaves and vein swelling.",
                "symptoms": [
                    "Ragged, torn, or serrated leaf margins.",
                    "Vein galls or small white/brown swollen ridges on the lower leaf surface and sheath.",
                    "Twisted and malformed flag leaves with delayed, incomplete flowering."
                ],
                "cultural": "Destroy weed hosts around irrigation ditches. Rogue out infected hills.",
                "organic": "Apply botanical insecticides like Neem Seed Kernel Extract (5%) to deter planthoppers.",
                "chemical": "Control the insect vector with Triflumezopyrim 10% SC @ 0.5 ml/L OR Pymetrozine 50% WDG @ 0.6 g/L.",
                "prevention": "Conserve beneficial insects (dragonflies, spiders). Monitor planthopper nymph populations weekly."
            },
            "yellow mottle1 virus": {
                "overview": "Rice Yellow Mottle Virus (RYMV) is a beetle-transmitted virus common in lowland rice that leads to chlorosis and stunting.",
                "symptoms": [
                    "Yellow or pale green mottling/streaking along leaf veins.",
                    "Stunting of young plants and reduced tiller count.",
                    "Panicles fail to emerge properly, with mottled, empty spikelets."
                ],
                "cultural": "Avoid transferring contaminated field water. Burn infected crop residues after harvest.",
                "organic": "Rogue out infected plants early. Apply bio-stimulants to enhance plant systemic resistance.",
                "chemical": "Control vector chrysomelid beetles by spraying Lambda-cyhalothrin 5% EC @ 1 ml/L or Deltamethrin @ 1 ml/L.",
                "prevention": "Use RYMV-tolerant rice varieties and clean farming tools between plots."
            },
            "Healthy Rice Leaf": {
                "overview": "Your rice crop leaf shows optimal health! The leaf tissue is free from fungal lesions, bacterial blights, or viral symptoms.",
                "symptoms": [
                    "Uniform vibrant green color with no necrotic spots or lesions.",
                    "Smooth, erect leaf blade structure with healthy cell turgidity.",
                    "No signs of insect feeding, vector transmission, or chlorosis."
                ],
                "cultural": "Maintain 2–5 cm water depth during active tillering. Ensure fields are weed-free.",
                "organic": "Apply fermented compost tea, Jeevamrutham, or seaweed extract every 15 days to boost plant immunity.",
                "chemical": "No chemical fungicides or bactericides required. Maintain regular soil-tested N-P-K nutrient schedules.",
                "prevention": "Continue periodic scouting (twice weekly) to detect any early pest or disease outbreaks before they spread."
            }
        }

    def _init_client(self):
        """Initializes OpenAI client if api_key is present."""
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        if self.api_key and self.api_key != "your_openai_api_key_here":
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
                print(f"[INFO] OpenAI client initialized with model: {self.model}")
            except Exception as e:
                print(f"[WARNING] Failed to initialize OpenAI client: {e}")
                self.client = None
        else:
            self.client = None

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        """Calls Google Gemini API (100% free tier available at aistudio.google.com)."""
        gemini_key = os.getenv("GEMINI_API_KEY", "")
        if not gemini_key:
            return ""
        try:
            import requests
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": f"System Instructions: {system_prompt}\n\nUser Question: {user_prompt}"}
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.4,
                    "maxOutputTokens": 800
                }
            }
            resp = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=15)
            if resp.ok:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                print("[INFO] Google Gemini response generated successfully.")
                return text
            else:
                print(f"[WARNING] Gemini API error: {resp.status_code}")
        except Exception as e:
            print(f"[WARNING] Gemini call failed: {e}")
        return ""

    def _call_groq(self, system_prompt: str, user_prompt: str) -> str:
        """Calls Groq API (100% free tier available at console.groq.com)."""
        groq_key = os.getenv("GROQ_API_KEY", "")
        if not groq_key:
            return ""
        try:
            from openai import OpenAI
            groq_client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=groq_key)
            resp = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=800
            )
            text = resp.choices[0].message.content.strip()
            print("[INFO] Groq Llama-3 response generated successfully.")
            return text
        except Exception as e:
            print(f"[WARNING] Groq call failed: {e}")
        return ""

    def _chat(self, system_prompt: str, user_prompt: str) -> str:
        """Calls Groq, Gemini, or OpenAI ChatGPT API, or provides rule-based fallback."""
        # 1. Try Groq (if configured)
        if os.getenv("GROQ_API_KEY"):
            resp = self._call_groq(system_prompt, user_prompt)
            if resp:
                return resp

        # 2. Try Google Gemini (if configured)
        if os.getenv("GEMINI_API_KEY"):
            resp = self._call_gemini(system_prompt, user_prompt)
            if resp:
                return resp

        # 3. Try OpenAI ChatGPT
        if not self.client:
            self._init_client()
            
        if self.client:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=600
                )
                return response.choices[0].message.content.strip()
            except Exception as e:
                print(f"[WARNING] OpenAI API call failed (credits exhausted or error): {e}")
                logger.error(f"OpenAI API call failed: {e}")
        
        # Fallback if AI providers failed
        print("[FALLBACK] Using structured offline response template.")
        return ""

    def translate_message(self, text: str, target_lang: str) -> str:
        """Translates a message to the target language using ChatGPT, or returns original if unavailable."""
        if not text or target_lang in ['en', '', None]:
            return text
            
        lang_name = self.lang_map.get(target_lang, target_lang)
        system_prompt = (
            f"You are a professional agricultural translator. "
            f"Accurately translate the provided text into {lang_name}. "
            f"Output ONLY the translated text without extra conversation or formatting quotes."
        )
        translated = self._chat(system_prompt, text)
        return translated if translated else text

    def translate_to_english(self, text: str, source_lang: str) -> str:
        """Translates a message to English using ChatGPT."""
        if not text or source_lang in ['en', '', None]:
            return text
            
        lang_name = self.lang_map.get(source_lang, source_lang)
        system_prompt = (
            f"You are a professional agricultural translator. "
            f"Accurately translate the provided {lang_name} text into English. "
            f"Output ONLY the English translation without extra commentary."
        )
        translated = self._chat(system_prompt, text)
        return translated if translated else text

    # Intent classification for conversational messages
    _GREETING_PATTERNS = [
        r'^\s*(hi+|hello+|hey+|hii+|hiii+|howdy|greetings|namaste|vanakkam|namaskaram|yo+)\b',
        r'^\s*(good\s*(morning|afternoon|evening|night))\b',
    ]
    
    _IDENTITY_PATTERNS = [
        r'^\s*what(\'s|\s+is)\s+(you|your)\s+name\b',
        r'^\s*who\s+are\s+(you|u)\b',
        r'^\s*who\s+made\s+(you|u)\b',
        r'^\s*who\s+created\s+(you|u)\b',
        r'^\s*tell\s+me\s+about\s+(yourself|you)\b',
        r'^\s*your\s+name\b',
    ]

    _CAPABILITY_PATTERNS = [
        r'\bwhat\s+can\s+you\s+do\b',
        r'\bhow\s+can\s+you\s+help\b',
        r'\bhow\s+do\s+you\s+work\b',
        r'\bfeatures\b',
    ]

    _HELP_PATTERNS = [
        r'\b(need\s+a?\s*help|need\s+some\s+help|help\s+me|can\s+you\s+help|please\s+help|guide\s+me|how\s+to\s+use)\b',
        r'^\s*help\s*$',
    ]

    _STATUS_PATTERNS = [
        r'^\s*how\s+are\s+(you|u)\b',
        r'^\s*how\s+is\s+it\s+going\b',
        r'^\s*what\s+are\s+you\s+doing\b',
    ]

    _COURTESY_PATTERNS = [
        r'^\s*thanks?\s*(you|u)?\b',
        r'^\s*thank\s+you\b',
        r'^\s*bye\b',
        r'^\s*goodbye\b',
        r'^\s*ok\b',
        r'^\s*okay\b',
        r'^\s*cool\b',
        r'^\s*nice\b',
        r'^\s*great\b',
    ]

    _QUESTION_PROMPT_PATTERNS = [
        r'\b(can\s+i\s+ask|may\s+i\s+ask|i\s+have\s+a\s+question|want\s+to\s+ask|got\s+a\s+question|ask\s+you\s+(something|a\s+question|one\s+thing))\b',
        r'^\s*question\s*$',
    ]

    def is_conversational_message(self, text: str) -> bool:
        """Determines if the message is conversational / greeting / identity (not an agricultural query)."""
        if not text:
            return True
        text_stripped = text.strip()
        text_lower = text_stripped.lower()
        
        # Check explicit disease/farming keywords
        disease_keywords = [
            'disease', 'crop', 'leaf', 'rice', 'blight', 'blast', 'fungal', 'treatment',
            'diagnos', 'spot', 'rot', 'plant', 'symptom', 'pest', 'fertilizer', 'spray',
            'scald', 'tungro', 'stunt', 'sheath', 'pesticide', 'insect', 'weed', 'yield'
        ]
        has_disease_kw = any(kw in text_lower for kw in disease_keywords)
        if has_disease_kw:
            return False

        # Match regex patterns
        all_patterns = (
            self._GREETING_PATTERNS + 
            self._IDENTITY_PATTERNS + 
            self._CAPABILITY_PATTERNS + 
            self._HELP_PATTERNS + 
            self._STATUS_PATTERNS + 
            self._COURTESY_PATTERNS +
            self._QUESTION_PROMPT_PATTERNS
        )
        for pattern in all_patterns:
            if re.search(pattern, text_lower):
                return True

        # Short non-disease message (< 8 words) is conversational
        words = text_stripped.split()
        if len(words) <= 7:
            return True

        return False

    def get_conversational_reply(self, text: str) -> str:
        """Generates a warm, intelligent ChatGPT-quality conversational reply."""
        text_lower = text.strip().lower()

        # Specific: "Can I ask one thing", "I have a question", "May I ask"
        for pattern in self._QUESTION_PROMPT_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "Of course! Please go ahead and ask me anything. 😊\n\n"
                    "Whether it's about your crops, leaf diseases, fertilizers, plant symptoms, or how to use GreenLensAI — I'm ready to help you!"
                )

        # Help request ("I need a help", "help me")
        for pattern in self._HELP_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "I'm here to help you! 🌾 Tell me what's going on with your crop.\n\n"
                    "Here are 3 ways we can solve your crop issue right now:\n"
                    "1. 📸 **Upload a Photo**: Click the attachment icon 📎 or camera to send a picture of an affected leaf. I will identify the disease instantly.\n"
                    "2. 💬 **Describe Symptoms**: Tell me what you're seeing (e.g., *'my rice leaves have brown spots'* or *'tips are drying and turning white'*).\n"
                    "3. 💊 **Ask for Treatment**: Ask about any specific disease or treatment (e.g., *'how to cure blast'* or *'best spray for sheath blight'*).\n\n"
                    "What crop problem are you currently facing?"
                )

        # Identity
        for pattern in self._IDENTITY_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "I am **GreenLensAI**, your personal AI agricultural assistant! 🌾\n\n"
                    "I specialize in:\n"
                    "• 📸 **Diagnosing crop diseases** from leaf photographs\n"
                    "• 💊 Providing **step-by-step treatment plans** (cultural, organic, and chemical)\n"
                    "• 📲 **Monitoring your crops daily** with helpful SMS recovery updates\n\n"
                    "How can I assist your farm today? Feel free to ask a question or upload a photo of your crop!"
                )

        # Capabilities
        for pattern in self._CAPABILITY_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "Here is how **GreenLensAI** can assist you on your farm: 🌿\n\n"
                    "1. **Photo Disease Detection**: Click the attachment icon 📎 or camera to upload an image of a plant leaf. I'll identify the disease with high accuracy.\n"
                    "2. **Detailed Treatment Guidance**: Get comprehensive remedies including organic solutions, safe chemical dosages, and cultural field practices.\n"
                    "3. **Daily SMS Monitoring**: When a crop issue is diagnosed, I track your progress and send daily recovery check-ins via SMS.\n"
                    "4. **Farming Advice**: Ask me any questions about rice diseases, crop management, or pest defense.\n\n"
                    "What would you like help with today?"
                )

        # Status ("How are you?")
        for pattern in self._STATUS_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "I'm doing great, thank you for asking! 😊 I'm ready and standing by to help you take care of your crops.\n\n"
                    "How are your fields doing today? If you notice any yellowing, spots, or wilted leaves, just upload a picture or describe the symptoms!"
                )

        # Courtesy ("Thank you", "Bye")
        for pattern in self._COURTESY_PATTERNS:
            if re.search(pattern, text_lower):
                if any(w in text_lower for w in ['bye', 'goodbye', 'night']):
                    return "You're very welcome! Have a great day and take good care of your crops. Feel free to return anytime you need assistance! 🌾👋"
                return "You're very welcome! Happy to assist you. Let me know whenever you have more questions about your crops or farming! 🌿"

        # If user starts with greeting AND has follow-up question prompt (e.g. "Hii, Can I ask one thing...")
        for pattern in self._QUESTION_PROMPT_PATTERNS:
            if re.search(pattern, text_lower):
                return (
                    "Hello! 😊 Yes, absolutely! Feel free to ask whatever you'd like to know. I'm here to help!"
                )

        # Default Greeting ("Hi", "Hello")
        return (
            "Hello! 👋 I am **GreenLensAI**, your AI agricultural assistant.\n\n"
            "How can I help you with your crops today? You can:\n"
            "• 📸 **Upload a photo** of any crop leaf for an instant health diagnosis\n"
            "• 💬 **Ask a question** about crop symptoms, pests, or fertilizers\n"
            "• 📋 **Track treatments** and receive daily SMS progress updates\n\n"
            "Upload an image or ask me a question to get started!"
        )

    def generate_chat_response(self, user_message_english: str, rag_context: str, language: str) -> str:
        """
        Generates a context-aware response:
        - For conversational/greeting messages: friendly conversational reply (no disease template).
        - For disease/crop queries: structured diagnosis + treatment plan.
        """
        is_conversational = self.is_conversational_message(user_message_english)

        if is_conversational:
            # Try ChatGPT if client is available
            system_prompt = (
                "You are GreenLensAI, a friendly and intelligent AI agricultural assistant created for farmers. "
                "Respond naturally, warmly, and politely like ChatGPT. "
                "Keep your reply helpful and concise. Mention that you can diagnose crop diseases from photos, "
                "provide treatment plans, and track crop health. Do NOT invent a disease diagnosis for a greeting."
            )
            response = self._chat(system_prompt, user_message_english)
            if response:
                if language and language != 'en':
                    return self.translate_message(response, language)
                return response

            # Fallback to rich conversational response
            reply = self.get_conversational_reply(user_message_english)
            if language and language != 'en':
                return self.translate_message(reply, language)
            return reply

        # Disease / agricultural query
        system_prompt = (
            "You are GreenLensAI, an expert AI agricultural scientist. "
            "Respond in a clear, professional, ChatGPT-style format with markdown sections:\n"
            "- ### 🌿 Overview & Identification\n"
            "- 🔍 Key Symptoms\n"
            "- 💊 Step-by-Step Treatment (Cultural, Organic, and Chemical options with dosages)\n"
            "- 🛡️ Prevention Tips\n"
            "- Reassure the farmer that GreenLensAI will monitor their crop daily with SMS check-ins.\n"
            "Never dump a raw single paragraph. Always use clean headings, bullet points, and spacing."
        )
        user_prompt = f"Farmer Query:\n{user_message_english}\n"
        if rag_context:
            user_prompt += f"\nExpert Reference from Agricultural Database:\n{rag_context}\n"

        response = self._chat(system_prompt, user_prompt)
        if response:
            if language and language != 'en':
                return self.translate_message(response, language)
            return response

        # Structured fallback for general crop query
        # Try to match one of the known diseases from user text
        matched_disease = None
        for d_name in self.disease_knowledge:
            if d_name.lower() in user_message_english.lower():
                matched_disease = d_name
                break

        if matched_disease:
            fallback_reply = self.format_disease_solution(matched_disease)
        else:
            clean_rag = rag_context.strip() if rag_context and len(rag_context.strip()) >= 30 else ""
            fallback_reply = (
                f"### 🌾 Agricultural Advisory: {user_message_english.title()}\n\n"
                f"**🔍 Overview:**\n"
                f"Here are the recommended management practices for your crop query.\n\n"
                f"**💊 Recommended Action Plan:**\n"
                f"{clean_rag if clean_rag else '• Inspect plant leaves closely for discoloration, lesions, or insect presence.\n• Ensure balanced soil fertilization and avoid excessive waterlogging.\n• Apply organic bio-agents like *Pseudomonas fluorescens* (10g/L) for general plant health.\n• Consult your local agricultural extension officer if symptoms worsen.'}\n\n"
                f"**🛡️ Best Practices:**\n"
                f"• Clean farming equipment between field plots.\n"
                f"• Use certified disease-free seeds.\n\n"
                f"🤝 *GreenLensAI is here to assist your crop journey each day!*"
            )

        if language and language != 'en':
            return self.translate_message(fallback_reply, language)
        return fallback_reply

    def format_disease_solution(self, disease_name: str, confidence: Optional[float] = None) -> str:
        """Formats an expert, multi-section ChatGPT-style guide for a given disease."""
        # Find closest match in disease knowledge base
        info = None
        for k, v in self.disease_knowledge.items():
            if k.lower() == disease_name.lower():
                info = v
                disease_name = k
                break

        if not info:
            # Fallback info
            info = {
                "overview": f"{disease_name} is a crop condition requiring immediate attention and proper field management.",
                "symptoms": [
                    "Visible leaf spotting, discoloration, or leaf tip drying.",
                    "Reduced photosynthetic activity and delayed plant vigor."
                ],
                "cultural": "Drain standing water if waterlogged. Remove and safely dispose of heavily infected leaves.",
                "organic": "Apply 5% Neem Seed Kernel Extract (NSKE) or *Pseudomonas fluorescens* (10g/L).",
                "chemical": "Consult local agrochemical guidelines for approved fungicides/bactericides.",
                "prevention": "Use certified resistant seeds and avoid excessive nitrogen application."
            }

        conf_str = f" (Confidence: {confidence:.1%})" if confidence else ""

        if disease_name == "Healthy Rice Leaf":
            return (
                f"### 🎉 Diagnosis: **Healthy Rice Leaf**{conf_str}\n\n"
                f"**🔍 Health Status:**\n"
                f"{info['overview']}\n\n"
                f"**🌱 Recommended Field Care:**\n"
                f"• **Water Management:** {info['cultural']}\n"
                f"• **Nutrient Care:** {info['organic']}\n"
                f"• **Monitoring:** {info['prevention']}\n\n"
                f"🌟 *Great job maintaining your field! GreenLensAI is always here whenever you want to check your crop.*"
            )

        symptoms_bullets = "\n".join([f"• {s}" for s in info['symptoms']])

        return (
            f"### 🌿 Diagnosis: **{disease_name}**{conf_str}\n\n"
            f"**🔍 Disease Overview:**\n"
            f"{info['overview']}\n\n"
            f"**⚠️ Key Symptoms:**\n"
            f"{symptoms_bullets}\n\n"
            f"**💊 Step-by-Step Treatment Plan:**\n"
            f"• **Cultural Measures:** {info['cultural']}\n"
            f"• **Organic / Bio-Control:** {info['organic']}\n"
            f"• **Chemical Control:** {info['chemical']}\n\n"
            f"**🛡️ Prevention Tips:**\n"
            f"• {info['prevention']}\n\n"
            f"🤝 *Don't worry! GreenLensAI will actively monitor your crop daily with SMS updates until it is fully healed.*"
        )

    def generate_diagnosis_chat_response(self, disease_name: str, confidence: float, rag_context: str, language: str) -> str:
        """Generates a complete, structured ChatGPT response for image prediction."""
        system_prompt = (
            "You are GreenLensAI, an expert AI agricultural scientist. "
            "A farmer has uploaded a photo of a rice leaf, and the AI model has detected the disease. "
            "Formulate a compassionate, highly structured, ChatGPT-style diagnosis response with:\n"
            "- ### 🌿 Diagnosis: [Disease Name] (Confidence: [X]%)\n"
            "- **🔍 Disease Overview:** (1-2 sentences on what it is)\n"
            "- **⚠️ Key Symptoms:** (bullet points)\n"
            "- **💊 Step-by-Step Treatment Plan:** (Cultural, Organic, and Chemical options with exact dosages)\n"
            "- **🛡️ Prevention Tips:** (bullet points)\n"
            "- A warm closing note promising daily SMS monitoring.\n"
            "If the leaf is healthy, warmly congratulate the farmer with maintenance tips.\n"
            "Format with clean markdown headers and bullet points. Never dump a single raw paragraph."
        )
        user_prompt = f"Diagnosis Result:\n- Disease Detected: {disease_name}\n- Model Confidence: {confidence:.2%}\n"
        if rag_context and len(rag_context.strip()) >= 30:
            user_prompt += f"\nAdditional Agricultural Guide Reference:\n{rag_context}\n"

        response = self._chat(system_prompt, user_prompt)
        if response:
            if language and language != 'en':
                return self.translate_message(response, language)
            return response

        # Structured expert fallback
        fallback = self.format_disease_solution(disease_name, confidence)
        if language and language != 'en':
            return self.translate_message(fallback, language)
        return fallback

    def parse_rag_solution_into_days(self, solution_text: str) -> List[str]:
        """Parses a solution string into daily treatments."""
        day_splits = re.split(r'Day\s*\d+\s*[-:]', solution_text, flags=re.IGNORECASE)
        if len(day_splits) <= 1:
            sentences = [s.strip() for s in solution_text.split('.') if len(s.strip()) > 10]
            return sentences[:5] if sentences else [solution_text]
            
        days = [split.strip() for split in day_splits if split.strip()]
        return days

    def generate_daily_sms(self, day_number: int, disease_name: str, language: str = 'en', feedback_code: Optional[int] = None) -> str:
        """
        Generates the exact daily SMS as specified:
        Day 1 — Disease detection:
            "Your rice crop may show signs of {disease_name} disease. Follow the recommended treatment instructions provided by GreenLensAI. We will check your crop progress tomorrow."

        Day 2 — Follow-up and monitoring:
            "GreenLensAI: Have you applied the recommended treatment for rice {disease_name} disease? Reply 1 if completed, 2 if not completed, or 3 if symptoms have increased. Your response will help us guide your next step."

        Day 3 onward — Adaptive guidance based on farmer's feedback and progress.
        """
        if day_number == 1:
            sms_text = (
                f"Your rice crop may show signs of {disease_name} disease. "
                f"Follow the recommended treatment instructions provided by GreenLensAI. "
                f"We will check your crop progress tomorrow."
            )
        elif day_number == 2:
            sms_text = (
                f"GreenLensAI: Have you applied the recommended treatment for rice {disease_name} disease? "
                f"Reply 1 if completed, 2 if not completed, or 3 if symptoms have increased. "
                f"Your response will help us guide your next step."
            )
        else:
            # Day 3 onward adaptive guidance
            if feedback_code == 1:
                sms_text = (
                    f"Day {day_number} Update: Great job applying the treatment for {disease_name}! "
                    f"Continue regular irrigation and monitor leaf recovery. Please upload a new leaf photo if you see any changes."
                )
            elif feedback_code == 2:
                sms_text = (
                    f"Day {day_number} Reminder: Please apply the recommended treatment for {disease_name} as soon as possible "
                    f"to prevent disease spread. Check the GreenLensAI app for exact spray dosages."
                )
            elif feedback_code == 3:
                sms_text = (
                    f"Day {day_number} Alert: Symptoms have increased! Please upload a fresh leaf photo in GreenLensAI "
                    f"immediately for updated diagnosis and corrective treatment."
                )
            else:
                sms_text = (
                    f"Day {day_number} Monitoring: How is your crop doing against {disease_name}? "
                    f"Upload a new leaf photo in GreenLensAI or reply with your crop status for adaptive guidance."
                )
            
        if language and language != 'en':
            return self.translate_message(sms_text, language)
        return sms_text

    # Backwards compatibility methods
    def generate_daily_prompt(self, disease_name: str, day_number: int, treatment_step: str, language: str, is_first_day: bool = False) -> str:
        return self.generate_daily_sms(day_number=1 if is_first_day else day_number, disease_name=disease_name, language=language)

    def generate_photo_request(self, day_number: int, language: str) -> str:
        return self.generate_daily_sms(day_number=day_number, disease_name="affected crop", language=language)

agent_service = AgentService()
