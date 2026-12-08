# Build Playbook

## From idea to a running feature, the way we build

A project-agnostic template. Plan first, with numbered architecture docs and an approved plan. Then implement in small slices, test first, with the whole project running in Docker. Deployment is out of scope here; this playbook ends with the feature running and tested on your own machine.

## Six rules that hold the whole flow together

1. **No code before an approved plan.** Architecture and decisions are written and signed off first. Tests count as code.
2. **Docker from the first line of code.** The project runs in containers on every machine. “Works on my machine” is not accepted.
3. **Tests before code, errors first.** The failing test and the error cases exist before the implementation does.
4. **Small, surgical slices.** One slice touches only what it needs and can be reviewed alone.
5. **Review, then prove.** Independent reviewers, then lint, types and tests inside Docker. Evidence before claims.
6. **Docs are part of done.** Plans, decisions and results live in the repo for the next person.

## Workflow at a glance

Phases 0–4 are planning and happen once per feature. Implementation starts at phase 5. Phases 6–10 repeat for each slice. When a bug is found, write a failing test first, then fix it and repeat the loop.

| Phase | Name | Focus |
|---|---|---|
| 0 | Setup | Rules, memory, standards, Docker installed |
| 1 | Discover | Read code, research, challenge the idea |
| 2 | Design | Numbered docs, diagrams, testing strategy |
| 3 | Decide and approve | Decisions list, review, owner says “go” |
| 4 | Slice and plan | Vertical slices, tests per slice |
| 5 | Dockerize | Dockerfile and Compose; app and tests run |
| 6 | Build test-first | Red, green, refactor; errors first, in Docker |
| 7 | Review | Four parallel reviewers; address small findings |
| 8 | Verify in Docker | Lint, types, all tests inside containers |
| 9 | Run and E2E in Docker | Start locally and exercise browser journeys |
| 10 | Docs and close | Update docs and report every repo |

## Phase by phase

### Phase 0 — Setup

**Goal:** Make the rules, tools and context permanent so every session starts from the same place.

**Steps**
1. Install Docker (Docker Desktop on macOS and Windows, Docker Engine on Linux) plus Docker Compose v2. Check with `docker version` and `docker run --rm hello-world`.
2. Create the repo. Add `CLAUDE.md` in the repo and a global one in `~/.claude` with standing rules: which skills to use, no AI commits or pushes, and plan approval before code.
3. Create `docs/architecture/README.md` as an index with three headings: Done, Planning, Next.
4. Write `13-coding-standards.md`: file size limit, naming, comment style, strict types, error handling.
5. Turn on memory so decisions and corrections survive between sessions.

**Example request:** “Set up CLAUDE.md for this repo: follow Karpathy guidelines, prefer ECC skills, never commit or push, no code before I approve the plan.”

**Suggested skills:** `andrej-karpathy-skills:karpathy-guidelines`, `ecc:coding-standards`, `ecc:project-init`, `ecc:codebase-onboarding`, `ecc:configure-ecc`.

**Exit when:** `docker run --rm hello-world` works; the rules file and standards doc exist; the docs README index exists.

### Phase 1 — Discover

**Goal:** Understand the problem and existing code before proposing anything.

**Steps**
1. Write the problem in three sentences: who has it, what hurts, and what “fixed” looks like.
2. Read the code the feature will touch. Trace the real execution path from input to output.
3. List unknowns. Research each from primary sources (official docs and the code itself). Save notes in `1-discovery/`.
4. Have the AI challenge the idea, one question at a time, until no hidden assumption is left.
5. Write remaining open questions for the owner.

**Example request:** “Grill me on this feature idea: `<idea>`. One question at a time. Challenge my assumptions.”

**Suggested skills and agents:** `mattpocock-skills:grilling`, `ecc:search-first`, `mattpocock-skills:research`, `ecc:deep-research`, `graphify`, `ecc:code-explorer`, `Explore`.

**Exit when:** The problem fits in three sentences and open questions are written down.

### Phase 2 — Design the architecture in docs

**Goal:** Discuss and document the design first. Use numbered files, one concern each, read in order.

**Steps**
1. Brainstorm two or three options with trade-offs and one recommendation.
2. Write the numbered docs: vision, system architecture, domain model, guardrails, reliability, testing strategy, and roadmap.
3. Draw each flow that crosses a boundary: who calls whom, what is stored, what can fail. Label every arrow.
4. **Runtime view:** list required containers (app, database, cache, worker), their ports, environment variables, and volumes. This becomes the Docker plan in phase 5.
5. Write the testing strategy: what is tested at unit, contract, component, and browser levels, and which error cases matter most.
6. Record each real choice as a decision with its reason.

