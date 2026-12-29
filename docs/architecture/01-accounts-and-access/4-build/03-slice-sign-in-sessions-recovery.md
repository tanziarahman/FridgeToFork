# Slice 3 — Sign-In, Sessions, and Recovery

> **Owner update (2026-12-29):** Sign-in and password-reset requests now use a
> username instead of an email address. The email-era workflow below is
> retained as historical planning context.

**Risk:** High — controls account access after registration.

**Depends on:** Slice 2 and the session-lifetime decision in Gate 2 of
[the roadmap](00-roadmap.md).

## Behavior

Users sign in with email/password without an OTP, can sign out, and remain
signed in on a device according to the agreed expiry policy. They can reset a
forgotten password through a one-time email link or change it by providing the
current password. Email changes are not supported. Multiple device sessions
are allowed. Password reset revokes other sessions; routine password change
offers the agreed option to revoke other sessions.

## Files it may touch

- Sign-in/sign-out UI and session-state handling under `src/accounts/`.
- Identity-adapter operations for sign-in, reset-link initiation, password
  change, and session revocation under `src/accounts/identity/`.
- Provider callback/redirect handling under the selected UI/runtime.
- Account settings view for password change and sign-out.
- Auth integration/provider-contract tests under `tests/accounts/`.

## Tests — errors first

1. Wrong credentials and expired/revoked sessions cannot access protected data;
   responses do not reveal whether an email is registered.
2. Sign-in does not require or send an OTP.
3. Expired or reused reset links cannot change a password.
4. Password change with an incorrect current password is rejected.
5. Email-change attempts are unavailable or rejected.
6. Successful reset revokes other sessions; routine change presents the
   approved revocation option.
7. Valid sign-in/sign-out works across supported devices.

## Done checklist

- [ ] Gate 2 session-lifetime decision is recorded.
- [ ] Reset-link expiry and one-time use are verified with the provider.
- [ ] Session revocation behavior matches the approved policy.
- [ ] No credential or token is placed in logs, URLs, or user-facing errors.
- [ ] Browser tests cover sign-in, sign-out, reset, and password change.
