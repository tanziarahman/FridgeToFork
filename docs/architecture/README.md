# Architecture

## Done

- `13-coding-standards.md` — initial, stack-neutral coding standards.
- `01-accounts-and-access/README.md` and
  `01-accounts-and-access/4-build/00-gate-0-runtime-foundation.md` — Gate 0
  approved stack and Phase 5 Docker walking skeleton (Python 3.12, FastAPI,
  PostgreSQL 16, pytest); `make up` and `make test` verified.
- `01-accounts-and-access/` — Feature 1 services implemented for accounts,
  username/password registration with immediate sign-in (email OTP verification
  removed on 2026-12-28; email address fields replaced by usernames on
  2026-12-29), sessions, private conversations/messages, conversation deletion,
  and account-owned data handling; tests under `tests/accounts/` and
  `tests/conversations/`.
- Browser frontend served by FastAPI at `/` from `src/fridge_to_fork/web/static/`
  with same-origin `/api/...` auth, conversation, preference, result, recipe,
  export, and deletion wiring; `PersistentFakeIdentityProvider` keeps demo
  identities in PostgreSQL, and `demo_seed.py` seeds the local catalogue.
  Tests under `tests/web/`.
- `02-start-a-recipe-search/` — Feature 2 typed ingredient/dish search start,
  cuisine validation, idempotent submission and handoff; tests under
  `tests/search_start/`.
- `03-recipe-preferences/` — Feature 3 preference capture, revisioned updates,
  strict eligibility and relaxation flows; tests under `tests/preferences/`.
- `04-search-by-ingredients/` — Feature 4 ingredient recognition, matching,
  outcomes and catalogue contract; tests under `tests/ingredient_search/`.
- `05-search-by-dish-name/` — Feature 5 local dish search, genuine-miss web
  fallback trigger, extraction validation and permitted/transient caching;
  implemented through `recipe_data` and `search_start`; tests under
  `tests/recipe_data/` and `tests/search_start/`.
- `06-search-results/` — Feature 6 result cards and display grouping; tests
  under `tests/search_results/`.
- `07-recipe-details/` — Feature 7 local/web recipe detail, selection handles,
  ingredient comparison, substitutions and related content; tests under
  `tests/recipes/`.
- `08-recipe-data-preparation/` — Feature 8 import, quality report, explicit
  atomic snapshot promotion, USDA-backed catalogue/nutrition, dish search,
  background enrichment and permitted web recipes; tests under
  `tests/recipe_data/`.
- `09-essential-and-optional-ingredients/` — Feature 9 offline role
  classification, confidence thresholds, saved-label reads and RAG-quality
  review boundary; tests under `tests/ingredient_roles/`.
- `10-agent-and-tools/` — Feature 10 implemented: nine-tool allow-listed
  registry, deterministic ingredient/dish chains wired to owning features,
  bounded model interpretation/phrasing boundary, preference reruns with
  stale discard, and guardrail scenarios. Gate records are in
  `10-agent-and-tools/3-decisions/03-implementation-gate-record.md`; scenario
  evidence is in `10-agent-and-tools/5-results/guardrail-scenario-evidence.md`.
  Tests under `tests/agent_tools/`.
- Full Docker suite verified on 2026-12-28: `make test` → **169 passed**.
  The modular monolith includes the FastAPI-served browser frontend and live
  Docker smoke checks for auth, chat modes, preferences, relaxation, recipe
  details, export, and account deletion. Fakes remain the default for the
  non-production demo; no live provider keys are required.

## Planning / Next

- `recipe-agent-features.md` — planned feature inventory and originally open
  product/provider questions retained as historical planning context. The
  documented features 1–10 are implemented in the backend/service layer;
  a future UI or production provider selection remains out of the current
  non-production scope.
