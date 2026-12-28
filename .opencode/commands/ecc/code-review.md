---
description: Review local changes for correctness, security, tests, and maintainability; report findings without editing or publishing.
agent: code-reviewer
subtask: true
---

Review the local change set for: $ARGUMENTS

Follow the repository `AGENTS.md` and treat the approved architecture and
feature documents under `docs/architecture/` as the source of truth. This
command is **local and read-only**:

- Review the actual local diff and read each changed file in full, plus enough
  surrounding code, callers, and tests to judge correctness.
- If `$ARGUMENTS` names a PR number, URL, or branch, do not fetch private data
  or post reviews, comments, approvals, or change requests. Review the local
  diff and state that remote PR publishing is disabled in this project.
- Do not edit application code, tests, or docs, and do not create files under
  `.claude/`. Return findings to the parent session.
- Run non-destructive validation only when available and appropriate. In this
  repository, `make test` runs pytest in the Docker `test` profile. Never claim
  a check ran or passed unless it was actually run and passed; list checks that
  were skipped or unavailable.

## Review Checklist

- **Correctness (CRITICAL/HIGH):** logic errors, off-by-ones, null handling,
  edge cases, race conditions, error propagation, silent failures.
- **Security (CRITICAL/HIGH):** hardcoded credentials, injection, auth and
  authorization gaps, unsafe input handling, path traversal, SSRF, secret
  exposure in logs.
- **Tests (HIGH):** error-first coverage for changed behavior, missing failure
  and boundary cases, assertions that would catch real regressions.
- **Types and contracts (HIGH):** type mismatches, unsafe casts, API/schema
  drift from approved architecture.
- **Project compliance (HIGH):** matches `AGENTS.md`, approved architecture,
  `docs/architecture/13-coding-standards.md`, and existing project patterns.
- **Maintainability (MEDIUM/LOW):** unnecessary complexity, deep nesting,
  duplicated logic, dead code, unclear naming, missing docs for public
  interfaces.

Report only high-confidence findings you can tie to an exact file and line.
A clean review with zero findings is acceptable; do not manufacture issues.

## Report Format

For each finding:

```text
[SEVERITY] path/to/file.py:LINE
Issue: <concrete problem>
Trigger: <input, state, or path that produces the bad outcome>
Fix: <smallest safe remediation>
```

Then include:

- **Validation:** checks run and their actual results, plus checks not run.
- **Decision:** `APPROVE`, `REQUEST CHANGES`, or `BLOCK` based on the highest
  severity finding (`CRITICAL` blocks, `HIGH` requests changes).
