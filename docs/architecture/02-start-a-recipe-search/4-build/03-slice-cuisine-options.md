# Slice 3 — Catalogue-Backed Cuisine Options

## Goal

Offer a useful, optional cuisine filter only on the Ingredients path, with
choices owned by Feature 8 and tied to the catalogue snapshot that produced
them.

## Behavior

- The Ingredients form defaults to **Any** and permits one cuisine choice.
- The Recipe-name form never displays or submits cuisine.
- The Feature 1 application boundary requests eligible cuisine options from
  Feature 8; Feature 8 owns the count cutoff and option validation.
- The option response includes the active catalogue snapshot version.
- A selected cuisine is submitted with that version. If the active snapshot
  changed, reject the stale choice, refresh options, and retain ingredient text.
- If options cannot load, apply the owner-approved F2-D09 behavior; recommended
  behavior is to keep **Any** available and show a non-blocking message.

## Files it may touch

Logical boundaries, with exact names/extensions frozen at Gate 0:

- `src/ui/search-start/` — Ingredients-only cuisine selector and stale-list
  refresh state.
- Feature 1's existing application option-loading route/interface.
- Feature 8's existing cuisine-options contract only if it does not already
  provide eligible values and snapshot version. Do not duplicate its counting
  rules in Feature 2.
- `tests/ui/search-start/` — selector/loading/stale-state tests.
- `tests/integration/` — contract tests using a controlled Feature 8 catalog
  boundary and disposable database.

## Tests — errors first

1. Catalogue/database unavailable: do not display fabricated cuisine options;
   preserve **Any** only if the approved contract allows unfiltered search.
2. Unsupported cuisine or cuisine sent from the Recipe-name path is rejected
   server-side.
3. Snapshot promoted after options load: old choice returns a stale-option
   response, refreshes the list, and retains ingredient text.
4. Empty/low-count cuisines are excluded according to the owner-approved
   cutoff.
5. Healthy catalogue returns only eligible cuisines with its snapshot version;
   selecting **Any** sends no cuisine restriction.

## Done checklist

- [ ] F2-D06 and F2-D09 are answered and the catalogue contract is approved.
- [ ] Feature 8 is the sole source of eligible cuisine values and count rules.
- [ ] Cuisine choices carry and validate their source snapshot version.
- [ ] Cuisine appears only in the Ingredients path and defaults to **Any**.
- [ ] Stale/unavailable-option behavior preserves the user's ingredient input.
- [ ] Contract and component tests pass in Docker.

## Open items before execution

- Close Gate 2: answer F2-D06/F2-D09 and review the active catalogue counts.
- Confirm Feature 8 provides the authoritative option/snapshot contract.
- Confirm the Feature 2 design and shared stack before implementation.
