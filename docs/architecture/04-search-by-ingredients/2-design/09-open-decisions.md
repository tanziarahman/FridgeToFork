# Open Decisions

The owner-confirmed behavior is recorded in
[`../3-decisions/01-owner-decisions.md`](../3-decisions/01-owner-decisions.md).
The following implementation contracts remain to be agreed; Feature 4 must not
invent Feature 8/9 data policies.

## Cross-feature contracts

1. Feature 8 must implement the typed `Feature8CatalogPort` contract in
   `src/fridge_to_fork/ingredient_search/` without leaking storage-row shapes.
2. Feature 8/9 must implement the agreed role/review states; only approved
   essential/optional labels support confirmed matches. F9-D04 thresholds are
   owner-approved.
3. Feature 2/3 must consume the `CatalogReason` values for cuisine versus
   strict-preference no-match and offer the appropriate user-controlled action.
4. Candidate continuation/pagination and selection-handle fields remain to be
   agreed with Features 1 and 6. Feature 4 must preserve rank across pages.
5. Decide the Feature 8 soft-goal ordering evidence needed by Feature 4 after
   its primary ingredient-fit dimensions (F3-D18). The initial Slice 2 ranks
   ingredient fit only.

## Product and operational details

6. Exact input ceilings and copy/accessibility behavior are owned by Feature 2
   and the shared application design.
7. Feature 8's cuisine eligibility/count threshold and active-snapshot policy.

Implementation default: use ascending stable `source_srno` as the final
tie-break after the owner-defined ingredient-fit dimensions.

The runtime foundation is approved. The UI framework, identity provider, and
external model/search providers are project-level decisions, not Feature 4
stack blockers. No production SLO or backup/restore gate applies to this demo.

## Approval

The owner approved this design and build roadmap on 2026-12-23. The Feature 4
consumer contract is defined; close provider adoption and downstream contracts
before the dependent integration slices.
