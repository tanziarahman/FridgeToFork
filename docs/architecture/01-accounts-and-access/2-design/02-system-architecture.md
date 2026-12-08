# Accounts and Access — System Architecture

## Scope

The system supports account-based recipe discovery, conversation history,
recipe details, and optional web content. It has two search entry paths:

1. Match a user's available ingredients against the curated recipe collection.
2. Find a requested dish in the collection, then use an approved web-recipe
   tool if there is no local match.

The UI framework and application stack are not selected. The diagram shows
logical boundaries, not a prescribed technology.

## Logical containers and responsibilities

- **User interface:** account flows, conversation list, search modes,
  preferences, results, recipe detail, and chat-history export.
- **Modular application:** verifies identity tokens; enforces ownership;
  orchestrates conversation context and internal tools; performs recipe
  filtering, matching, ranking, comparison, and detail lookup; stores chat and
  recipe data; calls external providers when needed.
- **Managed identity service:** email/password registration and sign-in,
  registration OTP, password-reset links, and session lifecycle.
- **Application data store:** accounts mapped to identity subjects, recipe
  catalog and derived data, conversation records, and messages.
- **External AI/web services:** generate language responses or provide web
  recipes, articles, and videos. External services are not trusted as the
  source of recipe ranking or fabricated links.
- **Recipe-data preparation:** an offline import/enrichment operation that
  cleans the source dataset and persists validated recipe and nutrition data.

## Context diagram

```mermaid
flowchart LR
    U[User] --> UI[Recipe Agent UI]
    UI <--> IDP[Managed identity service]
    UI --> APP[Modular application]
    APP --> DB[(Application data store)]
    APP --> LLM[LLM provider]
    APP --> WEB[Web search / recipe tools]
    APP --> YT[Video provider]
    PREP[Offline recipe-data preparation] --> DB
    NUT[Nutrition data provider] --> PREP
```

The UI may communicate with the identity provider for its supported
authentication flow. Recipe and conversation data is accessed only through
the application backend, which derives the owner from a verified identity
token rather than trusting a user-supplied owner ID.

## Application modules

1. **Identity adapter:** validates tokens and maps the provider's stable subject
   to an application account record. It does not store passwords.
2. **Conversation module:** creates and lists conversations, appends messages,
   constructs context from one conversation only, exports history, and deletes
   conversations.
3. **Preference module:** applies the currently supported diet and nutrition
   filters. Preferences are not shared across conversations.
4. **Recipe catalog/search module:** provides dataset lookup, cuisine and
   preference filters, fuzzy dish matching, ingredient matching, ranking, and
   recipe retrieval.
5. **Ingredient comparison/enrichment module:** compares available and
   required ingredients; creates essential/optional classifications once when
   absent and saves them for later searches.
6. **Web tools module:** invokes permitted web recipe/article/video providers,
   validates returned links, and handles web-recipe tagging and caching.
7. **Nutrition/data-preparation module:** imports and validates source records
   and nutrition values. User-facing uncertainty and provenance rules remain
   to be decided.

These are logical modules within one application deployment, not separate
services.

## Request path

```mermaid
flowchart TD
    A[User submits a message and search mode] --> B[Verify session and account]
    B --> C[Load only the selected conversation]
    C --> D[Build bounded context for that conversation]
    D --> E[Interpret request and select application tools]
    E --> F{Search mode}
    F -->|Ingredients| G[Match, filter, rank, compare ingredients]
    F -->|Dish name| H[Dataset fuzzy-name search]
    H --> I{Local match?}
    I -->|Yes| J[Return ranked local results]
    I -->|No| K[Web recipe tool and extraction]
    G --> L[Save user and assistant messages]
    J --> L
    K --> L
    L --> M[Render results or recipe detail]
```

The language model may interpret a request and produce an explanation. The
application tools remain authoritative for filters, search results, ranking,
ingredient comparison, nutrition fields, and source links. Web content is
untrusted input and must not override system rules.

## Trust and data boundaries

- Identity credentials and primary authentication state belong to the managed
  identity service.
- The application stores only the minimum identity mapping needed to associate
  product data with a stable account subject.
- Conversations and messages are account-owned application data.
- Conversation context is limited to the selected conversation and a finite
  model context budget. The strategy for older messages is still open.
- External AI and web services receive only the information required for the
  requested operation. The provider's retention/training policy is an open
  decision and must be disclosed before launch.
- Recipe data and user chat data have distinct ownership and deletion
  lifecycles; deleting an account must not delete shared catalog records.

## Important failure paths

- Invalid or expired identity session: reject protected operations and offer
  sign-in; do not return chat data.
- Database unavailable: fail the operation clearly; do not claim a message,
  export, or deletion succeeded unless it was persisted.
- LLM unavailable: local deterministic recipe search may still be possible;
  exact fallback UX is an open decision.
- Web provider unavailable: return local results where available and clearly
  indicate that optional web content could not be loaded.
- No local ingredient match: the product's retry/relaxation behavior needs an
  owner decision.
- No dish match and no web result: report not found and suggest similar dishes
  only when supported by actual catalog results.
