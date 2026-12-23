# Feature 9 Planner Decisions

## Status

The owner instructed that features be planned directly without owner question
rounds, and confirmed this project will not go into production. Decisions
below are therefore planner defaults with reasons, mirroring Feature 7's
register. Earlier owner-confirmed decisions that already settle a point
(Feature 4's F4-D02/F4-D05/F4-D06) are treated as settled and cited, not
re-decided.

### F9-D01 — Classification timing

**Decision:** Classify offline during data preparation, before any search.
Never classify during a user search or detail request. This supersedes the
older overview flow that classified at first need.

**Reason:** Feature 4's F4-D05 already decided prepare-before-search;
request-time calls add latency/cost to searches and make ranking depend on
that day's model answer.

### F9-D02 — Vocabulary and ownership

**Decision:** One vocabulary — `ESSENTIAL` (= required/main) vs `OPTIONAL` —
everywhere. Feature 9 owns classification policy and the label contract;
Feature 8 owns running batches and storing snapshot-bound rows; Features 4/7
only read.

**Reason:** Three names for one distinction caused drift across documents;
Feature 8 already owns snapshots/canonical ingredients, so it should execute
and store what Feature 9 defines.

### F9-D03 — Generation method

**Decision:** An LLM helper drafts one label per canonical ingredient per
recipe, in bounded offline batches, from dish name + ingredient names only.
Tests and the default demo path use a fake classifier; a live provider is
optional wiring behind the data-prep environment.

**Reason:** The overview specifies an LLM helper (free Gemini tier); quantity
heuristics cannot judge garnish vs core, and full manual labelling of
thousands of recipes is not viable even for a demo.

### F9-D04 — Confidence and review thresholds

**Owner-approved decision (2026-12-23):** Confidence ≥ 0.85 → `approved`;
0.60–0.84 → `pending_review`; < 0.60 → `rejected`. A recipe supports
confirmed matching only when every ingredient is `approved`. Manual review can
move pending items either way.

**Reason:** Feature 8 requires uncertain roles to be unable to establish a
primary match; explicit demo defaults keep that guarantee testable and can be
retuned after seeing the first report.

**Owner confirmation:** Approved for the demo on 2026-12-23. Any later
threshold change requires owner approval.

### F9-D05 — Output validation

**Decision:** Accept model output only when it labels every input ingredient
exactly once with enum roles and in-range confidence. Allow one bounded retry
for malformed output, then route the recipe to the review queue. Never
partially accept or repair output by guessing.

**Reason:** Model output is untrusted data; strict shape validation is the
cheapest guardrail that stops silent catalogue corruption.

### F9-D06 — Versioning and cache reuse

**Decision:** Labels bind to (snapshot version, recipe, canonical
ingredient) with method, classifier version, confidence, review state, and
run ID. A cache key over (classifier version, dish name, ordered ingredient
names) reuses identical classifications in later snapshots as new
snapshot-bound rows referencing the original run.

**Reason:** Feature 8 snapshots are immutable; the cache makes re-runs and
new snapshots cheap without letting labels drift across changed recipes.

### F9-D07 — Batch execution and provider boundary

**Decision:** Classification runs as Feature 8's one-shot `data-prep` command:
dry-run counts first, bounded batches, resumable/idempotent, key only in the
data-prep environment, and only dish name + ingredient names sent. No separate
classification worker container; Feature 8's nutrition-enrichment worker is a
distinct process.

**Reason:** Matches Feature 8's runtime plan and keeps provider cost and
secrets out of the serving app; volume is demo-scale.

### F9-D08 — Review workflow and partial coverage

**Decision:** Uncertain items appear in the data-prep quality/review report;
the operator records approve/reject decisions through the data-prep step (no
UI). A snapshot may promote with partial coverage, with counts stated in the
report; uncovered recipes simply cannot be confirmed matches.

**Reason:** A review UI is production-grade overhead for a demo; partial
coverage honestly degrades to "uncertain" instead of blocking the catalogue.
