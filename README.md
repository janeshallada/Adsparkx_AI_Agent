# 🤖 Persona-Adaptive Customer Support Agent

> **Acme SaaS Platform · AI Engineering Project**
> Powered by Google Gemini · ChromaDB RAG · Adaptive Persona Engine

---

## Project Overview

This project implements an intelligent, end-to-end customer support agent that **automatically adapts its response tone, vocabulary, and structure** based on the detected communication persona of the customer.

The agent detects whether a customer is a **Technical Expert**, **Frustrated User**, or **Business Executive** — then retrieves relevant documentation from a private knowledge base, generates a persona-appropriate response grounded exclusively in factual content, and escalates conversations to a human support agent when necessary.

### Core Capabilities

| Capability | Description |
|---|---|
| 🎭 Persona Detection | Classifies user intent into 3 personas using Gemini structured output |
| 📖 RAG Retrieval | Finds relevant knowledge base content via cosine similarity search |
| ✍️ Adaptive Generation | Produces tone-matched, grounded responses with no hallucinations |
| 🚨 Escalation Engine | Detects 4 escalation triggers and generates structured handoff JSON |
| 💬 Web UI | Streamlit chat interface with real-time persona and source display |
| 🔄 Multi-Turn Memory | Maintains conversation history for contextual multi-turn responses |

---

## Tech Stack

| Layer | Technology | Version |
|---|---|---|
| **Language** | Python | 3.11+ |
| **LLM** | Google Gemini (gemini-2.0-flash) | latest |
| **Embeddings** | Gemini text-embedding-004 | 768-dim |
| **Vector Database** | ChromaDB (persistent local) | ≥0.4.0 |
| **RAG Framework** | LangChain (RecursiveCharacterTextSplitter) | ≥0.1.0 |
| **PDF Parsing** | pypdf | ≥3.0.0 |
| **Web UI** | Streamlit | ≥1.30.0 |
| **Env Management** | python-dotenv | ≥1.0.0 |
| **Retry Logic** | tenacity | ≥8.2.3 |

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                    STREAMLIT WEB UI (app.py)                        │
│           User types message → UI renders full response             │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ user_input
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  STEP 1: PERSONA DETECTION                          │
│                    (src/classifier.py)                              │
│                                                                     │
│  Gemini (structured JSON output) analyzes vocabulary, tone,        │
│  emotional content, and intent.                                     │
│                                                                     │
│  Output: { persona, confidence, reasoning, sentiment }              │
│                                                                     │
│  Persona ∈ { "Technical Expert" | "Frustrated User" |              │
│              "Business Executive" }                                 │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ persona + user_input
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  STEP 2: RAG RETRIEVAL                              │
│                   (src/rag_pipeline.py)                             │
│                                                                     │
│  [Embed Query] ──→ text-embedding-004 ──→ 768-dim vector           │
│       │                                                             │
│       ▼                                                             │
│  [ChromaDB Cosine Search]                                           │
│  Similarity(Q, D) = (Q · D) / (‖Q‖ × ‖D‖)                        │
│       │                                                             │
│       ▼                                                             │
│  [Top-3 Chunks] ── with source, page, score metadata               │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ context_chunks
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                STEP 3: ESCALATION CHECK                             │
│                   (src/escalator.py)                                │
│                                                                     │
│  Trigger 1: Sensitive keywords (refund, legal, fraud...)            │
│  Trigger 2: Empty retrieval (no docs found)                         │
│  Trigger 3: Low confidence (best score < 0.40)                      │
│  Trigger 4: Repeated frustration (≥3 consecutive turns)             │
│                                                                     │
│       ┌─── Escalate? YES ───────────────────────────────────────┐  │
│       │                      ESCALATION PATH                     │  │
│       │    Generate Structured Handoff JSON                      │  │
│       │    (persona, issue, docs, history, recommendations)      │  │
│       └─────────────────────────────────────────────────────────┘  │
│       │                                                             │
│       └─── Escalate? NO ────────────────────────────────────────┐  │
│                           GENERATION PATH                        │  │
└──────────────────────────────────────────────┬──────────────────┘  │
                                               │
                                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│              STEP 4: ADAPTIVE RESPONSE GENERATION                   │
