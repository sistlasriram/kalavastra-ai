<<<<<<< HEAD
# AI-Powered Marketplace & Design Assistant for Handloom Weavers and Tailors

A full-stack, SQL-backed, bilingual (**Telugu & English**) platform integrating **all 14 functional modules** across **Customers**, **Tailors**, and **Handloom Weavers**, preserving the role-based entry, phone/password login & registration, OTP password reset, and Telugu voice helper.

## Implemented Modules (All 14)
1. **Consumer & Market Intelligence** (`backend/intelligence.py`, `backend/market_seed.py`)
2. **Demand Forecasting & Evaluation** (`ml_models/forecasting_eval.py`) — real holdout MAE/RMSE/MAPE metrics
3. **Weaver Resource & Feasibility Analysis** (`backend/onboarding.py`, `backend/intelligence.py`)
4. **AI Product & Textile Design Generation** (`backend/generative_design.py`) — procedural Pillow weave generator + optional `GEMINI_API_KEY` enhancement
5. **Pricing & Production Guidance** (`backend/pricing.py`)
6. **Smart Loom & Production Assistance** (`backend/loom_monitor.py`, `ml_models/acoustic_detector.py`) — WAV audio anomaly detection & visual frame inspection
7. **Tailor Design & Customization** (`backend/tailoring.py`) — fabric-to-garment matching & alteration interpreter
8. **AI Virtual Fitting & Personalized Avatar** (`backend/virtual_fitting.py`) — parametric avatar PNG generation
9. **Cutting Optimization & Waste Reduction** (`ml_models/cutting_optimizer.py`) — 2D shelf packing + SVG layout preview
10. **Marketplace & Artisan Connection** (`backend/marketplace.py`) — products, search/filters, artisan discovery, enquiries, reviews
11. **Multilingual Voice Assistant** (`backend/tts.py`, `frontend/voice-helper.js`) — Telugu (`te`) & English (`en`) TTS + Web Speech dictation
12. **AI Agent Orchestration & Recommendation** (`ai_agents/orchestrator.py`, `ai_agents/agents.py`, `ai_agents/state.py`)
13. **Order & Production Lifecycle** (`backend/marketplace.py`) — inventory checks, optional tailor assignment, status transitions
14. **Notifications & System Management** (`backend/marketplace.py`) — unread notifications, analytics & audit logs

## Database
Uses **SQLite** (`data/handloom_platform.db`, SQL relational schema in `backend/db.py`).

## Run Locally
```powershell
python backend/server.py
```
Open **http://127.0.0.1:8000/** in Microsoft Edge or Google Chrome.

## Run Automated Tests
```powershell
python tests/test_auth.py
python tests/test_phase2.py
python tests/test_customer_shop.py
python tests/test_all_modules.py
```

## Deploy on Render (Blueprint)
This repository uses Python's built-in `ThreadingHTTPServer` (`backend/server.py`) serving both the REST API, SQLite database (`backend/db.py`), media storage (`storage/`), and static frontend (`frontend/`) over a single HTTPS Web Service — zero CORS issues, no separate build step required.

1. **Important Security Step:** Rotate your `GEMINI_API_KEY` in Google AI Studio if `.env` was ever committed previously. `.env` is now ignored via `.gitignore`.
2. Push this repository to GitHub (`https://github.com/sistlasriram/handloom-ai-assistant`).
3. In **Render Dashboard → New → Blueprint**, select the repository. Render reads `render.yaml` automatically:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python backend/server.py`
   - **Health Check:** `/api/health`
4. Set secret/environment variables in Render:
   - `GEMINI_API_KEY` (required for live Gemini Voice NLU & TTS)
   - `APP_BASE_URL` (your deployed URL, e.g., `https://kalavastra-ai.onrender.com`)
   - `CORS_ALLOWED_ORIGINS` (`*` or your separate Static Site origin)
   - `HANDLOOM_DATA_DIR` (optional; set to `/var/data` if attaching a Render Persistent Disk)
5. Optional separate Static Site: If you deploy `frontend/` as a Render Static Site, set `window.KALAVASTRA_API_BASE = "https://kalavastra-ai.onrender.com"` before loading `app.js` and restrict `CORS_ALLOWED_ORIGINS` to that Static Site URL.
=======
# handloom-ai-assistant
>>>>>>> 317a6a08475b312a6e8959bcf75b46b871977bc7
