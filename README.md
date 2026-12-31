# Uruguay Guide 🇺🇾

A small, stateless, multilingual AI assistant for people considering Uruguay (residency, nationality, cities, cost of living, banking, ...). React + FastAPI, shipped as one Docker image.

```
User → FastAPI → keyword scope check → optional official-source retrieval → one LLM call → answer (+ sources)
```

- **Streaming**: `/api/chat` sends the answer while the LLM writes it, as one JSON object per line (`AnswerEvent` in `backend/app/schemas/chat.py`): a start with the sources, the text in pieces, and an end. A failure before the text is a normal HTTP error. An answer without its end was cut, and the app offers to try again. A proxy in front of the app must not buffer the response.

- **No LLM for UI or language selection**: static strings live in `frontend/src/i18n/*.json`; the chosen language and the conversation live only in memory, so every visit (or reload) starts at the language picker with a fresh conversation. The language is sent with each chat request, where it goes into the system prompt. **New conversation** also returns to the language picker, so the language can only change between conversations. The languages are listed once on each side, `LanguageCode` in `backend/app/schemas/chat.py` and `LANGUAGES` in `frontend/src/i18n/index.ts`; `backend/tests/unit/test_languages.py` fails if they differ, or if a translation map or file misses one.
- **Answers** are Markdown (headings, lists, tables, links), rendered by `react-markdown` in its own file, downloaded after the language is chosen. Raw HTML shows as plain text, images are left out, and only http(s) links are clickable. The official sources sit next to the answer.
- **Scope check** (`backend/app/services/scope.py`): multilingual keyword categories. Only clear abuse (malware, prompt injection phrases) gets a local reply, with no LLM call. Everything else goes to the LLM, and the system prompt declines other off-topic questions.
- **Official sources** (`backend/app/knowledge/`): every in-scope answer returns `sources`. For legal categories (nationality, citizenship, residency, immigration, documents, taxes) the backend fetches a curated allowlist of `gub.uy` / `impo.com.uy` / `corteelectoral.gub.uy` pages (cached 6 h, downloaded in the background when the app starts; an expired page is still used, for up to 7 days, while its new copy downloads; up to 20,000 characters each: every page fits today, and a longer one is cut and logged; headings and lists are kept, so the LLM can tell the cases of a page apart), passes them to the LLM as context and returns them with `retrieved_at`. Other categories return the matching official links only, with no fetch and no `retrieved_at` — those answers are not grounded in retrieved text. Users can never supply URLs, so there is no SSRF surface. If retrieval fails, links are still returned and the prompt tells the model to say the info must be verified.
- **Current date**: the system prompt states today's date, so the model does not present older rules, prices or fees as current and says which year a figure refers to.
- **Cost controls**: message ≤ 2000 chars, last 6 history messages, `max_tokens` cap, up to about 40,000 characters of official text for legal questions, one completion per question, 10 req/min/IP.
- **Usage & Costs** (`/costs-control`, admin only): token usage (input/output per day) and daily spend over 7, 30 or 90 days, cost per 1K tokens, month-to-date spend and what is left of `MONTHLY_BUDGET_USD`. Data comes from the OpenAI organization Usage and Costs APIs, which are slow and soon answer 429, so the backend keeps the last 90 days in memory for 5 minutes: every period is built from them, Refresh reads OpenAI again, and if OpenAI fails the panel shows the last known numbers with their time (`backend/app/admin/costs.py`) with an admin key (`OPENAI_ADMIN_KEY`, never sent to the browser). Admins sign in at `/admin` with an email and password from the `users` table (role `admin`). The session is an HttpOnly, SameSite=Strict cookie signed with `SESSION_SECRET` and valid for 8 hours; login is rate limited and gives the same answer for a wrong password, an unknown email or a non-admin. Without a database (or, in production, without `SESSION_SECRET`) the admin API returns 404. The budget is a reference only, it does not block requests.
- **Database & users**: MySQL 8.4 (LTS) is part of the compose stack, reached through SQLAlchemy 2 (async, `aiomysql`) with Alembic migrations in `backend/alembic/`. It is optional: without `DATABASE_URL` the app runs exactly as before (stateless chat, no DB). There is one `users` table for every account type, with a `role` column (`admin` or `user`, plain string, so a new role needs no migration). Passwords are stored as Argon2id hashes, emails are unique and stored lowercase, timestamps are UTC. The admin login reads it. Locally, `docker compose up` creates `admin@localhost` / `admin` (only with `APP_ENV=development`, via `python -m app.cli seed-dev-admin`); in production create admins with `python -m app.cli create-admin EMAIL`.
- **LLM provider**: any OpenAI-compatible `/chat/completions` API via `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`. The key stays on the backend.

## Run locally

```bash
cp .env.example .env     # fill in LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
docker compose up --build
# frontend http://localhost:5173  (proxies /api)   backend http://localhost:8000
```

`docker compose up` also starts MySQL (`db`, port 3306 on localhost only) and the backend applies pending migrations before it starts. Create the first admin (the password is asked twice and never printed; for scripts set `ADMIN_PASSWORD`):

```bash
docker compose exec backend uv run --no-dev python -m app.cli create-admin you@example.com
# also: create-user EMAIL, reset-password EMAIL
```