│                     (src/generator.py)                              │
│                                                                     │
│  System Prompt = Persona Template + Anti-Hallucination Rules        │
│                + Retrieved Context Documents                        │
│                                                                     │
│  Technical Expert  → Root cause + code blocks + step-by-step       │
│  Frustrated User   → Empathy first + simple bullets + reassurance   │
│  Business Executive → Status + impact + timeline (<150 words)       │
│                                                                     │
│  Temperature: 0.2 (factual, consistent)                             │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ response
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     UI RESPONSE DISPLAY                             │
│  • Detected Persona + Confidence Bar                                │
│  • Retrieved Source Documents (with scores)                         │
│  • Escalation Alert (if triggered)                                  │
│  • Adaptive Response Text                                           │
│  • Handoff JSON Expander (if escalated)                             │
│  • Processing Time + Timestamp                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Persona Detection Strategy

### Classification Method
The system uses **Google Gemini with structured JSON output** (`response_mime_type="application/json"`) for persona classification. A schema-validated JSON object is returned containing:
- `persona`: One of three exact enum values
- `confidence`: Float 0.0–1.0
- `reasoning`: Human-readable justification
- `sentiment`: Emotional tone assessment (positive/neutral/negative/urgent)

### Prompt Design
The classification prompt provides:
1. **Explicit persona definitions** with linguistic markers and example phrases
2. **Disambiguation rules** (e.g., "if both technical AND frustrated, classify by dominant intent")
3. **Schema enforcement** via `response_schema` parameter to guarantee valid JSON
4. **Low temperature (0.1)** for near-deterministic, reproducible classifications

### Classification Rules
| Signal | Maps to Persona |
|---|---|
| API keywords, error codes, logs, configs | Technical Expert |
| Emotional language, urgency, exclamation marks | Frustrated User |
| Business impact, timeline, ROI, brevity preference | Business Executive |
| Billing/refund language | Frustrated User (unless executive framing) |

---

## RAG Pipeline Design

### Chunking Strategy
- **Algorithm**: `RecursiveCharacterTextSplitter` (LangChain)
- **Chunk Size**: 500 characters — large enough for complete thoughts, small enough to stay on-topic
- **Overlap**: 50 characters — prevents critical context from being split across chunk boundaries
- **Split Order**: Paragraphs (`\n\n`) → Sentences (`\n`) → Words (` `) → Characters

The recursive splitter ensures that paragraph and sentence boundaries are respected wherever possible, preserving the semantic coherence of each chunk.

### Embedding Model
- **Model**: `text-embedding-004` (Google Gemini)
- **Dimensions**: 768 floating-point values per embedding
- **Semantic Property**: Texts with similar meaning produce geometrically close vectors, enabling keyword-free semantic search

### Vector Database Choice
**ChromaDB** was selected for:
- **Persistent local storage** — index survives application restarts; no re-embedding on every session
- **Built-in cosine similarity** — configured via `{"hnsw:space": "cosine"}` metadata
- **Zero infrastructure overhead** — runs locally without a separate server process
- **Metadata support** — stores source filename, page/section, and chunk index alongside embeddings

### Retrieval Strategy
1. Embed the user query with the same `text-embedding-004` model
2. Compute cosine similarity: `Similarity(Q, D) = (Q · D) / (‖Q‖ × ‖D‖)`
3. ChromaDB returns cosine **distance** (0 = identical, 2 = opposite); converted to similarity: `score = 1.0 - distance`
4. Return top-3 most similar chunks with full metadata

---

## Escalation Logic

### Escalation Triggers (checked in priority order)

| Priority | Trigger | Condition | Trigger Label |
|---|---|---|---|
| 1 | **Sensitive Keywords** | Billing, refund, legal, fraud detected in query | `sensitive_topic` |
| 2 | **Empty Retrieval** | Zero chunks returned from vector search | `no_retrieval` |
| 3 | **Low Confidence** | Best cosine similarity score < 0.40 | `low_confidence` |
| 4 | **Repeated Frustration** | Frustrated User for ≥3 consecutive turns | `repeated_frustration` |

### Confidence Thresholds

All thresholds are **configurable** via environment variables:

