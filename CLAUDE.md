# Rules for this project

Uruguay Guide is a small AI assistant for people who want to move to Uruguay.
The backend is FastAPI (Python). The frontend is React. The README explains how to run it.

## Code

Keep the code simple, clean, and easy to maintain. Avoid duplicate code and unnecessary complexity. Check React components, state, re-renders, FastAPI validation, API contracts, security, performance, error handling, and tests for critical flows. Remove unused code and dependencies.

## Design

The design is minimalist and calm, with a Uruguayan identity: navy (`#0B1F3A`) on warm ivory (`#F8F9F6`), white cards with thin borders, sky blue as the second color and gold only as a rare accent. The font is Inter. The admin pages use the same look, with no shadows and no motion in the costs panel.
All styles live in `frontend/src/styles.css`. Colors, spaces, sizes and shadows are the tokens at its top: use them, do not write new values. Text must pass WCAG AA (4.5:1) and touch targets are at least 44px.
Icons are Lucide paths copied as inline SVGs in `frontend/src/components/Icons.tsx`, with no CSS or icon library. Do not add new gradients, glass effects or animations without a clear reason.

## Languages

- The app has six languages: pt-BR, es, en, fr, de, it.
- The list lives in two places only: `LanguageCode` in `backend/app/schemas/chat.py` and `LANGUAGES` in `frontend/src/i18n/index.ts`. Do not write the list anywhere else in the code: use these.
- Every language is in every place: the UI texts, the API, the prompt, the scope keywords and the golden set.
- When you add a text, add it in all six languages.
- To add a language, add it to the two lists and run the tests. `tests/unit/test_languages.py` and the golden set tests name every place that still needs it.

## Before a pull request

Run all the checks. They must pass.

```bash
cd backend && uv run ruff check . && uv run pyright && uv run pytest
cd frontend && npm test && npm run typecheck && npm run build
```

## Pull requests

- Open every pull request against `main`.
- Do not open a pull request against another feature branch. This repo does not delete merged branches, so the work can stay out of `main`.
- One pull request does one thing.
- Write every pull request description with this template:

```markdown
## Why
Explain why this change is needed.

## Changes
Describe what was implemented.

## Acceptance Criteria
- Given: Initial context.
- When: An action occurs.
- Then: Expected behavior.

## Testing
Describe how the change was validated.

## Impact
Describe affected services and potential risks.
```

## Commits

- Write the title in English, in the imperative: "Add ...", "Fix ...".
- In the body, say why you made the change.

## Evals

- The evals (`backend/evals/`) call the real LLM. They cost money.
- Run them only when the user asks.
- Always run them with `DEEPEVAL_TELEMETRY_OPT_OUT=1`. Why: without it, DeepEval sends data about your runs to its company.

## Secrets

- Never commit `.env` or any key.
- Keys stay on the backend. Never send them to the browser.