The data lives in the `mysql_data` volume. `docker compose down -v` deletes it.

Without Docker (point `DATABASE_URL` at any MySQL 8, then `uv run alembic upgrade head`; skip it to run without a database):

```bash
cd backend && uv sync              # needs uv: https://docs.astral.sh/uv/
uv run uvicorn app.main:app --reload
cd frontend && npm ci && npm run dev
```

## Evals

[DeepEval](https://github.com/confident-ai/deepeval) lives in its own `evals` dependency group, so a plain `uv sync` and the production image do not install it (CI installs it only to lint and type-check `evals/`):

```bash
cd backend && uv sync --group evals
```

Evals measure the quality of real answers, so unlike the tests they call the real LLM and the real official pages. The cases live in `backend/evals/golden.json`: each entry is one behavior, with the same question written in every supported language (`LanguageCode`) and its criteria written once, in English. Each question becomes its own test (`<id>-<language>`), is run through the real `ChatService` and graded by a judge LLM (DeepEval GEval) against the criteria, which always include answering in the question's language. An entry that misses a language fails to load, and a case whose official pages could not be fetched gets a warning, since its score then says nothing about the prompt. The deterministic half runs with the normal tests in CI, with no LLM: `tests/unit/test_golden_set.py` loads `golden.json` and checks that the scope check gives each question its `expected_category`. Run the evals with the `.env` of the app (`LLM_API_KEY` is required):

```bash
cd backend && DEEPEVAL_TELEMETRY_OPT_OUT=1 uv run --group evals --env-file ../.env deepeval test run evals/
# or in Docker: docker compose run --rm --no-deps backend uv run --frozen --group evals deepeval test run evals/
```

The DeepEval CLI sends usage data as it starts, before `evals/conftest.py` can turn it off: keep `DEEPEVAL_TELEMETRY_OPT_OUT=1` in the command (`docker-compose.yml` and CI already set it).

The judge is pinned to `gpt-4.1-mini` (`DEFAULT_JUDGE_MODEL` in `evals/conftest.py`), with the app's key and base URL, so a DeepEval upgrade never changes it and scores stay comparable across runs; override it with `EVAL_JUDGE_MODEL`, `EVAL_JUDGE_API_KEY` and `EVAL_JUDGE_BASE_URL`. After changing the judge, rerun the evals to get a new baseline. `pytest` alone never collects `evals/`.

## Benchmark

`backend/benchmarks/latency.py` measures what the user waits for (first text, whole answer, admin panel) on a running API, and prints P50, P95 and P99. It calls the real LLM, so it costs a few cents and is not in CI. To compare two branches, run the API of each with the same settings, one port each, and raise `RATE_LIMIT_REQUESTS` so the measurements are not refused:

```bash
cd backend && uv run python -m benchmarks.latency chat --url http://localhost:8000
cd backend && uv run python -m benchmarks.latency admin --url http://localhost:8000   # needs the development admin
```

What makes the app fast is also checked by the normal tests, without a clock: the text arrives before the LLM finishes, OpenAI is read in parallel, and changing the period makes no request.

## Checks (also run in CI)

```bash
cd backend && uv run ruff check . && uv run pyright && uv run pytest --cov   # tests never call a real LLM
cd frontend && npm test && npm run typecheck && npm run build
```

Backend tests live in two folders:

- `backend/tests/unit`: small tests for one function or class, no HTTP (`uv run pytest tests/unit`)
- `backend/tests/feature`: tests that call the API like a real client (`uv run pytest tests/feature`)

## Production image

```bash
docker build -t uruguay-guide .
docker run -p 8000:8000 --env-file .env uruguay-guide
```

Run migrations and create admins in the same image, against your `DATABASE_URL` (`mysql://...` works too): `docker run --rm --env-file .env uruguay-guide alembic upgrade head`, then `docker run --rm -it --env-file .env uruguay-guide python -m app.cli create-admin you@example.com`. The app does not migrate on its own at startup.

Multi-stage build: Node builds the React app, then Python serves `/api/*` and the static files from one container (no CORS). It honors `$PORT`.

**Render**: create a Web Service from this repo (Docker runtime, free plan; `render.yaml` is provided), set `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, and `TRUST_PROXY_HEADERS=true` so rate limiting sees the real client IP. Render has no managed MySQL, so for the users table point `DATABASE_URL` at an external one. Railway works the same way. Free instances cold-start.

## Credits

- Photo of the first page (`frontend/src/assets/rambla-*.jpg`): [Montevideo, Uruguay. River Plate.](https://commons.wikimedia.org/wiki/File:Montevideo,_Uruguay._River_Plate._(12454985913).jpg) by Lynda, [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/), cropped and resized. The license requires the credit shown on the photo.
- Icons: [Lucide](https://lucide.dev), ISC license.

## Notes / limits

- Rate limiting, the retrieval cache and the costs cache are in-memory, per process. Run a single worker, or move them to Redis later.
- The curated source list (`knowledge/sources.py`) is deliberately small, and the pages are summarized by plain text extraction. Review and extend it before relying on it. The answers are general information, not legal advice.
