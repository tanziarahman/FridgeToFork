# Feature 6 Owner Decisions

## Status

The decisions below were confirmed by the owner during discovery. Where the
owner accepted a recommendation without giving an additional rationale, that
is stated explicitly rather than inventing a reason.

### F6-D01 — “See more” sources

**Question:** Should **See more** include only local matches or also validated
web recipes?

**Owner answer:** Include additional local matches and validated web recipes
for dish-name searches. Keep web recipes clearly separated and tagged
**From the web**.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F6-D02 — Fewer than three reliable results

**Question:** Should the result list be padded with weak candidates when fewer
than three reliable matches exist?

**Owner answer:** No. Show fewer results rather than filling the list with weak
matches.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F6-D03 — Estimated/unavailable calories

**Question:** How should estimated or unavailable calories appear on a result
card?

**Owner answer:** Label estimated calories as estimated; show unavailable when
calories are missing rather than displaying a number or implied zero.

**Reason:** The owner accepted the recommendation; no additional reason was
stated.

### F6-D04 — Local/web result layout

**Question:** Should local and web candidates appear in sections on one page or
in separate tabs?

**Recommended answer:** Use one results page with a Local section first and a
separate **From the web** section when web candidates exist.

**Reason:** Both sources remain visible at once while staying clearly
distinguished.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F6-D05 — Initial result limit

**Question:** Does the initial limit of three apply to the combined ranked set
or to each source section?

**Recommended answer:** Show up to three candidates total in the search
service's returned order, then expose more through the relevant section's
**See more** action.

**Reason:** A combined limit keeps the first screen focused and avoids silently
showing six cards.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F6-D06 — “See more” behavior

**Question:** Should **See more** append the next page of candidates or replace
the current list?

**Recommended answer:** Use one query-level continuation for the ranked
candidate stream. Append each returned page, then group visible cards by source;
preserve the ranking and avoid duplicate cards.

**Reason:** One cursor and one See-more action avoid separate paging state for
local and web groups while keeping already viewed results visible.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F6-D07 — Result-card fields

**Question:** Which fields should each result card display?

**Recommended answer:** Start from the existing flowchart: image, recipe name,
cooking time, calorie value/status (include unit, serving basis, and provenance
before calling a value known), and ingredient-match state (all required
ingredients available or count missing). Show web source and match-quality
labels when applicable; lazy-load approved bounded thumbnails.

**Reason:** These fields let users compare cooking effort, nutrition status, and
ingredient fit before opening details.

**Owner answer:** Pending.

**Owner reason:** Pending.

### F6-D08 — Preference-match indicator

**Question:** Should cards explain whether a result meets the user's selected
preferences?

**Recommended answer:** Show only a match status returned by Feature 3/4/5;
Feature 6 must not infer that a recipe meets a preference from displayed
values.

**Reason:** The search/data layer owns match validity; the UI should not
recalculate or overstate it.

**Owner answer:** Pending with Feature 3 and search-feature contracts.

**Owner reason:** Pending.

### F6-D09 — Detail handoff

**Question:** What should happen when the user selects a result card?

**Recommended answer:** Send an opaque, short-lived selection handle to
Feature 1. Feature 1 resolves the server-owned candidate ID, source, and
snapshot/cache/transient detail reference, then hands that to Feature 7. Do not
trust client-supplied source/detail IDs or make the card the source of details.

**Reason:** Detail lookup should use authoritative Feature 8/Feature 7 data and
preserve local-versus-web provenance.

**Owner answer:** Pending with Feature 7.

**Owner reason:** Pending.

### F6-D10 — Uncertain and near-miss candidates

**Question:** How should uncertain ingredient matches, local near-misses, and
catalogue-backed similar-dish suggestions appear?

**Recommended answer:** Show them in a separate **Other possibilities**
section after reliable results, with an explicit status label. Do not mix them
into or count them toward the top three reliable results.

**Owner answer:** Yes. Show them separately as recommended; do not count them
toward the top three.

**Owner reason:** The owner accepted the recommendation; no additional reason
was stated.

### F6-D11 — Transient web-candidate details

**Question:** If a web recipe may be displayed but must not be cached, should
the user still be able to select it and open recipe details?

**Recommended answer:** Yes, when source terms permit transient use. Pass a
short-lived opaque reference through Feature 1/8 to Feature 7 without creating
a durable cache entry. If source terms do not permit transient detail access,
show the permitted summary/link only and do not offer the detail action.

**Reason:** This preserves a usable detail flow without retaining content when
long-term reuse is not allowed.

**Owner answer:** Yes. A transient web recipe may be selected and opened when
source terms permit temporary detail use. Use a short-lived reference through
Feature 1/8; do not create a durable cache. If terms prohibit that use, do not
offer the detail action.

**Owner reason:** The owner accepted the recommendation; no additional reason
was stated.

### F6-D12 — Reliable versus other-possibility status

**Question:** Which upstream candidate statuses count as reliable, and which
belong in **Other possibilities**?

**Recommended answer:** Features 4/5 provide an explicit display classification.
Feature 6 treats approved full/partial ingredient matches, plausible local dish
matches, and validated web recipes as reliable; uncertain ingredient-role
matches and disclosed local near-misses/similar dishes belong in
**Other possibilities**. Reject or separately handle candidates with no
recognized status; do not infer reliability from raw scores in the UI.

**Reason:** The search/data owners know their quality signals; Feature 6 should
present those signals rather than independently reinterpret them.

**Owner answer:** Yes. Features 4/5 provide explicit reliability/display
classification. Feature 6 displays it without recalculating reliability.

**Owner reason:** The owner accepted the recommendation; no additional reason
was stated.

### F6-D13 — Partial and pending source outcomes

**Question:** If one source returns results while another source is unavailable
or still pending, how should Feature 6 present the overall state?

**Recommended answer:** Preserve successful source results and show a
source-specific unavailable/pending message for the other source. Do not turn a
partial result into an empty failure or claim all sources completed.

**Reason:** A useful local result should remain visible when optional web
results are pending or unavailable.

**Owner answer:** Pending with Features 4/5.

**Owner reason:** Pending.

### F6-D14 — Reconcile pending source operations

**Question:** How should Feature 6 let users check a source that is still
pending/unknown?

**Recommended answer:** Pass an opaque, scoped operation-status reference
through Feature 1 and reconcile the existing operation. Do not submit a new
search to check status; merge completed candidates into the same result set.

**Reason:** A provider/search operation may have completed after the UI timed
out, and resubmitting could duplicate work or cost.

**Owner answer:** Pending with Features 1/4/5.

**Owner reason:** Pending.

## Open items at this planning checkpoint

- Owner answers remain pending for F6-D04–F6-D09 and F6-D13–F6-D14: layout, combined
  limit, paging behavior, card fields, preference indicator, detail handoff,
  partial/pending source outcomes, and pending-operation reconciliation.
- F6-D11 is resolved with a short-lived Feature 1/8 reference for transient
  details only when source terms allow it; no durable cache is added.
- F6-D10 is resolved: show uncertain/near-miss/similar candidates separately
  under **Other possibilities**, outside the reliable top-three count.
- F6-D12 is resolved: Features 4/5 own reliability classification; Feature 6
  displays it without recalculating reliability.
- Features 4, 5, and 7 must agree on their candidate/detail contracts.
- Feature 6 design and build plan require owner review/approval.
- No implementation is authorized by these discovery decisions.
