# Uruguay Guide 🇺🇾

A small, stateless, multilingual AI assistant for people considering Uruguay (residency, nationality, cities, cost of living, banking, ...). React + FastAPI, shipped as one Docker image.

```
User → FastAPI → keyword scope check → optional official-source retrieval → one LLM call → answer (+ sources)
```

- **No LLM for UI or language selection**: static strings live in `frontend/src/i18n/*.json`; the chosen language and the conversation live only in memory, so every visit (or reload) starts at the language picker with a fresh conversation. The language is sent with each chat request, where it goes into the (short) system prompt. **New conversation** also returns to the language picker, so the language can only change between conversations.
- **Scope check** (`backend/app/services/scope.py`): multilingual keyword categories. Clearly unrelated prompts get a local reply, with no LLM call. Ambiguous text goes to the LLM.
- **Official sources** (`backend/app/knowledge/`): every in-scope answer returns `sources`. For legal categories (nationality, citizenship, residency, immigration, documents, taxes) the backend fetches a curated allowlist of `gub.uy` / `impo.com.uy` / `corteelectoral.gub.uy` pages (cached 6 h, truncated), passes them to the LLM as context and returns them with `retrieved_at`. Other categories return the matching official links only, with no fetch and no `retrieved_at` — those answers are not grounded in retrieved text. Users can never supply URLs, so there is no SSRF surface. If retrieval fails, links are still returned and the prompt tells the model to say the info must be verified.
- **Current date**: the system prompt states today's date, so the model does not present older rules, prices or fees as current and says which year a figure refers to.
- **Cost controls**: message ≤ 2000 chars, last 6 history messages, `max_tokens` cap, short prompt, one completion per question, 10 req/min/IP.
- **Usage & Costs** (`/costs-control`, admin only): token usage (input/output per day) and daily spend over 7, 30 or 90 days, cost per 1K tokens, month-to-date spend and what is left of `MONTHLY_BUDGET_USD`. Data comes from the OpenAI organization Usage and Costs APIs (`backend/app/admin/costs.py`) with an admin key (`OPENAI_ADMIN_KEY`, never sent to the browser). The page and `GET /api/admin/costs` need `ADMIN_TOKEN` (Bearer); without it the API returns 404, except with `APP_ENV=development`, where it opens without a token. The budget is a reference only, it does not block requests.
- **LLM provider**: any OpenAI-compatible `/chat/completions` API via `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`. The key stays on the backend.

## Run locally

```bash
cp .env.example .env     # fill in LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
docker compose up --build
# frontend http://localhost:5173  (proxies /api)   backend http://localhost:8000
```

Without Docker:

```bash
cd backend && uv sync              # needs uv: https://docs.astral.sh/uv/
uv run uvicorn app.main:app --reload
cd frontend && npm ci && npm run dev
```

## Checks (also run in CI)

```bash
cd backend && uv run ruff check . && uv run pyright && uv run pytest --cov   # tests never call a real LLM
cd frontend && npm run typecheck && npm run build
```

Backend tests live in two folders:

- `backend/tests/unit`: small tests for one function or class, no HTTP (`uv run pytest tests/unit`)
- `backend/tests/feature`: tests that call the API like a real client (`uv run pytest tests/feature`)

## Production image

```bash
docker build -t uruguay-guide .
docker run -p 8000:8000 --env-file .env uruguay-guide
```

Multi-stage build: Node builds the React app, then Python serves `/api/*` and the static files from one container (no CORS). It honors `$PORT`.

**Render**: create a Web Service from this repo (Docker runtime, free plan; `render.yaml` is provided), set `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, and `TRUST_PROXY_HEADERS=true` so rate limiting sees the real client IP. Railway works the same way. Free instances cold-start.

## Notes / limits

- Rate limiting and the retrieval cache are in-memory, per process. Run a single worker, or move them to Redis later.
- The curated source list (`knowledge/sources.py`) is deliberately small, and the pages are summarized by plain text extraction. Review and extend it before relying on it. The answers are general information, not legal advice.
