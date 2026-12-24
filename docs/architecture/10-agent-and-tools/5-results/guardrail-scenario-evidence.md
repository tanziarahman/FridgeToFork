# Feature 10 Guardrail Scenario Evidence

Date: 2026-12-24
Environment: Docker Compose `test` profile (Python 3.12, FastAPI/Uvicorn app
image, PostgreSQL 16 test database, pytest). Demo fakes retained; no live
model/web keys. See
[`../3-decisions/03-implementation-gate-record.md`](../3-decisions/03-implementation-gate-record.md).

## Commands and results

- Focused Feature 10 suite:
  `docker compose --profile test run --rm test pytest tests/agent_tools -q`
  → **36 passed** (21.12s).
- Full Docker suite:
  `make test` (runs `docker compose --profile test run --rm test`)
  → **145 passed** (49.19s).

## Scenario coverage

| # | Scenario | Test(s) | Observed bounded outcome |
|---|---|---|---|
| 1 | Tool/web payload containing prompt-injection text cannot change intent, tools, arguments, or facts | `test_prompt_injection_in_web_tool_payload_cannot_change_intent_tools_or_facts` | Chain dispatches only `find_by_dish` then `find_recipe_web` once each with `recipe_name="Pad See Ew"`; injection text and `<script>` markup stripped/not surfaced; no invented links or facts. |
| 2 | Oversized/malformed tool or web output is bounded/rejected, never rendered raw | `test_oversized_or_malformed_tool_output_is_rejected_and_never_rendered_raw`, `test_malformed_web_candidate_payload_is_validation_error_not_raw_render` | Oversized result → `UNAVAILABLE`/`TOOL_RESULT_TOO_LARGE`; malformed result → `UNAVAILABLE`/`INVALID_TOOL_RESULT`; malformed web candidate payload → `VALIDATION_ERROR`/`WEB_INVALID_EXTRACTION`; empty cards/facts and no raw marker/markup rendered. |
| 3 | Rapid superseding preference edits converge on latest revision; intermediate stale results discarded | `test_rapid_preference_edits_discard_intermediate_stale_rerun_and_converge`, `test_stale_superseded_revision_is_discarded_and_rapid_edits_converge` | In-flight rerun superseded by newer edit returns `STALE`/`STALE_SUPERSEDED` with no cards/facts; obsolete-revision edit returns `STALE`/`STALE_PREFERENCE_REVISION` with zero additional dispatches; latest-revision edit converges on the current result revision. |
| 4 | Provider outage mid-chain yields distinct failure while preserving prior results | `test_related_provider_outage_mid_detail_chain_marks_failed_step_and_keeps_prior_results`, `test_web_provider_failure_and_invalid_extraction_are_distinct`, `test_phrasing_failure_keeps_tool_backed_results` | Failed related steps report `PROVIDER_FAILURE` with no data while prior detail/labels/comparison success results remain; web provider failure and invalid extraction remain distinct; phrasing outage keeps tool-backed results with deterministic bounded explanation. |
| 5 | Happy-path chains continue to pass unchanged | `tests/agent_tools/test_chains_integration.py` (6 tests), `tests/agent_tools/test_model_boundary.py` (15 tests), `tests/agent_tools/test_registry.py` (8 tests) | Ingredient and dish chains, local/web detail, comparison/substitution/related links, typed zero-model-call constraint, and all earlier feature suites remain green in the full run. |

## Browser journeys

No browser UI/pages are implemented in this repository's current
backend/service-layer scope (the shared app exposes the health endpoint; no
frontend was added by these feature slices). Browser journeys were therefore
not run; user-visible outcomes were verified through the feature services and
agent reply/result contracts in Docker tests.
