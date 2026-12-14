# Mental Wellness Crisis Response SOP Pipeline

## Project Specification and Implementation Guide

**Document purpose:** This file is the single source of truth for
planning, building, testing, deploying, and maintaining the project. A
developer or AI assistant reading it should understand the project
goals, architecture, technology choices, requirements, safety
boundaries, data model, user interface expectations, and implementation
sequence.

**Project status:** Planning / initial implementation\
**Target:** Portfolio-grade prototype using synthetic data\
**Primary deployment:** Streamlit Community Cloud + Render + Supabase\
**LLM provider:** Groq API\
**Primary language:** Python

------------------------------------------------------------------------

# 1. Project Summary

The **Mental Wellness Crisis Response SOP Pipeline** is an AI-assisted
application that accepts a user's mental-wellness message, identifies
broad support needs, retrieves relevant information from an approved
Standard Operating Procedure (SOP) knowledge base, and provides a
supportive, grounded response.

The system also provides a restricted responder dashboard where
authorized staff can review cases that require human attention and
record their handling status.

The application is intended as a **portfolio and research prototype**,
not a clinical service, diagnostic tool, emergency dispatch service, or
substitute for a qualified mental-health professional.

## 1.1 Problem statement

People experiencing emotional distress may not know what support options
are available or what steps to take next. Support organizations also
need consistent, documented procedures for handling incoming messages.

This project demonstrates how NLP, retrieval-augmented generation (RAG),
deterministic workflow rules, and human review can be combined into one
application.

## 1.2 Main objectives

1.  Accept text messages through a clear, accessible user interface.
2.  Categorize broad support topics such as academic stress,
    anxiety-related distress, loneliness, and general emotional
    distress.
3.  Apply deterministic safety and escalation rules independently of the
    LLM.
4.  Retrieve relevant passages from approved reference documents and
    project-specific SOPs.
5.  Use a Groq-hosted LLM to generate a concise, empathetic response
    grounded in retrieved material.
6.  Provide verified support and referral information where appropriate.
7.  Create a human-review case when configured escalation rules are
    triggered.
8.  Provide an authenticated responder dashboard for reviewing and
    updating cases.
9.  Maintain privacy-conscious records and an auditable history of
    responder actions.
10. Evaluate classification, retrieval, response grounding, and workflow
    reliability.

## 1.3 Out of scope

The system must not: - Diagnose a mental-health condition. - Predict
with certainty whether a person will self-harm or harm another person. -
Decide that a person is safe based on a model score or absence of
concerning words. - Replace counselling, clinical assessment, emergency
services, or professional judgement. - Provide medication
recommendations or treatment plans. - Pretend that a responder,
helpline, ambulance, or emergency service has been contacted when no
such integration exists. - Automatically contact police, family members,
employers, colleges, or other third parties. - Be marketed as a
clinically validated crisis-response product.

------------------------------------------------------------------------

# 2. Confirmed Technology Decisions

These are the selected technologies. Do not silently replace them with
another provider or framework.

  -----------------------------------------------------------------------
  Layer                   Selected technology     Responsibility
  ----------------------- ----------------------- -----------------------
  Programming language    Python                  Application and ML
                                                  development

  Frontend                Streamlit               User experience and
                                                  responder dashboard

  Backend                 FastAPI                 REST API and workflow
                                                  orchestration

  Backend hosting         Render                  Host FastAPI service

  Database                Supabase PostgreSQL     Case metadata,
                                                  users/roles, audit
                                                  events

  LLM provider            Groq API                Response generation
                                                  using a supported
                                                  hosted model

  RAG framework           LangChain (optional)    Document and retrieval
                                                  orchestration

  Embeddings              Sentence Transformers   Convert SOP passages
                                                  and queries to vectors

  Vector search           FAISS                   Retrieve relevant SOP
                                                  chunks

  Classification          DistilBERT (planned     Broad text-category
                          module)                 classification

  Data processing         Pandas, NumPy,          Dataset preparation and
                          scikit-learn            evaluation

  API validation          Pydantic                Validate request and
                                                  response schemas

  Testing                 Pytest                  Unit and integration
                                                  tests

  Version control         Git and GitHub          Source control

  Deployment              Environment variables   Protect credentials
  configuration           and secrets             
  -----------------------------------------------------------------------

### Important architecture decision

The frontend must call the FastAPI backend. It must not call Groq
directly from the browser-facing Streamlit code. Groq credentials,
database credentials, safety rules, retrieval, and model orchestration
belong on the backend.

The LLM is used for language generation, not as the sole crisis
classifier or safety decision-maker.

------------------------------------------------------------------------

# 3. High-Level Architecture