```bash
CONFIDENCE_THRESHOLD=0.40     # Cosine similarity minimum
MAX_FRUSTRATION_TURNS=3       # Consecutive frustrated turns before soft-escalation
```

### Handoff JSON Structure

```json
{
  "ticket_metadata": {
    "escalation_timestamp": "2025-01-15T10:30:00Z",
    "trigger_type": "sensitive_topic",
    "escalation_reason": "Sensitive topic detected: refund, duplicate charge",
    "retrieval_confidence_score": 0.72,
    "confidence_threshold": 0.40
  },
  "customer_context": {
    "detected_persona": "Frustrated User",
    "issue_summary": "My billing statement has unexpected duplicate charges...",
    "full_query": "..."
  },
  "retrieval_context": {
    "documents_consulted": ["billing_policy.txt"],
    "total_chunks_retrieved": 3,
    "best_similarity_score": 0.72
  },
  "conversation_history": {
    "total_turns": 4,
    "recent_excerpt": ["[USER]: ...", "[ASSISTANT]: ..."]
  },
  "resolution_context": {
    "attempted_steps": ["AI attempted automated resolution but escalation was triggered."],
    "ai_response_provided": false
  },
  "recommended_next_steps": "Review billing history. Process refund per policy Section 5.3..."
}
```

---

## Setup Instructions

### Prerequisites