**Example request:** “Use brainstorming for `<feature>`. Give two options with a recommendation, then write the docs under `docs/architecture/NN-<feature>/2-design`, including a container list for Docker.”

**Suggested skills and agents:** `superpowers:brainstorming`, `ecc:plan`, `ecc:architecture-decision-records`, `ecc:contract-first`, `ecc:api-design`, `engineering-skills:senior-architect`, `ecc:hexagonal-architecture`, `ecc:architect`, `ecc:code-architect`.

**Exit when:** Every flow has a diagram and an error path; the container list is written; the testing strategy covers every layer.

### Phase 3 — Decide and get approval

**Goal:** Settle every open question, review the design for risks, and get explicit approval before any code.

**Steps**
1. Put each open question in a decisions doc with a recommended answer. The owner answers; record the answer and reason.
2. Run an independent design review for security, reliability, cost, and simplicity. Each reviewer returns numbered findings.
3. Fix the design for each finding or document why it is deferred.
4. Repeat the short open-items list at the end of every planning step.
5. Ask for the “go”.

> **Gate:** The owner says “go” on the plan. Until then, do not edit code or tests.

**Example request:** “Review this design as a security reviewer and a reliability reviewer. Return numbered findings with severity.”

**Suggested skills and agents:** `mattpocock-skills:grilling`, `engineering-skills:adversarial-reviewer`, `ecc:council`, `ecc:security-review`, `ecc:security-reviewer`, `ecc:database-reviewer`, `ecc:rag-pipeline-reviewer`.

**Exit when:** Every decision has an owner answer; findings are fixed or consciously deferred; the owner gives a written “go”.

### Phase 4 — Break down into slices and plan

**Goal:** Turn the approved design into small slices that each deliver something testable.

**Steps**
1. Cut vertically: each slice goes from input to visible result, not “all models, then all APIs”.
2. Make slice 1 a **walking skeleton**: the smallest thing that runs in Docker and passes one test. It proves the setup before real features.
3. For each slice, write the behaviour in plain words, files it may touch, tests (errors first), and a done checklist.
4. Order slices by risk and dependency. Mark which can run in parallel because they share no state.
5. Save them in `4-build/` as numbered slice docs.

**Example request:** “Use writing-plans. Cut the approved design into vertical slices. Slice 1 is a Docker walking skeleton. For each slice: behaviour, files, tests (errors first), checklist.”

**Suggested skills and agents:** `superpowers:writing-plans`, `ecc:plan`, `ecc:blueprint`, `ecc:epic-decompose`, `gsd-plan-phase`, `ecc:planner`, `Plan`.

**Exit when:** Each slice has behaviour, files, tests, and a checklist; dependencies and parallel slices are marked.

### Phase 5 — Dockerize the project

**Goal:** Before real features, get an empty but working project running in containers. Everything after this runs through Docker.

**Steps**
1. Check the machine with `uname -m` and `docker version`. Note the OS and CPU type (`x86_64` or `arm64`).
2. Write a multi-stage `Dockerfile` with `base`, `deps`, `dev`, and `test` stages.
3. Add `.dockerignore` and `.env.example`. Copy the example to `.env`; never commit `.env`.
4. Write `compose.yaml` from the phase 2 container list: app, database, test service, healthchecks, and named volumes.
5. Add a `Makefile` with `up`, `test`, `shell`, `logs`, and `reset`.
6. Add one trivial endpoint (or command) and one passing test.
7. Run `make up` and `make test`. Both must work from a clean checkout.

**Example request:** “Dockerize this project: multi-stage Dockerfile, Compose with app and db, healthchecks, Makefile. My machine is `<macOS arm64 / Windows WSL2 / Ubuntu x86_64>`.”

**Suggested skills:** `ecc:docker-patterns`, `engineering-skills:senior-devops`, `superpowers:test-driven-development`.

**Exit when:** `make up` starts a healthy stack; `make test` passes in a container; a teammate can run it from a fresh clone.

### Phase 6 — Build the slice, test first

**Goal:** The test is the specification. Write the failing test, make it pass with the smallest change, then clean up. Code runs in containers.

**Steps**
1. Start the stack with `make up`. Keep it running; the source folder is mounted so edits reload.
2. Open the slice doc. List cases, errors, and edge cases first.
3. **Red:** write one failing test. Run `make test`; confirm it fails for the right reason.
4. **Green:** write the smallest code that passes. No extras.
5. **Refactor:** clean names and structure while tests stay green. Match the surrounding code style.
6. Repeat for the next case. Touch only the files the slice lists.
7. If you add a dependency, rebuild with `docker compose build`.

