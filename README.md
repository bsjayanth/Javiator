# Javiator — AI-Powered Logistics Intelligence Control Tower

Javiator is a full-stack logistics dispatch, route optimization, and fleet telemetry control-tower application built with **Django REST Framework**, **Django Channels (WebSockets)**, **Celery**, **scikit-learn**, **SciPy**, **PostgreSQL**, **Redis**, and **Next.js 16 (TypeScript)**.

> **Honest scope note:** This repository is a portfolio demonstration and simulation platform, not a production TMS. The ML ETA regressor is trained on a deterministic **synthetic Bengaluru corridor dataset** (clearly documented in `backend/dispatch/ml/dataset.py`, not proprietary fleet logs), and vehicle movement is simulated along decoded OpenRouteService road polylines rather than ingested from live GPS hardware.

---

## System Architecture

```mermaid
flowchart LR
  UI["Next.js 16 UI (javiator-ui)"] -->|"HTTPS + Bearer JWT (Silent Refresh)"| API["Django 5.2 + DRF + Daphne ASGI"]
  UI -->|"WSS + JWT (?token=...)"| API
  API --> ML["scikit-learn GradientBoosting ETA & Delay Risk (<2ms)"]
  API --> OPT["SciPy Hungarian Global Matcher + 2-Opt Multi-Stop Sequencer"]
  API --> COP["DB-Grounded Operations Copilot (Gemini API / Telemetry Fallback)"]
  API --> DB[("PostgreSQL")]
  API --> CACHE["LRU Route Cache + OpenRouteService API"]
  API -.->|"Local Docker Compose"| REDIS[("Redis + Celery Worker/Beat")]
```

### Repository Structure

```text
Javiator/
├── backend/
│   ├── config/                   # 12-factor settings, URLs, ASGI/WSGI, JWT WS auth, Celery, health probes
│   ├── accounts/                 # Custom User model, RBAC permissions, register/me, `seed_demo` command
│   ├── users/                    # JWT login & refresh-token logout blacklisting (/api/users/)
│   ├── fleet/                    # Vehicle models, read-only telemetry serializer, KPIs, tick & WS consumer
│   ├── orders/                   # Order models, event-driven dispatch, batch optimize API, WS consumer
│   ├── dispatch/
│   │   ├── ml/                   # scikit-learn ETA & delay-risk training, inference, and model_metrics.json
│   │   ├── optimizer.py          # SciPy Hungarian global solver + multi-stop 2-opt sequencer + benchmarks
│   │   ├── routing.py            # OpenRouteService client with bounded LRU coordinate cache
│   │   ├── services.py           # Atomic select_for_update() assignment & multi-stop polyline builder
│   │   ├── tasks.py              # Auto-dispatch sweep & deduplicated alerts
│   │   └── management/commands/  # `train_eta_model` reproducible training & evaluation command
│   ├── tracking/                 # Simulated polyline telemetry progression & WebSocket broadcasting
│   ├── analytics/                # Live SQL aggregations, model metrics, insights, & Operations Copilot
│   ├── notifications/            # Deduplicated operational alert APIs
│   ├── Dockerfile                # Slim non-root Python 3.11 image with build-time ML model artifact
│   └── start.sh                  # Migrate, optional auto-seed, and Daphne startup entrypoint
├── javiator-ui/                  # Next.js 16 + React 19 + TypeScript + Tailwind 4 + Leaflet + Recharts
├── .github/workflows/ci.yml      # Automated Django tests + Next.js typecheck, lint & production build
├── render.yaml                   # Render Free-Tier Blueprint
├── docker-compose.yml            # Full local stack (Daphne, Celery worker/beat, Redis, PostGIS/Postgres)
├── CHANGELOG.md                  # Commit-aligned history from May 2026 onward
└── .env.example                  # Safe environment-variable template
```

---

## Core Intelligence & Engineering Highlights