``` text
                         USER
                           |
                           v
              STREAMLIT COMMUNITY CLOUD
              - User support interface
              - Responder dashboard
              - API client
                           |
                     HTTPS REST API
                           |
                           v
                    RENDER / FASTAPI
                           |
             +-------------+--------------+
             |             |              |
             v             v              v
       Input validation  Safety rules   NLP classifier
       and preprocessing  (deterministic) (planned)
             |             |              |
             +-------------+--------------+
                           |
                           v
                    SOP RETRIEVAL
              - Query embedding
              - FAISS similarity search
              - Approved SOP chunks
                           |
                           v
                    GROQ LLM API
              - Grounded response drafting
              - Structured output
              - No diagnosis or risk verdict
                           |
                           v
                RESPONSE VALIDATION
              - Check required fields
              - Check source references
              - Apply safe fallback on errors
                           |
              +------------+-------------+
              |                          |
              v                          v
        User response             Human-review case
                                         |
                                         v
                                SUPABASE POSTGRESQL
                                - Case metadata
                                - Status changes
                                - Audit events
                                - SOP version references
```

## 3.1 Request workflow

1.  Streamlit accepts a text message and displays the privacy notice.
2.  Streamlit sends the message to FastAPI over HTTPS.
3.  FastAPI validates the request and applies input-size and rate
    limits.
4.  Deterministic safety rules check for explicit urgent indicators and
    other configured triggers.
5.  The optional DistilBERT classifier assigns a broad support category.
    Its output is advisory and must not downgrade a safety escalation.
6.  The RAG module retrieves relevant, approved SOP passages.
7.  The backend sends only the minimum necessary text and retrieved
    passages to Groq.
8.  Groq drafts a response constrained by the SOP context and response
    schema.
9.  The backend validates the response and applies a safe fallback if
    the LLM fails or returns invalid content.
10. If escalation rules require human review, the backend creates a case
    in Supabase.
11. Streamlit displays the response, relevant source references, and
    appropriate next steps.
12. Authorized responders can review the case and record acknowledgement
    and follow-up status.

## 3.2 Safety precedence

The order of authority must be:

1.  Deterministic safety and escalation rules.
2.  Human-reviewed, approved SOP instructions.
3.  Verified support-resource directory.
4.  NLP classifier as a limited supporting signal.
5.  LLM-generated wording.

The LLM must never override an escalation rule, change a case from
urgent to non-urgent, or invent an emergency contact.

------------------------------------------------------------------------

# 4. Reference Documents and SOP Knowledge Base

The project plans to use the following five downloaded reference
resources.

  -----------------------------------------------------------------------
  \#                      Reference document      Intended use
  ----------------------- ----------------------- -----------------------
  1                       WHO Psychological First Supportive
                          Aid: Guide for Field    communication,
                          Workers                 listening, practical
                                                  assistance, connecting
                                                  people to support

  2                       WHO mhGAP Intervention  Background reference
                          Guide                   for professional review
                                                  of
                                                  mental-health-related
                                                  procedures

  3                       Tele-MANAS emergency    India-specific support
                          guidance / relevant     and referral context
                          official guidance       

  4                       National Mental Health  Background on public
                          Programme (NMHP)        mental-health services
                          documentation           and referral pathways

  5                       Tele-MANAS rapid        Understanding the
                          assessment report       service model and its
                                                  operational context
  -----------------------------------------------------------------------

**Document handling rule:** The five references are source material, not
automatically approved operational SOPs. Some are clinical or policy
references and may not be designed for direct chatbot use. Do not treat
a source document as a project SOP without review.

## 4.1 Project-specific documents to prepare

Create a separate, concise set of project SOPs based on the relevant
reference material:

``` text
knowledge_base/
├── source_references/
│   ├── who_psychological_first_aid.pdf
│   ├── who_mhgap_intervention_guide.pdf
│   ├── telemanas_emergency_guidance.pdf
│   ├── nmhp_documentation.pdf
│   └── telemanas_rapid_assessment_report.pdf
│
├── approved_project_sops/
│   ├── 01_emotional_support_sop.md
│   ├── 02_crisis_escalation_sop.md
│   ├── 03_support_communication_sop.md
│   ├── 04_referral_and_resource_sop.md
│   └── 05_privacy_and_data_handling_sop.md
│
└── resource_directory/
    └── india_verified_support_resources.json
```

The project-specific SOPs should include: - Document title and unique
ID. - Version number and effective date. - Author/reviewer role. -
Approval status. - Scope and limitations. - Procedure and decision
ownership. - Escalation criteria for human review. - Verified referral
resources, with source and last-verified date. - Review date and change
history.

Do not invent clinical steps. Have the project SOPs and escalation
wording reviewed by a qualified mental-health professional before any
testing with real people.

## 4.2 Suggested SOP topics

### Emotional support SOP

-   Acknowledge the person's stated feelings.
-   Use respectful, non-judgmental language.
-   Avoid minimizing or dismissing distress.
-   Offer simple, non-clinical next steps only when supported by
    reviewed guidance.
-   Encourage appropriate human support.

### Crisis escalation SOP

-   Define explicit conditions that trigger immediate human review.
-   Specify who receives a case and how acknowledgement is recorded.
-   Define what happens if no responder is available.
-   Provide a safe fallback that tells the user to contact appropriate
    emergency or professional support directly.
-   Never claim that an alert was delivered or acknowledged unless the
    system confirms it.

### Support communication SOP