**Example request:** “Slice 2, test first. List the cases with errors first. Write the failing test, run it in Docker, then the smallest code to pass.”

**Suggested skills and agents:** `superpowers:test-driven-development`, `ecc:tdd-workflow`, `mattpocock-skills:tdd`, `andrej-karpathy-skills:karpathy-guidelines`, `ecc:python-testing`, `ecc:react-testing`, `superpowers:executing-plans`, `superpowers:subagent-driven-development`, `ecc:tdd-guide`.

**Exit when:** All new tests pass in the container, none are skipped; the diff touches only planned files.

### Phase 7 — Review

**Goal:** Get independent eyes on the slice before it counts as done.

**Steps**
1. Run four reviewers in parallel: correctness, security, language idioms, and test quality.
2. Ask one reviewer to hunt specifically for swallowed errors and silent fallbacks.
3. Check Docker files too: no secrets baked in, non-root user, pinned versions.
4. Fix small findings immediately. Write bigger ones in the slice doc for the owner.
5. Verify each finding before applying it. Do not accept feedback blindly.

**Example request:** “Run four reviewers in parallel on this slice: code, security, python, tests. Return findings by severity and fix the small ones.”

**Suggested skills and agents:** `ecc:code-review`, `ecc:security-review`, `ecc:python-review`, `superpowers:requesting-code-review`, `superpowers:receiving-code-review`, `ecc:code-reviewer`, `ecc:security-reviewer`, `ecc:python-reviewer`, `ecc:typescript-reviewer`, `ecc:silent-failure-hunter`, `ecc:pr-test-analyzer`.

**Exit when:** There are no open high-severity findings; deferred items are written down.

### Phase 8 — Verify in Docker

**Goal:** Prove it works before saying it works, in the same environment everyone else uses.

**Steps**
1. Run lint, type check, and the full test suite inside the containers, not on the host.
2. Run the coverage report and read the gaps.
3. Rebuild from scratch with `docker compose build --no-cache`, then run `make test`. This catches dependencies hidden by cached layers.
4. Paste the real output into the checkpoint. If something fails, say so with the output; never report a skipped step as done.
5. Write the checkpoint doc: what was built, what was tested, and what is left.

**Example request:** “Run lint, type check and the full test suite inside the containers after a no-cache rebuild. Show the real output.”

**Suggested skills:** `superpowers:verification-before-completion`, `ecc:quality-gate`, `ecc:verification-loop`, `ecc:test-coverage`, `ecc:checkpoint`.

**Exit when:** Lint, types, and tests are green after a clean build; the checkpoint doc is written.

### Phase 9 — Run and E2E in Docker

**Goal:** Bring the whole stack up locally and drive it like a real user.

**Steps**
1. Run `make reset`, then `make up` for a clean stack. Load seed data if needed.
2. Open the app at `http://localhost:<port>`. Watch logs with `make logs`.
3. Run the browser journeys planned in phase 2: happy path, then each error path. Use a real browser (Chrome DevTools MCP or Playwright).
4. Record each scenario as pass or fail with evidence: screenshot, network trace, or console output.
5. On failure, reproduce it in a test first, fix it, and run the loop again.
6. Save the results report in `5-results/`.

**Example request:** “Bring the stack up with Docker Compose, then run the browser journeys for slice 2. Report pass or fail per scenario with evidence.”

**Suggested skills and agents:** `ecc:e2e-testing`, `ecc:browser-qa`, `engineering-skills:senior-qa`, `superpowers:systematic-debugging`, `mattpocock-skills:diagnosing-bugs`, Chrome DevTools MCP, `ecc:e2e-runner`.

**Exit when:** All planned scenarios pass on the local stack; the results report is saved.

### Phase 10 — Docs and close

**Goal:** Leave the repo easier to understand than you found it. Deployment is handled outside this playbook.

**Steps**
1. Update the docs index: move the feature from Planning to Done and list what is next.
2. Add test results and deferred items.
3. Document how to run it: exact Docker commands in the feature README.
4. End with a short report listing every repo touched (code and docs) and every repo not touched.
5. The developer reviews the diff, commits, and pushes.

**Example request:** “Update the docs index and write the per-repo report: code and docs changed, or not touched.”

**Suggested skills:** `ecc:update-docs`, `ecc:update-codemaps`, `ecc:living-docs-governance`, `superpowers:finishing-a-development-branch`, `ecc:save-session`.

