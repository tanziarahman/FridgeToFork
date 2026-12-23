# Accounts and Access — Component Interactions and Workflows

## Account registration and sign-in

The managed identity service owns passwords, email verification, and
authentication sessions. The application stores an account mapping only after
the identity subject is verified.

```mermaid
sequenceDiagram
    actor User
    participant UI as Recipe Agent UI
    participant ID as Managed Identity
    participant Mail as Email Delivery
    participant App as Application
    participant DB as Application DB

    User->>UI: Submit email and password
    UI->>ID: Create pending account
    ID->>Mail: Send registration OTP
    Mail-->>User: OTP
    User->>UI: Enter OTP
    UI->>ID: Verify OTP
    ID-->>UI: Verified identity and session
    UI->>App: Initialize account with session
    App->>ID: Validate identity/session
    App->>DB: Ensure account mapping exists
    App-->>UI: Account ready
```

After OTP verification, the user is signed in immediately. Sign-in uses email
and password without an OTP. Password reset uses a single-use link delivered
to the verified email. Email changes are not supported. An in-session password
change requires the current password. A reset revokes other active sessions;
a normal password change should offer revocation of other sessions.

**Failure handling:** OTP delivery or verification failure must not activate
the account; provide a bounded resend path. Exact OTP expiry, resend limits,
and enumeration-safe messages are open decisions. Identity-service outages
must fail closed for protected data.

## Conversation and recipe search

```mermaid
sequenceDiagram
    actor User
    participant UI as UI
    participant App as Modular Application
    participant DB as Application DB
    participant LLM as LLM Provider
    participant Web as Web Tools

    User->>UI: Choose mode, enter request, choose preferences
    UI->>App: Submit request + conversation ID + session
    App->>App: Verify session and enforce ownership
    App->>DB: Load selected conversation and matching recipes
    App->>App: Build bounded context from this conversation only
    App->>LLM: Interpret request / prepare response
    App->>DB: Search, filter, rank, compare via application tools
    alt Ingredient search
        App->>DB: Find matches and missing ingredients
    else Dish name has local match
        App->>DB: Fuzzy name search and preference filters
    else Dish name has no local match
        App->>Web: Search and extract an online recipe
    end
    App->>DB: Persist user/assistant messages and any web cache record
    App-->>UI: Results or a clear error/degraded response
    UI-->>User: Render results and conversation history
```

The LLM must not invent search rankings, nutrition facts, or links. Application
tools own data lookup, filtering, ranking, ingredient comparison, and source
validation. If an essential/optional classification is missing, a bounded
enrichment helper may generate it once, save it, and reuse it.

## Recipe detail and related content

1. The user selects a result.
2. The application fetches the complete recipe from the local catalog or the
   separate web-recipe cache.
3. It displays the recipe's source tag, times, servings, ingredients the user
   has/needs, steps, and nutrition values with the agreed provenance treatment.
4. Substitution suggestions are returned by an application tool.
5. Related articles and videos are optional. Display only links returned by
   approved web tools; if a provider fails, omit that optional section and
   explain the limitation without fabricating links.

## Conversation export

1. The authenticated user requests an export.
2. The application derives the account subject from the session.
3. It selects only conversations owned by that subject and serializes the
   requested history.
4. The UI provides the export as a download.

Export format, inclusion of tool traces, and whether export can be per-thread
or account-wide are open decisions.

## Conversation deletion

1. The user chooses a conversation and confirms deletion.
2. The application checks ownership.
3. The application deletes the conversation, messages, and conversation-scoped
   preferences from active storage.
4. The UI removes it from history and confirms only after success.

No other user's data or shared recipe catalog records are affected.

## Account deletion

1. The signed-in user explicitly confirms permanent deletion; there is no
   recovery window.
2. The application immediately blocks further access and revokes sessions.
3. The application deletes all owned conversations, messages, preferences,
   exports under its control, and the local identity mapping.
4. The managed identity is deleted. A retryable deletion record may be needed
   to complete this cross-system operation without making the account
   recoverable.
5. The non-production demo has no app-managed backup/restore service. Disclose
   any retention by the managed identity/LLM providers; do not claim those
   providers have deleted data until their documented process confirms it.

The exact ordering, provider deletion guarantees, and handling of
provider-side request logs remain open. User-facing success must not be claimed
until active application data is removed and remaining cleanup is accurately
described.
