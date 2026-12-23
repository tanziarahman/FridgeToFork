# Accounts and Access — Domain Model

## Model overview

The model separates identity, conversation history, and the shared recipe
catalog. The diagram is conceptual; field types and physical schema depend on
the selected database.

```mermaid
erDiagram
    ACCOUNT ||--o{ CONVERSATION : owns
    CONVERSATION ||--o{ MESSAGE : contains
    CONVERSATION ||--o{ CONVERSATION_PREFERENCE : has
    RECIPE ||--o{ RECIPE_INGREDIENT : uses
    INGREDIENT ||--o{ RECIPE_INGREDIENT : appears_in
    RECIPE ||--o| NUTRITION_PROFILE : has
    RECIPE ||--o| ESSENTIAL_OPTIONAL_CLASSIFICATION : classified_by
    RECIPE ||--o{ WEB_RECIPE_CACHE : may_reference

    ACCOUNT {
        string identity_subject
        datetime created_at
    }
    CONVERSATION {
        string id
        string owner_subject
        string title
        datetime created_at
        datetime updated_at
    }
    MESSAGE {
        string id
        string conversation_id
        string role
        text content
        datetime created_at
        int sequence
    }
    CONVERSATION_PREFERENCE {
        string conversation_id
        string preference_key
        string preference_value
    }
    RECIPE {
        string id
        string name
        string cuisine
        string instructions
        int prep_time_min
        int cook_time_min
        int servings
        string source
    }
    INGREDIENT {
        string id
        string canonical_name
    }
    RECIPE_INGREDIENT {
        string recipe_id
        string ingredient_id
        string quantity
        boolean optional
    }
    NUTRITION_PROFILE {
        string recipe_id
        string basis
        string provenance
        string values
    }
    ESSENTIAL_OPTIONAL_CLASSIFICATION {
        string recipe_id
        string provenance
        datetime created_at
    }
    WEB_RECIPE_CACHE {
        string id
        string source_url
        datetime fetched_at
        datetime expires_at
    }
```

## Entities and ownership

- **Account:** application-side identity mapping using the managed provider's
  stable subject. The provider owns credentials and verified email. No extra
  profile fields are required by the agreed scope.
- **Conversation:** belongs to exactly one account. It is the boundary for
  visible history and model context. Multiple conversations per account are
  supported.
- **Message:** belongs to exactly one conversation. User and assistant
  messages are part of the readable/exportable history. Whether tool traces
  are stored is not yet decided; raw provider payloads should not be stored by
  default.
- **Conversation preference:** holds preferences associated with a
  conversation, not account-wide memory. Preferences persist when that
  conversation is reopened; a new conversation starts without preferences.
  See Feature 3 decision F3-D04.
- **Recipe:** curated source record with identity, description, instructions,
  cuisine, type, times, serving data, and provenance.
- **Ingredient / recipe ingredient:** canonical ingredients and their
  quantities/relationship to recipes. Essential/optional status is generated
  once and reused; the exact storage representation is an implementation
  decision.
- **Nutrition profile:** nutrition values with units, per-serving basis,
  source, and an indication of estimated or unavailable values. Exact display
  and quality rules are open.
- **Web recipe cache:** separate from curated recipes, tagged as “From the
  web,” with source URL and freshness metadata. Cache lifetime and refresh
  policy are open.

## Invariants

1. Every conversation has exactly one owner; every message belongs to a
   conversation.
2. The backend derives account ownership from the verified session. A client
   cannot gain access by changing an account or conversation identifier.
3. No new conversation receives context from another conversation.
4. Older messages remain available as history until the user deletes them,
   but only a bounded subset or derived summary can fit into a model request.
   The truncation/summarization rule is still open.
5. Deleting a conversation removes its messages and conversation-scoped
   preferences from active application data.
6. Deleting an account makes its conversations inaccessible and permanently
   removes them from active application data. The demo has no app-managed
   backup/restore service; provider-side retention remains subject to each
   provider's documented deletion policy.
7. Account deletion does not remove shared recipe catalog data or
   recipe-level essential/optional classifications.
8. Export includes only the requesting user's conversations and messages.
9. A web recipe remains distinguishable from a curated dataset recipe, and
   displayed links must originate from a tool result.

## Context and retention

The full transcript is retained for user-visible history until deletion. The
model context is finite and thread-local. This document does not decide whether
older messages are omitted, summarized, or selected by relevance. Any
conversation summary used as derived context must remain scoped to that
conversation and be deleted/exported with it.
