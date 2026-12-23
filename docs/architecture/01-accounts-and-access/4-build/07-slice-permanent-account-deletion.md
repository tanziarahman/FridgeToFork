# Slice 7 — Permanently Delete an Account

**Risk:** Highest — irreversible, cross-system deletion and provider-retention
implications.

**Depends on:** Slices 2–6 and Gate 4. Account access, conversation lifecycle,
export behavior, and provider deletion guarantees must be understood first.

## Behavior

After explicit confirmation, account deletion has no recovery window. The
application immediately blocks access and revokes sessions, removes all
account-owned active conversations/messages and the local identity mapping,
then completes managed-identity deletion. Cleanup is safely retryable. The
demo has no app-managed backup/restore service. Disclose provider-side
retention/cleanup limitations. Shared recipes and recipe classifications
remain. The product cannot remove copies the user previously downloaded.

## Files it may touch

- Account-deletion coordinator and idempotent cleanup boundary under
  `src/accounts/deletion/`.
- Account deletion confirmation and progress/failure UI under
  `src/accounts/`.
- Identity-provider deletion/revocation adapter under
  `src/accounts/identity/`.
- Database cleanup logic/migration only if required by the approved schema.
- Redacted operational logging for incomplete cleanup.
- Provider contract, retry, database integration, authorization, and browser
  tests under `tests/accounts/deletion/`.

## Tests — errors first

1. Provider or database failure blocks access immediately and does not report
   deletion as complete prematurely.
2. Retrying deletion is idempotent and neither restores access nor duplicates
   cleanup side effects.
3. Revoked sessions cannot read history while provider cleanup is pending.
4. A deleted account cannot be restored through an application recovery path.
5. Successful deletion removes account-owned active data and preserves shared
   recipes/classifications.
6. User-facing confirmation distinguishes active application-data removal from
   any remaining provider-side retention.

## Done checklist

- [ ] Gate 4 is recorded and provider deletion/retention terms are verified.
- [ ] There is no recovery window.
- [ ] Access is revoked before asynchronous provider cleanup completes.
- [ ] Cleanup failure is observable and retryable without exposing chat data.
- [ ] No app-managed backup/restore is introduced; provider retention limits
  are accurately disclosed.
- [ ] End-to-end tests cover full deletion and a partial-provider-failure path.
- [ ] Security and database reviews address authorization, cascades, retries,
  and transaction boundaries.
