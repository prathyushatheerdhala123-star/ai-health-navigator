import logging

from fastapi import FastAPI, HTTPException
from google.genai import errors
from pydantic import ValidationError

from app.schemas import TriageRequest, TriageResult
from app.triage import run_triage

logger = logging.getLogger("triage")

UNAVAILABLE_MESSAGE = (
    "Our assessment service is temporarily unavailable, so we could not review your symptoms. "
    "If you have severe symptoms such as chest pain, difficulty breathing, heavy bleeding, "
    "sudden weakness, or thoughts of harming yourself, call 112 now. "
    "Otherwise, please try again in a few minutes or contact a doctor."
)

app = FastAPI(title="AI Health Navigator", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/triage", response_model=TriageResult)
def triage(req: TriageRequest):
    try:
        return run_triage(req)

    except (errors.APIError, ValueError, ValidationError):
        # Log the real error for us, show the user a safe message.
        logger.exception("Triage failed")
        raise HTTPException(status_code=503, detail=UNAVAILABLE_MESSAGE)