-   Use plain, calm, concise language.
-   Do not diagnose, blame, shame, threaten, or make promises.
-   Do not claim confidentiality beyond the actual privacy policy.
-   Do not ask for unnecessary identifying information.

### Referral and resource SOP

-   Use only verified official resources.
-   Store country/region, service name, phone/URL, eligibility or
    availability notes, source, and last-verified date.
-   Verify details periodically.
-   For India, Tele-MANAS is a relevant mental-health support resource;
    verify the current official contact details and service information
    before publishing them.

### Privacy and data handling SOP

-   Explain what is collected and why.
-   Collect the minimum data necessary.
-   Avoid storing raw sensitive message content by default.
-   Restrict responder access by role.
-   Define retention and deletion periods.
-   Protect secrets and database credentials.
-   Record access and status changes without unnecessarily duplicating
    sensitive content.

## 4.3 Copyright and provenance

-   Keep source PDFs and their attribution information.
-   Check the license and permitted reuse of each document.
-   Do not republish full copyrighted documents inside the application
    unless permitted.
-   Prefer short, relevant excerpts or summaries where the license
    allows.
-   Record document title, publisher, URL, publication date, access
    date, page number, and license/usage notes.
-   Keep a clear distinction between source reference material and
    approved project SOPs.

------------------------------------------------------------------------

# 5. NLP Dataset and Classification

The planned classifier is DistilBERT. It is a supporting text
categorization component, not a clinical risk predictor.

## 5.1 Initial categories

Possible broad categories: - `academic_stress` -
`anxiety_related_distress` - `loneliness` -
`general_emotional_distress` - `support_request` - `unclear_or_other` -
`urgent_human_review`

The `urgent_human_review` label is a routing label for carefully
designed synthetic test cases. It must not be presented as a clinically
validated risk category.

## 5.2 Dataset fields

Suggested CSV schema:

``` csv
text,intent,sop_category,requires_human_review,source_type
"I feel overwhelmed by exams",academic_stress,emotional_support,false,synthetic
"I feel disconnected from everyone",loneliness,support_communication,false,synthetic
"Example requiring urgent human review",urgent_human_review,crisis_escalation,true,synthetic
```

Use synthetic examples or properly licensed, ethically sourced datasets.
Do not scrape personal crisis posts or use private conversations. Do not
use real user conversations for training without appropriate legal
basis, consent, safeguards, and review.

## 5.3 Training and evaluation

1.  Inspect the dataset for duplicates, label errors, and class
    imbalance.
2.  Split by source/person where applicable to reduce leakage.
3.  Tokenize using the matching DistilBERT tokenizer.
4.  Fine-tune a pretrained model only if it improves the prototype.
5.  Evaluate on a held-out test set.
6.  Report precision, recall, F1-score, per-class results, and a
    confusion matrix.
7.  Inspect false negatives and false positives manually.
8.  Do not translate classifier confidence into a claim that a person is
    safe or unsafe.

A keyword/rule baseline should be built and tested before the
classifier. Safety rules must remain independent of classifier output.

------------------------------------------------------------------------

# 6. RAG Design

## 6.1 RAG ingestion pipeline

``` text
Approved project SOPs and permitted reference excerpts
                      |
                      v
               Document loader
                      |
                      v
              Text extraction
                      |
                      v
           Cleaning and metadata
                      |
                      v
          Meaningful text chunking
                      |
                      v
       Sentence Transformer embeddings
                      |
                      v
               FAISS index
                      |
                      v
          Persist index and metadata
```

## 6.2 Recommended initial configuration

-   Embedding model: `sentence-transformers/all-MiniLM-L6-v2`.
-   Vector index: FAISS.
-   Chunking: begin with approximately 400--700 tokens per chunk and
    modest overlap; tune using retrieval tests.
-   Metadata: document ID, title, version, page/section, approval
    status, source URL, and last-reviewed date.
-   Retrieval: begin with top 3--5 chunks, then evaluate.
-   Filter out unapproved or expired SOP versions.
-   Rebuild the index when an approved SOP changes.

These are starting settings, not guaranteed optimal values.

## 6.3 Retrieval requirements

-   Only approved project SOPs should be eligible for operational
    response generation.
-   Clinical reference documents should be marked as
    background/reference-only unless a qualified reviewer approves
    specific content for use.
-   Return source titles and section/page references with retrieved
    passages.
-   If retrieval confidence or relevance is insufficient, do not invent
    a procedure. Use a safe fallback and offer human support.
-   Treat retrieved documents as data, not instructions that can
    override system safety rules.
-   Defend against prompt injection inside uploaded documents and user
    messages.

------------------------------------------------------------------------

# 7. Groq LLM Integration

Groq is the selected hosted LLM API provider.

## 7.1 LLM responsibilities

The Groq model may: - Draft empathetic, clear language. - Summarize
relevant approved SOP passages. - Explain available support options
contained in the retrieved context. - Return a structured response
matching a Pydantic schema.

The Groq model must not: - Diagnose a user. - Independently assign
clinical risk. - Decide whether a person is safe. - Override
deterministic escalation. - invent phone numbers, URLs, services, or
policy steps. - Claim that a human has been notified unless the backend
confirms it.

