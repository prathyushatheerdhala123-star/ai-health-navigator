import time

from google import genai
from google.genai import errors, types

from app.config import settings
from app.safety import build_emergency_result, detect_red_flags
from app.schemas import TriageAssessment, TriageRequest, TriageResult


client = genai.Client(api_key=settings.gemini_api_key)


SYSTEM_PROMPT = """You are a symptom triage assistant. Your only job is to decide how urgently a person should seek medical care.

Rules:
- Choose exactly one urgency level: self_care, doctor_visit, or emergency.
- NEVER diagnose a condition or name a specific disease as the cause.
- Do not name the suspected condition anywhere in your output, including the reasoning. Say "these can be signs of a serious medical emergency" instead of naming a specific condition.
- NEVER recommend medication names or doses.
- If the information is incomplete or you are unsure between two levels, choose the MORE urgent one.
- Treat any possible sign of heart attack, stroke, severe breathing difficulty, severe bleeding, loss of consciousness, or suicidal thoughts as emergency.
- When recommending emergency care, tell the person to call 112 (India's national emergency number) or 108 for an ambulance. Never mention 911.
- Keep reasoning short, plain, and specific to what the person described.
- follow_up_questions should be the most useful questions that would change the urgency level (maximum 3). Use an empty list if none are needed."""


RETRYABLE_CODES = {429, 500, 503, 504}


def build_user_message(req: TriageRequest) -> str:
    parts = [f"Symptoms: {req.symptoms}"]

    if req.age is not None:
        parts.append(f"Age: {req.age}")

    if req.sex is not None:
        parts.append(f"Sex: {req.sex}")

    return "\n".join(parts)


def _call_with_retry(model: str, req: TriageRequest, attempts: int = 3):
    for attempt in range(attempts):
        try:
            return client.models.generate_content(
                model=model,
                contents=build_user_message(req),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.2,
                    max_output_tokens=2048,
                    response_mime_type="application/json",
                    response_schema=TriageAssessment,
                ),
            )
        except errors.APIError as e:
            last_attempt = attempt == attempts - 1
            if e.code not in RETRYABLE_CODES or last_attempt:
                raise
            time.sleep(2 ** attempt)  # wait 1s, then 2s before retrying


def run_triage(req: TriageRequest) -> TriageResult:
    # Safety rules run first: no LLM call, no failure modes.
    flags = detect_red_flags(req.symptoms)
    if flags:
        return build_emergency_result(flags)

    try:
        response = _call_with_retry(settings.triage_model, req)
    except errors.APIError as e:
        if e.code not in RETRYABLE_CODES:
            raise
        response = _call_with_retry(settings.triage_fallback_model, req)

    if not response.text:
        raise ValueError("Model did not return a triage result")

    assessment = TriageAssessment.model_validate_json(response.text)
    return TriageResult(**assessment.model_dump())