# Vision and Goals

## Problem

People may want recipe suggestions to reflect their diet, a maximum calorie
value, or a nutrition goal. If every choice is treated identically, users may
mistake a ranking preference for a guarantee, or believe an uncertain nutrition
value satisfies a strict limit.

## Goal

Let a user set clear recipe preferences for one conversation, apply them
consistently to ingredient and dish-name searches, understand why a result does
or does not qualify, and explicitly choose whether to relax a strict filter
when no qualifying recipes are found.

## Goals

- Offer **Any**, **vegetarian**, and **non-vegetarian** diet choices.
- Support an optional maximum-calories-per-serving strict filter.
- Support one soft nutrition goal at a time: **high protein**, **low carb**, or
  **low fat**.
- Keep preferences with their conversation; reopening that conversation restores
  them, while a new conversation starts without preferences.
- Let a user change one setting without losing the others and rerun the search.
- Make strict requirements visibly distinct from ranking goals.
- Use only authoritative search/data results to report preference status.
- Ask before changing a strict filter; apply only the change the user selects.

## Non-goals

- Allergy or health-condition screening or guarantees.
- Vegan, pescatarian, religious, equipment, cooking-time, or serving-count
  filters in the first version.
- Account-wide preference defaults or cross-conversation personalization.
- Defining nutrition thresholds for claims such as “high protein.”
- Reimplementing recipe search, match ranking, nutrition quality, or web
  extraction in Feature 3.
- Automatically relaxing a diet or calorie filter.

## Success signals

- A saved conversation preference is applied to subsequent searches in that
  conversation and is not visible to another account or conversation.
- Strict-filter failures and soft-goal ranking are represented distinctly.
- Unknown or estimated data is never reported as a verified strict match.
- A no-match result does not trigger an unapproved relaxation or web search.
- Users can identify, choose, and confirm any proposed filter change.

## Constraints

- Feature 1 owns authentication, conversation access, UI, orchestration, and
  conversation persistence.
- Feature 8 owns recipe-aware filtering, nutrition-quality checks, and
  preference-match evidence.
- Features 4 and 5 own ingredient and dish search behavior; Feature 6 owns
  candidate presentation.
- The shared runtime is approved; the UI framework and physical persistence
  schema remain to be finalized with Feature 1 and the implementation design.
