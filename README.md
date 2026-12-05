# ScamLens

**ScamLens — Fraud Shield: Fighting AI-Powered Scams**

ScamLens is a scam detection and analysis project that helps users examine suspicious messages, URLs, QR-code images, and phone numbers. It combines transparent, rule-based checks with optional LLM-generated explanations to highlight warning signs, estimate risk, and recommend safer next steps.

> **Important:** ScamLens is an assistive screening tool, not a guarantee that something is safe or fraudulent. A low-risk result does not prove legitimacy. Always verify requests through an organisation's official website, app, or independently confirmed contact details.

---

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [How ScamLens Works](#how-scamlens-works)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Local Installation](#local-installation)
- [Running ScamLens](#running-scamlens)
- [Configuration](#configuration)
- [API Endpoints](#api-endpoints)
- [Data and Privacy](#data-and-privacy)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Future Improvements](#future-improvements)
- [Contributing](#contributing)
- [License](#license)

---

## Features

### Multi-input scam analysis

- **Message analyser:** Examine suspicious SMS messages, emails, chat messages, and call transcripts.
- **URL checker:** Inspect a URL for suspicious patterns and warning indicators.
- **QR / image scanner:** Upload an image containing a QR code and inspect the decoded destination when one can be extracted.
- **Phone checker:** Check phone-number formatting and available risk indicators.

### Explainable risk assessment

- Produces a risk score from `0–100`.
- Groups results into **Low**, **Moderate**, **High**, and **Critical** risk levels.
- Highlights evidence-backed indicators such as urgency, threats, secrecy, impersonation, payment pressure, and requests for sensitive information.
- Provides recommendations intended to help users decide what to verify next.
- Keeps deterministic evidence and scoring authoritative; an LLM explanation does not independently override the rule-based risk result.

### Accounts and dashboard

- Account registration, login, logout, and session-based authentication.
- Guest access to the analysis tools.
- Persistent analysis history for signed-in users.
- Dashboard summaries and risk distribution.
- Analysis result export as JSON.
- Account and session functionality backed by the configured database.

### Optional language-model explanations

- Rule-based detection is the default foundation.
- Optional **Ollama** integration for local model-assisted explanations.
- Optional **Groq** integration when an API key is configured.
- The LLM is an explanatory layer; deterministic checks remain the source of the risk score.

---

## Screenshots

The following screenshots show the ScamLens interface.

| Home page | Analysis workspace |
| --- | --- |
| ![Home page](screenshots/home.png) | ![Analysis workspace](screenshots/analysis.png) |

| Dashboard | Sign-up page |
| --- | --- |
| ![Dashboard](screenshots/dashboard.png) | ![Sign-up page](screenshots/sign-up.png) |

---

## How ScamLens Works

ScamLens uses a two-stage approach for message analysis:

1. **Approach analysis** — examines the communication channel, claimed identity, impersonation target, and requested actions.
2. **Hook analysis** — looks for manipulation techniques such as urgency, fear, threats, secrecy, advance-fee pressure, and OTP-related pressure.

The detection engine combines the extracted indicators into a risk assessment and presents the evidence and recommended precautions to the user.

For URL, QR-image, and phone-number inputs, ScamLens applies the corresponding input-specific checks. The checks are intended to identify warning signs; they do not replace independent verification.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, JavaScript, CSS, lucide-react |
| Backend | Python 3.12, Flask, Flask-CORS |
| Database | SQLite for local development; PostgreSQL support for deployment |
| Detection | Rule-based / deterministic detection engine |
| Optional AI | Ollama and Groq |
| Image / QR processing | OpenCV, Pillow, QR decoding utilities |
| Phone validation | phonenumbers |
| Production server | Gunicorn |
| Deployment configuration | Render (backend) and Vercel (frontend) |

---

## Project Structure

```text
ScamLens/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── account.py
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── routes.py
│   ├── detection/
│   ├── tests/
│   ├── .env.example
│   ├── Procfile
│   ├── requirements.txt
│   ├── run.py
│   └── migrate_sqlite_to_postgres.py
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── .env.example
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
├── screenshots/
│   ├── home.png
│   ├── analysis.png
│   ├── dashboard.png
│   └── sign-up.png
├── render.yaml
└── README.md
```

The tree highlights the main project areas; individual files may vary as development continues.

---

## Prerequisites

Install the following before running the project:

- Python 3.12 recommended.
- Node.js and npm.
- Git.
- Windows PowerShell (commands below use PowerShell syntax).

Optional:

- Ollama, if you want to run a supported local language model.
- A Groq API key, if you want to use the Groq provider.
- PostgreSQL, if you are configuring the PostgreSQL deployment setup. Local development can use SQLite.

---

## Local Installation

Clone the repository and open the project folder:

```powershell
git clone https://github.com/JoelJustin006/scamlens_001.git
cd scamlens_001
```

### 1. Set up the backend

```powershell
cd backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

Copy-Item .env.example .env
```

If PowerShell blocks virtual-environment activation, you can run the backend using the virtual environment's Python executable directly, as shown in the next section.

### 2. Set up the frontend

Open a second PowerShell terminal from the project root:

```powershell
cd frontend
npm install
```

---

## Running ScamLens

Run the backend and frontend in two separate terminals.

### Terminal 1 — Flask backend

From the `backend` directory:

```powershell
.\.venv\Scripts\python.exe run.py
```

The backend runs at:

```text
http://127.0.0.1:5001
```

Check the backend health endpoint:

```text
http://127.0.0.1:5001/api/health
```

### Terminal 2 — React frontend

From the `frontend` directory:

```powershell
npm run dev
```

Open the local website:

```text
http://localhost:5174
```

The Vite development configuration proxies `/api` requests to the local Flask backend. Keep both development servers running while using the application.

---

## Configuration

### Backend environment

Copy `backend/.env.example` to `backend/.env` and review the available settings. Use the example file as the source of truth for the exact variable names supported by your current checkout.

Common configuration areas include:

- Flask environment and session secret.
- Database connection settings.
- Allowed frontend origin / CORS settings.
- LLM provider selection.
- Optional Ollama model and service settings.
- Optional Groq API key.

> Never commit `.env` files, API keys, database passwords, or session secrets. Keep secrets in local environment files or your deployment provider's secret/environment-variable settings.

### Frontend environment

Review `frontend/.env.example` for the frontend environment variables. For a deployed frontend, configure its API base URL to point to the deployed backend service, then rebuild and redeploy the frontend.

---

## API Endpoints

The backend exposes the following main endpoints:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Reports API and persistence health |
| `POST` | `/api/analyze` | Analyses a suspicious message or text |
| `POST` | `/api/check-url` | Checks a submitted URL |
| `POST` | `/api/scan-image` | Scans an uploaded image for a QR destination |
| `POST` | `/api/check-phone` | Checks a submitted phone number |
| `POST` | `/api/auth/register` | Registers a user |
| `POST` | `/api/auth/login` | Authenticates a user |
| `POST` | `/api/auth/logout` | Ends the current session |
| `GET` | `/api/auth/me` | Returns the current authentication state |

Protected account/history endpoints require an authenticated session. For request payloads and response schemas, refer to the current backend route implementation.

### Health check

Open `http://127.0.0.1:5001/api/health` while the backend is running. A healthy response should indicate that the service is available and report the current detection and persistence status.

---

## Data and Privacy

- Local development uses SQLite unless a PostgreSQL database URL is configured.
- Signed-in users' analysis records are associated with their accounts.
- Guest analyses are not stored as registered-user history.
- Analysis results may contain sensitive information copied from messages, URLs, or other inputs. Avoid submitting real passwords, OTPs, full payment-card details, or other secrets.
- Do not expose database credentials, API keys, or session secrets in source control, screenshots, logs, or public issue reports.

---

## Testing

### Backend tests

From the `backend` directory:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Frontend production build

From the `frontend` directory:

```powershell
npm run build
```

To run the frontend locally in development mode:

```powershell
npm run dev
```

---

## Troubleshooting

### The website opens but shows “API Offline”

1. Confirm the Flask backend is running in its own terminal.
2. Open `http://127.0.0.1:5001/api/health` directly.
3. If the health endpoint fails, read the backend terminal output and fix that error first.
4. Confirm the frontend is using the expected local API proxy / API base URL.
5. Restart the backend and frontend after changing environment variables.

### `ModuleNotFoundError` when starting the backend

Make sure the virtual environment is active and install the dependencies:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Frontend dependency or build errors

From the `frontend` directory:

```powershell
npm install
npm run build
```

### Login or registration fails

- Confirm the backend health endpoint is available.
- Check the browser Developer Tools Network tab for the failing `/api/auth/...` request and its response.
- Check the backend terminal for the corresponding error.
- Confirm the frontend API base URL and CORS origin match the address from which the frontend is being served.
- Do not delete the SQLite database as a troubleshooting shortcut; it may contain existing account or analysis data.

---

## Future Improvements

Potential areas for continued development:

- Broader scam-pattern coverage and improved multilingual detection.
- More robust URL reputation and domain-intelligence integrations.
- Stronger QR destination analysis and image preprocessing.
- More detailed evidence explanations and downloadable reports.
- Additional privacy controls and configurable data-retention options.
- Expanded automated tests and deployment monitoring.

---

## Contributing

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make focused changes and add or update tests.
4. Run the backend tests and frontend production build.
5. Open a pull request describing the changes.

Please do not include secrets, private user data, or real scam victims' personal information in issues or test fixtures.

---

## License

No license has been specified yet. Unless a license is added to this repository, all rights remain with the copyright holder and reuse is not automatically granted.
