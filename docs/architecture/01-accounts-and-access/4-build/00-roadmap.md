# Accounts and Access — Slice Roadmap

**Status:** Draft for owner review. The modular-monolith direction is approved;
this roadmap is not approval to implement.

**Goal:** Give every user a verified account with private, persistent,
thread-isolated chat history and account-level export and deletion controls.

**Architecture:** Managed email/password identity with OTP verification at
registration; one application backend owns account-linked conversations and
messages. Model context is bounded and scoped to the selected conversation.

**Tech stack:** Not selected. Do not infer language, UI framework, database
engine, test runner, or base image.

## Plan-wide constraints

- No application code or tests until the owner explicitly approves the plan.
- Docker is the development and test environment from the first implementation
  slice. Tests are written error-first.
- The identity provider handles passwords, OTPs, reset links, and sessions.
  The application must derive ownership from verified identity.
- A conversation's model context must never include another conversation's
  messages.
- Account deletion has no recovery window. Backup expiry must be disclosed and
  must not restore a deleted account to active use.
- Do not commit or push changes.
- `make up` and `make test` become the expected entry points when Slice 1
  defines them. They are not verified project commands yet.

## Decision gates

Resolve each gate before starting the dependent slice; record owner decisions
before implementation.

| Gate | Needed before | Decisions |
|---|---|---|
| **0 — Runtime and test foundation** | Slice 1 | Language/runtime, UI/application framework, relational database engine, test runner, base images, ports, and exact source/test paths. |
| **1 — Identity and email** | Slice 2 | Managed identity and email-delivery providers; OTP expiry, resend/abuse limits, and test sandbox. |
| **2 — Sessions and context** | Slices 3–4 | Inactive-session lifetime; finite-context treatment of older messages; provider retention/training terms before sending chat text. |
| **3 — Export** | Slice 6 | Export format, scope, and whether tool traces are included. |
| **4 — Permanent deletion** | Slice 7 | Backup expiry and the selected providers’ deletion/retention guarantees. |

## Slice order, risk, and dependencies

| # | Slice | User-visible result | Depends on | Risk |
|---|---|---|---|---|
| 1 | [Docker walking skeleton](01-slice-docker-walking-skeleton.md) | Minimal app runs in Docker and one smoke test passes. | Gate 0 | Medium: establishes the runtime foundation. |
| 2 | [Registration and OTP](02-slice-registration-otp.md) | A user verifies email and reaches the signed-in app. | Slice 1, Gate 1 | High: identity and account activation. |
| 3 | [Sign-in, sessions, and recovery](03-slice-sign-in-sessions-recovery.md) | Users can sign in/out and recover/change passwords. | Slice 2, Gate 2 | High: credential and session lifecycle. |
| 4 | [Private chat history](04-slice-private-chat-history.md) | Users create, reopen, and continue isolated conversations. | Slices 1–2, Gate 2 | High: cross-account and cross-thread data isolation. |
| 5 | [Delete a conversation](05-slice-delete-conversation.md) | A user can permanently remove one owned thread. | Slice 4 | High: destructive data lifecycle. |
| 6 | [Export chat history](06-slice-export-chat-history.md) | A user downloads only their own history. | Slice 4, Gate 3 | Medium-high: sensitive-data boundary. |
| 7 | [Permanently delete an account](07-slice-permanent-account-deletion.md) | Account access is revoked and active account data is removed without recovery. | Slices 2–6, Gate 4 | Highest: cross-system deletion and retention. |

## Parallelism

**No slices are currently marked safe to run in parallel.** Registration and
sessions share identity state; conversation, export, and conversation deletion
share account-owned history; account deletion crosses all those boundaries.
After interfaces and file ownership are frozen, individual implementation
tasks may be parallelized only if they have disjoint files and no shared
database or provider state.

## Common verification contract

- Run focused tests first, then the full suite inside Docker.
- Start with failure cases in each slice; prove each expected failure before
  adding its success path.
- Slice 1 defines the test-runner-specific focused command and Makefile
  wrappers. Until then, no application test command is assumed.
- After the stack exists, follow the Build Playbook's clean Docker rebuild,
  full verification, and browser-journey gates.
- Security review is required for account, authorization, export, and deletion
  flows; database review is required for ownership, transactions, indexes, and
  deletion behavior.

## Approval gate

Review this roadmap and every numbered slice document. No code or tests are
authorized until the owner explicitly approves the plan and closes the
decisions required by the next slice.
