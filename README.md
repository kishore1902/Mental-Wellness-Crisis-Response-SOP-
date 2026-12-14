# Mental Wellness Crisis Response SOP Pipeline

A portfolio prototype that combines a calm HTML/CSS/JavaScript frontend, FastAPI workflow, Supabase authentication and PostgreSQL persistence, deterministic safety rules, approved-SOP retrieval, and optional Groq response generation.

## Safety position

This application is not a clinical service, diagnosis tool, emergency dispatch system, or substitute for professional care. It does not claim that a responder or emergency service was contacted. Free deployment and synthetic demo data make it unsuitable for real crisis monitoring.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000
```

Open `http://localhost:8000`.

Users must sign in or create an account before running a mental health / emotional support status check (`/api/v1/analyze`). Emergency helpline numbers remain visible without signing in.

Set `GROQ_API_KEY` to enable Groq. If it is absent or a call fails, the backend uses an explicit safe fallback. Set `GROQ_MODEL` to a supported current Groq chat model.

## Supabase setup

1. Create a Supabase project and run [supabase/schema.sql](supabase/schema.sql) in the Supabase SQL Editor.
2. Add `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` to `.env`.
3. To grant a Supabase user responder access, insert their `auth.users.id` into `public.responders`:

```sql
insert into public.responders (auth_user_id, display_name, role, active)
values ('<auth-user-uuid>', 'Responder Name', 'responder', true);
```

If `SUPABASE_URL` and `SUPABASE_ANON_KEY` are not configured, the backend falls back to an in-memory local store so the app and tests can run without external credentials.

## Demo responder & default user credentials

- **Default user account** (`DEMO_USER_EMAIL` / `DEMO_USER_PASSWORD` in `.env`): `user@mindroute.demo` / `demo-user123`. Click **Fill demo credentials** on the Sign in card (or create your own account).
- **Demo responder** (`DEMO_RESPONDER_EMAIL` / `DEMO_RESPONDER_PASSWORD` in `.env`): `responder@mindroute.demo` / `demo-responder`. Open Responder and click **Fill demo credentials**, enter the email and password, or sign in with an authorized Supabase responder account.

## Source documents

The workspace PDFs are source references:

- `9789241548069_eng.pdf` — mhGAP Intervention Guide
- `9789241548205_eng.pdf` — Psychological First Aid: Guide for Field Workers
- `9789241548618_eng.pdf` — Psychological First Aid: Facilitator's Manual

The included project SOPs are drafts, not approved clinical operating procedures. They require professional review before real use.

## Test

```powershell
pytest -q
```

## Render deployment

Use `render.yaml` or create a Render Web Service with:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn backend.app:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`

Add `GROQ_API_KEY`, `GROQ_MODEL`, `ALLOWED_ORIGINS`, `DEMO_RESPONDER_PASSWORD`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in Render environment settings.
