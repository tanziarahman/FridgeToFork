# Options and Decision

## Context

Feature 1 already placed an LLM and web tools inside the modular application,
and later features defined their own search/detail behaviours. What no feature
yet owns is the shared contract layer: the named tools, their argument/result
shapes, a common error vocabulary, and hard rules for model output. Without
it, every feature would wire the model slightly differently.

## Options

### A. Contract layer inside Feature 1's orchestrator — selected

Feature 10 defines a registry of nine tools with validated contracts and a
strict model boundary. Feature 1 executes turns and dispatches calls;
owning features implement each tool behind its contract.

- **Benefits:** One place enforces "tools compute, model talks"; features
  keep their behaviour ownership; no new deployment unit.
- **Costs:** Contracts must be frozen jointly with Features 3–9 owners.
- **Deployment:** Logical module in the existing app; no new service.

### B. Separate agent service/framework wrapper

- **Benefits:** Framework conveniences (the overview floated LangChain).
- **Costs:** A second orchestration owner beside Feature 1, new deployment
  and credential surface, and a stack commitment the project has not made —
  disproportionate for a non-production demo.
- **Deployment:** New service/container. Rejected.

### C. No shared contract; each feature wires the model itself

- **Benefits:** Zero coordination.
- **Costs:** Inconsistent errors, duplicated prompt rules, and no single
  place to stop invented rankings/links. Rejected.

## Decision

**Option A is selected** (planner decisions F10-D01–F10-D03). The overview's
LangChain/Gemini/Streamlit names remain unapproved candidates; implementation
chooses adapters behind these contracts. The shared runtime gate is closed;
agent-framework and provider choices remain open.
