# Accounts and Access — Guardrails and Reliability

## Product and data guardrails

- Accounts are required for all recipe searches.
- The managed identity service owns password storage and sign-in credentials;
  the application must not store plaintext passwords.
- Email is verified by OTP during registration. Sign-in does not require OTP.
- Password reset uses a verified-email link. Email changes are not supported.
- Chat history is private to its owner. Every read, write, export, and deletion
  checks ownership on the server.
- A conversation's model context never includes another conversation's
  messages. Full history is for the user's view; model input is bounded.
- Saved chats are used for that user's history and context, not cross-user
  personalization. Whether external LLM providers may retain or train on
  submitted text is unresolved and must be addressed before launch.
- Account deletion has no recovery window and removes active account/chat data.
  The non-production demo has no app-managed backup/restore service; do not
  promise one. Provider-side deletion/retention limits must be disclosed.
- Only tool-returned, validated links may be shown. The LLM must not invent URLs.
- Search and ranking are application-controlled; LLM output cannot override
  recipe filters or claim a result exists when the data layer returned none.
- Recipe nutrition requires units, serving basis, and provenance. Unavailable
  or estimated values must not be presented as precise verified values.
- A diet preference must not be represented as an allergy-safety guarantee.
  Allergy/ingredient-exclusion support is an unresolved product question.
- Web pages and recipe text are untrusted input. Extracted content cannot
  instruct the agent to disclose data, change authorization, or ignore policy.
- Secrets belong in local environment or secret-management configuration, not
  source code, container images, or committed documentation.

## Authentication and account protections

- Use provider-supported OTP expiry, resend throttling, password policy,
  password-reset expiry, and session revocation. Exact limits are open.
- Use generic responses where revealing whether an email has an account would
  enable account enumeration.
- Verify identity tokens at the backend and fail closed when validation fails.
- Do not accept a client-supplied `owner_id` as proof of ownership.
- Restrict account and chat operations to the authenticated owner; authorize
  again on every object-level operation.
- Revoke other sessions after password reset. A normal password change should
  offer revoking other sessions.

## Reliability strategy

- Apply bounded timeouts to database and external-provider calls.
- Retry only transient failures, with bounded attempts and backoff. Do not
  retry non-idempotent operations without an idempotency strategy.
- Do not report a message, export, or deletion as successful until the
  application has persisted or completed the operation.
- Database failure blocks protected reads and writes; never substitute
  success-shaped empty data.
- Identity-provider failure blocks new authentication and protected requests
  when the session cannot be validated.
- If web search, video, or article providers fail, preserve available local
  recipe results and degrade optional content clearly.
- If the LLM is unavailable, the application may still perform deterministic
  search; the exact fallback response is open.
- Account deletion across the app database and identity provider must be
  retryable while immediately preventing access. A partial failure must be
  visible to operators and must not create a recovery path for the user.
- Production backup/restore infrastructure and restore drills are out of scope.
  Preserve active-data deletion and disclose third-party provider retention.
- Add health checks for local containers and structured, redacted logs for
  operational errors. Do not log full chat content or credentials by default.
- Production latency, availability, and concurrent-user SLOs are out of scope.
  Demo request limits and external-provider cost safeguards remain required.

## Degraded states to design and test

| Failure | Expected behavior |
|---|---|
| Invalid/expired session | Reject protected request; do not return account data. |
| Database unavailable | Show a useful failure; do not lose or falsely confirm a write. |
| LLM unavailable | Preserve deterministic search where possible; use a clear fallback. |
| Local recipe data unavailable | Report search unavailable; do not fabricate results. |
| Web search unavailable | Return local matches if any and omit web-only content. |
| Email/OTP delivery unavailable | Keep account unverified and allow a safe retry path. |
| Account deletion provider call fails | Keep access blocked, retry cleanup, and report status honestly. |
| Nutrition value missing/estimated | Apply the eventual display rule; never imply verified precision. |

Specific provider choices, failure budgets, retry intervals, provider-retention
disclosures, and user-facing fallback copy remain open. No app-managed backup
duration is planned for the demo.
