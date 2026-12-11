# AI-Email-Assistant

[![CI](https://github.com/michaelromero212/AI-Email-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/michaelromero212/AI-Email-Assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?logo=googlegemini&logoColor=white)

**AI-Email-Assistant** is an AI-powered email assistant for Microsoft 365 / Outlook. It connects to your inbox through the Microsoft Graph API, then uses Google Gemini to score every email by priority, pull out projects, invoice and ticket numbers, and deadlines, flag what still needs a reply, and answer questions about your inbox with cited sources.

Email content is never stored: messages are fetched fresh on each request, analyzed in memory, and discarded.

![Demo: the inbox is scored and tagged by AI, emails are grouped by project and by who still needs a reply, and the assistant answers "What should I handle first today?" with cited sources](screenshots/demo.gif)

<sub>Real recording of demo mode with a fictional sample inbox, analyzed live by Gemini. The wait while the model answers is trimmed.</sub>

> **No Microsoft 365 account? Click "Try the demo"** on the sign-in screen to explore the full app on a fictional sample inbox, analyzed live by Gemini. See [Demo Mode](#-demo-mode).

---

## 📸 Gallery

*All screenshots show demo mode with a fictional sample inbox.*

### Email Detail Panel
*Full email view with AI-generated priority, reason, reference tags, deadline, and reply status.*
<img src="screenshots/email-detail.jpg" width="100%" />

### Login Screen
*Sign in with Microsoft 365, or try the demo with no account needed.*
<img src="screenshots/login.jpg" width="100%" />

### Priority Inbox
*Every email scored 1–10 with a one-line reason, grouped from critical to low.*
<img src="screenshots/priority-inbox.jpg" width="100%" />

### Projects & References
*Emails grouped by detected projects, plus invoice, ticket, and order numbers.*
<img src="screenshots/projects-and-references.jpg" width="100%" />

### Reply Queue
*Emails still waiting on your response, ranked by urgency, with overdue items flagged.*
<img src="screenshots/reply-queue.jpg" width="100%" />

### AI Assistant
*Ask anything about your inbox. Every insight cites the email it came from.*
<img src="screenshots/ai-assistant.jpg" width="100%" />

---

## ✨ Features

| | |
|---|---|
| **📊 Priority Inbox** | AI scores every email 1–10 with a one-line reason, then groups them into critical / high / medium / low |
| **🏷️ Projects & References** | Groups emails by named project, and extracts identifiers you'd search for later: invoices, POs, support tickets, agreements, release versions |
| **↩ Reply Queue** | Surfaces emails that still need a response. Conversations you've already replied to are cleared automatically by checking Sent Items |
| **👤 Sender Roles** | Infers who's writing (client, manager, executive, teammate, vendor…) to weight urgency |
| **📅 Deadline Detection** | Pulls due dates out of email text, including relative ones like "by Friday" |
| **💬 AI Assistant** | Ask anything ("What deadlines are coming up?") and get a structured answer where every insight cites its source email |
| **🧪 Demo Mode** | Explore everything on a fictional sample inbox, no Microsoft account required |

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

## 🧪 Demo Mode

Want to see it without connecting a mailbox? Start the backend and frontend (see below), open [http://localhost:5173](http://localhost:5173), and click **Try the demo**.

- Loads a fictional inbox for "Alex Morgan" at a made-up company: a client escalation, an overdue invoice, roadmap requests, newsletters, and more ([`backend/demo/sample_inbox.json`](backend/demo/sample_inbox.json))
- Every email is analyzed live by Gemini, using the same prompts and code paths as a real mailbox
- Only a `GEMINI_API_KEY` is needed. The Azure settings can stay empty
- Enrichment results are cached per server process, so refreshing doesn't re-bill the API
- Demo routes require no sign-in, so set `ENABLE_DEMO=false` on any internet-facing deployment

---

## 🧰 Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, MSAL (`@azure/msal-react`), DOMPurify
- **Backend:** Python, FastAPI, httpx, Pydantic, Google Gen AI SDK
- **Integrations:** Microsoft Graph API, Google Gemini (`gemini-3.8-flash` by default, configurable per feature)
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

> Only want the demo? Skip this step and leave the Azure values empty.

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
| `GEMINI_ENRICH_MODEL` | | `gemini-3.8-flash` | Model for batch scoring and tagging |
| `GEMINI_CHAT_MODEL` | | `gemini-3.8-flash` | Model for the AI Assistant |
| `ALLOWED_ORIGINS` | | `http://localhost:5173` | Comma-separated CORS origins |
| `ENABLE_DEMO` | | `true` | Set to `false` to turn off demo mode |
| `GRAPH_BASE_URL` | | `https://graph.microsoft.com/v1.0` | Override for Microsoft national clouds |

**Frontend:** `frontend/.env.local`

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_AZURE_CLIENT_ID` | ✅ | | Application (client) ID |
| `VITE_AZURE_TENANT_ID` | ✅ | | Directory (tenant) ID |
| `VITE_REDIRECT_URI` | | `http://localhost:5173` | Must match the App Registration |
| `VITE_API_BASE` | | `http://localhost:8000` | Backend URL |
| `VITE_AZURE_AUTHORITY_HOST` | | `https://login.microsoftonline.com` | Override for Microsoft national clouds |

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
│   │   ├── ai.py                # AI Assistant Q&A
│   │   └── demo.py              # Demo mode (sample inbox, no sign-in)
│   ├── demo/
│   │   └── sample_inbox.json    # Fictional emails for demo mode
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
            ├── TagView.tsx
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
- **AI guardrails:** prompts tell the model to treat email text as data (not instructions), never to repeat passwords, codes, or card numbers, and to cite only real emails. Citations to emails that weren't provided are dropped server-side

> **Note:** Email content is sent to Google Gemini for analysis. Confirm this meets your organization's data-handling policy before connecting a work mailbox.
