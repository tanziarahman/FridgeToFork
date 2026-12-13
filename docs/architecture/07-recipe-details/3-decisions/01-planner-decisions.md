# Feature 7 Planner Decisions

## Status

The owner instructed that no questions be asked and that Feature 7 be planned
directly, as the other features were. This project will not go into production.
The decisions below are therefore recorded as planner decisions with reasons,
not owner answers. They are the defaults the design and build plan assume; the
owner can override any of them later by editing this register.

### F7-D01 — Ownership of recipe details

**Decision:** Feature 8 owns the authoritative recipe record and read model.
Feature 7 owns the detail flow: selection resolution (with Feature 1), page
assembly, ingredient comparison, substitutions, and related content.

**Reason:** Feature 8's roadmap already includes a detail/read module; making
Feature 7 the page/flow owner avoids a duplicate detail page and keeps
data-preparation separate from presentation behaviour.

### F7-D02 — Detail layout by search path

**Decision:** Ingredient searches show **You have** / **You need** using the
user-ingredient context bound to the originating search. Dish-name searches
show one **Ingredients** list. Missing optional ingredients are marked
Optional in the full list and never appear in **You need**.

**Reason:** Dish searches have no user ingredient list to compare against, and
Feature 4 already decided optional ingredients are not required or missing.

### F7-D03 — Nutrition and missing-field display

**Decision:** Show per-serving calories, protein, carbohydrates, and fat, each
with the status Feature 8 supplies (`KNOWN`, `ESTIMATED`, `UNAVAILABLE`).
Estimated values are labelled estimated. Missing times, servings, quantities,
or nutrition read Unavailable or are omitted — never 0 or invented.

**Reason:** Matches Feature 6's card rules and the overview's Screen 4;
prevents false precision. The strict-filter meaning of estimates stays with
Feature 3/8 (F3-D23); Feature 7 only displays status.

### F7-D04 — Ingredient substitutions

**Decision:** Substitutions come from a deterministic `suggest_substitute`
lookup over curated catalogue data, requested per needed ingredient. "No
substitution available" is a normal result. The language model may phrase the
answer but never selects or invents a substitute.

**Reason:** Keeps suggestions tool-backed and testable, consistent with the
overview rule that code does the work and the model does the talking.

### F7-D05 — Related articles and videos

**Decision:** Show at most two articles and two videos from the existing web
tools, after validating each URL. If a tool fails, returns nothing, or returns
only invalid links, omit the Learn more section; the core recipe still loads.

**Reason:** Related content is optional garnish in the overview; it must never
fail the detail page or display invented links.

### F7-D06 — Images

**Decision:** Display an image only when Feature 8 supplies a validated image
reference; otherwise use a neutral placeholder. Feature 7 never fetches,
scrapes, or uploads images.

**Reason:** Keeps one owner for image references (Feature 8/6 contract) and
avoids hotlinking or unvalidated remote content.

### F7-D07 — Web recipe details

**Decision:** A web selection resolves through Feature 8 to a permitted-cache
record or a short-lived transient reference, shown with the **From the web**
tag and source link. An expired transient reference or unavailable cache
returns the user to the preserved result list with a clear message. Feature 7
creates no cache entry.

**Reason:** Mirrors Feature 6's resolved F6-D11 rule and keeps cache policy
with Feature 8.

### F7-D08 — Non-production scope

**Decision:** No production hardening: no SLOs, backup/restore design,
provider SLAs, analytics, or added infrastructure. Tests use fakes; live
related-content/substitution providers are optional demo wiring through
Feature 1's existing settings.

**Reason:** The owner confirmed this project will not go into production and
asked to stop planning overhead; a small working demo is the goal.
