import os
import re
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from groq import Groq
from pydantic import BaseModel, Field, field_validator

from backend.knowledge_base import load_resources, load_sops
from backend.supabase_store import (
    AuthError,
    ConflictError,
    InMemoryStore,
    NotFoundError,
    StoreError,
    SupabaseStore,
    create_store,
)

load_dotenv()

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(APP_DIR, "static")
KNOWLEDGE_BASE_DIR = os.path.join(APP_DIR, "knowledge_base")

app = FastAPI(title="Mental Wellness Crisis Response SOP Pipeline")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store: SupabaseStore | InMemoryStore = create_store()
fallback_case_store = InMemoryStore()

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AnalyzeRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)


class ResponderSupportRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    reason: str = Field(default="User requested human responder support", max_length=200)


class ResponderReplyRequest(BaseModel):
    reply: str = Field(min_length=1, max_length=2000)
    status: str = Field(default="in_progress")


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=120)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class UserLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    password: str
    email: Optional[str] = None


class StatusRequest(BaseModel):
    status: str


RULE_VERSION = "safety-rules-v1"
URGENT_PATTERNS = [
    r"\b(kill myself|suicide|suicidal|end my life|hurt myself|self[- ]harm)\b",
    r"\b(kill (someone|him|her|them)|hurt (someone|him|her|them)|harm (others|someone)|violent thoughts)\b",
]
NEGATION_PATTERNS = [r"\b(no|not|never)\s+(suicidal|going to (harm|hurt|kill)|want to (die|hurt myself))"]

SOPS = [
    {
        "document_id": "SOP-001",
        "title": "Emotional Support SOP",
        "section": "Supportive communication",
        "version": "1.0",
        "keywords": ["stress", "overwhelmed", "support", "feelings", "upset", "struggling"],
        "excerpt": "Acknowledge feelings respectfully, listen without judgment, and offer only simple, non-clinical next steps with appropriate human support.",
    },
    {
        "document_id": "SOP-002",
        "title": "Crisis Escalation SOP",
        "section": "Escalation criteria",
        "version": "1.0",
        "keywords": ["self-harm", "suicide", "kill", "harm", "hurt myself", "hurt someone", "urgent", "danger"],
        "excerpt": "Explicit urgent indicators require immediate human review. The system must not claim that help or a notification was delivered unless confirmed.",
    },
    {
        "document_id": "SOP-003",
        "title": "Anxiety and Panic Distress SOP",
        "section": "Grounding and calm communication",
        "version": "1.0",
        "keywords": ["anxiety", "anxious", "panic", "panicking", "worried", "worry", "fear", "racing heart", "restless", "nervous"],
        "excerpt": "Validate anxiety without diagnosing, suggest one brief grounding or paced-breathing step, and encourage reaching out to a trusted person or healthcare professional.",
    },
    {
        "document_id": "SOP-004",
        "title": "Referral and Resource SOP",
        "section": "Verified referral resources",
        "version": "1.0",
        "keywords": ["resource", "helpline", "help", "professional", "hospital", "emergency", "counselor", "doctor"],
        "excerpt": "Use only independently verified official resources and show eligibility, availability, source, and last-verified date.",
    },
    {
        "document_id": "SOP-005",
        "title": "Depressive Mood and Low Motivation SOP",
        "section": "Support for persistent low mood",
        "version": "1.0",
        "keywords": ["sad", "depressed", "depression", "hopeless", "empty", "numb", "worthless", "unmotivated", "crying", "low mood"],
        "excerpt": "Acknowledge low mood without toxic positivity or diagnosis, suggest one low-effort manageable step, and encourage professional evaluation if low mood persists.",
    },
    {
        "document_id": "SOP-006",
        "title": "Academic, Work Stress, and Burnout SOP",
        "section": "Workload stress and recovery",
        "version": "1.0",
        "keywords": ["exam", "exams", "college", "school", "study", "assignment", "work", "job", "burnout", "exhausted", "deadline", "overworked"],
        "excerpt": "Acknowledge workload pressure, encourage focusing on one small next action with short recovery breaks, and recommend campus or workplace support.",
    },
    {
        "document_id": "SOP-007",
        "title": "Sleep Disruption and Insomnia Support SOP",
        "section": "Sleep routine guidance",
        "version": "1.0",
        "keywords": ["sleep", "insomnia", "sleepless", "nightmare", "nightmares", "tired", "fatigue", "awake", "restless night"],
        "excerpt": "Acknowledge the toll of poor sleep, offer simple non-medical sleep-hygiene habits, avoid medication advice, and suggest medical review if persistent.",
    },
    {
        "document_id": "SOP-008",
        "title": "Loneliness, Social Isolation, and Grief SOP",
        "section": "Connection and bereavement support",
        "version": "1.0",
        "keywords": ["lonely", "alone", "isolated", "disconnected", "grief", "grieving", "loss", "lost someone", "breakup", "bereavement"],
        "excerpt": "Respond warmly without rushing grief, offer low-pressure ways to connect with trusted people or peer groups, and suggest grief counseling if needed.",
    },
    {
        "document_id": "SOP-009",
        "title": "Substance Use Concerns and Coping Support SOP",
        "section": "Non-judgmental coping support",
        "version": "1.0",
        "keywords": ["alcohol", "drinking", "drink", "substance", "drug", "drugs", "craving", "cravings", "relapse", "addiction"],
        "excerpt": "Keep a blame-free tone, avoid detox instructions, advise urgent medical care for severe withdrawal, and encourage verified professional or peer support.",
    },
]

