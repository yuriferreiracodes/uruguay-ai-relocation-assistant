# Rules for this project

Uruguay Guide is a small AI assistant for people who want to move to Uruguay.
The backend is FastAPI (Python). The frontend is React. The README explains how to run it.

## Code

Keep the code simple, clean, and easy to maintain. Avoid duplicate code and unnecessary complexity. Check React components, state, re-renders, FastAPI validation, API contracts, security, performance, error handling, and tests for critical flows. Remove unused code and dependencies.

## Languages

- The app has six languages: pt-BR, es, en, fr, de, it.
- Every language is in every place: the UI texts, the API, the prompt, the scope keywords and the golden set.
- When you add a text, add it in all six languages.

## Before a pull request

Run all the checks. They must pass.

```bash
cd backend && uv run ruff check . && uv run pyright && uv run pytest
cd frontend && npm run typecheck && npm run build
```

## Pull requests

- Open every pull request against `main`.
- Do not open a pull request against another feature branch. This repo does not delete merged branches, so the work can stay out of `main`.
- One pull request does one thing.

## Commits

- Write the title in English, in the imperative: "Add ...", "Fix ...".
- In the body, say why you made the change.

## Evals

- The evals (`backend/evals/`) call the real LLM. They cost money.
- Run them only when the user asks.
- Always run them with `DEEPEVAL_TELEMETRY_OPT_OUT=1`.

## Secrets

- Never commit `.env` or any key.
- Keys stay on the backend. Never send them to the browser.