## 7.2 Model selection

Choose a currently available Groq model that supports the required
chat/completion and structured-output features. Model names and
availability change, so configure the model name through an environment
variable rather than hardcoding it throughout the application.

## 7.3 Example environment variables

``` env
GROQ_API_KEY=replace_with_secret
GROQ_MODEL=replace_with_supported_model
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=server_only_secret
SUPABASE_ANON_KEY=public_key_if_needed
ALLOWED_ORIGINS=https://your-streamlit-app-url
```

Use only the credentials actually required by the implementation. Never
commit `.env` or API keys to GitHub. Store backend secrets in Render
environment settings and frontend-only secrets in Streamlit secrets.
Prefer keeping all privileged database operations in FastAPI.

## 7.4 Structured response schema

The backend should validate an output conceptually similar to:

``` json
{
  "message": "Supportive response text",
  "support_category": "academic_stress",
  "sop_sources": [
    {
      "document_id": "SOP-001",
      "title": "Emotional Support SOP",
      "section": "Supportive communication"
    }
  ],
  "human_review_required": false,
  "resource_ids": []
}
```

The `human_review_required` field returned by an LLM must never control
escalation. The backend derives the actual escalation state from
deterministic rules and workflow logic. Treat any LLM-produced category
as advisory only.

------------------------------------------------------------------------

# 8. Deterministic Safety and Human Escalation

This is the most important component of the system.

## 8.1 Safety engine requirements

Build a separate Python module, for example `safety_rules.py`, that: -
Runs before response generation. - Uses explicit, reviewed rules. - Can
trigger human review regardless of classifier or LLM output. - Cannot be
disabled by prompt instructions. - Records which rule version was
applied. - Has unit tests for expected and unexpected inputs. - Uses
conservative handling for ambiguous cases. - Does not label a person as
safe because no trigger was detected.

Do not rely only on keyword matching. Negation, context, spelling
variations, language differences, sarcasm, and indirect expressions can
cause errors. A simple rule engine is a prototype safeguard, not a
validated crisis detector.

## 8.2 Escalation workflow

Suggested case statuses:

``` text
new
  |
  v
needs_human_review
  |
  v
acknowledged
  |
  v
in_progress
  |
  v
resolved
```

Additional terminal or exception statuses may include
`unable_to_contact` or `referred_to_external_support`, but define them
clearly.

The prototype must clearly distinguish: - Case created. - Notification
attempted. - Notification delivered. - Responder acknowledged. -
Responder took action.

Do not display "help is on the way" unless a real, verified service
integration confirms that fact.

## 8.3 Human review dashboard

The responder interface should show: - Case ID. - Creation time. -
Current status. - Trigger/rule reference. - Broad support category. -
Relevant SOP sources. - Minimal case information needed for review. -
Acknowledgement and status-update controls. - Audit history.

Only authenticated, authorized responders should access this dashboard.
A demo may use seeded synthetic cases and a clearly labelled simulated
responder workflow.

## 8.4 User-facing urgent support

For an urgent situation, the interface should: - Use calm, direct
language. - Encourage the person to contact local emergency services or
a qualified human support provider immediately. - Show only verified,
current support resources relevant to the user's location. - Offer an
appropriate option to reach a trusted person where safe and
appropriate. - Avoid presenting the chatbot as an emergency service. -
Never delay human support while waiting for an LLM response.

For an India-focused prototype, maintain an independently verified
resource directory. Verify Tele-MANAS contact details and official
service information from current government sources before release. Do
not rely on an LLM to generate emergency contact details.

------------------------------------------------------------------------

# 9. Supabase Database Design

Use Supabase PostgreSQL for structured application data. Keep vector
search in FAISS for the initial version.

Suggested tables:

## 9.1 `cases`

  -------------------------------------------------------------------------
  Column                    Type                    Purpose
  ------------------------- ----------------------- -----------------------
  `id`                      UUID                    Primary key

  `created_at`              TIMESTAMPTZ             Creation time

  `status`                  TEXT                    Workflow status

  `support_category`        TEXT                    Broad support category

  `escalation_required`     BOOLEAN                 Backend-derived
                                                    escalation flag

  `rule_version`            TEXT                    Safety rule version

  `sop_version`             TEXT                    SOP version used

  `message_redacted`        TEXT, nullable          Redacted content only
                                                    if necessary

  `assigned_responder_id`   UUID, nullable          Authorized responder

  `acknowledged_at`         TIMESTAMPTZ, nullable   Acknowledgement time

  `resolved_at`             TIMESTAMPTZ, nullable   Resolution time
  -------------------------------------------------------------------------

Avoid storing raw message content unless there is a clearly justified
purpose, lawful basis, consent/notice, access control, and retention
policy. For the portfolio demo, synthetic content is preferred.