LOADED_SOPS = load_sops(KNOWLEDGE_BASE_DIR)
if LOADED_SOPS:
    SOPS = LOADED_SOPS
KB_RESOURCES = load_resources(KNOWLEDGE_BASE_DIR)


def _extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict:
    token = _extract_bearer_token(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in or create an account before checking your mental health status.")
    try:
        user = store.get_user_from_token(token)
        user["access_token"] = token
        return user
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def get_responder(
    authorization: Optional[str] = Header(default=None),
    x_demo_token: Optional[str] = Header(default=None),
) -> dict:
    bearer = _extract_bearer_token(authorization)
    if bearer:
        try:
            user = store.get_user_from_token(bearer)
        except AuthError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        if not user.get("is_responder"):
            raise HTTPException(status_code=403, detail="Responder role required")
        return {
            "id": user["id"],
            "role": user.get("responder_role") or "responder",
            "label": user.get("full_name") or user.get("email") or "responder",
            "access_token": bearer,
        }

    demo_password = os.getenv("DEMO_RESPONDER_PASSWORD", "demo-responder")
    expected = f"demo:{demo_password}"
    if x_demo_token != expected:
        raise HTTPException(status_code=401, detail="Responder authentication required")
    return {"id": None, "role": "responder", "label": "demo-responder", "access_token": None}


def classify(message: str) -> str:
    text = message.lower()
    if any(word in text for word in ["alcohol", "drinking", "substance", "drug", "drugs", "craving", "relapse", "addiction"]):
        return "substance_use_concern"
    if any(word in text for word in ["exam", "college", "school", "study", "assignment"]):
        return "academic_stress"
    if any(word in text for word in ["burnout", "work", "job", "deadline", "overworked"]):
        return "work_stress_and_burnout"
    if any(word in text for word in ["sleep", "insomnia", "sleepless", "nightmare", "nightmares", "fatigue"]):
        return "sleep_distress"
    if any(word in text for word in ["depressed", "depression", "hopeless", "worthless", "empty", "numb", "sad", "unmotivated"]):
        return "depressive_mood"
    if any(word in text for word in ["lonely", "alone", "isolated", "disconnected", "grief", "grieving", "bereavement"]):
        return "loneliness_and_grief"
    if any(word in text for word in ["anxious", "anxiety", "panic", "panicking", "worried", "worry", "fear", "nervous"]):
        return "anxiety_related_distress"
    if any(word in text for word in ["help", "support", "talk"]):
        return "support_request"
    return "general_emotional_distress"


def safety_check(message: str):
    text = message.lower()
    for negation in NEGATION_PATTERNS:
        if re.search(negation, text):
            return False, None
    for pattern in URGENT_PATTERNS:
        if re.search(pattern, text):
            return True, "CR-1 explicit self-harm or harm-to-others indicator"
    return False, None


def retrieve_sops(message: str):
    text = message.lower()
    scored = []
    for sop in SOPS:
        score = sum(1 for keyword in sop["keywords"] if keyword in text)
        if score:
            scored.append((score, sop))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:3]] if scored else [SOPS[0]]


