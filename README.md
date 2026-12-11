# AI-Email-Assistant

[![CI](https://github.com/michaelromero212/AI-Email-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/michaelromero212/AI-Email-Assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?logo=googlegemini&logoColor=white)

**AI-Email-Assistant** is an AI-powered email triage tool for government contractors. It connects to your Microsoft 365 / Outlook inbox through the Microsoft Graph API, then uses Google Gemini to score every email by priority, detect contract and task-order references, flag what still needs a reply, and answer questions about your inbox with cited sources.

Email content is never stored: messages are fetched fresh on each request, analyzed in memory, and discarded.

---

## 📸 Gallery

### Email Detail Panel
*Full email view with AI-generated priority, tags, deadlines, and reply status.*
<img src="screenshots/email-detail.jpg" width="100%" />

### Login Screen
*Secure Microsoft 365 OAuth sign-in.*
<img src="screenshots/login.jpg" width="100%" />

### Priority Dashboard
*Every email scored 1–10 and sorted by urgency.*
<img src="screenshots/priority-inbox.jpg" width="100%" />

### Contract Tags View
*Auto-detected contract numbers (TO-12, GS-35F) and project tags.*
<img src="screenshots/contracts-and-projects.jpg" width="100%" />

### Reply Queue
*Emails still waiting on a response, ranked by urgency and sender role.*
<img src="screenshots/reply-queue.jpg" width="100%" />

### AI Assistant Chat
*Freeform Q&A over your inbox with cited sources.*
<img src="screenshots/ai-assistant.jpg" width="100%" />

*(More views are in the [`screenshots/`](screenshots) directory.)*

---

## ✨ Features

| | |
|---|---|
| **📊 Priority Inbox** | AI scores every email 1–10 with a one-line reason, then groups them into critical / high / medium / low |
| **🏷️ Contracts & Projects** | Detects contract numbers, task orders, and CLIN/CDRL/PWS references (TO-12, GS-35F-0001, N00014-24-C-1234…) and named projects |
| **↩ Reply Queue** | Surfaces emails that still need a response. Conversations you've already replied to are cleared automatically by checking Sent Items |
| **👤 Sender Roles** | Recognizes Contracting Officers, CORs, PMs, TPOCs, and other stakeholders to weight urgency |
| **📅 Deadline Detection** | Pulls due dates out of email text, including relative ones like "by Friday" |
| **💬 AI Assistant** | Ask anything ("What deadlines are coming up?") and get a structured answer where every insight cites its source email |
| **🏛️ GCC High Ready** | Switch to government cloud endpoints with two environment variables, no code changes |

---

## 🏗️ How It Works

```mermaid
flowchart LR
    U[User] -->|Sign in| MSAL[React + MSAL<br/>localhost:5173]
    MSAL -->|Bearer token| API[FastAPI backend<br/>localhost:8000]
    API -->|Fetch inbox + sent items| G[Microsoft Graph API]
    API -->|Score, tag, answer| AI[Google Gemini]
    API -->|Enriched emails| MSAL
```

1. The user signs in with Microsoft 365 in the browser (delegated `Mail.Read` permission, so each user sees only their own mail).
2. The frontend sends the short-lived access token to the FastAPI backend, refreshing it silently when it expires.
3. The backend fetches the inbox and sent items from Microsoft Graph in parallel.
4. Gemini enriches the whole batch in a single call. Results are validated and normalized, so malformed AI output never breaks the UI.
5. If the AI provider is unavailable, emails still load and a banner explains why.

---

## 🧰 Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, MSAL (`@azure/msal-react`), DOMPurify
- **Backend:** Python, FastAPI, httpx, Pydantic, Google Gen AI SDK
- **Integrations:** Microsoft Graph API, Google Gemini (`gemini-2.5-flash` for enrichment, `gemini-2.5-pro` for chat; both configurable)
- **Quality:** pytest test suite and GitHub Actions CI

---

## 🚀 Getting Started

### Prerequisites

- Node.js 20.19+
- Python 3.11+
- A Microsoft 365 account and an Azure App Registration (steps below)
- A [Gemini API key](https://aistudio.google.com/apikey)

### 1. Azure App Registration

1. Go to [portal.azure.com](https://portal.azure.com) → **Microsoft Entra ID** → **App registrations** → **New registration**
2. Name: `AI-Email-Assistant`
3. Redirect URI: `http://localhost:5173` (platform: **Single-page application**)
4. Under **API permissions**, add these Microsoft Graph → **Delegated** permissions:
   - `User.Read`
   - `Mail.Read`
   - `Mail.ReadBasic`
5. Copy the **Application (client) ID** and **Directory (tenant) ID** from the Overview page

### 2. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # then add your GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

Check it's running at [http://localhost:8000/health](http://localhost:8000/health). Interactive API docs are at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Frontend

```bash
cd frontend
npm install

cp .env.example .env.local      # then add your Azure client + tenant IDs
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) and sign in.

---

## ⚙️ Configuration

**Backend:** `backend/.env`

| Variable | Required | Default | Description |
|---|---|---|---|
| `GEMINI_API_KEY` | ✅ | | Google Gemini API key |
| `GEMINI_ENRICH_MODEL` | | `gemini-2.5-flash` | Model for batch scoring and tagging |
| `GEMINI_CHAT_MODEL` | | `gemini-2.5-pro` | Model for the AI Assistant |
| `ALLOWED_ORIGINS` | | `http://localhost:5173` | Comma-separated CORS origins |
| `GRAPH_BASE_URL` | | `https://graph.microsoft.com/v1.0` | Use `https://graph.microsoft.us/v1.0` for GCC High |

**Frontend:** `frontend/.env.local`

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_AZURE_CLIENT_ID` | ✅ | | Application (client) ID |
| `VITE_AZURE_TENANT_ID` | ✅ | | Directory (tenant) ID |
| `VITE_REDIRECT_URI` | | `http://localhost:5173` | Must match the App Registration |
| `VITE_API_BASE` | | `http://localhost:8000` | Backend URL |
| `VITE_AZURE_AUTHORITY_HOST` | | `https://login.microsoftonline.com` | Use `https://login.microsoftonline.us` for GCC High |

---

## 🧪 Testing

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

The tests mock Microsoft Graph and Gemini, so they run offline with no credentials. CI runs them along with a production frontend build on every push.

---

## 📁 Project Structure

```
AI-Email-Assistant/
├── backend/
│   ├── main.py                  # FastAPI app, CORS, error handling
│   ├── requirements.txt
│   ├── models/
│   │   └── schemas.py           # Pydantic models
│   ├── routes/
│   │   ├── auth.py              # Bearer-token dependency
│   │   ├── emails.py            # Email fetch + enrichment
│   │   └── ai.py                # AI Assistant Q&A
│   ├── services/
│   │   ├── graph_service.py     # Microsoft Graph client
│   │   └── ai_service.py        # Gemini prompts, parsing, validation
│   └── tests/                   # pytest suite
└── frontend/
    └── src/
        ├── App.tsx              # Layout, auth gate, tab routing
        ├── hooks/
        │   ├── useAuth.ts       # MSAL sign-in + silent token refresh
        │   └── useEnrichedEmails.ts
        ├── lib/
        │   ├── api.ts           # Authenticated fetch helper
        │   └── msalConfig.ts    # Azure AD config
        └── components/
            ├── PriorityDashboard.tsx
            ├── ContractTagView.tsx
            ├── ReplyQueue.tsx
            ├── ChatPanel.tsx
            └── EmailDetailPanel.tsx
```

---

## 🔒 Security & Privacy

- **No storage:** email data is fetched per request, analyzed in memory, and discarded
- **Delegated auth:** each user sees only their own mailbox, using short-lived OAuth tokens kept in session storage
- **Sanitized rendering:** email HTML is sanitized with DOMPurify before display, so scripts, forms, and style injection from senders are stripped
- **Locked-down CORS:** only the configured frontend origin can call the API
- **AI guardrails:** prompts instruct the model never to repeat credentials or SSNs, to flag content that may exceed CUI, and to cite only real emails. Citations to emails that weren't provided are dropped server-side
- **Gov cloud:** for GCC High, set `GRAPH_BASE_URL` and `VITE_AZURE_AUTHORITY_HOST` (see Configuration above)

> **Note:** Email content is sent to Google Gemini for analysis. Confirm this meets your organization's data-handling policy before connecting a work mailbox.