**Exit when:** The docs index is current; run instructions are written; the per-repo report is sent.

## Docker guide

Every project in this playbook runs in containers from day one. A new teammate clones the repo, copies `.env.example` to `.env`, runs `make up`, and has the same environment as everyone else.

### Files every project has

| File | Purpose |
|---|---|
| `Dockerfile` | Multi-stage image definition: `base`, `deps`, `dev`, `test`. |
| `compose.yaml` | Runs the whole stack: app, database, cache, test service. Healthchecks and named volumes live here. |
| `.dockerignore` | Keeps `.git`, `.env`, virtual envs, `node_modules`, and caches out of the build. |
| `.env.example` | Every variable with a safe placeholder. The real `.env` is never committed. |
| `Makefile` | Short commands so teammates do not need to memorize Docker flags. |

### Write the Dockerfile for your machine

1. **Find your platform.** Run `uname -m` (`x86_64` means Intel/AMD; `arm64` or `aarch64` means Apple Silicon or ARM). Run `docker version --format '{{.Server.Os}}/{{.Server.Arch}}'` to see what Docker will run.
2. **Pick an official base image** with a pinned minor version, such as `python:3.12-slim` or `node:22-slim`. Never use `latest`. Confirm the tag supports your platform: `docker buildx imagetools inspect python:3.12-slim` lists `linux/amd64` and `linux/arm64`.
3. **Install dependencies before copying source.** Copy only `requirements.txt` (or `package.json` and the lockfile), install, then copy the code. Rebuilds can reuse the cached dependency layer.
4. **Use stages.** `dev` runs the app; `test` runs the test suite. Same dependencies, different command.
5. **Run as a non-root user.** Create a user and switch to it with `USER`.
6. **Add `.dockerignore`** before the first build so secrets and large folders never enter the image.
7. **Test it alone:** `docker build --target dev -t app:dev .`, then `docker run --rm -p 8000:8000 app:dev`.
8. **Wrap it in Compose** with the database and healthchecks, then add Makefile shortcuts.

### Example Dockerfile (Python)

For Node, swap the base image and install command.

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN useradd --create-home app

FROM base AS deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM deps AS dev
COPY --chown=app:app . .
USER app
CMD ["python", "-m", "app"]

