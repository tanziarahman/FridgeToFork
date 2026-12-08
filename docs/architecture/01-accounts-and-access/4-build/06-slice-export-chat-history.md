# Slice 6 — Export Chat History

**Risk:** Medium-high — export is a sensitive-data boundary.

**Depends on:** Slice 4 and Gate 3: choose the export format, scope, and
whether tool traces are included. Slice 5 is ordered first so deletion
semantics are established, though the two slices must not be developed in
parallel because they operate on the same conversation data.

## Behavior

An authenticated user downloads only their own requested history in the
approved format and scope. The export is generated on demand; the application
does not retain an extra unmanaged copy.

## Files it may touch

- Export authorization/request operation under `src/exports/`.
- Serializer for the approved format under `src/exports/`.
- UI download action and empty/error states.
- Export unit, authorization, database integration, and browser tests under
  `tests/exports/`.

## Tests — errors first

1. A request for another account's conversation cannot export its data.
2. Empty history produces the agreed empty export/result.
3. Serialization failure does not return a truncated export as successful.
4. A conversation deleted during export is omitted or yields a consistent
   failure according to the approved transaction strategy.
5. A successful export contains exactly the owner's approved data and scope,
   with no tokens or internal provider payloads.

## Done checklist

- [ ] Gate 3 is recorded before implementation.
- [ ] Export contains no other account's data.
- [ ] Format, scope, and maximum export size are documented.
- [ ] The browser test verifies the downloaded content and failure state.
- [ ] The user is told that deleting an account cannot retract files already
  downloaded to their device.
