import os
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import razorpay
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
from pydantic import BaseModel

from rules import evaluate_policy
from schemas import AnalyzeResponse, ExtractedDocument

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

DB_PATH = str(BASE_DIR / "procurement.db")
GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite")

app = FastAPI(title="Agentic B2B Procurement Concierge")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS procurement_requests (
                id TEXT PRIMARY KEY,
                vendor_name TEXT,
                department TEXT,
                doc_type TEXT,
                total_amount REAL,
                decision TEXT,
                status TEXT,
                payment_link_url TEXT,
                created_at TEXT
            )
            """
        )
        conn.commit()


init_db()


class AnalyzeRequest(BaseModel):
    document_text: str


class ApproveRequest(BaseModel):
    approved_by: str = "Finance Lead"


def get_gemini_client() -> genai.Client:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set in backend/.env")
    return genai.Client(api_key=api_key)


def generate_with_retry(client: genai.Client, prompt: str):
    last_error = None
    for model_name in GEMINI_MODELS:
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=ExtractedDocument,
                        temperature=0.1,
                    ),
                )
                if resp.parsed:
                    return resp
            except Exception as exc:
                last_error = exc
                err_str = str(exc)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise HTTPException(status_code=502, detail=f"Gemini extraction error: {exc}") from exc

    raise HTTPException(
        status_code=503,
        detail=f"Gemini models busy after retries ({', '.join(GEMINI_MODELS)}): {last_error}",
    )


def create_razorpay_test_link(request_id: str, vendor_name: str, amount_inr: float) -> str:
    mock_url = f"https://rzp.io/i/mock_{request_id[:8]}"
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()

    if not key_id or not key_secret:
        return mock_url

    amount_paise = max(100, int(round(float(amount_inr) * 100)))
    payload = {
        "amount": amount_paise,
        "currency": "INR",
        "accept_partial": False,
        "description": f"Procurement settlement for {vendor_name} ({request_id[:8]})",
        "reference_id": request_id[:20],
        "notify": {"sms": False, "email": False},
    }

    try:
        client = razorpay.Client(auth=(key_id, key_secret))
        link = client.payment_link.create(data=payload)
        return link.get("short_url") or link.get("id") or mock_url
    except Exception as exc:
        print(f"[Razorpay fallback] Using mock link for {request_id[:8]}: {exc}")
        return mock_url


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "gemini_configured": bool((os.getenv("GEMINI_API_KEY") or "").strip()),
        "razorpay_configured": bool(
            (os.getenv("RAZORPAY_KEY_ID") or "").strip()
            and (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
        ),
        "db_path": DB_PATH,
    }


@app.post("/analyze-document", response_model=AnalyzeResponse)
def analyze_document(req: AnalyzeRequest) -> AnalyzeResponse:
    if not req.document_text.strip():
        raise HTTPException(status_code=400, detail="document_text cannot be empty")

    client = get_gemini_client()
    prompt = (
        "Extract structured B2B quote or invoice data from the text below. "
        "If benchmark_price is not explicitly stated, estimate a realistic market benchmark unit price in INR "
        "for that B2B item/service. If po_quantity is not stated, set po_quantity equal to total line item quantity.\n\n"
        f"DOCUMENT:\n{req.document_text}"
    )

    response = generate_with_retry(client, prompt)
    extracted: ExtractedDocument = response.parsed
    policy = evaluate_policy(extracted)
    request_id = str(uuid.uuid4())
    status = "AUTO_LINK_READY" if policy.decision == "AUTO_APPROVE" else "PENDING_ACTION"

    payment_url = None
    if policy.decision == "AUTO_APPROVE":
        payment_url = create_razorpay_test_link(request_id, extracted.vendor_name, extracted.total_amount)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO procurement_requests
            (id, vendor_name, department, doc_type, total_amount, decision, status, payment_link_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                extracted.vendor_name,
                extracted.department,
                extracted.doc_type,
                extracted.total_amount,
                policy.decision,
                status,
                payment_url,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()

    return AnalyzeResponse(request_id=request_id, extracted=extracted, policy=policy)


@app.post("/approve-and-pay/{request_id}")
def approve_and_pay(request_id: str, body: ApproveRequest) -> dict:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT id, vendor_name, total_amount, status FROM procurement_requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Procurement request not found")

        _, vendor_name, total_amount, _ = row
        payment_url = create_razorpay_test_link(request_id, vendor_name, float(total_amount))
        safe_approver = body.approved_by.strip().replace(" ", "_") or "Finance_Lead"

        conn.execute(
            "UPDATE procurement_requests SET status = ?, payment_link_url = ? WHERE id = ?",
            (f"APPROVED_BY_{safe_approver}", payment_url, request_id),
        )
        conn.commit()

    return {
        "request_id": request_id,
        "status": "APPROVED_AND_PAYMENT_CREATED",
        "approved_by": body.approved_by,
        "payment_link_url": payment_url,
    }


@app.get("/requests")
def list_requests() -> list[dict]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM procurement_requests ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]