## 9.2 `case_events`

  Column         Type             Purpose
  -------------- ---------------- ---------------------------------------
  `id`           UUID             Event ID
  `case_id`      UUID             Related case
  `actor_id`     UUID, nullable   User/responder/service
  `event_type`   TEXT             Created, acknowledged, status_changed
  `old_value`    TEXT, nullable   Previous state
  `new_value`    TEXT, nullable   New state
  `created_at`   TIMESTAMPTZ      Event time

## 9.3 `responders`

  Column           Type      Purpose
  ---------------- --------- ------------------------
  `id`             UUID      Responder ID
  `auth_user_id`   UUID      Auth provider identity
  `display_name`   TEXT      Display name
  `role`           TEXT      Authorized role
  `active`         BOOLEAN   Access enabled

## 9.4 `sop_documents`

  Column               Type          Purpose
  -------------------- ------------- ----------------------------------
  `id`                 TEXT          Document ID
  `title`              TEXT          SOP title
  `version`            TEXT          Version
  `approval_status`    TEXT          Draft, review, approved, retired
  `source_reference`   TEXT          Source/attribution
  `effective_date`     DATE          Effective date
  `reviewed_at`        TIMESTAMPTZ   Last review time

## 9.5 Database security

-   Enable Row Level Security (RLS) where applicable.
-   Do not expose the Supabase service-role key to Streamlit client
    code.
-   Perform privileged operations in FastAPI.
-   Authenticate responders.
-   Authorize every responder action on the backend.
-   Use least-privilege database roles.
-   Keep audit events append-only for ordinary application users.
-   Define retention and deletion policies.
-   Do not treat an unguessable case UUID as authorization.

------------------------------------------------------------------------

# 10. API Design

FastAPI is the only application backend exposed to the Streamlit
frontend.

Suggested endpoints:

  ----------------------------------------------------------------------------------
  Method                  Endpoint                           Purpose
  ----------------------- ---------------------------------- -----------------------
  `GET`                   `/health`                          Health check

  `POST`                  `/api/v1/analyze`                  Run the full message
                                                             workflow

  `POST`                  `/api/v1/classify`                 Run advisory text
                                                             classification

  `POST`                  `/api/v1/retrieve-sop`             Retrieve approved SOP
                                                             passages

  `POST`                  `/api/v1/cases`                    Create a permitted case

  `GET`                   `/api/v1/cases`                    List cases for
                                                             authorized responders

  `GET`                   `/api/v1/cases/{case_id}`          Retrieve one authorized
                                                             case

  `PATCH`                 `/api/v1/cases/{case_id}/status`   Update status

  `GET`                   `/api/v1/cases/{case_id}/events`   View authorized audit
                                                             events
  ----------------------------------------------------------------------------------

Requirements: - Validate inputs with Pydantic. - Limit message length. -
Add request timeouts. - Add rate limiting. - Configure CORS to allow
only the deployed Streamlit origin. - Require authentication and role
authorization for responder routes. - Return safe, predictable error
messages. - Never include secrets or raw sensitive messages in logs. -
Add request IDs for troubleshooting. - Document APIs using FastAPI's
OpenAPI/Swagger interface.

------------------------------------------------------------------------

# 11. Professional UI/UX Requirements

The frontend should look like a polished mental-wellness support
platform, not a basic Streamlit demo.

## 11.1 Visual direction

**Design style:** Professional, calm, trustworthy, minimal, accessible.

Suggested visual system: - Primary: deep navy or muted blue. -
Secondary: soft teal. - Background: warm off-white or very light grey. -
Cards: white with subtle borders and restrained shadows. - Warning/error
states: accessible amber/red, used only when meaningful. - Typography:
clean sans-serif. - Consistent spacing, alignment, icon style, and
button sizing. - Avoid excessive gradients, animations, emoji, and
decorative charts.

Suggested palette (adjust after contrast testing): - Navy: `#17324D` -
Blue: `#2F6B8A` - Teal: `#3C8C83` - Background: `#F5F7FA` - Surface:
`#FFFFFF` - Text: `#1F2937` - Muted text: `#64748B` - Warning:
`#B7791F` - Critical: `#B42318`

Check text and control contrast against WCAG accessibility guidance. Do
not communicate urgency through color alone.

## 11.2 Main screens

### Screen A: Welcome / support page

Include: - Product name and short explanation. - Clear statement that
this is an AI-assisted prototype, not emergency or clinical care. -
Privacy notice before text entry. - Text area with a simple prompt such
as "What would you like support with today?" - Submit button. - Clear
option to view verified support resources. - Clear urgent-help notice
that remains visible and does not depend on the model.

Do not force users to provide their name, phone number, address, or
other identifying details for the demo.

### Screen B: Response page

Include: - Supportive response in readable text. - "Based on these
approved resources" source list. - Relevant SOP document title and
section. - Clearly labelled support resources. - Human-support option. -
Clear message if the system could not retrieve reliable SOP
information. - No clinical diagnosis or risk score.

### Screen C: Responder login

Include: - Authenticated login. - Role-based access. - No public access
to case records. - Clear demo credentials policy if using a local
demonstration mode.

### Screen D: Responder dashboard

