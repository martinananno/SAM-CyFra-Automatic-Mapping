import json
import os
import urllib.error
import urllib.request

OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434/api/generate')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen2.5:14b')
OLLAMA_TEMPERATURE = float(os.getenv('OLLAMA_TEMPERATURE', '0.0'))
MAX_GENERATED_TOKENS = 2048
REQUEST_TIMEOUT_SECONDS = 1800
MIN_MOTIVATION_CHARS = 15
MAX_MOTIVATION_WORDS = 30

def propose_mappings(subcategory_name, subcategory_description, candidates):
    """Return validated proposals: code, original description, motivation."""
    if not candidates:
        return []
    reference = {item['Control_Code']: item for item in candidates}
    compact = [
        {'code': c['Control_Code'], 'description': c['Control_Description']}
        for c in candidates
    ]
    prompt = f"""You are an expert cybersecurity auditor. Assess the semantic correspondence
between one FNCS-DP subcategory and ONLY the candidate controls listed below.
Select controls with direct correspondence or substantial partial coverage.
Exclude controls with only generic or indirect relationships.
Do not invent controls or requirements not supported by their descriptions.

Return EXCLUSIVELY a JSON object with a 'mappings' key containing a list of
objects with 'code' and 'motivation' keys.
For EACH selected control, write a grammatically correct, natural English
motivation of no more than 30 words. Use a complete sentence explaining HOW
that specific control contributes to the FNCS-DP subcategory.
LANGUAGE REQUIREMENT:
The "motivation" field MUST be written entirely in English.
Even if the subcategory or control descriptions are in Italian, respond in English.
Never translate control codes or identifiers.
Do not merely restate the control title, use telegraphic phrases, or add
unsupported claims. Keep the motivations precise and specific.
Do not select extra controls merely to increase the number of mappings.
If there are no suitable controls, return {{"mappings":[]}}.

FNCS-DP SUBCATEGORY: {subcategory_name}
DESCRIPTION: {subcategory_description}
CANDIDATE CONTROLS (JSON):
{json.dumps(compact, ensure_ascii=False)}
"""
    payload = {
        'model': OLLAMA_MODEL,
        'prompt': prompt,
        'stream': False,
        'format': 'json',
        'options': {'temperature': OLLAMA_TEMPERATURE, 'num_predict': MAX_GENERATED_TOKENS},
    }
    request = urllib.request.Request(
        OLLAMA_URL, data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST',
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            envelope = json.loads(response.read().decode('utf-8'))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f'Unable to contact Ollama: {exc}') from exc
    try:
        raw = envelope['response']
        parsed = json.loads(raw)
        mappings = parsed['mappings']
        if not isinstance(mappings, list):
            raise ValueError('mappings is not a list')
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError('Ollama did not return the expected mapping JSON format.') from exc

    output = []
    seen = set()
    for item in mappings:
        if not isinstance(item, dict):
            continue
        code = str(item.get('code') or '').strip()
        motivation = ' '.join(str(item.get('motivation') or '').split())
        if code not in reference or code in seen or len(motivation) < MIN_MOTIVATION_CHARS:
            continue
        if len(motivation.split()) > MAX_MOTIVATION_WORDS:
            motivation = ' '.join(motivation.split()[:MAX_MOTIVATION_WORDS])
        seen.add(code)
        output.append({
            'Control_Code': code,
            'Control_Description': reference[code]['Control_Description'],
            'Motivation': motivation,
        })
    return output
