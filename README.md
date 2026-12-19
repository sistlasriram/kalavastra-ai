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
python tests/test_all_modules.py
```
=======
# handloom-ai-assistant
>>>>>>> 317a6a08475b312a6e8959bcf75b46b871977bc7
