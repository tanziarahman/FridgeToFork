# Slice 3 — Local Dish Search and Recipe Detail

**Risk:** Medium — first end-user path over the validated snapshot.

**Depends on:** Slice 2. Can run in parallel with Slice 4 after the shared
candidate/result contract is frozen and files are disjoint.

## Behavior

A user enters a dish name and sees plausible local recipe candidates. The
user selects a candidate and sees its instructions, serving count, source
attribution, and available details. Similar local names are shown for user
selection; the system does not silently choose a fuzzy match. If no plausible
local result exists, this slice shows a clear “not found locally” state;
Slice 7 later adds web fallback.

## Files it may touch

- Dish-name query module under `src/catalog/dish-search/`.
- Recipe detail/read module under `src/catalog/recipe-detail/`.
- Separate dish-search and recipe-detail UI components/routes.
- Candidate DTO/repository boundary only if the contract from Slice 2 is
  insufficient; any change must be coordinated with Slice 4.
- Unit, catalog-integration, and browser tests under
  `tests/catalog/dish-search/` and `tests/catalog/recipe-detail/`.

## Tests — errors first

1. Empty/invalid dish input returns validation feedback.
2. No plausible local candidate returns the local not-found state without
   inventing a recipe.
3. Several similar titles show distinct candidates and stable `Srno`
   identities; the user must select.
4. A selected candidate displays only its own recipe fields/source.
5. A valid local dish query returns candidates and opens the selected detail.

## Done checklist

- [ ] Search is against the active snapshot version pinned for the request.
- [ ] Fuzzy ranking is deterministic and does not use model-generated
  candidates.
- [ ] Duplicate titles remain distinguishable by stable source ID.
- [ ] No web fallback is introduced until Slice 7.
- [ ] Browser journey covers query → candidate choice → recipe detail.

