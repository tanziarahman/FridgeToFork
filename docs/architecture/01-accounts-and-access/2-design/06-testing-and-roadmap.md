# Accounts and Access — Testing Strategy and Roadmap

This is a plan for future verification. No tests or application code are being
created in this planning task.

## Testing strategy

### Unit tests

Test domain behavior without external services:

- Ingredient normalization, matching, missing-ingredient comparison, and
  deterministic ranking.
- Dish-name matching and preference filtering.
- Conversation ownership checks and thread-local context selection.
- Context-budget behavior once truncation/summarization policy is decided.
- Nutrition unit conversion, per-serving basis, and estimated/unavailable
  value labeling.
- Web recipe source tagging and link validation.
- Account deletion planning so user-owned data is selected without deleting
  shared recipe catalog data.

### Database integration tests

- Persist/retrieve conversations and messages with the correct owner.
- Reject cross-account reads, edits, exports, and deletes.
- Ensure deleting one conversation removes its messages and preferences only.
- Ensure account deletion removes user-owned active data but preserves shared
  recipes and recipe classifications.
- Test migration, transaction, unique identity-subject, and retry behavior.

### Identity/provider contract tests

Use a provider sandbox or test double; never run destructive tests against
production accounts:

- Registration OTP success, invalid/expired OTP, resend throttling, and
  unverified-account restrictions.
- Verified registration creates a session immediately.
- Email/password sign-in works without OTP.
- Reset link success, expiry, reuse rejection, and session revocation.
- Password change requires the current password.
- Provider outage, invalid token, revoked session, and identity deletion.

### External API contract tests

- LLM timeout, malformed output, refusal, and provider error.
- Web-search no-result, bad URL, malformed recipe extraction, and timeout.
- Video/article provider quota or outage.
- Nutrition API missing values, unit mismatch, quota limit, and timeout.
- Assert application ranking and displayed links do not originate from
  untrusted model text.

### End-to-end tests in Docker

Planned browser journeys:

1. Register, receive test OTP, verify, and land signed in.
2. Sign in with email/password without OTP.
3. Create two conversations and verify they remain isolated.
4. Search by ingredients, see ranked results, and open details.
5. Search by dish, use local match or web fallback, and see correct source tag.
6. Export only the signed-in user's history.
7. Delete one conversation and verify it is absent from history/context.
8. Delete the account, verify sessions are revoked, and verify the account
   cannot be recovered.
9. Exercise provider/database failure states and ensure no data is exposed or
   success falsely reported.

Run all future tests inside the approved Docker foundation per the project
Build Playbook. Gate 0 records the shared focused and full test commands.

## Development roadmap (proposal)

1. **Resolve remaining design decisions:** choose the UI framework and external
   providers; settle privacy, context, data-quality, API, and deletion policies.
2. **Docker walking skeleton:** complete. Reuse the shared app/database/test
   foundation; do not recreate it.
3. **Accounts and conversation lifecycle:** managed identity, OTP registration,
   sign-in, reset, session behavior, private history, export, and deletion.
4. **Recipe-data preparation:** source/license validation, cleaning, schema,
   nutrition provenance, and import validation.
5. **Deterministic local search:** ingredient and dish search, filters, ranking,
   and no-match behavior.
6. **Preferences and ingredient comparison:** thread-scoped preferences,
   essential/optional classification, and missing-ingredient results.
7. **Recipe details:** full details, nutrition presentation, and substitutions.
8. **Web extension:** dish fallback, web recipe cache, articles, and videos.
9. **Demo verification:** provider/request cost limits, active-data deletion,
   accessibility, useful error states, and browser error-path coverage.
   Production SLOs and backup/restore infrastructure are out of scope.

This order follows the current feature inventory while placing account and
privacy foundations before persistent chat history. It is a planning sequence,
not implementation approval.