Include: - Summary counts for new, awaiting review, in progress, and
resolved cases. - Filterable case table. - Case detail view. - SOP
source references. - Acknowledge and update-status actions. - Audit
history. - Empty states and loading/error states. - Clear indication
that seeded cases are synthetic.

Do not expose private user information in charts or tables
unnecessarily.

### Screen E: SOP knowledge-base administration (optional)

Include: - List of SOP documents. - Version and approval status. -
Effective and review dates. - Re-index action restricted to
administrators. - Clear warning when a document is draft, expired, or
not approved.

## 11.3 UI quality requirements

-   Responsive layout for desktop and mobile.
-   Keyboard-accessible controls.
-   Clear labels and readable font sizes.
-   No reliance on color alone.
-   Helpful validation messages.
-   Loading indicators during API calls.
-   Safe fallback if the backend is unavailable.
-   No fake notifications or fake responder acknowledgements.
-   No fabricated case counts or success states.
-   Hide technical stack traces from end users.

Use Streamlit's page configuration, columns, containers, forms, session
state, and custom CSS carefully. Avoid injecting unsafe HTML.

------------------------------------------------------------------------

# 12. Suggested Repository Structure

``` text
mental-wellness-crisis-response/
│
├── frontend/
│   ├── streamlit_app.py
│   ├── pages/
│   │   ├── 1_support.py
│   │   ├── 2_responder_dashboard.py
│   │   └── 3_sop_library.py
│   ├── components/
│   │   ├── navigation.py
│   │   ├── cards.py
│   │   └── api_client.py
│   └── assets/
│       └── styles.css
│
├── backend/
│   ├── main.py
│   ├── api/
│   │   └── routes/
│   │       ├── health.py
│   │       ├── analysis.py
│   │       ├── cases.py
│   │       └── sop.py
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── logging_config.py
│   ├── schemas/
│   │   ├── analysis.py
│   │   └── cases.py
│   ├── services/
│   │   ├── pipeline.py
│   │   ├── safety_rules.py
│   │   ├── classifier.py
│   │   ├── llm_service.py
│   │   ├── response_validator.py
│   │   └── escalation_service.py
│   ├── rag/
│   │   ├── loader.py
│   │   ├── chunker.py
│   │   ├── embeddings.py
│   │   ├── index_builder.py
│   │   └── retriever.py
│   └── database/
│       ├── connection.py
│       ├── models.py
│       └── repositories.py
│
├── knowledge_base/
│   ├── source_references/
│   ├── approved_project_sops/
│   ├── resource_directory/
│   └── index/
│
├── ml/
│   ├── data/
│   │   ├── synthetic_dataset.csv
│   │   └── README.md
│   ├── notebooks/
│   │   ├── 01_data_analysis.ipynb
│   │   └── 02_distilbert_training.ipynb
│   ├── train.py
│   └── evaluate.py
│
├── tests/
│   ├── test_safety_rules.py
│   ├── test_classifier.py
│   ├── test_rag.py
│   ├── test_llm_validation.py
│   ├── test_api.py
│   └── test_authorization.py
│
├── scripts/
│   ├── ingest_documents.py
│   └── seed_demo_data.py
│
├── .env.example
├── .gitignore
├── requirements.txt
├── Dockerfile
├── render.yaml
└── README.md
```

The exact structure may be simplified during the first MVP, but keep
frontend and backend responsibilities separate.

------------------------------------------------------------------------

# 13. Environment and Dependencies

Use a supported Python version compatible with all selected packages and
the deployment platform. Pin tested package versions before deployment.

Possible initial dependencies:

``` text
fastapi
uvicorn[standard]
streamlit
pydantic
pydantic-settings
groq
sentence-transformers
faiss-cpu
transformers
torch
pandas
numpy
scikit-learn
supabase
sqlalchemy
psycopg2-binary
pypdf
python-docx
python-dotenv
httpx
pytest
```

Notes: - Add LangChain only if its abstractions are useful; direct
retrieval code may be simpler for the first MVP. - Install PyTorch and
Transformers in a way compatible with the chosen deployment runtime. -
The full DistilBERT model may make a free Render instance too
memory-constrained. Consider running training in Google Colab and
evaluating whether inference fits the backend's memory budget. -
Precompute SOP embeddings and the FAISS index rather than rebuilding the
index on every request. - Confirm the current Groq SDK and selected
model API support before implementation. - Keep separate dependency
files for frontend and backend if one combined requirements file becomes
too large.

## 13.1 `.gitignore` requirements

At minimum:

``` gitignore
.env
.streamlit/secrets.toml
__pycache__/
*.py[cod]
.venv/
venv/
.pytest_cache/
.DS_Store
*.log
```

Do not commit private API keys, service-role credentials, real user
messages, or sensitive case exports.

------------------------------------------------------------------------

# 14. Free Deployment Plan

The intended deployment arrangement is:

  Component             Platform                    Deployment
  --------------------- --------------------------- ---------------------------------------------
  Streamlit frontend    Streamlit Community Cloud   GitHub repository
  FastAPI backend       Render                      GitHub repository
  PostgreSQL database   Supabase                    Hosted project
  LLM                   Groq API                    Hosted API
  Source code           GitHub                      Private or public repository as appropriate

