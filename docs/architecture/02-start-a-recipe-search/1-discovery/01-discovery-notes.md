# Feature 2: Start a Recipe Search — Discovery Notes

## Status

Discovery notes captured from the owner's answers. This records the agreed
user-facing flow so far; it is not a completed design, implementation plan, or
approval to write application code or tests.

## Goal

Let a user start one of two focused recipe-search paths through a single agent:

- Search using ingredients the user has.
- Search for a recipe by name.

Feature 2 collects and submits the request to the selected path. Preferences,
recipe matching, and results are handled by later feature work.

## Agreed flow

1. Show two path buttons: ingredients and recipe name.
2. The user selects a path and confirms it. They may change their selection
   before confirming.
3. After confirmation, show the form for that path:
   - **Recipe path:** one text box for a recipe name. It is not a general
     cooking-question input.
   - **Ingredients path:** one text box for a comma-separated list of ingredient
     names. Ingredient quantities are not required.
4. On the ingredients path only, offer an optional single-cuisine choice.
   Default to **Any**. Show only cuisines with enough recipes to make searching
   useful.
5. Provide a separate **Search** button. Keep it disabled until the relevant
   text box contains a value: a recipe name or at least one ingredient.
6. Before search submission, let the user go back and change paths. Clear the
   path-specific text input when switching paths.
7. While the search is in progress, show progress and prevent duplicate
   submissions.
8. If submission fails, retain the input and allow the user to retry.

## Open questions

- Set the minimum recipe-count threshold for cuisine options after inspecting
  the catalog; do not guess the threshold in this discovery.
- Define the user-facing labels and helper text for the two path choices and
  their input fields.
- Define navigation and path-switching behavior after a search has been
  submitted.
- Confirm how the submitted request is handed off to the later search features.
- Decide whether an unsent form draft survives a page reload or browser restart.

## Dependencies and constraints

- The application stack is still unselected in the project architecture index;
  do not assume a framework, language, or implementation approach.
- The cuisine choices and their usefulness depend on the prepared recipe
  catalog.
- This discovery does not authorize implementation. Follow the project plan,
  design-review, and owner-approval gates before writing application code or
  tests.
