---
description: Create a risk-aware, vertical-slice implementation plan and wait for owner approval.
agent: build
---

Use the `writing-plans` skill to plan: $ARGUMENTS

Follow the repository `AGENTS.md` and local `Build Playbook.md`. Treat the
approved architecture and feature documents as the source of truth. If a
decision that changes the design or implementation path is unresolved, ask
the owner rather than inventing a stack, provider, command, or behavior.

For multi-slice work, save the roadmap and numbered slice documents in
`docs/architecture/<feature-folder>/4-build/`. Each slice must deliver a
visible end-to-end behavior and list behavior, allowed files, error-first
tests, dependencies/parallelism, and a done checklist. Make Slice 1 a Docker
walking skeleton unless the owner directs otherwise.

This command creates planning documentation only. Do not write application
code or tests, and wait for explicit owner approval before implementation.
Never commit or push.