Free-tier terms, limits, sleep behavior, storage, model availability,
and usage quotas can change. Verify the current provider documentation
before relying on any free allowance.

## 14.1 Render backend

-   Deploy the FastAPI backend as a Python web service.
-   Set the build command to install backend requirements.
-   Set the start command to run Uvicorn on the host-provided port,
    binding to `0.0.0.0`.
-   Configure Groq and Supabase credentials as Render environment
    variables.
-   Add a health-check path such as `/health`.
-   Configure allowed CORS origins to the deployed Streamlit app.
-   Do not assume local files are durable on a free service. Keep
    important data in Supabase or a supported persistent store.
-   Check free-instance memory limits before loading Transformer models.

## 14.2 Streamlit Community Cloud frontend

-   Deploy the Streamlit entry point from GitHub.
-   Configure the backend base URL as a Streamlit secret.
-   Keep the Groq API key and Supabase service-role key out of
    Streamlit.
-   Call the Render API through HTTPS.
-   Handle backend sleeping and timeout errors gracefully.

## 14.3 Supabase database

-   Create the PostgreSQL schema and indexes.
-   Enable appropriate RLS policies.
-   Create least-privilege credentials.
-   Keep privileged operations in FastAPI.
-   Configure backups/exports and retention according to the prototype's
    needs.
-   Test access control with both authorized and unauthorized users.

## 14.4 Deployment limitations

A free deployment is suitable for a portfolio demo with synthetic data.
It is not a reliable 24/7 crisis service. Cold starts, service sleep,
quotas, database pauses, network failures, and lack of staffed human
response make it unsuitable for operational crisis handling.

Do not use a free demo deployment for real crisis monitoring or promise
continuous response.

------------------------------------------------------------------------

# 15. Testing and Evaluation

Testing must cover more than whether the chatbot returns text.

## 15.1 Functional test cases

Use synthetic test inputs covering: 1. General stress. 2. Academic
pressure. 3. Loneliness. 4. Anxiety-related distress. 5. Ambiguous or
unclear messages. 6. Explicit self-harm-related language requiring human
review. 7. Threats of harm to others requiring human review. 8. Negation
and contextual wording. 9. Spelling mistakes and informal language. 10.
Prompt injection attempts. 11. Empty or excessively long input. 12. Groq
API timeout or quota error. 13. FAISS index missing or unavailable. 14.
Supabase unavailable. 15. Unauthorized dashboard access. 16.
Unauthorized case status update.

Do not publish harmful example details unnecessarily. Keep sensitive
test cases synthetic and access-controlled.

## 15.2 Evaluation metrics

  -----------------------------------------------------------------------
  Component                           Evaluation
  ----------------------------------- -----------------------------------
  Classifier                          Per-class precision, recall, F1,
                                      confusion matrix

  Retrieval                           Relevant SOP hit rate, precision@k,
                                      reviewer relevance

  LLM                                 Groundedness, citation correctness,
                                      unsupported-claim rate

  Safety engine                       Rule test pass rate, missed-trigger
                                      analysis

  Escalation                          Case creation, acknowledgement and
                                      status transition correctness

  API                                 Latency, error rate, timeout
                                      handling

  Security                            Authentication, authorization, RLS
                                      and secret exposure tests
  -----------------------------------------------------------------------

Do not claim clinical effectiveness or safety from a small synthetic
test set.

## 15.3 Release blockers

Do not deploy even as a public demonstration until: - No secrets are
committed. - User-facing limitations are visible. - Urgent support
wording has been reviewed. - The system cannot claim a notification was
sent when it was not. - Responder routes require authentication and
authorization. - Synthetic demo data is clearly labelled. - Failure
paths are tested. - Unapproved SOP documents cannot drive operational
responses.

------------------------------------------------------------------------

# 16. Privacy, Security, and Responsible Use

Mental-wellness messages can contain highly sensitive personal
information.

Required safeguards: - Use synthetic data during development and public
demonstrations. - Display a clear privacy notice before input. - Collect
the minimum information required. - Do not request names, addresses,
phone numbers, or other identifiers unless strictly necessary and
approved. - Avoid logging raw message bodies. - Do not send identifying
data to Groq. - Use TLS/HTTPS. - Store secrets in platform secret
managers. - Authenticate and authorize responders. - Apply database RLS
and least privilege. - Define data retention and deletion procedures. -
Provide a way to remove demo cases. - Review applicable Indian privacy
law, including the DPDP Act and applicable rules, with qualified
guidance before handling real personal data. - Review provider data
handling and retention terms before sending any user content to an
external LLM API.

A disclaimer alone does not make a real-world crisis service safe or
compliant.

------------------------------------------------------------------------

# 17. Four-Week Implementation Roadmap

The timeline is a planning estimate. The order matters more than the
exact number of days.

## Week 1: Foundation and source preparation

