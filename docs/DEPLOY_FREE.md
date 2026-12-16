# Free Online Deployment Guide ($0/mo Architecture)

## Platform Comparison & Measured Memory Footprint

Although this app orchestrates three NVIDIA Nemotron models, **all LLM inference runs remotely over HTTPS via NVIDIA NIM APIs** (zero local GPU required). Because ChromaDB uses its built-in **ONNX `all-MiniLM-L6-v2`** embeddings with **zero PyTorch / `sentence-transformers` dependency**, measured backend WorkingSet RSS memory on startup + ChromaDB query + LangGraph initialization is **`~172 MB`** (`133.1 MB` after FastAPI + DB init, `169.9 MB` after ChromaDB ONNX query, `171.9 MB` after LangGraph init).

| Platform | Free Resources | Fits This Stack? | Notes |
| :--- | :--- | :---: | :--- |
| **Hugging Face Spaces (Docker SDK — Backend)** | **16 GB RAM**, 2 vCPU, 50 GB disk | **Yes (Best Backend)** | Zero credit card, ample RAM headroom, sleeps after 48h idle; auto-reseeds ChromaDB from Supabase on boot |
| **Streamlit Community Cloud (Frontend)** | ~1 GB RAM, native Streamlit CI | **Yes (Best Frontend)** | Free forever, connects to HF Spaces backend via `st.secrets["API_URL"]` |
| **Render Free Web Service** | **512 MB RAM**, sleeps at 15 min | **Supported** | Fits within 512 MB (`~172 MB` measured baseline, `GET /health`, `PORT` env var, startup ChromaDB reseed); ~30–50s cold starts |
| **Railway** | $5 30-day trial, then $5/mo min | **No ongoing free tier** | Not free after trial ends |

---

## Pre-Deployment Checklist Implemented

1. **Secrets Hygiene:** `.env`, `chroma_data/`, `logs/`, and `.streamlit/secrets.toml` are in `.gitignore`. Zero secrets appear in tracked files or git history. `.env.example` documents placeholders only.
2. **Environment Config & Health Checks:** `PORT`, `API_URL`, `FRONTEND_URL`, `CORS_ORIGINS`, and `DEMO_CHAT_RATE_LIMIT_PER_HOUR` are read from environment variables; both `GET /health` and `GET /api/v1/health` are active.
3. **Ephemeral Vector Reseed:** `DatabaseManager.reseed_chroma_if_empty()` runs on startup in `lifespan` to rebuild local ChromaDB embeddings from Supabase tasks whenever ephemeral container storage resets.
4. **Lightweight ONNX Embeddings (Zero PyTorch):** Verified `torch` and `sentence-transformers` are absent from `requirements.txt` and runtime; ChromaDB uses built-in ONNX `all-MiniLM-L6-v2` directly.
5. **Public Demo Protection:**
   - **Per-session hourly cap (`20` chats/hour default):** Enforced server-side in `backend/api/routes.py` (`X-Session-ID` header / client IP sliding window, returning HTTP `429`), tracked via `GET /api/v1/agent/quota` and shown in AI Agent Studio (`Quota: X/20/hr`).
   - **Reset Demo Data button:** Available in the sidebar and Settings (`POST /api/v1/demo/reset`) to restore clean starter tasks in Supabase + ChromaDB.
   - **Spend-limited demo key:** Provision a dedicated spend-capped NVIDIA NIM demo API key before sharing the public URL, and keep `LANGFUSE_TRACING_ENABLED=False`.

---

## Step 1: Deploy Backend on Hugging Face Spaces (Free Docker, 16 GB RAM)

1. Create a new Space at `https://huggingface.co/new-space` with **Docker** SDK (`Blank`) and **CPU basic · 2 vCPU · 16 GB · FREE**.
2. Push this repository (`Dockerfile` listens on port `7860` under UID `1000`).
3. Add **Secrets** in Space Settings: `NVIDIA_API_KEY` *(use a dedicated spend-capped demo key)*, `NVIDIA_SUPER_VL_API_KEY`, `NVIDIA_LIGHTNING_API_KEY`, `NVIDIA_ULTRA_API_KEY`, `SUPABASE_URL`, `SUPABASE_API_KEY`.
4. Add **Variables**: `LLM_PROVIDER=nvidia`, `NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1`, `NVIDIA_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b`, `FRONTEND_URL=https://<your-app>.streamlit.app`, `CORS_ORIGINS=https://<your-app>.streamlit.app`, `DEMO_CHAT_RATE_LIMIT_PER_HOUR=20`, `LANGFUSE_TRACING_ENABLED=False`.
5. Verify health endpoint: `https://<your-hf-user>-<your-space>.hf.space/health`.

## Step 2: Deploy Frontend on Streamlit Community Cloud

1. Open `https://share.streamlit.io` (or **Manage app → Settings → General**).
2. Set:
   - **Repository / Branch:** `suhasrv/task_manager_ai_agent` (`main`)
   - **Main file path:** `frontend/app.py` *(Streamlit Cloud automatically picks up [`frontend/requirements.txt`](../frontend/requirements.txt) next to `frontend/app.py`, skipping heavy backend dependencies in root `requirements.txt`)*
   - **Python version (Advanced settings → Python version):** **`3.12`** *(Recommended; avoids Python 3.14 source builds, though `frontend/requirements.txt` resolves binary wheels on both 3.12 and 3.14)*
3. Configure **Secrets** (`st.secrets` takes priority over env vars; supports `API_BASE_URL` or `API_URL`):
   ```toml
   API_BASE_URL = "https://<your-render-or-hf-service>/api/v1"
   ```
4. If updating an existing Streamlit Cloud app that lacked the Python `3.12` selector in Settings, **Delete app → Redeploy** choosing `3.12` under Advanced settings.
