# Feature 10: Agent and Tool Responsibilities — Discovery Notes

**Date:** 2026-12-15  
**Status:** Planner-written discovery. The owner asked that no questions be
asked and that remaining features be planned directly. This project will not
go into production, so choices favour a small working demo. This is not
implementation approval.  
**Decisions:** See [`../3-decisions/01-planner-decisions.md`](../3-decisions/01-planner-decisions.md).

## Goal

Make the single Recipe Agent predictable: code/tools do all searching,
filtering, matching, ranking, and detail fetching; the language model only
understands requests and explains results — and can never become the source
of a ranking, a nutrition value, a substitute, a classification, or a link.

## Behavior (from the feature inventory §10 and overview)

- Use application tools/code for recipe search, filtering, matching, ranking,
  ingredient comparison, and fetching recipe details.
- Use the language model to interpret the user's request and explain results;
  it should not be the source of search rankings or fabricated links.
- Provide tools for ingredient search, dish search, ingredient comparison,
  essential/optional ingredients, recipe details, and substitutions.
- Provide web tools for online recipe search, related articles, and YouTube
  videos.
- Handle changes to preferences by rerunning the search flow with the updated
  preference list.
- The overview names nine tools: `find_by_ingredients`, `find_by_dish`,
  `compare_ingredients`, `get_essential_optional`, `get_recipe`,
  `suggest_substitute`, `find_recipe_web`, `find_articles`, `find_videos`.

## Already settled by earlier features (not re-decided here)

- Feature 1 owns authentication, conversation context and persistence,
  orchestration requests, and the modular-monolith deployment; the
  overview's LangChain/Gemini/Streamlit names are unapproved candidates.
- Typed entry forms (Feature 2) produce structured intents that need no LLM
  parsing; web fallback triggers only on a genuine local dish miss
  (Features 3/5); labels are read, never generated, at request time
  (Features 4/9).
- Conversation context is bounded and conversation-scoped (Feature 1).

## Planner decisions for this discovery

- **Feature 10 is a contract layer, not a second orchestrator.** It defines
  the tool registry, call/result shapes, error taxonomy, and model boundary;
  Feature 1 executes turns inside the existing application.
- **Exactly the overview's nine tools.** No new tools; each maps to an owning
  feature (see the design's tool table). The model can only *request* a call;
  the application validates arguments and executes it.
- **Fake-first demo:** a fake LLM and fake tool implementations drive tests
  and the default demo path; live model/provider wiring is optional and
  configured server-side by Feature 1.

## Inventory §11 open questions — where each one landed

| Question | Owning feature / outcome |
|---|---|
| Sign-in mandatory or guests? | Feature 1/2: account required. |
| Account recovery / profile fields? | Feature 1: managed identity, minimal profile. |
| What is saved to an account? | Feature 1 conversations; Feature 3 conversation-scoped preferences; no favourites/history profile. |
| Exclude ingredients (allergy/health)? | Out of scope (Features 3/8); no medical claims. |
| Equipment constraints (no microwave/cooker)? | Deferred with other filters (Feature 3, F3-D03); revisit only if planned. |
| Estimated/unavailable nutrition presentation? | Features 3/6/7/8 status rules. |
| What should "see more" return? | Feature 6 (F6-D01): local + validated web for dish searches. |
| Cuisine dropdown threshold? | Features 2/8 catalogue counts. |
| Web/nutrition service acceptability? | Features 5/8 provider gates; fakes for the demo. |

No remaining inventory section lacks an owning feature after Feature 10.

## Feature ownership and dependencies

- Feature 1 executes agent turns and owns identity, conversation, and the
  request envelope (auth, idempotency, correlation, generation).
- Feature 10 owns tool contracts, the model boundary, and the deterministic
  chain sequences using those tools.
- Features 3–9 own each tool's behaviour and data; Feature 10 only calls
  them and enforces how results may be used and phrased.

No application code, tests, or Docker configuration were changed for this
discovery.
