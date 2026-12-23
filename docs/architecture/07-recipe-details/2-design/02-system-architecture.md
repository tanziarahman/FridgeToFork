# System Architecture

## Scope and boundaries

Feature 7 is the detail flow inside the existing modular monolith. It does not
create a service, database, cache, or worker.

- **Feature 1** owns authentication, conversation authorization, UI routing,
  and resolving Feature 6's opaque selection handle to a server-owned
  candidate/source/snapshot or transient reference.
- **Feature 8** owns the authoritative recipe record: validated local snapshot
  recipes, permitted web-recipe cache entries, the transient web reference
  check, canonical ingredients, and essential/optional classifications.
- **Feature 7** owns detail assembly: summary, ingredients, steps, nutrition
  display, You have / You need comparison, substitution lookup, and related
  content.
- **Feature 4** supplies the ingredient-search context (the user's recognized
  ingredients) when the selection came from that path.
- **Feature 6** owns result cards and selection; it never supplies detail data.

Feature 1 Gate 0 has approved Python 3.12, FastAPI/Uvicorn, PostgreSQL 16,
pytest, and the shared Docker runtime. Diagrams remain logical; the UI
framework and external providers remain open.

## Logical components

- **Detail flow (Feature 7):** takes a resolved selection, loads the record
  via Feature 8's read model, compares ingredients when context exists, and
  returns a typed detail view.
- **Substitution tool (Feature 7, backed by Feature 8 data):** deterministic
  lookup of substitutes for one missing ingredient.
- **Related-content tools (Feature 1 web tools):** `find_articles` /
  `find_videos` return validated links; Feature 7 caps and displays them.
- **Failure states:** stale selection, expired transient reference, missing
  record, and data-store failure are distinct outcomes that return the user to
  the preserved result list.

## Boundary and container view

Every arrow is labeled with the action or data crossing the boundary. All
application modules are logical components, not separate services.

```mermaid
flowchart LR
    U[User] -->|selects a result card| UI[Feature 1 UI]
    UI -->|opaque selection handle| APP[Feature 1 orchestrator]
    APP -->|verified session and conversation ownership check| IDP[Managed identity]
    APP -->|resolve handle to candidate, source, snapshot or transient ref| F7[Feature 7 detail flow]
    F7 -->|read recipe record by stable ID and source| F8[Feature 8 recipe read model]
    F8 -->|snapshot, permitted-cache, or transient record reads| DB[(Shared application database)]
    DB -->|recipe record with provenance and quality status| F8
    F8 -->|authoritative recipe record| F7
    F7 -->|missing-ingredient substitution lookup| SUB[suggest_substitute tool]
    SUB -->|curated substitution data| DB
    F7 -->|related-content request for the recipe| WEB[Feature 1 web tools]
    WEB -->|validated article and video links| F7
    F7 -->|typed detail view or bounded failure| APP
    APP -->|detail page or return-to-results state| UI
    UI -->|show recipe or preserved results| U
```

## Data flow rules

1. The client sends only the opaque selection handle; it cannot choose a
   recipe ID, source, or snapshot.
2. Feature 7 loads the record fresh from Feature 8 — never from card text.
3. Ingredient comparison uses the user-ingredient context bound to the
   originating search by Feature 1/4, rechecked against the resolved selection.
4. Related content is optional: failures degrade to an omitted section, never
   to a failed detail page.

## Integration constraint

Feature 8's local dish-search slice already names a recipe-detail read
module. Under F7-D01 that module is Feature 8's read model consumed here; it
must not grow its own detail page, comparison, or related-content logic.
