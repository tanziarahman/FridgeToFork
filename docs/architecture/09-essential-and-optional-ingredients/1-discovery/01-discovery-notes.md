# Feature 9: Essential and Optional Ingredients — Discovery Notes

**Date:** 2026-12-13  
**Status:** Planner-written discovery. The owner asked that no questions be
asked and that features be planned directly, as Features 3 and 7 were. This
project will not go into production, so choices favour a small working demo
over production hardening. This is not implementation approval.  
**Decisions:** See [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md).

## Goal

Know, for every recipe ingredient, whether cooking without it still makes the
dish (optional) or not (essential) — saved once in the catalogue so later
searches and detail pages can compare a user's ingredients honestly:
essential-and-missing counts against a match; optional-and-missing does not.

## Behavior (from the feature inventory and overview)

- For recipes without saved classifications, use an LLM helper to classify
  ingredients as essential or optional.
- Save the classification and reuse it on later searches rather than
  generating it each time.
- Use the classification when comparing a user's ingredients with a recipe.

## Already settled by earlier features (not re-decided here)

- **Timing:** labels are prepared and saved **before** user searches; no LLM
  call happens during a search (Feature 4, F4-D05). This supersedes the older
  overview flow that classified at first need during a search.
- **Matching:** only required/main ("essential") ingredients count as
  required or missing; optional ingredients never do (F4-D02).
- **Uncertainty:** recipes whose labels remain uncertain may be shown
  separately with an explicit uncertainty label, never ranked as confirmed
  matches (F4-D06, Feature 6 "Other possibilities").
- **Storage home:** Feature 8's snapshot data model already carries an
  ingredient-role record per recipe with confidence, method, and review
  state; uncertain roles cannot establish a primary match (Feature 8).

## Planner decisions for this discovery

- **One canonical vocabulary:** `ESSENTIAL` (= required/main) and `OPTIONAL`
  everywhere; the three older names mean the same two roles.
- **LLM drafts, rules and review gate:** an LLM helper labels each recipe's
  canonical ingredients offline in batches; output is validated structurally
  and by confidence before it can count as approved.
- **Cheap reuse:** identical recipes (same dish name + ingredient list) share
  one classification via a cache key, so a new catalogue snapshot does not
  re-pay for labels it already has.
- **Review without a UI:** uncertain labels are listed in the data-prep
  quality report; the operator approves/rejects with a simple data-prep
  command. No review screen is built for this demo.
- **Missing labels never block the demo:** a snapshot may promote with some
  recipes unclassified; those recipes simply cannot be confirmed matches.

## Feature ownership and dependencies

- Feature 9 owns the classification policy: method, output validation,
  confidence/review thresholds, cache key, and the saved-label contract.
- Feature 8 owns execution and storage: the one-shot `data-prep` run inside
  the shared app image writes labels bound to a snapshot version.
- Feature 4 consumes approved labels for confirmed ingredient matching;
  Feature 7 consumes them for You have / You need. Neither may classify at
  request time; the `get_essential_optional` tool only reads saved labels.

## Remaining unknowns (decided for the demo, listed for honesty)

1. The live LLM provider/model and its key/quota — faked in tests, wired
   optionally for the demo through the data-prep environment only.
2. Exact confidence thresholds — planner defaults in F9-D04, adjustable after
   eyeballing the first classification report.
3. Review throughput — if the pending queue is huge, the demo accepts fewer
   confirmed recipes rather than building review tooling.

No application code, tests, or Docker configuration were changed for this
discovery.
