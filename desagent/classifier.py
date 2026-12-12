"""
FR-07: Multimodal 4-stream waste image classifier for desagent.
Validates image with Pillow, uses Gemini Vision when GEMINI_API_KEY is configured,
and provides deterministic filename/visual-cue fallback for offline testing and dev.
"""

import base64
import json
import os
import urllib.request
from PIL import Image

STREAM_GUIDES = {
    'WET': {
        'en': ('Wet / Biodegradable Waste', 'Place in green bin. Suitable for composting or biomethanation.'),
        'hi': ('गीला / जैविक कचरा', 'हरे डिब्बे में डालें। कम्पोस्टिंग या बायोमिथेनेशन के लिए उपयुक्त।'),
        'mr': ('ओला / जैविक कचरा', 'हिरव्या डब्यात टाका. कंपोस्टिंग किंवा बायोमिथेनेशनसाठी योग्य.'),
    },
    'DRY': {
        'en': ('Dry / Recyclable Waste', 'Rinse/dry if needed and place in blue bin for MRF or authorized Kabadiwala.'),
        'hi': ('सूखा / रीसायकल योग्य कचरा', 'साफ व सूखा करके नीले डिब्बे में रखें और MRF या कबाड़ीवाले को दें।'),
        'mr': ('सुका / पुनर्वापरयोग्य कचरा', 'स्वच्छ व कोरडा करून निळ्या डब्यात टाका आणि MRF किंवा भंगारवाल्याला द्या.'),
    },
    'SANITARY': {
        'en': ('Sanitary Waste', 'Wrap securely in newspaper or biodegradable pouch marked with a red dot before handover.'),
        'hi': ('सैनिटरी कचरा', 'अखबार या बायोडिग्रेडेबल थैली में सुरक्षित लपेटकर लाल निशान के साथ अलग दें।'),
        'mr': ('सॅनिटरी कचरा', 'कागदात किंवा बायोडिग्रेडेबल पिशवीत लाल खुणेसह नीट गुंडाळून वेगळा द्या.'),
    },
    'SPECIAL_CARE': {
        'en': ('Special Care / Domestic Hazardous', 'Do NOT mix with household bins. Store separately for authorized hazardous/e-waste drop-off.'),
        'hi': ('स्पेशल केयर / घरेलू खतरनाक कचरा', 'सामान्य कचरे में न मिलाएं। अधिकृत ई-कचरा या खतरनाक अपशिष्ट केंद्र को दें।'),
        'mr': ('स्पेशल केअर / घरगुती धोकादायक कचरा', 'नेहमीच्या कचऱ्यात मिसळू नका. अधिकृत ई-कचरा किंवा धोकादायक संकलन केंद्राकडे द्या.'),
    },
}

KEYWORD_STREAM_MAP = [
    ('SPECIAL_CARE', ['battery', 'bulb', 'cfl', 'medicine', 'paint', 'syringe', 'ewaste', 'charger', 'laptop', 'phone', 'chemical']),
    ('SANITARY', ['diaper', 'napkin', 'pad', 'sanitary', 'mask', 'bandage', 'tissue']),
    ('WET', ['food', 'peel', 'banana', 'vegetable', 'fruit', 'leaf', 'garden', 'organic', 'compost', 'wet', 'tea']),
    ('DRY', ['bottle', 'plastic', 'paper', 'cardboard', 'can', 'metal', 'glass', 'tin', 'carton', 'box', 'dry']),
]


def _classify_by_cues(filename: str, hint: str, img: Image.Image) -> str:
    combined = f'{filename} {hint}'.lower()
    for stream, keywords in KEYWORD_STREAM_MAP:
        if any(kw in combined for kw in keywords):
            return stream

    # Color heuristic fallback on RGB mean when no text cue is given
    rgb = img.convert('RGB').resize((32, 32))
    pixels = list(rgb.getdata())
    r_avg = sum(p[0] for p in pixels) / len(pixels)
    g_avg = sum(p[1] for p in pixels) / len(pixels)
    b_avg = sum(p[2] for p in pixels) / len(pixels)

    if g_avg > r_avg + 15 and g_avg > b_avg + 10:
        return 'WET'
    if r_avg > g_avg + 30 and r_avg > b_avg + 30:
        return 'SPECIAL_CARE'
    return 'DRY'


def _maybe_classify_with_gemini(image_bytes: bytes, mime_type: str, hint: str, lang: str) -> dict | None:
    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    if not api_key:
        return None
    b64 = base64.b64encode(image_bytes).decode('ascii')
    prompt = (
        'Classify this waste item under India SWM Rules 2026 into exactly one of: '
        'WET, DRY, SANITARY, SPECIAL_CARE. Return strict JSON with keys '
        '{"stream": "...", "item_label": "...", "disposal_instruction": "..."} '
        f'with disposal_instruction written in language code "{lang}". Hint: {hint}'
    )
    url = (
        'https://generativelanguage.googleapis.com/v1beta/models/'
        f'gemini-2.0-flash:generateContent?key={api_key}'
    )
    payload = json.dumps({
        'contents': [{
            'parts': [
                {'text': prompt},
                {'inline_data': {'mime_type': mime_type, 'data': b64}},
            ],
        }],
    }).encode('utf-8')
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            raw_text = data['candidates'][0]['content']['parts'][0]['text']
            match = json.loads(raw_text[raw_text.find('{'):raw_text.rfind('}') + 1])
            if match.get('stream') in STREAM_GUIDES:
                return match
    except Exception:
        return None
    return None


def classify_waste_image(uploaded_file, hint: str = '', lang: str = 'en') -> dict:
    if lang not in ('en', 'hi', 'mr'):
        lang = 'en'

    uploaded_file.seek(0)
    raw_bytes = uploaded_file.read()
    uploaded_file.seek(0)

    img = Image.open(uploaded_file)
    img.verify()
    uploaded_file.seek(0)
    img = Image.open(uploaded_file)

    mime_type = getattr(uploaded_file, 'content_type', '') or 'image/jpeg'
    gemini_result = _maybe_classify_with_gemini(raw_bytes, mime_type, hint, lang)
    if gemini_result:
        stream = gemini_result['stream']
        title, _ = STREAM_GUIDES[stream][lang]
        return {
            'stream': stream,
            'stream_title': title,
            'item_label': gemini_result.get('item_label', ''),
            'disposal_instruction': gemini_result.get('disposal_instruction', ''),
            'language': lang,
            'mode': 'gemini-vision',
        }

    stream = _classify_by_cues(getattr(uploaded_file, 'name', ''), hint, img)
    title, instruction = STREAM_GUIDES[stream][lang]
    return {
        'stream': stream,
        'stream_title': title,
        'item_label': hint or getattr(uploaded_file, 'name', 'Uploaded item'),
        'disposal_instruction': instruction,
        'language': lang,
        'mode': 'local-vision-classifier',
    }
