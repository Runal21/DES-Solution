"""
FR-08: Multilingual RAG knowledge base for India SWM Rules 2026, Plastic EPR, and E-Waste.
Supports English (en), Hindi (hi), and Marathi (mr) with optional Gemini API augmentation.
"""

import json
import os
import re
import urllib.request

KNOWLEDGE_CHUNKS = [
    {
        'id': 'swm-2026-4streams',
        'keywords': [
            '4 stream', 'four stream', 'segregation', 'wet', 'dry', 'sanitary', 'special care',
            'swm rules 2026', 'separate', 'bin', 'colour', 'color', 'गीला', 'सूखा', 'सैनिटरी',
            'ओला', 'सुका', 'सॅनिटरी', 'वर्गीकरण', 'कचरा',
        ],
        'en': (
            'Under India SWM Rules 2026 (effective April 1, 2026), all waste generators must segregate '
            'waste at source into 4 streams: (1) Wet/Biodegradable (food, garden waste), '
            '(2) Dry/Recyclable (paper, clean plastic, metal, glass), '
            '(3) Sanitary Waste (diapers, sanitary napkins—securely wrapped in biodegradable/marked pouches), and '
            '(4) Special Care / Domestic Hazardous (expired medicines, paint cans, batteries, CFLs, sharps).'
        ),
        'hi': (
            'भारत के ठोस अपशिष्ट प्रबंधन (SWM) नियम 2026 (1 अप्रैल 2026 से प्रभावी) के अनुसार, सभी कचरा '
            'उत्पादकों को स्रोत पर 4 श्रेणियों में कचरा अलग करना अनिवार्य है: (1) गीला कचरा (भोजन, बगीचे का कचरा), '
            '(2) सूखा कचरा (कागज, साफ प्लास्टिक, धातु, कांच), (3) सैनिटरी कचरा (डायपर, सैनिटरी पैड—सुरक्षित रूप से '
            'लपेटकर अलग दें), और (4) स्पेशल केयर / घरेलू खतरनाक कचरा (बैटरी, पेंट, एक्सपायर्ड दवाएं, सीएफएल)।'
        ),
        'mr': (
            'भारताच्या घनकचरा व्यवस्थापन (SWM) नियम 2026 (1 एप्रिल 2026 पासून लागू) नुसार, प्रत्येक कचरा '
            'निर्मात्याने कचरा स्त्रोतावरच 4 भागांत वेगळा करणे बंधनकारक आहे: (1) ओला कचरा (अन्न, बागेचा कचरा), '
            '(2) सुका कचरा (कागद, स्वच्छ प्लास्टिक, धातू, काच), (3) सॅनिटरी कचरा (डायपर, सॅनिटरी पॅड—नीट गुंडाळून), '
            'आणि (4) स्पेशल केअर / घरगुती धोकादायक कचरा (बॅटरी, पेंट, कालबाह्य औषधे, बल्ब).'
        ),
    },
    {
        'id': 'swm-2026-bwg-ebwgr',
        'keywords': [
            'bwg', 'bulk waste generator', 'ebwgr', 'society', 'housing', 'hotel', 'hospital',
            'composting', 'biomethanation', 'threshold', 'area', 'water', '100 kg', '20000',
            'बल्क वेस्ट', 'कम्पोस्टिंग', 'बृहद', 'सोसायटी', 'मोठे कचरा',
        ],
        'en': (
            'Bulk Waste Generators (BWGs) such as large housing societies, hotels, malls, hospitals, and '
            'institutions (meeting built-up area >= 20,000 sqm, water >= 40,000 L/day, or waste >= 100 kg/day) '
            'must register with the ULB, process wet waste on-site via composting/biomethanation or through '
            'authorized processors, maintain digital handover manifests, and fulfill Extended Bulk Waste Generator '
            'Responsibility (EBWGR) compliance reporting.'
        ),
        'hi': (
            'बल्क वेस्ट जनरेटर (BWG) जैसे बड़ी हाउसिंग सोसायटी, होटल, मॉल, अस्पताल और संस्थान (20,000 वर्ग मीटर '
            'क्षेत्रफल, 40,000 लीटर/दिन पानी या 100 किग्रा/दिन कचरा) को नगर निकाय में पंजीकरण कराना, गीले कचरे का '
            'ऑन-साइट कम्पोस्टिंग/बायोमिथेनेशन करना, डिजिटल पिकअप मैनिफेस्ट रखना और EBWGR अनुपालन पूरा करना आवश्यक है।'
        ),
        'mr': (
            'बल्क वेस्ट जनरेटर (BWG) म्हणजेच मोठ्या हाऊसिंग सोसायट्या, हॉटेल्स, मॉल्स, रुग्णालये आणि संस्था '
            '(20,000 चौ.मी. क्षेत्रफळ, 40,000 लिटर/दिवस पाणी किंवा 100 किलो/दिवस कचरा) यांनी महापालिकेकडे नोंदणी '
            'करणे, ओल्या कचऱ्यावर जागेवरच कंपोस्टिंग/बायोमिथेनेशन करणे, डिजिटल मॅनिफेस्ट ठेवणे आणि EBWGR नियम पाळणे बंधनकारक आहे.'
        ),
    },
    {
        'id': 'plastic-epr',
        'keywords': [
            'plastic', 'epr', 'extended producer', 'mlp', 'packaging', 'single use', 'recycler',
            'प्लास्टिक', 'ईपीआर', 'रीसाइक्लिंग', 'पुनर्चक्रण',
        ],
        'en': (
            'Under India Plastic Waste Management & EPR Guidelines, producers, importers, and brand owners (PIBOs) '
            'must meet annual plastic packaging recycling and end-of-life targets through CPCB-registered Plastic '
            'Waste Processors (PWPs). Clean dry plastic should enter the Dry stream for MRF recovery; banned single-use '
            'plastic items must not be distributed.'
        ),
        'hi': (
            'भारत के प्लास्टिक अपशिष्ट प्रबंधन और EPR दिशानिर्देशों के तहत उत्पादकों, आयातकों और ब्रांड मालिकों (PIBOs) '
            'को CPCB पंजीकृत रीसाइक्लर्स के माध्यम से वार्षिक रीसाइक्लिंग लक्ष्य पूरा करना होता है। साफ सूखा प्लास्टिक '
            'सूखे कचरे में दें ताकि MRF द्वारा उसकी रिकवरी हो सके।'
        ),
        'mr': (
            'भारताच्या प्लास्टिक कचरा व्यवस्थापन आणि EPR मार्गदर्शक तत्वांनुसार उत्पादक, आयातदार आणि ब्रँड मालक (PIBOs) '
            'यांनी CPCB नोंदणीकृत रिसायकलर्समार्फत वार्षिक रिसायकलिंग उद्दिष्ट पूर्ण करणे आवश्यक आहे. स्वच्छ सुके प्लास्टिक '
            'सुक्या कचऱ्यात द्यावे.'
        ),
    },
    {
        'id': 'ewaste-rules',
        'keywords': [
            'ewaste', 'e-waste', 'electronic', 'battery', 'laptop', 'phone', 'charger', 'pcb', 'cfl',
            'ई-कचरा', 'बैटरी', 'इलेक्ट्रॉनिक', 'ई-वेस्ट',
        ],
        'en': (
            'Under E-Waste (Management) Rules, discarded electronics, batteries, chargers, circuit boards, and CFLs '
            'must NEVER go into regular wet or municipal bins. Hand them over only to authorized E-Waste collection '
            'centers, dismantlers, or recyclers (or place domestic batteries/bulbs in the Special Care stream).'
        ),
        'hi': (
            'ई-कचरा (प्रबंधन) नियम के अनुसार खराब इलेक्ट्रॉनिक्स, बैटरी, चार्जर और सीएफएल को कभी भी सामान्य कचरे में न फेंकें। '
            'इन्हें केवल अधिकृत ई-कचरा संग्रह केंद्र या रीसाइक्लर को सौंपें (या घरेलू बैटरी/बल्ब को स्पेशल केयर स्ट्रीम में रखें)।'
        ),
        'mr': (
            'ई-कचरा (व्यवस्थापन) नियमांनुसार खराब इलेक्ट्रॉनिक वस्तू, बॅटरी, चार्जर आणि CFL कधीही नेहमीच्या कचऱ्यात टाकू नका. '
            'ते फक्त अधिकृत ई-कचरा संकलन केंद्र किंवा रिसायकलरकडे द्या (किंवा घरगुती बॅटरी/बल्ब स्पेशल केअर भागात ठेवा).'
        ),
    },
]

