# ArchNova — AI Smart House Structure Builder

Generative 2D/3D architectural floor plan studio with ML layout ranking, building code compliance, Vastu Shastra analysis, trade-wise cost estimation, A3 PDF export, and an English/Hindi/Hinglish AI Copilot.

## Prerequisites
- XAMPP MySQL running on `127.0.0.1:3306` (user `root`, empty password; DB `archnova` auto-created on startup, or import `backend/schema.sql`)
- Python 3.11+
- Node.js 18+

## Quick Start
```bash
# 1. Start XAMPP MySQL (port 3306)

# 2. Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# 3. Frontend (new terminal)
cd frontend
npm i && npm run dev
```

Open `http://localhost:5173` (API docs at `http://127.0.0.1:8000/docs`).
Demo login: `demo@archnova.com` / `demo123` (or use immediately as guest).