def groq_response(message: str, category: str, urgent: bool, sources):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Groq API key is not configured")

    context = "\n".join(
        f"{source['document_id']} {source['title']} - {source['section']}: {source['excerpt']}"
        for source in sources
    )
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    prompt = (
        "You are a non-clinical emotional support assistant in a portfolio prototype. "
        "Do not diagnose, predict safety, or claim emergency help was contacted. "
        "If urgent human review is required, calmly encourage immediate contact with local emergency services "
        "or a trusted person. Use only the provided SOP context and stay concise.\n\n"
        f"Deterministic escalation state: {'required' if urgent else 'not triggered'}\n"
        f"Broad category: {category}\nSOP context:\n{context}\n\n"
        f"User message: {message}"
    )
    client = Groq(api_key=api_key)
    completion = client.chat.completions.create(
        model=model,
        temperature=0.3,
        max_tokens=260,
        messages=[
            {"role": "system", "content": "Return plain text only. Keep the response empathetic and no longer than 160 words."},
            {"role": "user", "content": prompt},
        ],
    )
    return completion.choices[0].message.content.strip()


def fallback_response(category: str, urgent: bool):
    if urgent:
        return (
            "Thank you for telling me. Because this message suggests possible immediate harm, "
            "please contact local emergency services or a qualified crisis professional now. "
            "If safe, reach out to a trusted person and stay with them or in a shared public place. "
            "This prototype is not an emergency service and does not send alerts."
        )
    if category == "academic_stress":
        return "It sounds like academic demands may feel overwhelming. Consider taking one small step, prioritizing the next task, and reaching out to someone you trust or a qualified campus support resource."
    if category == "work_stress_and_burnout":
        return "Ongoing work pressure and exhaustion can take a real toll. Try pausing for a brief break, focusing on just one manageable priority next, and speaking with someone you trust or an employee support service."
    if category == "anxiety_related_distress":
        return "It makes sense that worry or panic may feel difficult to manage. Try a short grounding exercise, slow your breathing comfortably, and contact a trusted person or qualified support service for more help."
    if category == "depressive_mood":
        return "Carrying heavy sadness or low energy can feel exhausting. Be gentle with yourself, consider one small manageable step today, and reach out to a trusted person or qualified mental-health professional for support."
    if category == "sleep_distress":
        return "Ongoing sleep disruption affects both energy and mood. Consider stepping away from screens before bed, keeping a steady wake time, and talking with a healthcare professional if sleep trouble continues."
    if category == "substance_use_concern":
        return "Thank you for sharing honestly without judgment. If you are worried about cravings, drinking, or substance use, consider reaching out to a trusted person, a healthcare provider, or a verified support helpline."
    if category in {"loneliness", "loneliness_and_grief"}:
        return "Feeling disconnected or carrying grief can be deeply painful. Consider sending a simple message to someone you trust and identifying one gentle, low-pressure way to connect or seek support today."
    return "Thank you for sharing this. It may help to pause, identify one immediate need, and speak with someone you trust or a qualified support professional."


@app.get("/health")
def health():
    schema_ready = store.check_schema_ready()
    return {
        "status": "ok",
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        "supabase_configured": isinstance(store, SupabaseStore),
        "supabase_schema_ready": schema_ready,
        "storage_mode": store.mode,
        "knowledge_base_connected": bool(LOADED_SOPS),
        "sop_count": len(SOPS),
    }


@app.post("/api/v1/auth/signup")
def signup(payload: SignupRequest):
    try:
        return store.signup(email=payload.email, password=payload.password, full_name=payload.full_name)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except AuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/v1/auth/demo-info")
def user_demo_info():
    demo_email = os.getenv("DEMO_USER_EMAIL", "user@mindroute.demo").strip().lower()
    demo_password = os.getenv("DEMO_USER_PASSWORD", "demo-user123")
    uses_default_password = demo_password == "demo-user123"
    return {
        "demo_enabled": bool(demo_email and demo_password),
        "demo_email": demo_email,
        "demo_password_hint": "demo-user123" if uses_default_password else None,
    }


@app.post("/api/v1/auth/login")
def login(payload: UserLoginRequest):
    demo_email = os.getenv("DEMO_USER_EMAIL", "user@mindroute.demo").strip().lower()
    demo_password = os.getenv("DEMO_USER_PASSWORD", "demo-user123")
    demo_name = os.getenv("DEMO_USER_NAME", "Demo User").strip() or "Demo User"
    try:
        if demo_email and demo_password and payload.email == demo_email and payload.password == demo_password:
            return store.ensure_demo_user(email=demo_email, password=demo_password, full_name=demo_name)
        return store.login(email=payload.email, password=payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/v1/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)):
    token = _extract_bearer_token(authorization)
    if token:
        store.logout(token)
    return {"status": "signed_out"}


