# Testing Strategy

Tests follow the project error-first rule and run inside Docker after the shared
runtime is selected. No test framework or command is assumed here.

## Unit tests

Test the Feature 3 preference policy without database or provider access:

- accept only the three supported diet values and three supported nutrition
  goals;
- allow at most one nutrition goal;
- validate absent, cleared, and replaced fields distinctly;
- merge a partial update while retaining omitted values;
- accept integer calorie values from 1 through 5,000 kcal per serving and
  reject decimals, non-finite values, zero/negative values, and values above
  the ceiling;
- apply per-serving semantics and strict-versus-soft classifications;
- ensure an unknown diet or estimated calorie status cannot become a strict
  match;
- rank reliable soft-goal values only after search relevance/ingredient fit;
- generate no automatic filter relaxation;
- produce no calorie suggestion without a verified candidate value.

## Contract tests

Verify typed contracts between:

- Feature 1 and Feature 3 for load/update, clear, revision, authorization
  context, atomic revision update, ambiguous-commit reconciliation, and
  validation outcomes;
- Feature 1/Features 4 and 5 for search intent plus normalized preference set;
- Features 4/5 and Feature 8 for strict criteria and preference revision;
- Feature 8 and Feature 6 for the finalized estimation/provenance versus
  quality-eligibility contract and unmet-filter evidence, including each
  supported status combination;
- Features 1/5/8 web-search orchestration to ensure web fallback is triggered
  by a missing plausible local dish candidate, not solely by a preference
  mismatch.

Contract tests must prove that missing or unknown fields fail safely and that
consumer and provider representations do not drift.

## Component/integration tests

Use the isolated test database and fakes for identity, catalogue, and search:

- preferences persist with one conversation and are restored when it is
  reopened;
- a new conversation starts with no filters and no nutrition goal;
- another account/conversation cannot read or overwrite the preference set;
- changing one field preserves the others and reruns the active search;
- persistence failure prevents dispatch;
- two concurrent edits against the same revision cannot silently lose either
  update; a stale writer is rejected;
- a lost database acknowledgement is reconciled without applying an update
  twice;
- selected diet and calorie limits are applied by Feature 8, not reimplemented
  by Feature 3;
- estimated/unknown nutrition is not counted as meeting the calorie ceiling;
- missing nutrition does not by itself disqualify an otherwise valid recipe
  from a soft-goal search;
- a user must select a relaxation, and a proposed calorie limit requires
  confirmation;
- declining a relaxation leaves stored preferences unchanged;
- a relaxation proposal bound to an old preference revision, search generation,
  or catalogue snapshot is rejected at confirmation;
- preference evidence from Feature 8 reaches Feature 6 unchanged through the
  search/orchestration path;
- two overlapping searches with unchanged preferences cannot allow the older
  response to replace the newer query's results;
- if a preference save succeeds but its search fails, prior results are visibly
  stale and retry does not replay the update;
- rapid superseding edits are coalesced where practical and do not duplicate
  billable provider work;
- Feature 8, database, and search failures remain distinct from zero matches;
- preference-only no-match does not invoke web search, while a genuine
  no-plausible-local-dish outcome follows the approved Feature 5 fallback
  policy.

## Browser journeys

After the UI framework is selected, verify:

1. Set a diet filter, calorie limit, and one nutrition goal; confirm the UI
   distinguishes **Must meet** from **Prioritize**.
2. Reopen the same conversation and confirm its choices remain; start a new
   conversation and confirm it begins without them.
3. Change one preference and confirm the others remain selected and results
   rerun.
4. Trigger no strict matches; verify the app asks which filter to change and
   does not change it before user action.
5. Confirm a suggested calorie limit, then verify the exact confirmed value is
   saved and used; also verify declining leaves the prior value unchanged.
6. Verify estimated/unknown data is labeled and never shown as satisfying a
   strict filter.
7. Verify an unavailable search displays a failure state, not an empty success.
8. Verify a preference-only no-match does not start web search.

## Highest-risk cases

- Cross-conversation or cross-account preference leakage.
- A stale update, relaxation confirmation, or search response overwriting newer
  preference/search state.
- Estimated or unknown data being treated as an exact strict match.
- Automatic filter relaxation or silent web fallback.
- UI claims that the authoritative search/data layer did not return.
- Provider/database failure being collapsed into “no recipes found.”
- An unclear estimated-versus-quality-gated nutrition contract creating false
  strict matches or excluding every calculated value.
