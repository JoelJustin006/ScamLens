# ScamLens

ScamLens is a hackathon project focused on scam detection and analysis, initialized with a clean separation between a Python/Flask backend and a React/Vite frontend.

## Folder Structure

```text
ScamLens/
├── backend/
│   ├── .venv/
│   ├── app/
│   │   └── __init__.py
│   ├── detection/
│   │   └── __init__.py
│   ├── run.py
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
└── README.md
```

## Technology Stack

- **Backend:** Python 3.12, Flask, Flask-CORS, python-dotenv
- **Frontend:** React, Vite, lucide-react
- **Optional LLM Providers (configured in `.env`):** Rules (default), Groq API, Ollama (`http://localhost:11434`, `qwen2.5:3b`)

## Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- (Optional) Ollama running locally for local LLM inference in future phases

## Installation

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
```

## Running the Application (Windows PowerShell)

### Start the Flask Backend (Port 5001)

```powershell
cd backend
.\.venv\Scripts\python.exe run.py
```

The API will be available at `http://localhost:5001`.

### Start the Vite Frontend (Port 5174)

```powershell
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:5174` and proxies `/api` requests to `http://localhost:5001`.

## API Endpoints

### `GET /api/health`

Health check endpoint for the ScamLens API.

**Response (`200 OK`):**

```json
{
  "status": "ok",
  "service": "ScamLens API"
}
```
