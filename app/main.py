
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError
from google.genai import errors

from app.schemas import TriageRequest, TriageResult
from app.triage import run_triage


app = FastAPI(title="AI Health Navigator", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/triage", response_model=TriageResult)
def triage(req: TriageRequest):
    try:
        return run_triage(req)

    except errors.APIError as e:
        raise HTTPException(
            status_code=502,
            detail=f"LLM provider error: {e}"
        )

    except (ValueError, ValidationError) as e:
        raise HTTPException(
            status_code=502,
            detail=f"Invalid model output: {e}"
        )
