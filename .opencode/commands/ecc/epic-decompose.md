---
description: Draft a local, dependency-ordered decomposition of an epic without modifying GitHub.
agent: build
---

Use the epic-decomposition workflow for: $ARGUMENTS

Follow `AGENTS.md` and `Build Playbook.md`. Read the relevant approved feature
design and planning documents. Return a proposed breakdown with:

- numbered, vertical, independently reviewable work units;
- plain-language behavior and visible outcome for each;
- files/logical components each unit may touch;
- dependencies, risks, and any genuinely independent parallel work;
- error-first tests and a done checklist.

This OpenCode adaptation is **local and non-mutating**: do not create or edit
GitHub issues, branches, code, tests, or files. If the owner wants the plan
saved, place it in the feature's `docs/architecture/<feature-folder>/4-build/`
only after they request that. GitHub-backed epic decomposition requires the
separate ECC coordination script and explicit owner approval; that integration
is not installed in this project.