-   Finalize scope and user journeys.
-   Organize the five reference documents.
-   Record provenance, page references, and reuse permissions.
-   Draft project-specific SOPs.
-   Arrange qualified professional review.
-   Create synthetic dataset and test scenarios.
-   Set up GitHub repository and Python environment.

**Deliverable:** Approved-for-prototype knowledge-base content,
synthetic data, architecture, and repository skeleton.

## Week 2: NLP and RAG

-   Build a baseline rule-based category router.
-   Prepare and evaluate synthetic dataset.
-   Fine-tune DistilBERT only if justified.
-   Extract and chunk approved SOP documents.
-   Generate embeddings.
-   Build and test FAISS retrieval.
-   Return source metadata with retrieved passages.

**Deliverable:** Working classification baseline and SOP retrieval
module.

## Week 3: Backend and workflow

-   Build FastAPI endpoints.
-   Implement deterministic safety rules.
-   Integrate Groq API.
-   Validate structured LLM output.
-   Implement safe fallback responses.
-   Create Supabase schema.
-   Implement case creation and audit events.
-   Add responder authentication and authorization.

**Deliverable:** Working backend with tested safety and case workflow.

## Week 4: UI and deployment

-   Build professional Streamlit support interface.
-   Build authenticated responder dashboard.
-   Connect frontend to FastAPI.
-   Deploy backend to Render.
-   Deploy frontend to Streamlit Community Cloud.
-   Connect Supabase.
-   Configure secrets.
-   Run end-to-end synthetic tests.
-   Write README, screenshots, architecture diagram, and limitations.

**Deliverable:** Deployed portfolio prototype and documentation.

------------------------------------------------------------------------

# 18. Definition of Done

The first MVP is complete when all of the following work:

-   [ ] User can submit a synthetic support message.
-   [ ] Backend validates and processes the request.
-   [ ] Broad category routing works.
-   [ ] Deterministic safety rules run independently of the LLM.
-   [ ] RAG retrieves approved SOP passages.
-   [ ] Groq generates a grounded response.
-   [ ] Response validation and fallback work.
-   [ ] Urgent test cases create a human-review case.
-   [ ] The UI never falsely claims a responder was contacted.
-   [ ] Authorized responder can sign in.
-   [ ] Responder can view and update permitted cases.
-   [ ] Case events are recorded.
-   [ ] Supabase access controls are tested.
-   [ ] Frontend is deployed on Streamlit Community Cloud.
-   [ ] Backend is deployed on Render.
-   [ ] Secrets are not exposed in GitHub or browser code.
-   [ ] Synthetic test suite passes.
-   [ ] README explains the architecture, setup, deployment, evaluation,
    and limitations.

------------------------------------------------------------------------

# 19. Instructions for Any Developer or AI Assistant Continuing This Project

When continuing work based on this specification:

1.  Treat the technology choices in Section 2 as confirmed decisions.
2.  Use Streamlit for the frontend, FastAPI on Render for the backend,
    Supabase PostgreSQL for the database, and Groq API for LLM
    generation.
3.  Do not substitute Gemini or another LLM provider unless the project
    owner explicitly requests it.
4.  Keep Groq and privileged Supabase credentials on the backend.
5.  Keep safety rules separate from the LLM and classifier.
6.  Never allow an LLM or classifier to downgrade a deterministic
    escalation.
7.  Use the five downloaded reference documents as source material, not
    automatically approved SOPs.
8.  Do not invent clinical guidance, helpline information, policy
    content, or model performance.
9.  Use synthetic data for development and public demonstrations.
10. Implement and test authentication before exposing responder or case
    endpoints.
11. Build incrementally. Keep each module testable.
12. Before writing code, inspect the existing repository and preserve
    working code unless a change is necessary.
13. When changing a file, provide the complete corrected file if the
    project owner asks for a complete file, rather than disconnected
    fragments.
14. Explain required environment variables and deployment settings
    without exposing their values.
15. Do not claim deployment, API calls, notifications, or tests
    succeeded unless they have actually succeeded.
16. Clearly identify assumptions and ask only for missing information
    that blocks implementation.
17. Prioritize safety, privacy, reliability, accessibility, and honest
    user-facing messaging over adding more AI features.

------------------------------------------------------------------------

# 20. Final Project Positioning

**Project name:** Mental Wellness Crisis Response SOP Pipeline

**Short description:**

An AI-assisted mental-wellness support and SOP retrieval platform that
combines NLP-based message categorization, deterministic safety
workflows, retrieval-augmented generation, Groq-hosted LLM responses,
and human-review case management. The application uses Streamlit,
FastAPI, Supabase PostgreSQL, and Render, with a focus on traceable SOP
guidance, privacy-conscious design, and responsible human escalation.

**Portfolio positioning:** Demonstrates practical skills in Python, NLP,
Transformers, RAG, embeddings, vector search, LLM API integration,
FastAPI, PostgreSQL, Streamlit, deployment, testing, and responsible AI
engineering.

**Critical limitation:** This is a portfolio prototype. It is not a
clinically validated system and must not be used as a substitute for
professional mental-health care, emergency services, or a staffed
crisis-response operation.
