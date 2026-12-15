# Vision and Goals

## Vision

One agent, two deterministic chains: whatever the user types, the same
validated tools produce the same structured results, and the model only
helps understand and explain them.

## Goals

- Provide exactly nine application tools covering search, comparison,
  labels, details, substitutions, web recipes, articles, and videos.
- Validate every tool call's arguments server-side; execute tools only
  through the orchestrator.
- Let the model interpret free-form requests into validated structured
  intents (or ask a clarification) and phrase explanations strictly from
  tool results.
- Run both chains as fixed tool sequences, including preference-change
  reruns and the single approved web-fallback trigger.
- Give every tool failure a distinct, bounded outcome — never an empty
  success or a fabricated answer.

## Non-goals

- Choosing an agent framework, LLM provider, or prompt-optimisation program.
- Owning search/ranking/detail behaviour (Features 3–9 do).
- Model evaluation harnesses, fine-tuning, or autonomous multi-step planning
  beyond the two fixed chains.
- Production concerns: provider SLAs, spend accounting beyond inherited
  budgets, and agent observability platforms.

## Anti-goals

- The model must not rank, filter, invent nutrition/links/substitutes/
  classifications, or call databases/providers directly.
- Tool or web content must not instruct the model or the application.
- A tool failure must never be narrated as a successful empty result.
