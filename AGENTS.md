# FridgeToFork — OpenCode Instructions

## Project guidance

- Follow `Build Playbook.md` as the project's workflow guide when it is available in this local checkout. The playbook files are ignored by Git and therefore are not distributed with the repository.
- The owner approved the shared Phase 5 runtime foundation on 2026-12-15: Python 3.12, FastAPI + Uvicorn, PostgreSQL 16, pytest, app on `127.0.0.1:8000`, source under `src/fridge_to_fork/`, tests under `tests/`. Gate 0 details are in `docs/architecture/01-accounts-and-access/4-build/00-gate-0-runtime-foundation.md`.
- The architecture index is `docs/architecture/README.md`. Keep it current as architecture documents move between Done, Planning, and Next.
- Apply `docs/architecture/13-coding-standards.md` once implementation begins; add stack-specific standards only after the stack is chosen.
- Use OpenCode's `AGENTS.md` instructions rather than assuming Claude Code-specific setup or memory features.

## Project state

- Phase 5 Docker walking skeleton exists: root `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `.gitattributes`, `Makefile`, `requirements.txt`, `requirements-dev.txt`, FastAPI health entry point under `src/fridge_to_fork/`, and pytest tests under `tests/`. No CI workflow or lint/format configuration yet.
- The repository includes `.gitignore`, `docs/architecture/README.md`, `docs/architecture/13-coding-standards.md`, `skills-lock.json`, project skills under `.agents/skills/` and `.opencode/skills/`, and custom OpenCode agents/commands under `.opencode/`.
- `Build Playbook.md` and `Build Playbook.html` are present locally but ignored by Git.
- Docker Desktop on Windows (server `linux/x86_64`) and Docker Compose v2 are installed and working. GNU Make 4.4.1 is installed via winget; a new shell may need to be opened before `make` is on `PATH`.
- Verified project commands: `make up` (starts healthy app + db, health at `GET /health/live` and `GET /health/ready`), `make test` (runs pytest in the `test` Compose profile; 5 passed), `make reset`, `make shell`, `make logs`, `make ps`.
- Copy `.env.example` to `.env` before running Compose. `.env` is git-ignored and must never be committed.

## Standing instructions

- Do not write or modify application code or tests until the owner explicitly approves the proposed implementation plan. Tests count as code.
- Plan first: document architecture and decisions, review them, and obtain the owner's explicit approval before implementation.
- When implementation is approved, follow the playbook's Docker-first and test-first workflow.
- Never commit or push changes to GitHub.
- Keep durable project decisions, corrections, and conventions in this file or the relevant architecture documentation.
- Report checks honestly; do not claim a command passed unless it was run and passed.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, use the graph before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. For a precise structural lookup, run a terse `file:line` command — `graphify def NAME`, `graphify callers NAME` / `graphify callees NAME` (add `--depth 3` for callers of callers), `graphify chain FROM TO`, `graphify importers FILE`, `graphify tests NAME`, or `graphify outline FILE`; `callers` already cross-checks with rg, so do not grep again to confirm. Use `graphify query "<question>"` for a broad question about how a feature spans files. Read raw files only for the lines these commands point to. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

## Planning, architecture, and review capabilities

These are project-local OpenCode skills and agents. OpenCode skill IDs come
from their directory names; use the ID without Claude/ECC namespace prefixes
(for example, `@brainstorming`, not `@superpowers:brainstorming`). Load only
the capabilities relevant to the task rather than loading every skill.

### Expected workflow for new feature work

1. **Discover and challenge:** Use `@brainstorming` for non-trivial new
   behavior/design, `@grilling` to surface assumptions, and `@search-first`
   before adding a dependency or integration. Use `@research` or
   `@deep-research` when external facts need investigation. Use `@graphify`
   for codebase questions when its graph exists, following the graphify rules
   above. For execution-path exploration, use the `code-explorer` or built-in
   `explore` subagent.
2. **Design and record:** Use `@senior-architect`, the `architect` or
   `code-architect` subagent as appropriate; use
   `@architecture-decision-records` for durable architectural decisions,
   `@api-design` for API shape, `@contract-first` for shared contracts, and
   `@hexagonal-architecture` when ports/adapters boundaries are relevant.
   Store decisions in the relevant feature's existing `docs/architecture/`
   structure; do not create a separate `docs/adr/` tree unless the owner
   approves that structure. Do not run skill-provided scripts or install
   dependencies without approval.
3. **Plan before implementation:** Use `/ecc/plan` for a feature plan; it
   invokes the `writing-plans` workflow and saves plans under
   `docs/architecture/<feature-folder>/4-build/`. Use the `planner` subagent
   for read-only plan decomposition, `/ecc/epic-decompose` for local epic
   breakdowns, and `@blueprint` for large multi-session plans.
   `@gsd-plan-phase` is installed, but its upstream workflow references GSD
   helper agents and Claude-specific paths; verify those dependencies before
   relying on that workflow.
4. **Review:** For local changes, use `/ecc/code-review` (read-only; runs the
   `code-reviewer` subagent) or `/ecc/python-review` (runs `python-reviewer`).
   Use `@requesting-code-review` when finishing a task and
   `@receiving-code-review` when acting on review feedback. Use
   `@adversarial-reviewer` for a critical diff review, `@security-review` and
   the `security-reviewer` subagent for security-sensitive changes, the
   `python-reviewer` subagent for Python-specific checks, the
   `silent-failure-hunter` subagent for swallowed errors/fallbacks, the
   `pr-test-analyzer` subagent for test coverage quality, the
   `database-reviewer` subagent for schema/query work, and the
   `rag-pipeline-reviewer` subagent for RAG retrieval/evaluation work.
   `typescript-reviewer` is available if TypeScript/JavaScript is introduced.
   `@council` is for decisions with multiple credible options, not routine
   implementation.

### Installed IDs

- **Discovery:** `brainstorming`, `grilling`, `search-first`, `research`,
  `deep-research`, `graphify`.
- **Architecture/design:** `senior-architect`,
  `architecture-decision-records`, `api-design`, `contract-first`,
  `hexagonal-architecture`.
- **Planning:** `writing-plans`, `blueprint`, `gsd-plan-phase`; command
  `/ecc/plan`, `/ecc/epic-decompose`; subagent `planner`.
- **Implementation:** `docker-patterns`, `senior-devops`,
  `test-driven-development`, `tdd-workflow`, `tdd`, `tdd-guide`,
  `python-testing`, `react-testing`, `executing-plans`,
  `subagent-driven-development`.
- **Review:** skills `adversarial-reviewer`, `council`, `security-review`,
  `requesting-code-review`, `receiving-code-review`; commands
  `/ecc/code-review`, `/ecc/python-review`; subagents `code-reviewer`,
  `python-reviewer`, `typescript-reviewer`, `silent-failure-hunter`,
  `pr-test-analyzer`, `security-reviewer`.
- **Other previously selected skills:** `codebase-onboarding`,
  `coding-standards`, `configure-ecc`, `karpathy-guidelines`.
- **Skill provenance/safety:** `tdd-guide` is installed from
  `alirezarezvani/claude-skills` because the current ECC repository did not
  publish that ID. The Skills CLI flagged `subagent-driven-development` with a
  critical Snyk risk and `tdd-workflow` with a medium risk; review them before
  use. Installing `subagent-driven-development` does not override the standing
  rule to delegate only when explicitly requested. TDD skills overlap;
  `react-testing` applies only if a React UI is selected.
- **Custom subagents:** `code-explorer`, `architect`, `code-architect`,
  `database-reviewer`, `security-reviewer`, `rag-pipeline-reviewer`; built-in
  `Explore` remains available.
- **Review note:** The `hexagonal-architecture` skill has a medium Snyk
  warning because one example demonstrates Stripe/payment authorization. Use
  its architecture guidance only; do not execute payment examples or add
  payment integrations without explicit approval.
- **Review-skill provenance:** `requesting-code-review` and
  `receiving-code-review` were installed from `obra/superpowers` on 2026-12-27.
  The Skills CLI flagged them with critical and medium Snyk risks respectively;
  both `SKILL.md` files were read and contain workflow guidance only. Re-check
  them when updating.
- **Custom subagents:** `code-explorer`, `architect`, `code-architect`,
  `database-reviewer`, `security-reviewer`, `rag-pipeline-reviewer`,
  `code-reviewer`, `python-reviewer`, `typescript-reviewer`,
  `silent-failure-hunter`, `pr-test-analyzer`; built-in `Explore` remains
  available.
