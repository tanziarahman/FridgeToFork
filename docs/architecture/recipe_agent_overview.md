# Recipe Agent Project: Ideas & Design Notes

## 1. Project Overview

A **single-agent software** built around **two chains**:

- **Chain 1: Leftover ingredients.** The user lists the ingredients they have, and the agent suggests recipes that match.
- **Chain 2: Recipe name.** The user types the dish they want to cook, and the agent returns recipes for that dish.

Both chains show cook time, calories, steps, nutrition and more. The agent also suggests web articles and YouTube videos for a recipe. If a typed dish is not in the database, it finds the recipe online using tools and tells the user.

**Tech decisions**
- Agent framework: **LangChain**
- LLM: **Gemini API** (free tier), and free API
- Development environment: **VS Code** notebook
- Cuisine scope: **Indian cuisine** and few others

---

## 2. Dataset

### 2.1 Source
- **6000+ Indian Food Recipes** dataset (Mendeley, from Archana's Kitchen).
- Existing columns include: Cuisine, Course, Diet, dish type, Ingredients (comma-separated text), Instructions, preparation time, cook time.
- **No nutrition columns**, so calories and nutrition must be computed or estimated.

### 2.2 Original Problem
- No organized dataset existed.
- Considered using the dataset adding columns for calorie amount, nutrient-element amount and main/optional ingredients.
- Concern: multiple rows per dish could confuse the agent.

### 2.3 Planned Columns
`recipe_id`, `recipe_name`, `description`, `ingredients`, `ingredient_quantities`, `optional_ingredients`, `essential_ingredients`, `instructions`, `prep_time_min`, `cook_time_min`, `servings`, `cuisine`, `dish_type`, `calorie_per_serving`, `food_type`,`calories` / `protein` / `carbs` / `fat` and many other nutririous elements per serving

### 2.4 Design Decisions
- Keep **recipe steps together in one column** (no separate steps table).
- **per-ingredient calorie/nutrition columns** in the final dataset.
- **nutritious elements amount in per serving**
- Add two columns to the modified dataset at runtime:
  - **Main ingredients**: the must-have ingredients per recipe.
  - **Optional ingredients**: the rest.
  - An API or LLM API will be used to fill them.
- Essential/optional ingredients are generated **once by an LLM helper** and saved to the dataset.

### 2.5 Cuisine Imbalance
- The Cuisine column is imbalanced (e.g. Continental 729, Indian 663, North Indian 505, many cuisines under 30).
- Decision: **keep only cuisines with large recipe counts** in the cuisine dropdown.

### 2.6 Nutrition Plan
- Goal: store amounts of **protein, carbohydrate, fat, minerals** for each recipe.
- Method: find nutrition **per ingredient**, then **sum per recipe**.
- For now, calories (total and per serving) for the ~6600 recipes should come from a **free non-LLM API**, not an LLM, since the agent itself comes later.
- LLM enrichment (essential/optional ingredients) uses the **free Gemini API tier**.

---

## 3. Agent Behavior

The agent has two entry paths, **ingredients** (leftovers) and **dish name**, that share one pipeline. Search and ranking are done by code tools; the LLM only understands the request and writes the reply.

### 3.1 Main Flow

| Step | What happens | Screen |
|---|---|---|
| 1 | **Start.** The agent greets the user at the chat home. | Screen 1 |
| 2 | **Choose mode:** "I have ingredients" or "I want a specific dish". | Screen 1 |
| 3 | **Pick cuisine** from the optional dropdown. | Screen 1 |
| 4 | **Branch on mode.** Ingredients mode: the user types their ingredients. Dish mode: the user types the dish name. | Screen 1 |
| 5 | **Preferences card.** The user sets a diet, maximum calories per serving, and an optional nutrition goal, or taps **Skip**. | Screen 2 |
| 6 | **Search the dataset** using filters and a fuzzy dish-name match. | |
| 7 | **Check for a match.** If there is a match, continue to step 8. If not, follow the No Match flow (3.2). | |
| 8 | **Check the essential/optional ingredients.** If they are already saved for the recipe, continue to step 9. If not, an LLM tool works them out from the ingredient list and saves them to the database, then the flow continues. | |
| 9 | **Compare with the user's ingredients** and list what is missing (ingredient path). | |
| 10 | **Show the top 3 results**, each with how many more ingredients are needed, plus an option to see more. | Screen 3 |
| 11 | **The user picks a recipe.** | Screen 3 |
| 12 | **Recipe detail:** "You have" and "You need" lists with tap-to-substitute buttons, steps and per-serving nutrition. | Screen 4 |
| 13 | **Learn more (optional):** 2 articles and 2 videos from the web tools. | Screen 4 |
| 14 | **End.** The user cooks the recipe or starts a **new search** (back to chat home). | |

### 3.2 No Match Flow

If the dataset search returns nothing, the next step depends on what the user typed.

**Ingredients typed**
- Widen the cuisine or relax a filter.
- Retry the search (back to step 6).

**Dish name typed**
- The **web recipe tool** searches the web and extracts the recipe.
- **Found online:** the user picks a recipe and sees it on Screen 4, tagged **"From the web"**.
- **Not found online:** the agent says the dish was not found and **suggests similar dishes**. The user can then try something else (back to chat home).

### 3.3 Changing a Preference

- The user can change a preference **at any point** in the flow.
- The change is **added to the preference list**, and the earlier preferences are kept.
- The steps then **run again**, starting from the dataset search.

### 3.4 Rules

- **Code does the work, the LLM does the talking.** Search and ranking happen in tools, and the LLM only understands the request and writes the reply.
- **Links come only from tool results.** The LLM never types a link itself.
- **Web recipes are tagged and cached.** Recipes found online are tagged "From the web" and stored in a separate table.
- **Essential/optional ingredients are created once.** The LLM creates them the first time they are needed and they are then saved in the database.

---

## 4. Design (Excalidraw Wireframe)

The finished Excalidraw wireframe contains three parts: the **user flow**, the **four screens** and the **system diagram**. It is the design to build from.

### Screen 1: Chat Home

The first screen, where the user starts a search.

- **Greeting:** "Hi! How do you want to start?"
- **Mode buttons:** "I have ingredients" and "I want a specific dish".
- **Cuisine dropdown (optional):** defaults to "Any".
- **Input box:** "Type ingredients or dish..." with a **Send** button.

### Screen 2: Preferences Card

The agent asks "Any preferences before I suggest recipes?"

- **Nutrition goal:** High protein, Low carb or Low fat.
- **Max kcal per serving:** a number field (for example 400).
- **Diet:** Veg, Non-veg or Any.
- **Buttons:** **Skip** or **Apply**.

### Screen 3: Results

Shows the user's input at the top (for example "tomato, onion, paneer"), then "Top 3 for you (matches your goal)".

Each result card shows:
- A recipe image
- The recipe name
- Cook time and calories (for example "30 min · 320 kcal")
- How many ingredients are missing ("need 1 more") or "have all"
- A **View** button

### Screen 4: Recipe Detail

The full recipe page.

- **Header:** recipe name, with a **"From the web"** tag if the recipe came from an online search.
- **Summary line:** Prep time, Cook time, Servings and calories (for example "Prep 15 · Cook 30 · Serves 2 · 320 kcal").
- **You have:** ingredients the user already has, with quantities.
- **You need:** missing ingredients, each with tap-to-substitute buttons.
- **Steps:** the numbered cooking steps.
- **Per serving:** protein, carbs, fat and calories.
- **Learn more:** links to **2 articles** and **2 videos**, which come from tool results only.
- **Footnote:** the "From the web" tag applies to web recipes only.

---

## 5. System Architecture

**UI:** Streamlit / Gradio
**Agent:** Gemini LLM agent built with LangChain

### Database Tools
| Tool | Purpose |
|---|---|
| `find_by_ingredients` | Find recipes matching the user's ingredients |
| `find_by_dish` | Find recipes by dish name |
| `compare_ingredients` | Compare the user's ingredients with a recipe's needs |
| `get_essential_optional` | Get essential vs optional ingredients |
| `get_recipe` | Fetch full recipe details |
| `suggest_substitute` | Suggest ingredient substitutes |

### Web Tools
| Tool | Purpose |
|---|---|
| `find_recipe_web` | Find a recipe online when it is not in the database |
| `find_articles` | Find related web articles |
| `find_videos` | Find related YouTube videos |

Backed by a **web search API or Gemini search**, plus the **YouTube Data API**.

### Two Chains

The agent is built around **two chains** that share the same screens, preference list and recipe detail page. The first handles leftover ingredients and the second handles a typed recipe name.

### Chain 1: Leftover Ingredients

**Goal:** suggest recipes that can be cooked with the ingredients the user already has.

**Flow**
1. The user picks **"I have ingredients"** on Screen 1.
2. The user picks a cuisine (optional dropdown).
3. The user types the ingredients they have.
4. The user sets preferences on the preferences card (Screen 2), or taps **Skip**.
5. `find_by_ingredients` searches the dataset using the ingredients, cuisine and preference filters.
6. **No match:** widen the cuisine or relax a filter, then retry the search.
7. **Match:**
   - `get_essential_optional` returns the essential and optional ingredients. If they are not saved yet, the LLM helper creates them once and saves them to the dataset.
   - `compare_ingredients` lists what is missing for each recipe.
8. The **top 3** recipes are shown with "need N more" (Screen 3).
9. The user picks a recipe, and `get_recipe` loads the details.
10. **Recipe detail** (Screen 4) shows You have / You need, with `suggest_substitute` behind the substitute buttons.
11. Optional: `find_articles` and `find_videos` add 2 articles and 2 videos.

### Chain 2: Recipe Name

**Goal:** give the user recipes for a specific dish they want to cook.

**Flow**
1. The user picks **"I want a specific dish"** on Screen 1.
2. The user picks a cuisine (optional dropdown).
3. The user types the dish name.
4. The user sets preferences on the preferences card (Screen 2), or taps **Skip**.
5. `find_by_dish` searches the dataset with a fuzzy dish-name match plus the preference filters.
6. **No match:** `find_recipe_web` searches the web and extracts the recipe.
   - **Found online:** the recipe is shown on Screen 4, tagged **"From the web"**, and cached in a separate table.
   - **Not found online:** the agent says the dish was not found and suggests similar dishes. The user can then try something else (back to chat home).
7. **Match:**
   - `get_essential_optional` returns the essential and optional ingredients. If they are not saved yet, the LLM helper creates them once and saves them to the dataset.
   - `compare_ingredients` lists the extra ingredients needed.
8. The **top 3** recipes are shown (Screen 3).
9. The user picks a recipe, and `get_recipe` loads the details.
10. **Recipe detail** (Screen 4) shows You have / You need, with `suggest_substitute` behind the substitute buttons.
11. Optional: `find_articles` and `find_videos` add 2 articles and 2 videos.

### Side-by-Side Comparison

| | Chain 1: Leftover Ingredients | Chain 2: Recipe Name |
|---|---|---|
| Trigger | User picks "ingredients" mode on Screen 1 | User picks "specific dish" mode on Screen 1 |
| Input | Cuisine, then the list of ingredients the user has | Cuisine, then the dish name typed by the user |
| Main DB tool | `find_by_ingredients` | `find_by_dish` |
| If no match | Widen the cuisine or relax a filter, then retry the search | `find_recipe_web` searches online, or the agent suggests similar dishes |
| Missing ingredients | `compare_ingredients` | `compare_ingredients` |
| Web recipe tag | Not used | "From the web" tag, cached in a separate table |

### Shared Parts

Both chains share:
- The preferences step (Screen 2) and the session preference list
- `get_essential_optional`, `compare_ingredients`, `get_recipe` and `suggest_substitute`
- `find_articles` and `find_videos`
- The results screen (Screen 3) and the recipe detail screen (Screen 4)
- The rule that links come only from tool results

---

## 6. Queries

- What if the prefernce of the user is such that he does not have a microwave or do not want to cook in the cooker
- If the user wants to avoid a certain ingredient due to health issues
