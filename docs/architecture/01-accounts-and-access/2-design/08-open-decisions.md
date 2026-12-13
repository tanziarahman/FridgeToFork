# Accounts and Access — Open Decisions

Questions not explicitly marked **Resolved** remain open after approval of the
modular-monolith direction. They should be answered before the design is marked
final or implementation begins. Resolved entries are retained for traceability.

## Stack and providers

1. What language, UI framework, application framework, and database engine
   should be used? The overview mentions LangChain/Gemini and Streamlit/Gradio
   candidates, but they are not approved selections.
2. Which managed identity service supports registration OTP, email/password
   sign-in, reset links, session revocation, deletion, and the required
   provider-retention policy?
3. Which LLM provider/model is acceptable, and what are its prompt-retention
   and training terms? The user wants chat data used for that user's history
   and context only; the provider still processes text sent to generate a
   response.
4. Which web-search, recipe-source, video, nutrition, and email services meet
   availability, quota, cost, terms-of-use, and data-handling requirements?

## Chat and account policies

5. For a finite context window, should older messages be omitted, summarized
   within the same conversation, or selected by relevance? How will users know
   that the model may not have every old message in active context?
6. What are OTP expiry, resend throttling, and account-creation abuse limits?
7. How long may an inactive sign-in session remain valid?
8. What is the disclosed backup expiry schedule after permanent account
   deletion, and can the selected identity/LLM providers meet the deletion and
   retention promises?
9. What export format(s) are needed, and should export be per conversation,
   account-wide, or both?
10. Should conversation titles be user-entered, generated from the first
    message, or both?
11. What practical limits apply to number/size of chats and exported data?

## Recipe product and data policies

12. What is the licensed source dataset and what redistribution/storage terms
    apply?
13. How should unavailable, estimated, or low-confidence nutrition values be
    calculated and presented?
14. **Resolved for Feature 3:** Do not include time or serving-count
    preferences in the first version. Feature 3 supports diet, a maximum
    calories-per-serving limit, and one nutrition goal. See
    `docs/architecture/03-recipe-preferences/3-decisions/01-owner-decisions.md`
    (F3-D03).
15. Which cuisine counts qualify a cuisine for the dropdown?
16. **Resolved for Feature 4:** Ask before widening cuisine or relaxing
    ingredient-search filters. If the user declines, keep the current filters
    and let them edit the search. See
    `docs/architecture/04-search-by-ingredients/3-decisions/01-owner-decisions.md`.
17. **Resolved for Feature 6:** “See more” includes additional local matches
    and validated web recipes for dish-name searches, clearly source-tagged.
    Ingredient search remains local-only. See
    `docs/architecture/06-search-results/3-decisions/01-owner-decisions.md`.
18. What is the web-recipe cache freshness/expiry policy and which sources are
    allowed?
19. Should allergy or health-related ingredient exclusions be supported, and
    what safety language is required?
20. What non-functional targets (concurrent users, response latency, cost,
    availability) should guide capacity and reliability design?

## Recommended defaults for review

- Prefer a relational database for recipe relationships, ownership, and
  transactional chat deletion; select the engine with the stack.
- Configure the LLM provider not to use prompts for shared-model training, and
  disclose third-party processing to users.
- Keep context and any summaries strictly conversation-scoped.
- Use the smallest user profile possible: identity subject and verified email
  at the identity provider; no extra profile fields unless a feature requires
  them.
- Publish a short, explicit backup-expiry period and ensure backups cannot
  restore a deleted account to active use.

These are recommendations, not additional owner-approved decisions.
