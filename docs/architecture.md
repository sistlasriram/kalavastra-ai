# System Architecture & 14-Module Reference

## 1. Layered Architecture
1. **Presentation Layer (`frontend/`)**: Responsive HTML/CSS/JS SPA with bilingual Telugu (`te`) & English (`en`) UI, SVG time-series charts, cutting roll visualizations, and Web Speech + `/api/tts` audio assistant.
2. **API & Authentication Layer (`backend/server.py`, `backend/auth.py`)**: REST API with PBKDF2-HMAC password hashing, Bearer session tokens, OTP reset, and role-based access control (`customer`, `tailor`, `weaver`).
3. **Business Logic Layer (`backend/onboarding.py`, `backend/pricing.py`, `backend/tailoring.py`, `backend/marketplace.py`)**: Onboarding, pricing rules, fabric-to-garment matching, marketplace CRUD, order lifecycle, notifications, and audit logs.
4. **AI Agent Orchestration Layer (`ai_agents/`)**: Conditional multi-agent supervisor workflow (`orchestrator.py`, `agents.py`, `state.py`) with retry handling, human approval checkpoints, and persistent `agent_runs` & `recommendations`.
5. **Generative AI & ML Layer (`backend/generative_design.py`, `backend/intelligence.py`, `backend/loom_monitor.py`, `backend/virtual_fitting.py`, `ml_models/`)**:
   - **Forecasting (`ml_models/forecasting_eval.py`)**: OLS trend + seasonal anchor with real holdout MAE/RMSE/MAPE evaluation.
   - **Acoustic Anomaly Detection (`ml_models/acoustic_detector.py`)**: WAV signal preprocessing (RMS, crest factor, ZCR, FFT high-frequency energy ratio).
   - **2D Cutting Optimization (`ml_models/cutting_optimizer.py`)**: First-Fit Decreasing Height shelf packing with rotation.
   - **Generative Textile & Virtual Fitting (`Pillow` + optional `GEMINI_API_KEY`)**: Generates PNG woven textile concepts and measurement-scaled garment previews in `storage/`.
6. **Data & Storage Layer (`backend/db.py`, `data/handloom_platform.db`, `storage/`)**: Normalized SQLite SQL database with foreign keys, indexes, and disk-backed media storage.

## 2. External Dependency Boundaries
- **SMS OTP**: Defaults to `SMS_PROVIDER=dev` (logs OTP to server stdout and returns `dev_otp` for testing). Integrate Twilio/Fast2SMS in `auth.dispatch_sms_otp` for production SMS.
- **External Generative LLM**: Uses local procedural weave rendering by default; activates Gemini prompt refinement when `GEMINI_API_KEY` is provided.
- **Loom Sensors**: Operates on uploaded `.wav` audio and loom images (or generated sample test recordings) when physical microphone/camera IoT hardware is not attached.
