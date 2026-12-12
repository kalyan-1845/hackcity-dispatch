# VCPD AI Dispatch — HACK CITY (Team `nayaka`)

AI-Powered Wanted Level & Police Response Simulator built for **HACK CITY** (Challenge 2).

## Features
- **1–5★ Wanted Level Engine:** Escalates dynamically based on AI-classified crime severity and player history.
- **LLM Incident Classification & Strategy:** Supports **Google Gemini** and **Groq** with automatic retries and a built-in tactical fallback engine.
- **Interactive Vice City Radar Map:** Clickable districts (*Ocean Beach, Downtown Vice, Starfish Island, Vice Port, Escobar Intl*) with live VCPD units (*Patrol, Interceptor, Roadblock, SWAT, Air-1 Chopper*).
- **Live AI Police Radio & Voice Controls:** Real-time dispatcher chatter with optional Web Speech TTS voice and microphone voice commands.
- **Dynamic Counter-Missions & Random Events:** Generates adaptive escape challenges and city complications.

## Quick Start
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # Optional: add GEMINI_API_KEY or GROQ_API_KEY
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000` in your browser.

## Run Tests
```bash
pytest -v
```
