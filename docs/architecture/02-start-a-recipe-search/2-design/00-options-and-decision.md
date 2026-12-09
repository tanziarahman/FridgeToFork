# Options and Decision

## Context

The user wants one Recipe Agent with two distinct paths: search by a recipe
name, or search using ingredients. Feature 2 collects and submits the request;
it does not implement recipe matching.

Feature 1 already sets a modular-monolith direction. The application stack is
not selected.

## Options

### A. Structured request through the application — selected

The UI submits a typed request containing the selected path and only the
corresponding fields. The existing application validates it and hands it to the
appropriate recipe-search module.

- **Benefits:** explicit routing, predictable validation, and tests that do not
  depend on language-model interpretation.
- **Costs:** the request contract must be maintained between the UI and
  application modules.
- **Deployment:** remains inside the existing application; no new service or
  container.

### B. Conversational parsing

The UI submits the user's text as a chat message with a path hint. The agent
interprets the text and decides how to route it.

- **Benefits:** could later support flexible, conversational corrections.
- **Costs:** adds model dependence and ambiguity to a form flow with known,
  path-specific fields; it complicates validation and repeatable testing.

## Decision

The owner selected **Option A**. Send a structured request to the existing
application boundary. Do not use an LLM to choose the path or extract the
recipe/ingredient fields in Feature 2.

The exact transport, serialization, module interface, and physical file paths
remain for the builder after the stack and cross-feature contract are approved.