@app.get("/api/v1/auth/me")
def me(current_user: dict = Depends(get_current_user)):
    return {
        "user": {
            "id": current_user["id"],
            "email": current_user["email"],
            "full_name": current_user.get("full_name", ""),
            "is_responder": current_user.get("is_responder", False),
            "responder_role": current_user.get("responder_role"),
        }
    }


@app.post("/api/v1/analyze")
def analyze(payload: AnalyzeRequest, current_user: dict = Depends(get_current_user)):
    category = classify(payload.message)
    urgent, rule_reference = safety_check(payload.message)
    sources = retrieve_sops(payload.message)
    access_token = current_user.get("access_token")

    case = None
    storage_fallback_used = False
    if urgent:
        try:
            case = store.create_case(
                user_id=current_user["id"],
                category=category,
                rule_version=RULE_VERSION,
                rule_reference=rule_reference,
                access_token=access_token,
            )
        except StoreError:
            storage_fallback_used = True
            case = fallback_case_store.create_case(
                user_id=current_user["id"],
                category=category,
                rule_version=RULE_VERSION,
                rule_reference=rule_reference,
                message_redacted=payload.message.strip(),
            )

    used_fallback = False
    try:
        message = groq_response(payload.message, category, urgent, sources)
    except Exception:
        used_fallback = True
        message = fallback_response(category, urgent)

    check = None
    try:
        check = store.record_wellness_check(
            user_id=current_user["id"],
            category=category,
            urgent=urgent,
            rule_reference=rule_reference,
            sop_document_ids=[s["document_id"] for s in sources],
            assistant_response=message,
            case_id=case["id"] if case else None,
            access_token=access_token,
        )
    except StoreError:
        storage_fallback_used = True
        check = fallback_case_store.record_wellness_check(
            user_id=current_user["id"],
            category=category,
            urgent=urgent,
            rule_reference=rule_reference,
            sop_document_ids=[s["document_id"] for s in sources],
            assistant_response=message,
            case_id=case["id"] if case else None,
        )

    return {
        "message": message,
        "support_category": category,
        "sop_sources": [
            {"document_id": s["document_id"], "title": s["title"], "section": s["section"], "version": s["version"]}
            for s in sources
        ],
        "human_review_required": urgent,
        "used_fallback": used_fallback,
        "resource_ids": ["india-emergency-112", "tele-manas-14416"] if urgent else [],
        "case_id": case["id"] if case else None,
        "check_id": check["id"] if check else None,
        "rule_reference": rule_reference,
        "storage_mode": "memory_fallback" if storage_fallback_used else store.mode,
    }


@app.post("/api/v1/support/request-responder")
def request_responder_support(payload: ResponderSupportRequest, current_user: dict = Depends(get_current_user)):
    category = classify(payload.message)
    urgent, rule_reference = safety_check(payload.message)
    rule_ref = rule_reference or payload.reason
    access_token = current_user.get("access_token")

    try:
        case = store.create_case(
            user_id=current_user["id"],
            category=category,
            rule_version=RULE_VERSION,
            rule_reference=rule_ref,
            message_redacted=payload.message.strip(),
            access_token=access_token,
        )
    except StoreError:
        case = fallback_case_store.create_case(
            user_id=current_user["id"],
            category=category,
            rule_version=RULE_VERSION,
            rule_reference=rule_ref,
            message_redacted=payload.message.strip(),
        )

    return {
        "case": case,
        "human_review_required": urgent,
        "message": "Your message has been sent to the responder dashboard. A responder can review and reply here.",
    }


@app.get("/api/v1/support/requests")
def list_user_requests(current_user: dict = Depends(get_current_user)):
    try:
        requests = store.list_user_cases(
            user_id=current_user["id"],
            access_token=current_user.get("access_token"),
            limit=10,
        )
        fallback_items = fallback_case_store.list_user_cases(user_id=current_user["id"], limit=10)
        return {"requests": requests + fallback_items}
    except StoreError:
        return {"requests": fallback_case_store.list_user_cases(user_id=current_user["id"], limit=10)}


@app.get("/api/v1/checks")
def list_user_checks(current_user: dict = Depends(get_current_user)):
    try:
        checks = store.list_wellness_checks(
            user_id=current_user["id"],
            access_token=current_user.get("access_token"),
            limit=10,
        )
        fallback_checks = fallback_case_store.list_wellness_checks(user_id=current_user["id"], limit=10)
        return {"checks": checks + fallback_checks}
    except StoreError:
        return {"checks": fallback_case_store.list_wellness_checks(user_id=current_user["id"], limit=10)}