FROM deps AS test
COPY --chown=app:app . .
USER app
CMD ["pytest", "-q"]
```

### Example `compose.yaml`

```yaml
services:
  app:
    build:
      context: .
      target: dev
    env_file: .env
    ports: ["8000:8000"]
    volumes: [".:/app"]
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes: ["pgdata:/var/lib/postgresql/data"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10
  test:
    build:
      context: .
      target: test
    profiles: ["test"]
    env_file: .env
    depends_on:
      db:
        condition: service_healthy
volumes:
  pgdata:
```

### Example `Makefile`

```makefile
up:    ; docker compose up --build
test:  ; docker compose run --rm test
shell: ; docker compose exec app bash
logs:  ; docker compose logs -f app
reset: ; docker compose down -v
```

### Example `.dockerignore`

```text
.git
.env
.venv
node_modules
__pycache__
.pytest_cache
coverage
```

### What changes by machine

| Machine | What to know |
|---|---|
| Linux x86_64 | Native speed. Files created inside a container belong to root unless you set `user: "${UID}:${GID}"` on the service. Docker Engine; Desktop is not needed. |
| Linux arm64 | Use images that publish `linux/arm64`. Most official images do. Check with `docker buildx imagetools inspect <image>`. |
| macOS Apple Silicon (M1–M4) | Containers run as arm64. If an image only has amd64, set `platform: linux/amd64` on that service; it works but runs slower under emulation. Bind-mounting very large folders is slow, so keep `node_modules` or the virtualenv in a named volume. |
| macOS Intel | Native amd64. Same as Linux, with slower bind mounts. Give Docker Desktop enough memory in Settings → Resources. |
| Windows 10 or 11 | Docker Desktop with the WSL2 backend. Keep the repo inside the WSL Linux filesystem (for example `~/projects`), not under `/mnt/c`, or file watching is slow. Add `* text=auto eol=lf` to `.gitattributes` so shell scripts keep LF line endings. |
| Any machine | Reach the host from a container with `host.docker.internal`. Containers talk to each other by service name (`db`, not `localhost`). |

### Daily commands

| Task | Command |
|---|---|
| Start the stack and rebuild if needed | `make up` |
| Run the tests | `make test` |
| Open a shell inside the app | `make shell` |
| Follow the app logs | `make logs` |
| Rebuild after changing dependencies | `docker compose build` |
| Rebuild with no cache | `docker compose build --no-cache` |
| Wipe containers and database data | `make reset` |
| See what is running | `docker compose ps` |

> **Docker rules:** Pin image versions; never put secrets in the image or in git; use one process per container; keep data in named volumes; give every depended-on service a healthcheck; run tests in a container, not on the host. Suggested skills: `ecc:docker-patterns`, `engineering-skills:senior-devops`.

## The test-first loop (phase 6 in detail)

1. **List the cases:** one line per behaviour. Put errors, empty input, bad permissions, and timeouts first.
2. **Red:** write one failing test. Run it in Docker. Confirm it fails for the right reason.
3. **Green:** write the smallest code that passes. No extras.
4. **Refactor:** clean names and structure while tests stay green. Keep the diff surgical.
5. **Repeat:** take the next case. When the list is done, run the whole suite.

| Layer | What it proves | Written when | Tools and skills |
|---|---|---|---|
| Unit | One function or class behaves, including every error branch | Before the code, phase 6 | `superpowers:test-driven-development`, `ecc:python-testing` |
| Integration / contract | Services, database, and APIs agree on shape and errors | With the slice that crosses the boundary | `ecc:contract-first`, `ecc:api-design` |
| Frontend component | Components render and handle input and failure states | Before the component | `ecc:react-testing`, `engineering-skills:senior-qa` |
| Browser E2E | A real user journey works on the local Docker stack | Planned in phase 2, run in phase 9 | `ecc:e2e-testing`, `ecc:browser-qa`, Chrome DevTools MCP |
| Security and review | No injection, leaked secrets, or missing permission checks | Every slice, phase 7 | `ecc:security-review`, `ecc:security-reviewer` |

## Repo and docs folder template

```text
repo root/
  CLAUDE.md
  Dockerfile
  compose.yaml
  .dockerignore
  .env.example
  Makefile
  src/ ...
  tests/ ...
  docs/architecture/
    README.md          done / planning / next
    01-vision-and-goals.md
    02-system-architecture.md
    03-domain-model.md
    05-guardrails-and-security.md
    06-reliability-and-scalability.md
    07-testing-strategy.md
    08-implementation-roadmap.md
    13-coding-standards.md
    NN-feature-name/
      README.md        start here + how to run
      1-discovery/     research, notes
      2-design/        flows, diagrams, containers
      3-decisions/     questions + owner answers
      4-build/         slice docs + checkpoints
      5-results/       E2E reports
```

**Why numbered?** A new teammate reads the files in order and gets the story: why, what, how, how we test, and how we build.

**Slice doc template**
- Goal in one sentence
- Behaviour: inputs, outputs, errors
- Files allowed to change
- Tests, error cases first
- Docker commands to run it
- Done checklist and review notes

## Team rules

| Rule | Why |
|---|---|
| Plan approval before any code or test edit | Cheap to change a document, expensive to change merged code. |
| Everything runs in Docker, from slice 1 | Same environment for everyone. New teammates start with one command. |
| The AI does not commit or push | A person owns what reaches the repo. |
| Deployment is not part of this flow | It is handled separately by the owner. Do not change cloud resources from a build session. |
| Edit only inside the feature’s isolated folder | New work cannot break existing behaviour. |
| No secrets in code, docs, images, or chat | Use `.env` locally (git-ignored) and `.env.example` in the repo. |
| Short answers in chat, detail in files | Chat scrolls away, files stay. |
| Report every repo after changes | Nothing gets forgotten across backend, frontend, and tooling repos. |
| Say what failed and what was skipped | Trust in a “done” report depends on honest negatives. |

## Starting a new project: first-day checklist

- [ ] Install Docker and run `hello-world`.
- [ ] Create the repo and `docs/architecture/README.md`.
- [ ] Write `CLAUDE.md` with standing skill rules.
- [ ] Write the coding standards doc.
- [ ] Write vision and goals in three sentences.
- [ ] List open questions for the owner.
- [ ] Draft the architecture, container list, and testing strategy.
- [ ] Get the written “go”.
- [ ] Cut slice 1 as a Docker walking skeleton.
- [ ] Write its first failing test.

---

Skill names are from a Claude Code setup: Superpowers, ECC, Karpathy guidelines, mattpocock-skills, engineering-skills, and GSD. Swap in equivalents if you use a different toolset; the phases stay the same. Dockerfile and Compose snippets are starting points; adjust ports, base images, and services to your stack.
