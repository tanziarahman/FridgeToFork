# Vision and Goals

## Vision

Give users a clear starting point in the single Recipe Agent: they can either
name a recipe they want, or list ingredients they have. The chosen path
determines which focused form they see.

## Goals

- Let the user select **Recipe name** or **Ingredients** and confirm the choice.
- Show only the input relevant to the confirmed path.
- On the ingredients path, offer an optional single-cuisine filter, defaulting
  to **Any**.
- Validate and submit a structured request to the existing application.
- Show progress while submitting, prevent repeat submissions while busy, and
  retain entered values if submission fails.
- Allow the user to go back and change paths before searching; clear the
  path-specific text input when switching paths.

## Non-goals

- Matching, filtering, ranking, or returning recipes.
- Preferences, nutrition filters, missing-ingredient comparison, or recipe
  details.
- Web recipe search, extraction, caching, or related content.
- General-purpose cooking conversation or LLM interpretation of the form.
- Account creation, identity-provider selection, or a new chat-history system.

## Anti-goals

- Do not silently route one path as the other.
- Do not accept an empty request as a successful search.
- Do not claim a search succeeded when the application or downstream search
  module rejected it.
- Do not create a second agent, API service, database, worker, or cache for
  this feature.

## Success criteria

- A user can select either path, confirm, enter the appropriate input, and
  submit it.
- Recipe-name requests contain a recipe name only; ingredient requests contain
  one or more comma-separated ingredient names and may include one cuisine.
- Invalid input cannot be submitted, and server-side validation rejects
  malformed requests even if client validation is bypassed.
- Submission progress, duplicate prevention, and retry after failure behave as
  described in the discovery notes.
- The request reaches the selected application search boundary without
  model-based routing.
