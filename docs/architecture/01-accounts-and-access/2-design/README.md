# Accounts and Access — Design

**Status:** Planning. The owner approved the modular-monolith direction with
managed authentication and application-owned product data. Specific technologies
and several product policies remain open. This is not approval to implement.

## Read in order

1. [Architecture options and recommendation](01-options-and-decision.md)
2. [System architecture](02-system-architecture.md)
3. [Domain model](03-domain-model.md)
4. [Interactions and workflows](04-workflows.md)
5. [Guardrails and reliability](05-guardrails-and-reliability.md)
6. [Testing strategy and roadmap](06-testing-and-roadmap.md)
7. [Docker runtime/container plan](07-docker-runtime.md)
8. [Open decisions](08-open-decisions.md)
9. [Slice roadmap](../4-build/00-roadmap.md) — numbered slice documents follow
   in `../4-build/`; review and approve before implementation.

## Approved direction

- Use a modular monolith for the application.
- Use a managed identity service for email/password authentication and
  verification; keep recipe, conversation, and message data in an
  application-controlled database.
- Keep each conversation's agent context isolated from other conversations.
- Keep search and ranking in deterministic application tools; the language
  model interprets requests and explains results.

## Scope and limitations

These documents describe the proposed architecture and local Docker runtime.
They do not select a language, UI framework, database engine, authentication
vendor, LLM provider, or external API. Those choices and the questions in
`08-open-decisions.md` must be settled before the architecture is final.

No application code, tests, or Docker configuration is included.