MARATHI_HINTS = {'आहे', 'आहेत', 'कसे', 'कसा', 'कशी', 'नाही', 'करावे', 'ओला', 'सुका', 'माहिती', 'काय', 'आणि', 'वेगळा'}
HINDI_HINTS = {'क्या', 'कैसे', 'है', 'हैं', 'नहीं', 'गीला', 'सूखा', 'बताइए', 'करें', 'और', 'अलग'}


def detect_language(text: str, explicit_lang: str | None = None) -> str:
    if explicit_lang in ('en', 'hi', 'mr'):
        return explicit_lang
    lower = text.strip()
    tokens = set(re.findall(r'[\w\u0900-\u097F]+', lower))
    mr_score = len(tokens & MARATHI_HINTS) + (2 if any(ch in lower for ch in ('ळ', 'ऱ')) else 0)
    hi_score = len(tokens & HINDI_HINTS)
    if mr_score > hi_score:
        return 'mr'
    if hi_score > 0 or re.search(r'[\u0900-\u097F]', lower):
        return 'hi'
    return 'en'


def retrieve_relevant_chunks(query: str, top_k: int = 2) -> list[dict]:
    q_lower = query.lower()
    scored = []
    for chunk in KNOWLEDGE_CHUNKS:
        score = sum(1 for kw in chunk['keywords'] if kw in q_lower)
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def _maybe_call_gemini(query: str, lang: str, context_texts: list[str]) -> str | None:
    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    if not api_key:
        return None
    lang_name = {'en': 'English', 'hi': 'Hindi', 'mr': 'Marathi'}[lang]
    prompt = (
        f'You are DES Agent, an India Solid Waste Management assistant. Answer concisely in {lang_name} '
        f'using only the regulatory context below when applicable.\n\n'
        f'Context:\n' + '\n'.join(context_texts) + f'\n\nUser Question: {query}'
    )
    url = (
        'https://generativelanguage.googleapis.com/v1beta/models/'
        f'gemini-2.0-flash:generateContent?key={api_key}'
    )
    payload = json.dumps({'contents': [{'parts': [{'text': prompt}]}]}).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            return data['candidates'][0]['content']['parts'][0]['text'].strip()
    except Exception:
        return None


def answer_waste_query(query: str, explicit_lang: str | None = None) -> dict:
    lang = detect_language(query, explicit_lang)
    chunks = retrieve_relevant_chunks(query, top_k=2)

    if not chunks:
        chunks = [KNOWLEDGE_CHUNKS[0]]

    context_texts = [c[lang] for c in chunks]
    gemini_answer = _maybe_call_gemini(query, lang, context_texts)
    answer = gemini_answer or '\n\n'.join(context_texts)

    return {
        'language': lang,
        'answer': answer,
        'sources': [c['id'] for c in chunks],
        'mode': 'gemini-rag' if gemini_answer else 'local-rag',
    }
