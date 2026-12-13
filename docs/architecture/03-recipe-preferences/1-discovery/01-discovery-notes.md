# Feature 3: Recipe Preferences — Discovery Notes

**Date:** 2026-12-13  
**Status:** Owner-confirmed discovery; design remains a draft and is not
implementation approval.  
**Scope:** Capture and apply conversation-scoped diet and nutrition preferences
to the Recipe Agent's ingredient and dish-name searches.

## Goal

Let users guide recipe results with clear, understandable preferences without
claiming that estimated or unknown recipe data meets a strict requirement.
Users retain control over any change to a strict filter when no recipe
qualifies.

Feature 3 is part of the existing Recipe Agent, not a separate agent or service.

## Owner-confirmed behavior

### Preference choices

- Offer **Any**, **vegetarian**, and **non-vegetarian** as the first-version
  diet choices.
- Allow an optional maximum of **1–5,000 whole-number kcal per serving**.
- Allow one optional nutrition goal at a time: **high protein**, **low carb**, or
  **low fat**.
- Do not add cooking-time, serving-count, allergy, health-condition, vegan,
  pescatarian, or other diet filters in this version.
- Clearly distinguish strict filters (for example **Must meet**) from the soft
  nutrition goal (for example **Prioritize**).

### Strict filters and ranking goals

- Diet and maximum calories are strict filters.
- A nutrition goal changes ranking; it does not create a pass/fail threshold or
  claim that a recipe is “high protein,” “low carb,” or “low fat.”
- Search relevance and ingredient fit remain ahead of nutrition-goal ranking.
- Use reliable per-serving nutrition values to order comparable candidates.
- A candidate with missing goal-nutrient data may remain eligible if it meets
  strict filters, but it receives no goal-match claim and ranks after comparable
  candidates with reliable data.
- Estimated calories do not count as meeting a strict calorie limit.
- An unknown or uncertain diet classification does not count as meeting a
  selected diet. It may be shown separately as unverified where the result
  contract permits.
- Estimated or unverified web candidates may be shown separately, but must
  never be represented as meeting a strict filter without verified evidence.

### Conversation lifecycle and editing

- Store preferences with the conversation, not as account-wide defaults.
- Reopening a conversation restores its preferences; a new conversation starts
  without preferences.
- Changing a setting replaces only that setting; other choices remain selected
  and the search reruns.
- **Skip** does not clear preferences already saved in that conversation.
- Provide a separate per-field clear action.

### No-match behavior

- Never relax a strict filter automatically.
- When no strict matches exist, explain the no-match and let the user choose
  which currently selected filter, if any, to change.
- Change only the selected filter. If the user declines, keep the current
  preferences and do not rerun with looser constraints.
- If the user chooses to raise the calorie limit, suggest the value of a
  relevant candidate only when it satisfies every other active strict filter
  and has reliable per-serving calories. Explain the suggestion and wait for
  confirmation.
- A user-approved relaxation updates the current conversation preference and
  reruns the search.

### Web fallback

- A preference-only no-match does not trigger web search.
- Keep the existing dish-name fallback for the case where local search finds no
  plausible dish candidate.
- If fallback is triggered, a web recipe with unknown diet or calorie status
  may be presented separately as unverified when display is permitted; it must
  not be represented as meeting a strict filter.

## Feature ownership and dependencies

- Feature 1 owns identity, UI/orchestration, and durable conversation
  preference storage.
- Feature 3 owns preference definitions, validation, update semantics, and
  user-approved relaxation behavior.
- Feature 8 applies preferences to authoritative recipe, nutrition, and quality
  data and returns candidate-level evidence.
- Features 4 and 5 preserve that evidence with ingredient/dish search results;
  they do not infer preference matches.
- Feature 6 presents the statuses supplied by the search/data features.
- Allergy and health-condition filtering are out of scope; the system must not
  imply medical or allergen safety.

## Open discovery items for design

1. Define how Feature 8 marks a vegetarian/non-vegetarian classification as
   verified, including provenance and review criteria. Feature 3's settled
   behavior is that missing/uncertain classifications do not qualify.
2. Freeze the Feature 1/3 preference persistence and update contract, and the
   Feature 3/8 candidate-evidence contract, including propagation through
   Features 4/5 to Feature 6.
3. Reconcile Feature 3's no-preference-only-fallback decision with Feature 8's
   current draft, which allows web fallback when no candidate satisfies hard
   constraints.
4. Define how Feature 6 displays reliable, estimated, unknown, and unverified
   preference evidence without inferring a match.
5. Confirm how conversation preferences follow Feature 1's export, deletion,
   backup, and retention policies.
6. Resolve the project stack and shared Docker runtime through Feature 1 before
   implementation planning is finalized.

The Feature 1 open question about time and serving-count preferences is resolved
for this version: both are deferred. See the [Feature 3 owner decision
register](../3-decisions/01-owner-decisions.md).

No application code, tests, Docker configuration, dependencies, or data files
were changed for this discovery.