| Pillar | Implementation & Verified Metrics |
| --- | --- |
| **1. Predictive ETA & Delay Risk (`scikit-learn`)** | `GradientBoostingRegressor` trained on deterministic synthetic Bengaluru corridor trips via `python manage.py train_eta_model`. Held-out 600-trip evaluation achieves **4.51 min MAE** vs. **14.89 min** naive `distance * 3` baseline (**69.7% MAE reduction**, **R² = 0.9644**, ~1 ms inference). Surfaces `delay_risk` (`low`/`medium`/`high`) and top contributing factors per order. |
| **2. Global Dispatch & Multi-Stop Optimization (`SciPy`)** | `scipy.optimize.linear_sum_assignment` (Hungarian algorithm) solves global vehicle-to-order matching over an ML-informed multi-factor cost matrix (deadhead km, predicted ETA, fuel, capacity fit, priority) and benchmarks every run against a greedy nearest-vehicle baseline (`POST /api/orders/optimize-dispatch/`). Precedence-preserving 2-opt sequences multi-order pickup/drop clusters. |
| **3. DB-Grounded Operations Copilot** | `GET /api/analytics/insights/` and `POST /api/analytics/copilot/` ground answers in live PostgreSQL vehicle/order/ML-risk snapshots. Uses optional free-tier Gemini REST API (`GEMINI_API_KEY`) and degrades transparently to a deterministic telemetry rule engine (`mode: "gemini_grounded"` vs. `"telemetry_fallback"`). |
| **4. JWT Auth, RBAC & Real-Time WebSockets** | SimpleJWT login, rotated refresh tokens with `token_blacklist`, server-side logout revocation (`POST /api/users/logout/`), deduplicated silent frontend token refresh, server-enforced 4-role DRF RBAC (`admin`, `manager`, `driver`, `client`), read-only telemetry fields, and JWT-authenticated WebSockets (`ws/fleet/`, `ws/orders/`, `4401` on invalid/missing token). |
| **5. Live SQL Analytics & Demo UX** | Real PostgreSQL aggregations (`Count`, `Avg`, `Sum`, `Q`) powering Recharts pie/bar charts, driver leaderboard, ML & optimizer benchmark cards, `python manage.py seed_demo`, one-click demo role login, Bengaluru order route presets, and live `/healthz/` cold-start status indicator. |

---

## Local Development Setup

### 1. Environment Variables
Copy the placeholder template and configure your local values (never commit `.env`):

```bash
cp .env.example .env
```

### 2. Run Full Stack with Docker Compose
```bash
docker compose up --build
```

Seed demo accounts (`demo_admin`, `demo_manager`, `demo_driver`, `demo_client`) and sample Bengaluru fleet/orders:

```bash
docker compose exec web python manage.py seed_demo
```

### 3. Run the Next.js Frontend
```bash
cd javiator-ui
npm install
npm run dev
```

Open `http://localhost:3000/login` and use the **One-Click Demo Roles** or your own credentials.

---

## Testing & Verification

```bash
# Backend checks, ML training & automated Django test suite (14 tests, in-memory SQLite)
DATABASE_URL=sqlite:///:memory: CHANNEL_LAYER_BACKEND=memory DEBUG=True python backend/manage.py check
DATABASE_URL=sqlite:///:memory: CHANNEL_LAYER_BACKEND=memory DEBUG=True python backend/manage.py train_eta_model
DATABASE_URL=sqlite:///:memory: CHANNEL_LAYER_BACKEND=memory DEBUG=True python backend/manage.py test accounts dispatch analytics orders -v 2

# Frontend typecheck, lint & production build
cd javiator-ui
npx tsc --noEmit
npm run lint
npm run build
```

---

## Free-Tier Render Deployment Guide (`render.yaml`)

This repository includes a ready-to-use [render.yaml](render.yaml) Blueprint designed around Render's free tier:

1. Push this repo to GitHub and create a new **Blueprint** on Render pointing to the repository.
2. In Render's dashboard, set optional secrets on `javiator-api`:
   - `ORS_API_KEY` (OpenRouteService free tier — if omitted, `ALLOW_SYNTHETIC_ROUTE_FALLBACK=True` keeps the demo working with interpolated routes)
   - `GEMINI_API_KEY` (optional free Gemini API key — if omitted, the Operations Copilot runs in deterministic `telemetry_fallback` mode)
3. Update `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and `NEXT_PUBLIC_API_URL` if your Render service URLs differ from the defaults in `render.yaml`.

### Free-Tier Tradeoffs (Transparent Notes)
- **Cold starts:** Render Free Web Services sleep after 15 minutes of inactivity (~30–50s wake-up on the first request). The `/login` page pings `/healthz/` and shows a wake-up status indicator.
- **No free background workers:** On Render Free, `FREE_TIER_DEMO_MODE=True` runs dispatch inline on order creation, `CHANNEL_LAYER_BACKEND=memory` handles single-instance WebSockets, and the **Step GPS** button (`POST /api/fleet/tick/`) advances simulated vehicles on demand. Multi-worker Celery + Redis remains intact in `docker-compose.yml`.
- **30-day free Postgres expiration:** Render Free PostgreSQL expires 30 days after creation (`AUTO_SEED_DEMO=True` re-seeds cleanly if recreated). For a permanent CV link without 30-day resets, point `DATABASE_URL` at a non-expiring free PostgreSQL provider (such as Neon Free) and remove the `databases:` section from `render.yaml`.

For commit-level project history since May 2026, see [CHANGELOG.md](CHANGELOG.md).
