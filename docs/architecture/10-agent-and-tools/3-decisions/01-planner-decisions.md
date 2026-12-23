# Feature 10 Planner Decisions

## Status

The owner instructed that remaining features be planned directly without owner
question rounds, and confirmed this project will not go into production.
Decisions below are planner defaults with reasons, mirroring Features 7/9.
Points already settled by Features 1–9 are cited, not re-decided.

### F10-D01 — Placement and framework commitment

**Decision:** Feature 10 is a contract layer (tool registry, call/result
shapes, error taxonomy, model boundary) executed by Feature 1's orchestrator
inside the modular monolith. No agent service is created, and no agent
framework is committed: LangChain and Gemini remain unapproved
implementation/provider candidates. Feature 1 Gate 0 approved the Python
runtime but did not select an agent framework or LLM provider.

**Reason:** Feature 1 already owns orchestration, identity, and conversation
context; a parallel agent service would duplicate that ownership for a demo.

### F10-D02 — Tool registry

**Decision:** Exactly nine tools — `find_by_ingredients`, `find_by_dish`,
`compare_ingredients`, `get_essential_optional`, `get_recipe`,
`suggest_substitute`, `find_recipe_web`, `find_articles`, `find_videos` —
each implemented behind its contract by its owning feature. Arguments are
allow-listed and validated server-side; the model may propose a call, only
the orchestrator executes it.

**Reason:** The overview's tool list is the agreed surface; a registry is the
single place to validate calls and keep providers/databases unreachable from
the model.

### F10-D03 — Model boundary

**Decision:** The LLM may (a) turn a free-form request into a structured
intent proposal or a clarification question, and (b) phrase explanations
using only fields from successful tool results. It may not rank/filter,
assert nutrition, diet, labels, or substitutes, invent similar dishes or
links, or narrate failures as successes. Typed Feature 2 submissions bypass
model parsing entirely.

**Reason:** Inventory §10's core rule ("code does the work, LLM does the
talking"); structural enforcement beats prompt wording.

### F10-D04 — Deterministic chains and reruns

**Decision:** Both chains run fixed tool sequences (design §System
Architecture). Preference changes persist via Feature 3, then the same
sequence reruns under the new revision. `find_recipe_web` fires only on a
genuine no-plausible-local-dish outcome, subject to existing budgets.

**Reason:** Reproducible behaviour and cost control; preference-only
no-match fallback was already rejected by Features 3/5.

### F10-D05 — Context and untrusted content

**Decision:** Model context is bounded and conversation-scoped per Feature 1;
credentials and other conversations' data are never included. Tool outputs,
recipes, and web content are treated as bounded untrusted data: they cannot
select tools, alter arguments, or override instructions.

**Reason:** Feature 1's isolation model plus Feature 8's external-data rules;
injection via recipe text is the realistic demo threat.

### F10-D06 — Error taxonomy and budgets

**Decision:** All tools report through one taxonomy — `SUCCESS`, `NO_MATCH`,
`VALIDATION_ERROR`, `UNAUTHORIZED`, `PROVIDER_FAILURE`, `UNAVAILABLE`,
`STALE` — with bounded reasons. Retries, idempotency, and provider budgets
are inherited from Features 1/5; Feature 10 adds none of its own.

**Reason:** One vocabulary prevents features from inventing incompatible
failure shapes and keeps failures from masquerading as empty successes.

### F10-D07 — Fake-first execution

**Decision:** Tests and the default demo use a fake LLM and fake tool
implementations behind the same contracts. Live model/provider wiring is
optional server-side configuration via Feature 1 settings, smoke-checked
manually at most.

**Reason:** Non-production scope: contracts and boundaries are the valuable
part; prompt tuning and eval harnesses are not.

### F10-D08 — Superseded behaviours

**Decision:** Two older statements are superseded: the overview's
classify-at-first-need step and Feature 1's "enrichment helper creates
classifications when absent." `get_essential_optional` reads saved labels
only (Features 4/9); classification is offline in data-prep.

**Reason:** F4-D05 and Feature 9 settled timing after those documents were
written; leaving both readings alive would recreate request-time calls.
