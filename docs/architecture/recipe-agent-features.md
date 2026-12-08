# Recipe Agent: Feature Inventory

## Purpose and status

This document turns the current recipe-agent overview and flow chart into a
trackable feature inventory. It is a planning document, not an implementation
plan or approval to write application code.

The sign-up and sign-in feature is included because the project owner confirmed
that it is planned, although it is not shown in the current flow chart or
overview. No application stack is selected by this document.

## 1. Accounts and access

- **Register:** allow a new user to create an account.
- **Sign in:** allow a registered user to access the application.
- **Sign out:** allow a signed-in user to end their session.
- **Account recovery and profile management:** decide whether these are
  required.
- **Access policy:** decide whether recipe search can be used without signing
  in, or whether an account is required.
- **Account data:** decide whether anything beyond account credentials is
  associated with an account. The current design only describes preferences
  kept for a session; it does not specify saved preferences, search history,
  or saved recipes.

## 2. Start a recipe search

- Present two search modes:
  - **I have ingredients** — find recipes using ingredients the user has.
  - **I want a specific dish** — find recipes for a dish the user names.
- Let the user optionally select a cuisine; default to **Any**.
- Provide an input suited to the selected mode and a way to submit the search.

## 3. Recipe preferences

- Let the user set a nutrition goal: high protein, low carb, or low fat.
- Let the user set a maximum calories-per-serving value.
- Let the user choose a diet: vegetarian, non-vegetarian, or any.
- Let the user apply preferences or skip them.
- Allow preferences to be changed during the flow. Add new choices to the
  current preference list, retain earlier choices, and rerun the search.
- The current design does not specify whether preferences persist between
  sessions or across devices.

## 4. Search by ingredients

- Match the user's ingredient list against recipes in the recipe dataset.
- Apply the selected cuisine and preference filters.
- Rank matches and identify ingredients the user is missing for each recipe.
- If no recipes match, widen the cuisine or relax a filter and retry.

## 5. Search by dish name

- Search the dataset for the requested dish using a fuzzy name match and the
  selected filters.
- If the dataset has no match, search the web and extract a recipe.
- Label an online recipe **From the web** and cache it in a separate table.
- If no online recipe is found, tell the user and suggest similar dishes.

## 6. Search results

- Show the top three recipe matches and provide an option to see more.
- For each result, show its image, name, cooking time, calories, and whether
  the user has all required ingredients or how many are missing.
- Let the user select a result to view its details.

## 7. Recipe details and related content

- Show the recipe name, preparation time, cooking time, servings, and calories.
- Separate ingredients into **You have** and **You need**, including quantities
  where available.
- Show numbered cooking steps.
- Show per-serving calories, protein, carbohydrates, and fat.
- Provide ingredient-substitution suggestions for missing ingredients.
- Optionally show two related articles and two YouTube videos.
- Only display links returned by the web tools; the language model must not
  invent links.

## 8. Recipe data preparation

- Clean and organize the recipe source data.
- Store recipe identity, description, ingredients and quantities, instructions,
  preparation and cooking times, servings, cuisine, dish type, and nutrition.
- Obtain or calculate recipe nutrition, including calories per serving. The
  current overview proposes a free non-LLM nutrition API for the initial
  nutrition data.
- Limit cuisine choices to cuisines with sufficiently large recipe counts.
- Resolve nutrition data quality and estimation rules before relying on the
  values in user-facing recommendations.

## 9. Essential and optional ingredients

- For recipes without saved classifications, use an LLM helper to classify
  ingredients as essential or optional.
- Save the classification and reuse it on later searches rather than generating
  it each time.
- Use the classification when comparing a user's ingredients with a recipe.

## 10. Agent and tool responsibilities

- Use application tools/code for recipe search, filtering, matching, ranking,
  ingredient comparison, and fetching recipe details.
- Use the language model to interpret the user's request and explain results;
  it should not be the source of search rankings or fabricated links.
- Provide tools for ingredient search, dish search, ingredient comparison,
  essential/optional ingredients, recipe details, and substitutions.
- Provide web tools for online recipe search, related articles, and YouTube
  videos.
- Handle changes to preferences by rerunning the search flow with the updated
  preference list.

## 11. Open product questions

These are not settled by the current overview and need owner decisions during
planning:

- Is sign-in mandatory, or can users search as guests?
- Is account recovery required? What account/profile fields are needed?
- What, if anything, should be saved to an account (preferences, search
  history, favorite recipes, or other data)?
- Should users be able to exclude ingredients for allergies or health reasons?
- Should users be able to specify equipment constraints, such as no microwave
  or pressure cooker?
- How should nutrition values that are estimated or unavailable be presented?
- What should “see more” return: more dataset matches, web results, or both?
- Which cuisine counts qualify for the cuisine dropdown?
- Which web search and nutrition services are acceptable, including their
  availability, quotas, and terms?

## 12. Suggested delivery order

This is a feature grouping, not an approved implementation sequence:

1. Decide account access rules and the application stack.
2. Prepare recipe data and define nutrition-data handling.
3. Implement ingredient search, dish search, filtering, and result ranking.
4. Add preferences and missing-ingredient comparison.
5. Add recipe details and substitutions.
6. Add web fallback, recipe caching, related articles, and videos.
7. Add and verify account flows and any account-linked data after deciding what
   should persist.