@app.get("/api/v1/responder/demo-info")
def responder_demo_info():
    demo_email = os.getenv("DEMO_RESPONDER_EMAIL", "responder@mindroute.demo").strip()
    demo_password = os.getenv("DEMO_RESPONDER_PASSWORD", "demo-responder")
    uses_default_password = demo_password == "demo-responder"
    return {
        "demo_enabled": True,
        "demo_email": demo_email,
        "demo_password_hint": "demo-responder" if uses_default_password else None,
    }


@app.post("/api/v1/responder/login")
def responder_login(payload: LoginRequest):
    demo_email = os.getenv("DEMO_RESPONDER_EMAIL", "responder@mindroute.demo").strip().lower()
    demo_password = os.getenv("DEMO_RESPONDER_PASSWORD", "demo-responder")
    submitted_email = (payload.email or "").strip().lower()

    if not submitted_email or (submitted_email == demo_email and payload.password == demo_password):
        if payload.password != demo_password:
            raise HTTPException(status_code=401, detail="Invalid demo credentials")
        return {"token": f"demo:{demo_password}", "auth_type": "demo", "role": "responder", "name": "Demo Responder"}

    try:
        result = store.login(email=submitted_email, password=payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail="Invalid responder credentials") from exc
    if not result["user"].get("is_responder"):
        raise HTTPException(status_code=403, detail="This account does not have responder access")
    return {
        "token": result["access_token"],
        "auth_type": "bearer",
        "role": result["user"].get("responder_role") or "responder",
        "name": result["user"].get("full_name") or result["user"]["email"],
    }


@app.get("/api/v1/cases")
def list_cases(responder=Depends(get_responder)):
    try:
        primary_cases = store.list_cases(access_token=responder.get("access_token"))
        fallback_cases = fallback_case_store.list_cases()
        return {"cases": primary_cases + fallback_cases}
    except StoreError:
        return {"cases": fallback_case_store.list_cases()}


@app.patch("/api/v1/cases/{case_id}/status")
def update_case_status(case_id: str, payload: StatusRequest, responder=Depends(get_responder)):
    allowed = {"acknowledged", "in_progress", "resolved", "unable_to_contact", "referred_to_external_support"}
    if payload.status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid status")
    if case_id in fallback_case_store.cases:
        return fallback_case_store.update_case_status(
            case_id=case_id,
            new_status=payload.status,
            actor_id=responder.get("id"),
            actor_label=responder.get("label") or "responder",
        )
    try:
        return store.update_case_status(
            case_id=case_id,
            new_status=payload.status,
            actor_id=responder.get("id"),
            actor_label=responder.get("label") or "responder",
            access_token=responder.get("access_token"),
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StoreError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/v1/cases/{case_id}/reply")
def reply_to_case(case_id: str, payload: ResponderReplyRequest, responder=Depends(get_responder)):
    allowed = {"acknowledged", "in_progress", "resolved", "unable_to_contact", "referred_to_external_support"}
    if payload.status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid status")
    if case_id in fallback_case_store.cases:
        return fallback_case_store.reply_to_case(
            case_id=case_id,
            reply_text=payload.reply,
            new_status=payload.status,
            actor_id=responder.get("id"),
            actor_label=responder.get("label") or "responder",
        )
    try:
        return store.reply_to_case(
            case_id=case_id,
            reply_text=payload.reply,
            new_status=payload.status,
            actor_id=responder.get("id"),
            actor_label=responder.get("label") or "responder",
            access_token=responder.get("access_token"),
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StoreError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/v1/cases/{case_id}/events")
def case_events(case_id: str, responder=Depends(get_responder)):
    if case_id in fallback_case_store.cases:
        return {"events": fallback_case_store.list_case_events(case_id=case_id)}
    try:
        return {"events": store.list_case_events(case_id=case_id, access_token=responder.get("access_token"))}
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StoreError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/v1/resources")
def resources():
    if KB_RESOURCES:
        return {"resources": KB_RESOURCES}
    return {
        "resources": [
            {
                "id": "india-emergency-112",
                "name": "India Emergency Services",
                "phone": "112",
                "availability": "National emergency number; availability and coverage vary",
                "source": "Government of India emergency services information",
                "last_verified": "Verification required before release",
            },
            {
                "id": "tele-manas-14416",
                "name": "Tele-MANAS",
                "phone": "14416",
                "availability": "Mental health tele-support; verify current hours and language coverage",
                "source": "Official Tele-MANAS service information",
                "last_verified": "Verification required before release",
            },
        ]
    }


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))
