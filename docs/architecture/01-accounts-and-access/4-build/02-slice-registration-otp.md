# Slice 2 — Registration and OTP

> **Owner update (2026-12-28):** Email OTP verification was removed at the
> owner's request. Registration now activates the account and signs the user in
> immediately; verification codes are never generated, delivered, or verified.
>
> **Owner update (2026-12-29):** Sign-up and sign-in now use a case-insensitive
> username (3-32 characters: letters, numbers, dots, underscores, or hyphens)
> instead of an email address. Password recovery also accepts the username.
> The OTP/email details below are retained as historical planning context.

**Risk:** High — creates account identity and controls when an account becomes
usable.

**Depends on:** Slice 1 and Gate 1 in [the roadmap](00-roadmap.md): select the
managed identity/email providers and agree on OTP expiry, resend/abuse limits,
and provider test sandbox.

## Behavior

A user registers with email and password, receives and submits an OTP, and is
signed in immediately after successful verification. An unverified account
cannot access protected app data. The identity provider handles the password;
the application stores only the stable identity mapping needed to own product
data.

## Files it may touch

Logical source/test paths below are mapped to exact language-specific files
after Gate 0:

- Registration UI and request/response boundary under `src/accounts/`.
- Managed-identity adapter for registration and OTP verification under
  `src/accounts/identity/`.
- Account-mapping model and schema migration under the selected data/migration
  layout.
- Registration/verification tests under `tests/accounts/registration/`.
- Test email capture or identity-provider sandbox configuration for local
  Docker tests.

## Tests — errors first

1. Invalid email/password input is rejected without creating an application
   account.
2. Duplicate-email responses do not disclose whether a registered account
   exists.
3. Wrong, expired, or reused OTP does not verify the account or issue an
   authenticated application session.
4. Email delivery/provider failure leaves the account unverified and offers a
   safe retry path.
5. Successful verification creates the account mapping, starts a session,
   and allows a protected request.

## Done checklist

- [ ] Gate 1 is recorded.
- [ ] Passwords and OTPs are never logged or stored by the application.
- [ ] OTP expiry and resend throttling are enforced by the provider or a
  documented application boundary.
- [ ] Protected routes reject unverified identities.
- [ ] The user lands in the signed-in app immediately after OTP verification.
- [ ] Provider contract tests run against a sandbox/test double in Docker.
