import base64
import hashlib
import hmac
import json
import os
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from supabase import Client, create_client


class StoreError(Exception):
    """Base error raised by the auth/persistence store."""


class AuthError(StoreError):
    """Raised when authentication or token verification fails."""


class ConflictError(StoreError):
    """Raised when an account or resource already exists."""


class NotFoundError(StoreError):
    """Raised when a requested record does not exist."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_user_dict(user_obj: Any, responder_info: Optional[dict] = None) -> dict:
    metadata = getattr(user_obj, "user_metadata", None) or {}
    if isinstance(user_obj, dict):
        user_id = user_obj.get("id")
        email = user_obj.get("email", "")
        metadata = user_obj.get("user_metadata") or {}
    else:
        user_id = getattr(user_obj, "id", None)
        email = getattr(user_obj, "email", "") or ""
    return {
        "id": str(user_id),
        "email": email,
        "full_name": metadata.get("full_name") or "",
        "is_responder": bool(responder_info and responder_info.get("active", True)),
        "responder_role": responder_info.get("role") if responder_info else None,
    }


class SupabaseStore:
    """Supabase Auth + PostgreSQL persistence adapter."""

    def __init__(self, url: str, anon_key: str, service_role_key: Optional[str] = None):
        self.url = url.strip()
        self.anon_key = anon_key.strip()
        self.service_role_key = (service_role_key or "").strip() or None
        self.mode = "supabase"

    def _auth_client(self) -> Client:
        return create_client(self.url, self.anon_key)

    def _db_client(self, access_token: Optional[str] = None) -> Client:
        key = self.service_role_key or self.anon_key
        client = create_client(self.url, key)
        if not self.service_role_key and access_token:
            client.postgrest.auth(access_token)
        return client

    def _get_responder_info(self, auth_user_id: str, access_token: Optional[str] = None) -> Optional[dict]:
        try:
            client = self._db_client(access_token)
            resp = (
                client.table("responders")
                .select("id, role, active, display_name")
                .eq("auth_user_id", auth_user_id)
                .eq("active", True)
                .limit(1)
                .execute()
            )
            rows = resp.data or []
            return rows[0] if rows else None
        except Exception:
            return None

    def signup(self, email: str, password: str, full_name: str = "") -> dict:
        client = self._auth_client()
        try:
            res = client.auth.sign_up(
                {
                    "email": email.strip().lower(),
                    "password": password,
                    "options": {"data": {"full_name": full_name.strip()}},
                }
            )
        except Exception as exc:
            msg = str(exc)
            if "already registered" in msg.lower() or "already exists" in msg.lower():
                raise ConflictError("An account with this email already exists.") from exc
            raise AuthError(msg or "Could not create account.") from exc

        user = getattr(res, "user", None)
        if not user:
            raise AuthError("Could not create account.")

        identities = getattr(user, "identities", None)
        if identities is not None and len(identities) == 0:
            raise ConflictError("An account with this email already exists.")

        session = getattr(res, "session", None)
        access_token = getattr(session, "access_token", None) if session else None
        refresh_token = getattr(session, "refresh_token", None) if session else None
        responder_info = self._get_responder_info(str(user.id), access_token)

        return {
            "user": _extract_user_dict(user, responder_info),
            "access_token": access_token,
            "refresh_token": refresh_token,
            "email_confirmation_required": access_token is None,
        }

    def login(self, email: str, password: str) -> dict:
        client = self._auth_client()
        try:
            res = client.auth.sign_in_with_password(
                {"email": email.strip().lower(), "password": password}
            )
        except Exception as exc:
            raise AuthError("Invalid email or password.") from exc

        user = getattr(res, "user", None)
        session = getattr(res, "session", None)
        if not user or not session or not getattr(session, "access_token", None):
            raise AuthError("Invalid email or password.")

        access_token = session.access_token
        responder_info = self._get_responder_info(str(user.id), access_token)
        return {
            "user": _extract_user_dict(user, responder_info),
            "access_token": access_token,
            "refresh_token": getattr(session, "refresh_token", None),
        }

    def ensure_demo_user(self, email: str, password: str, full_name: str = "Demo User") -> dict:
        try:
            return self.login(email, password)
        except AuthError:
            pass

        if self.service_role_key:
            try:
                admin_client = self._db_client()
                admin_client.auth.admin.create_user(
                    {
                        "email": email.strip().lower(),
                        "password": password,
                        "email_confirm": True,
                        "user_metadata": {"full_name": full_name.strip()},
                    }
                )
            except Exception as exc:
                msg = str(exc).lower()
                if "already" not in msg and "exists" not in msg:
                    raise AuthError("Could not provision default demo account in Supabase.") from exc
            return self.login(email, password)

        signup_res = self.signup(email, password, full_name)
        if not signup_res.get("access_token"):
            raise AuthError(
                "Default demo user was created in Supabase, but email confirmation is enabled. "
                "Confirm the email or add SUPABASE_SERVICE_ROLE_KEY to .env."
            )
        return signup_res

    def get_user_from_token(self, token: str) -> dict:
        client = self._auth_client()
        try:
            res = client.auth.get_user(jwt=token)
        except Exception as exc:
            raise AuthError("Invalid or expired session token.") from exc

        user = getattr(res, "user", None)
        if not user:
            raise AuthError("Invalid or expired session token.")

        responder_info = self._get_responder_info(str(user.id), token)
        return _extract_user_dict(user, responder_info)

    def logout(self, token: str) -> None:
        return None

    def check_schema_ready(self) -> bool:
        try:
            client = self._db_client()
            client.table("wellness_checks").select("id").limit(1).execute()
            return True
        except Exception:
            return False

    def create_case(
        self,
        user_id: Optional[str],
        category: str,
        rule_version: str,
        rule_reference: Optional[str],
        message_redacted: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> dict:
        client = self._db_client(access_token)
        case_payload = {
            "user_id": user_id,
            "status": "needs_human_review",
            "support_category": category,
            "escalation_required": True,
            "rule_version": rule_version,
            "rule_reference": rule_reference,
            "message_redacted": message_redacted,
            "sop_version": "1.0",
            "synthetic": True,
        }
        try:
            res = client.table("cases").insert(case_payload).execute()
            if not res.data:
                raise StoreError("Failed to create case in Supabase.")
            case = res.data[0]

            client.table("case_events").insert(
                {
                    "case_id": case["id"],
                    "actor_id": user_id,
                    "actor_label": "system",
                    "event_type": "created",
                    "old_value": None,
                    "new_value": "needs_human_review",
                    "synthetic": True,
                }
            ).execute()
            return case
        except StoreError:
            raise
        except Exception as exc:
            raise StoreError(f"Supabase database error while creating case: {exc}") from exc

    def record_wellness_check(
        self,
        user_id: str,
        category: str,
        urgent: bool,
        rule_reference: Optional[str],
        sop_document_ids: list[str],
        assistant_response: str,
        case_id: Optional[str],
        access_token: Optional[str] = None,
    ) -> dict:
        client = self._db_client(access_token)
        payload = {
            "user_id": user_id,
            "support_category": category,
            "human_review_required": urgent,
            "rule_reference": rule_reference,
            "sop_document_ids": sop_document_ids,
            "assistant_response": assistant_response,
            "case_id": case_id,
        }
        try:
            res = client.table("wellness_checks").insert(payload).execute()
            if not res.data:
                raise StoreError("Failed to record wellness check in Supabase.")
            return res.data[0]
        except StoreError:
            raise
        except Exception as exc:
            raise StoreError(f"Supabase database error while recording check: {exc}") from exc

    def list_wellness_checks(
        self,
        user_id: str,
        access_token: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        client = self._db_client(access_token)
        try:
            res = (
                client.table("wellness_checks")
                .select("id, created_at, support_category, human_review_required, rule_reference, sop_document_ids, assistant_response, case_id")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return res.data or []
        except Exception as exc:
            raise StoreError(f"Supabase database error while loading checks: {exc}") from exc

    def list_cases(self, access_token: Optional[str] = None) -> list[dict]:
        client = self._db_client(access_token)
        try:
            res = client.table("cases").select("*").order("created_at", desc=True).execute()
            return res.data or []
        except Exception as exc:
            raise StoreError(f"Supabase database error while loading cases: {exc}") from exc

    def list_user_cases(
        self,
        user_id: str,
        access_token: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        client = self._db_client(access_token)
        try:
            res = (
                client.table("cases")
                .select("id, created_at, status, support_category, rule_reference, message_redacted, responder_reply, responded_at")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return res.data or []
        except Exception as exc:
            raise StoreError(f"Supabase database error while loading user requests: {exc}") from exc

    def reply_to_case(
        self,
        case_id: str,
        reply_text: str,
        new_status: str,
        actor_id: Optional[str],
        actor_label: str,
        access_token: Optional[str] = None,
    ) -> dict:
        client = self._db_client(access_token)
        try:
            existing = client.table("cases").select("*").eq("id", case_id).limit(1).execute()
            if not existing.data:
                raise NotFoundError("Case not found")
            case = existing.data[0]
            old_status = case["status"]
            now = _utc_now()
            updates: dict[str, Any] = {
                "responder_reply": reply_text.strip(),
                "responded_at": now,
                "status": new_status,
            }
            if not case.get("acknowledged_at"):
                updates["acknowledged_at"] = now
            if new_status == "resolved":
                updates["resolved_at"] = now

            updated = client.table("cases").update(updates).eq("id", case_id).execute()
            if not updated.data:
                raise StoreError("Failed to save responder reply")

            client.table("case_events").insert(
                {
                    "case_id": case_id,
                    "actor_id": actor_id,
                    "actor_label": actor_label,
                    "event_type": "responder_replied",
                    "old_value": old_status,
                    "new_value": new_status,
                    "synthetic": True,
                }
            ).execute()
            return updated.data[0]
        except (NotFoundError, StoreError):
            raise
        except Exception as exc:
            raise StoreError(f"Supabase database error while replying to case: {exc}") from exc

    def update_case_status(
        self,
        case_id: str,
        new_status: str,
        actor_id: Optional[str],
        actor_label: str,
        access_token: Optional[str] = None,
    ) -> dict:
        client = self._db_client(access_token)
        try:
            existing = client.table("cases").select("*").eq("id", case_id).limit(1).execute()
            if not existing.data:
                raise NotFoundError("Case not found")
            case = existing.data[0]
            old_status = case["status"]
            updates: dict[str, Any] = {"status": new_status}
            now = _utc_now()
            if new_status == "acknowledged" and not case.get("acknowledged_at"):
                updates["acknowledged_at"] = now
            if new_status == "resolved":
                updates["resolved_at"] = now

            updated = client.table("cases").update(updates).eq("id", case_id).execute()
            if not updated.data:
                raise StoreError("Failed to update case status")

            client.table("case_events").insert(
                {
                    "case_id": case_id,
                    "actor_id": actor_id,
                    "actor_label": actor_label,
                    "event_type": "status_changed",
                    "old_value": old_status,
                    "new_value": new_status,
                    "synthetic": True,
                }
            ).execute()
            return updated.data[0]
        except (NotFoundError, StoreError):
            raise
        except Exception as exc:
            raise StoreError(f"Supabase database error while updating case: {exc}") from exc

    def list_case_events(self, case_id: str, access_token: Optional[str] = None) -> list[dict]:
        client = self._db_client(access_token)
        try:
            existing = client.table("cases").select("id").eq("id", case_id).limit(1).execute()
            if not existing.data:
                raise NotFoundError("Case not found")
            res = (
                client.table("case_events")
                .select("*")
                .eq("case_id", case_id)
                .order("created_at", desc=False)
                .execute()
            )
            return res.data or []
        except NotFoundError:
            raise
        except Exception as exc:
            raise StoreError(f"Supabase database error while loading events: {exc}") from exc


class InMemoryStore:
    """Local in-memory fallback used only when Supabase env vars are not configured."""

    def __init__(self):
        self.mode = "memory_fallback"
        self.users_by_email: dict[str, dict] = {}
        self.sessions: dict[str, str] = {}
        self.cases: dict[str, dict] = {}
        self.case_events: dict[str, list[dict]] = {}
        self.wellness_checks: list[dict] = []
        self._secret = secrets.token_bytes(32)

    @staticmethod
    def _hash_password(password: str, salt_hex: Optional[str] = None) -> str:
        salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return f"{salt.hex()}:{digest.hex()}"

    @classmethod
    def _verify_password(cls, password: str, stored: str) -> bool:
        salt_hex, expected_hex = stored.split(":", 1)
        actual = cls._hash_password(password, salt_hex).split(":", 1)[1]
        return hmac.compare_digest(actual, expected_hex)

    def _issue_token(self, user_id: str) -> str:
        payload = base64.urlsafe_b64encode(json.dumps({"sub": user_id, "jti": secrets.token_hex(8)}).encode()).decode()
        sig = hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()
        token = f"local.{payload}.{sig}"
        self.sessions[token] = user_id
        return token

    def signup(self, email: str, password: str, full_name: str = "") -> dict:
        normalized = email.strip().lower()
        if normalized in self.users_by_email:
            raise ConflictError("An account with this email already exists.")
        user_id = str(uuid.uuid4())
        user = {
            "id": user_id,
            "email": normalized,
            "full_name": full_name.strip(),
            "password_hash": self._hash_password(password),
            "is_responder": False,
            "responder_role": None,
        }
        self.users_by_email[normalized] = user
        token = self._issue_token(user_id)
        return {
            "user": {
                "id": user_id,
                "email": normalized,
                "full_name": user["full_name"],
                "is_responder": False,
                "responder_role": None,
            },
            "access_token": token,
            "refresh_token": None,
            "email_confirmation_required": False,
        }

    def login(self, email: str, password: str) -> dict:
        normalized = email.strip().lower()
        user = self.users_by_email.get(normalized)
        if not user or not self._verify_password(password, user["password_hash"]):
            raise AuthError("Invalid email or password.")
        token = self._issue_token(user["id"])
        return {
            "user": {
                "id": user["id"],
                "email": user["email"],
                "full_name": user["full_name"],
                "is_responder": user["is_responder"],
                "responder_role": user["responder_role"],
            },
            "access_token": token,
            "refresh_token": None,
        }

    def ensure_demo_user(self, email: str, password: str, full_name: str = "Demo User") -> dict:
        normalized = email.strip().lower()
        if normalized not in self.users_by_email:
            return self.signup(normalized, password, full_name)
        return self.login(normalized, password)

    def get_user_from_token(self, token: str) -> dict:
        user_id = self.sessions.get(token)
        if not user_id:
            raise AuthError("Invalid or expired session token.")
        for user in self.users_by_email.values():
            if user["id"] == user_id:
                return {
                    "id": user["id"],
                    "email": user["email"],
                    "full_name": user["full_name"],
                    "is_responder": user["is_responder"],
                    "responder_role": user["responder_role"],
                }
        raise AuthError("Invalid or expired session token.")

    def logout(self, token: str) -> None:
        self.sessions.pop(token, None)

    def check_schema_ready(self) -> bool:
        return True

    def create_case(
        self,
        user_id: Optional[str],
        category: str,
        rule_version: str,
        rule_reference: Optional[str],
        message_redacted: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> dict:
        case_id = str(uuid.uuid4())
        now = _utc_now()
        case = {
            "id": case_id,
            "user_id": user_id,
            "created_at": now,
            "status": "needs_human_review",
            "support_category": category,
            "escalation_required": True,
            "rule_version": rule_version,
            "rule_reference": rule_reference,
            "message_redacted": message_redacted,
            "responder_reply": None,
            "responded_at": None,
            "sop_version": "1.0",
            "synthetic": True,
        }
        self.cases[case_id] = case
        self.case_events[case_id] = [
            {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "actor_id": user_id,
                "actor_label": "system",
                "event_type": "created",
                "old_value": None,
                "new_value": "needs_human_review",
                "created_at": now,
                "synthetic": True,
            }
        ]
        return case

    def record_wellness_check(
        self,
        user_id: str,
        category: str,
        urgent: bool,
        rule_reference: Optional[str],
        sop_document_ids: list[str],
        assistant_response: str,
        case_id: Optional[str],
        access_token: Optional[str] = None,
    ) -> dict:
        record = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "created_at": _utc_now(),
            "support_category": category,
            "human_review_required": urgent,
            "rule_reference": rule_reference,
            "sop_document_ids": sop_document_ids,
            "assistant_response": assistant_response,
            "case_id": case_id,
        }
        self.wellness_checks.append(record)
        return record

    def list_wellness_checks(
        self,
        user_id: str,
        access_token: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        matching = [item for item in self.wellness_checks if item["user_id"] == user_id]
        matching.sort(key=lambda item: item["created_at"], reverse=True)
        return matching[:limit]

    def list_cases(self, access_token: Optional[str] = None) -> list[dict]:
        return sorted(self.cases.values(), key=lambda item: item["created_at"], reverse=True)

    def list_user_cases(
        self,
        user_id: str,
        access_token: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        matching = [item for item in self.cases.values() if item.get("user_id") == user_id]
        matching.sort(key=lambda item: item["created_at"], reverse=True)
        return matching[:limit]

    def reply_to_case(
        self,
        case_id: str,
        reply_text: str,
        new_status: str,
        actor_id: Optional[str],
        actor_label: str,
        access_token: Optional[str] = None,
    ) -> dict:
        case = self.cases.get(case_id)
        if not case:
            raise NotFoundError("Case not found")
        old_status = case["status"]
        now = _utc_now()
        case["responder_reply"] = reply_text.strip()
        case["responded_at"] = now
        case["status"] = new_status
        if not case.get("acknowledged_at"):
            case["acknowledged_at"] = now
        if new_status == "resolved":
            case["resolved_at"] = now
        self.case_events.setdefault(case_id, []).append(
            {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "actor_id": actor_id,
                "actor_label": actor_label,
                "event_type": "responder_replied",
                "old_value": old_status,
                "new_value": new_status,
                "created_at": now,
                "synthetic": True,
            }
        )
        return case

    def update_case_status(
        self,
        case_id: str,
        new_status: str,
        actor_id: Optional[str],
        actor_label: str,
        access_token: Optional[str] = None,
    ) -> dict:
        case = self.cases.get(case_id)
        if not case:
            raise NotFoundError("Case not found")
        old_status = case["status"]
        now = _utc_now()
        case["status"] = new_status
        if new_status == "acknowledged" and not case.get("acknowledged_at"):
            case["acknowledged_at"] = now
        if new_status == "resolved":
            case["resolved_at"] = now
        self.case_events.setdefault(case_id, []).append(
            {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "actor_id": actor_id,
                "actor_label": actor_label,
                "event_type": "status_changed",
                "old_value": old_status,
                "new_value": new_status,
                "created_at": now,
                "synthetic": True,
            }
        )
        return case

    def list_case_events(self, case_id: str, access_token: Optional[str] = None) -> list[dict]:
        if case_id not in self.cases:
            raise NotFoundError("Case not found")
        return list(self.case_events.get(case_id, []))


def _is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return (
        not lowered
        or "your-project-ref" in lowered
        or lowered.startswith("your_supabase_")
        or lowered.startswith("replace_with_")
    )


def create_store() -> SupabaseStore | InMemoryStore:
    url = os.getenv("SUPABASE_URL", "").strip()
    anon_key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not _is_placeholder(url) and not _is_placeholder(anon_key):
        clean_service = None if _is_placeholder(service_role_key) else service_role_key
        return SupabaseStore(url=url, anon_key=anon_key, service_role_key=clean_service)
    return InMemoryStore()
