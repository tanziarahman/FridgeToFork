# Coding Standards

These are the initial, stack-neutral standards for FridgeToFork. Apply them when implementation begins. Once the language and framework are chosen, add their specific conventions and tool settings here.

## File size and structure

- Keep source files focused on one cohesive responsibility.
- Target no more than 300 non-blank, non-comment lines per source file. Split larger files when there is a clear, cohesive boundary; do not split solely to satisfy the limit.
- Keep generated files out of manual edits.

## Naming

- Follow the established conventions of the chosen language and framework.
- Use clear, descriptive names; avoid unexplained abbreviations and generic names where a domain term is available.
- Use consistent, readable names for tests that describe the behavior or outcome being checked.
- Use lowercase, hyphen-separated names for architecture documentation files, with the project’s numeric prefixes where applicable.

## Comments and documentation

- Prefer clear code and names over comments that merely repeat what the code does.
- Explain non-obvious intent, constraints, or trade-offs where they are needed by the next maintainer.
- Keep comments and documentation accurate when behavior changes.
- Do not put credentials, tokens, or other secrets in source code, comments, or documentation.

## Types

- Enable the strictest practical type-checking mode supported by the selected language and tooling.
- Prefer precise types at boundaries and in shared interfaces.
- Avoid untyped escape hatches and unsafe casts; when one is necessary, keep it narrow and document why.
- Python 3.12 is the approved runtime. Choose any language-specific type
  checker/configuration when its implementation plan is approved; do not add
  tooling ahead of that plan.

## Errors and failures

- Handle errors at the boundary where the application can respond meaningfully.
- Do not silently swallow errors or replace failures with success-shaped defaults.
- Provide useful, appropriately safe error context; do not expose secrets or sensitive internal details to users.
- Test important failure paths, including invalid input and unavailable dependencies, as the relevant feature is designed.

## Tests and verification

- Tests count as code and require an approved plan before they are added.
- Follow the Build Playbook’s test-first workflow: establish error cases first, then implement the smallest change that passes.
- Run the project’s verified checks in Docker once the project has been scaffolded; do not invent commands before they exist.