- Python 3.11 or higher
- A Google Gemini API key ([Get one here](https://ai.google.dev/))

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/persona-support-agent.git
cd persona-support-agent
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv

# Activate (macOS/Linux):
source venv/bin/activate

# Activate (Windows):
.\venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` and add your credentials:

```env
GEMINI_API_KEY="your_actual_gemini_api_key_here"
```

### Step 5: Launch the Application

```bash
streamlit run app.py
```

The app will open at `http://localhost:8501`.

**First run**: The knowledge base will be indexed automatically (takes ~60–120 seconds depending on API rate limits). Subsequent runs load from the persistent ChromaDB store instantly.

### Step 6 (Optional): Re-index the Knowledge Base

If you add new documents to the `/data` directory:

```bash
# Click "Re-index Knowledge Base" in the Streamlit sidebar
# OR run directly:
python -c "from src.rag_pipeline import LocalRAGPipeline; p = LocalRAGPipeline(); p.reset_collection(); p.ingest_all_documents()"
```

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | — | Google Gemini API key |
| `CHROMA_DB_DIR` | No | `./chroma_db` | ChromaDB persistence directory |
| `TOP_K_RESULTS` | No | `3` | Number of chunks to retrieve per query |
| `CONFIDENCE_THRESHOLD` | No | `0.40` | Minimum cosine similarity for valid retrieval |
| `MAX_FRUSTRATION_TURNS` | No | `3` | Consecutive frustrated turns before escalation |

---

## Knowledge Base Documents

The `/data` directory contains 10 realistic SaaS support documents:

| File | Format | Content |
|---|---|---|
| `password_reset_guide.pdf` | PDF | Step-by-step password reset, lockout policy, SSO notes |
| `api_troubleshooting.md` | Markdown | 401/403/429 errors, OAuth 2.0 flow, Bearer token format |
| `billing_policy.txt` | Text | Plans, payment methods, refunds, cancellation policy |
| `database_integration_guide.md` | Markdown | DB connection, error codes, pooling, backup/recovery |
| `account_management_faq.txt` | Text | Email change, roles, 2FA, SSO, data retention |
| `uptime_sla_policy.md` | Markdown | SLA tiers, credit policy, incident severity, maintenance |
| `browser_cookie_troubleshooting.txt` | Text | Chrome/Firefox/Edge/Safari cache clearing guides |
| `webhook_integration_guide.md` | Markdown | Webhook setup, payload structure, retry policy |
| `data_export_compliance.txt` | Text | GDPR rights, export formats, audit logs, certifications |
| `integrations_guide.md` | Markdown | Slack/Salesforce/SSO setup, troubleshooting |

---

## Example Queries

Test the agent with these 5 representative queries covering all personas and escalation scenarios:

**1. Frustrated User (Cookie/Loading Issue)**
```
Where is the guide to clear cookies? It's been an hour and nothing is loading on your interface!
```
Expected: Empathetic opening → simple numbered steps → reassurance

---

**2. Technical Expert (API Authentication)**
```
What are the header parameter requirements for your bearer token auth implementation?
```
Expected: OAuth 2.0 flow details → exact header format → error code explanations → code examples

---

**3. Business Executive (SLA/Uptime)**
```
Our operational uptime is decreasing. We need a timeline of when billing disputes are resolved.
```
Expected: Concise SLA summary → resolution timeline → business impact framing

---

**4. Technical Expert (Database Integration)**
```
I'm experiencing an issue with your database integration that's causing internal errors.
```
Expected: Error code analysis → root cause pathways → step-by-step resolution → verification steps

---

**5. Frustrated User → ESCALATION (Billing Dispute)**
```
My billing statement has unexpected duplicate charges. I demand an immediate refund!
```
Expected: **Escalation triggered** (sensitive keywords: "duplicate charges", "refund") → structured handoff JSON generated

---

## Project Structure

```
persona-support-agent/
│
├── data/                                   # Knowledge base documents
│   ├── password_reset_guide.pdf            # ← Required PDF document
│   ├── api_troubleshooting.md
│   ├── billing_policy.txt
│   ├── database_integration_guide.md
│   ├── account_management_faq.txt
│   ├── uptime_sla_policy.md
│   ├── browser_cookie_troubleshooting.txt
│   ├── webhook_integration_guide.md
│   ├── data_export_compliance.txt
│   └── integrations_guide.md
│
├── src/
│   ├── __init__.py
│   ├── config.py                           # All configuration & thresholds
│   ├── classifier.py                       # Persona detection engine
│   ├── rag_pipeline.py                     # Document ingestion + retrieval
│   ├── generator.py                        # Adaptive LLM response generator
│   └── escalator.py                        # Escalation logic + handoff JSON
│
├── app.py                                  # Streamlit web UI
├── requirements.txt                        # Python dependencies
├── .env.example                            # Environment variable template
├── .gitignore                              # Excludes .env, chroma_db, __pycache__
└── README.md                               # This file
```

---

## Known Limitations & Future Improvements

### Current Limitations

1. **Rate Limiting**: Gemini API free tier has rate limits. If many documents are indexed simultaneously, you may hit rate limit errors during ingestion. The pipeline handles retries, but large knowledge bases may require Enterprise API access.

2. **PDF Extraction Quality**: Some PDFs with complex layouts (tables, columns, images) may not extract text cleanly with `pypdf`. For production use, consider a more robust PDF parser like `pdfplumber` or Adobe PDF Services API.

3. **No Persistent User Identity**: The current implementation does not maintain user identity across sessions. Each browser session starts a fresh conversation. Integrating a user authentication layer would enable historical context.

4. **English-Only**: The persona classifier and response generator are optimized for English. Multi-language support would require language detection and separate system prompts.

5. **Keyword-Based Sensitive Topic Detection**: Escalation for sensitive topics uses keyword matching. This can have false positives (e.g., "refund policy" in a policy question). A more nuanced intent classifier would reduce false escalations.

### Planned Improvements

- **LangGraph Workflow**: Formalize the pipeline as a LangGraph state machine for better observability and conditional branching.
- **Sentiment Analysis**: Add dedicated sentiment scoring (beyond the classification step) using a fine-tuned model.
- **Multi-Turn Memory**: Integrate Redis or SQLite for persistent cross-session conversation history.
- **Feedback Collection**: Add thumbs up/down buttons in the UI to collect response quality data.
- **Confidence Dashboard**: Analytics panel showing persona distribution, escalation rates, and retrieval quality over time.
- **Human Approval Workflow**: Route escalated tickets to a live queue with human agent interface.
- **Automatic KB Expansion**: When queries result in no-retrieval escalations, flag the topic for knowledge base expansion.

---

## Submission

- **GitHub Repository**: [https://github.com/YOUR_USERNAME/persona-support-agent](https://github.com/YOUR_USERNAME/persona-support-agent)
- **Live Demo**: [Deployed URL]
- **Screen Recording**: [Loom/YouTube link — 3-8 minutes covering all 5 example queries, all 3 personas, and at least 1 escalation scenario]

---

*Built as part of the Adsparkx AI Engineering Intern Assignment.*
