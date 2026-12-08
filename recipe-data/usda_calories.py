"""
usda_calories.py - calories per 100 g for each ingredient (USDA FoodData Central), then recipe totals.
No LLM. Needs a free key from https://fdc.nal.usda.gov/api-key-signup (1,000 requests/hour per IP).

Colab usage (after ingredient_grams.build_long_table):
    import usda_calories as uc
    KEY = userdata.get('FDC_API_KEY')
    uc.quick_test(KEY)                                   # 5 lookups, checks key and matching
    uc.plan(long_df)                                     # how many names and how long
    kcal = uc.build_lookup_table(long_df, KEY, cache_path='/content/drive/MyDrive/recipe_project/kcal_cache.json')
    recipes_kcal = uc.price_recipes(long_df, kcal, df)
"""
import json, os, re, time, difflib
import requests
import pandas as pd
from urllib.parse import quote

SEARCH_URL = 'https://api.nal.usda.gov/fdc/v1/foods/search'
MIN_SECONDS_BETWEEN_CALLS = 3.8          # stays under 1,000 requests per hour
SCORE_THRESHOLD = 0.55

# names that carry no calories (matched on the last word of the name) - no lookup needed
ZERO_EXACT = {'water', 'salt', 'ice', 'ice cubes', 'salt and pepper', 'black salt', 'rock salt', 'sea salt'}
ZERO_LAST_WORD = {'water', 'salt', 'ice'}

# Indian / regional names -> a query USDA understands. Edit freely; check the review file.
QUERY_ALIASES = {
    'besan': 'chickpea flour', 'gram flour': 'chickpea flour', 'atta': 'wheat flour, whole-grain',
    'whole wheat flour': 'wheat flour, whole-grain', 'maida': 'wheat flour, white, all-purpose',
    'all purpose flour': 'wheat flour, white, all-purpose', 'sooji': 'semolina', 'rava': 'semolina',
    'ghee': 'butter oil, anhydrous', 'curd': 'yogurt, plain', 'dahi': 'yogurt, plain', 'yogurt': 'yogurt, plain',
    'jeera': 'spices, cumin seed', 'cumin seeds': 'spices, cumin seed', 'turmeric powder': 'spices, turmeric, ground',
    'haldi': 'spices, turmeric, ground', 'coriander powder': 'spices, coriander seed',
    'toor dal': 'pigeon peas, mature seeds, raw', 'moong dal': 'mung beans, mature seeds, raw',
    'chana dal': 'chickpeas, mature seeds, raw', 'rice': 'rice, white, long-grain, regular, raw',
    'milk': 'milk, whole', 'sugar': 'sugars, granulated', 'sunflower oil': 'oil, sunflower',
    'karela': 'bitter gourd', 'onion': 'onions, raw', 'tomato': 'tomatoes, red, ripe, raw',
    'potato': 'potatoes, raw', 'garlic': 'garlic, raw', 'ginger': 'ginger root, raw',
}
# kcal per 100 g typed in by hand (wins over the API). Example only - add your own.
OVERRIDE_KCAL = {}

DROP_WORDS = {'fresh', 'ripe', 'large', 'small', 'medium', 'big', 'chopped', 'sliced', 'diced', 'grated',
              'boiled', 'finely', 'whole'}


class RateLimit(Exception): pass
class AuthError(Exception): pass


REFERENCE_TYPES = {'Foundation', 'SR Legacy', 'Survey (FNDDS)'}
_last_call = 0.0
_FILTER_OK = True          # set to False automatically if USDA rejects the dataType filter
_KEY_IN_HEADER = True      # the key is sent as a header so it never shows up in error messages


def _clean_query(q):
    q = re.sub(r"[^\w ,'\-]", ' ', q).replace('_', ' ')     # drop / & ( ) and other symbols
    return re.sub(r'\s+', ' ', q).strip()


# constructs a URL for searching the USDA FoodData Central API using the ingredient name and other search parameters.
def _build_url(query, data_types, page_size, api_key=None):    
    parts = [f'query={quote(_clean_query(query), safe="")}', f'pageSize={page_size}']
    if data_types:                                   # spaces as %20, commas and brackets left alone
        parts.append('dataType=' + quote(data_types, safe=',()'))
    if api_key:
        parts.append(f'api_key={quote(api_key, safe="")}')
    return SEARCH_URL + '?' + '&'.join(parts)


# sends a request to the USDA API to find an ingredient, handles errors, and returns matching food records.
def _search(query, api_key, data_types=None, page_size=10):
    global _last_call, _FILTER_OK, _KEY_IN_HEADER
    if data_types and not _FILTER_OK:                # filter not accepted: search wide, filter here
        foods = _search(query, api_key, None, 50)
        return [f for f in foods if f.get('dataType') in REFERENCE_TYPES]
    for attempt in range(4):
        wait = MIN_SECONDS_BETWEEN_CALLS - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()
        url = _build_url(query, data_types, page_size, None if _KEY_IN_HEADER else api_key)
        headers = {'X-Api-Key': api_key} if _KEY_IN_HEADER else {}
        try:
            r = requests.get(url, headers=headers, timeout=30)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1)); continue
        code = r.status_code
        if code == 200:
            return r.json().get('foods', [])
        if code == 429:
            raise RateLimit('USDA rate limit reached - wait an hour and run the cell again')
        if code in (401, 403):
            if _KEY_IN_HEADER:                       # maybe the header is not accepted: try the usual way
                _KEY_IN_HEADER = False
                continue
            raise AuthError('USDA rejected the API key - check the FDC_API_KEY secret')
        if code == 400 and data_types:
            foods = _search(query, api_key, None, 50)       # raises if the query itself is the problem
            print('Note: USDA rejected the dataType filter; searching without it from now on.')
            _FILTER_OK = False
            return [f for f in foods if f.get('dataType') in REFERENCE_TYPES]
        if code >= 500:
            time.sleep(5 * (attempt + 1)); continue
        raise RuntimeError(f'USDA returned HTTP {code} for query "{query}": {r.text[:300]}')
    return []


def _tokens(s):
    return set(re.findall(r'[a-z]+', s.lower()))


# extracts the calorie value (in kcal per 100 grams) from a food record returned by the USDA API.
def _kcal(food):
    for n in food.get('foodNutrients', []):
        if str(n.get('nutrientName', '')).startswith('Energy') and n.get('unitName') == 'KCAL':
            try:
                return float(n['value'])
            except (TypeError, ValueError):
                return None
    return None


# calculates a similarity score between a query and a food record based on their descriptions and other attributes.
def _score(query, food):
    desc = food.get('description', '').lower()
    head = desc.split(',')[0]
    q = query.lower()
    qt, dt = _tokens(q), _tokens(desc)
    overlap = len(qt & dt) / max(1, len(qt))
    sim = difflib.SequenceMatcher(None, q, head).ratio()
    sc = 0.5 * overlap + 0.5 * sim
    if food.get('dataType') in ('Foundation', 'SR Legacy'):
        sc += 0.1
    if 'raw' in dt and 'cooked' not in qt:
        sc += 0.05
    if 'cooked' in dt and 'cooked' not in qt:
        sc -= 0.1
    return sc


# selects the best-matching food item from the USDA search results, but only if that item has a valid calorie value.
def _pick(query, foods):
    best, best_score = None, 0.0
    for f in foods:
        if _kcal(f) is None:
            continue
        sc = _score(query, f)
        if sc > best_score:
            best, best_score = f, sc
    return best, best_score


def is_zero_kcal(name):
    return name in ZERO_EXACT or (name.split(' ')[-1] in ZERO_LAST_WORD if name else False)


# generates different possible search terms for an ingredient so your program has a better chance of finding a matching food in the USDA database.
def candidate_queries(name, synonyms=''):
    qs = []
    def add(q):
        q = q.strip()
        if q and q not in qs:
            qs.append(q)
    add(QUERY_ALIASES.get(name, name))
    if '/' in name:                                   # e.g. 'mooli/ mullangi'
        for part in name.split('/'):
            add(QUERY_ALIASES.get(part.strip(), part.strip()))
    cleaned = ' '.join(w for w in name.split() if w not in DROP_WORDS)
    add(QUERY_ALIASES.get(cleaned, cleaned))
    for syn in [s for s in synonyms.split('|') if s][:2]:
        add(QUERY_ALIASES.get(syn, syn))
    return qs


# finds the calorie value per 100 grams for a given ingredient by checking manual values, handling zero-calorie ingredients, and searching the USDA database.
def lookup_one(name, api_key, synonyms=''):
    """Return dict(name, kcal_per_100g, matched, data_type, query, score). kcal is None when nothing fits."""
    if name in OVERRIDE_KCAL:
        return {'name': name, 'kcal_per_100g': OVERRIDE_KCAL[name], 'matched': 'manual override',
                'data_type': 'manual', 'query': '', 'score': 1.0}
    if is_zero_kcal(name):
        return {'name': name, 'kcal_per_100g': 0.0, 'matched': 'no calories', 'data_type': 'rule',
                'query': '', 'score': 1.0}
    qs = candidate_queries(name, synonyms)
    for q in qs:                                         # reference databases first
        food, sc = _pick(q, _search(q, api_key, 'Foundation,SR Legacy,Survey (FNDDS)'))
        if food and sc >= SCORE_THRESHOLD:
            return {'name': name, 'kcal_per_100g': _kcal(food), 'matched': food['description'],
                    'data_type': food.get('dataType'), 'query': q, 'score': round(sc, 2)}
    food, sc = _pick(qs[0], _search(qs[0], api_key))     # last resort: all data types incl. branded
    if food and sc >= SCORE_THRESHOLD + 0.1:
        return {'name': name, 'kcal_per_100g': _kcal(food), 'matched': food['description'],
                'data_type': food.get('dataType'), 'query': qs[0], 'score': round(sc, 2)}
    return {'name': name, 'kcal_per_100g': None, 'matched': '', 'data_type': '', 'query': qs[0], 'score': 0.0}


# identifies which ingredients should be looked up in the USDA database for calorie information.
def _names_to_lookup(long_df, min_lines=3, min_total_g=100):
    used = long_df[long_df['grams'] > 0]
    agg = used.groupby('name').agg(lines=('grams', 'size'), total_g=('grams', 'sum')).reset_index()
    agg = agg[(agg['lines'] >= min_lines) | (agg['total_g'] >= min_total_g)]
    syn = (long_df[long_df['synonyms'] != ''].groupby('name')['synonyms']
           .agg(lambda s: s.value_counts().index[0]))
    agg['synonyms'] = agg['name'].map(syn).fillna('')
    return agg.sort_values('total_g', ascending=False)


# preview of the calorie lookup process before it starts
def plan(long_df, min_lines=3, min_total_g=100):
    used = long_df[long_df['grams'] > 0]
    todo = _names_to_lookup(long_df, min_lines, min_total_g)
    todo = todo[~todo['name'].map(is_zero_kcal)]
    covered = used[used['name'].isin(todo['name'])]['grams'].sum() / used['grams'].sum()
    print(f'{used["name"].nunique()} distinct ingredient names with a weight; {len(todo)} to look up '
          f'(they hold {100 * covered:.1f}% of all grams).')
    print(f'Roughly {len(todo) * 1.5 * MIN_SECONDS_BETWEEN_CALLS / 60:.0f} minutes at the safe request rate '
          f'(about 1-2 requests per name).')


# builds a lookup table for ingredient calorie information by searching the USDA database
def build_lookup_table(
    long_df,
    api_key,
    cache_path='kcal_cache.json',
    min_lines=3,
    min_total_g=100
):
    """Look up ingredient names once and preserve results in a UTF-8 JSON cache."""

    # Load existing cache using UTF-8
    if os.path.exists(cache_path):
        with open(cache_path, 'r', encoding='utf-8') as f:
            cache = json.load(f)
    else:
        cache = {}

    todo = _names_to_lookup(long_df, min_lines, min_total_g)
    pending = [r for r in todo.itertuples() if r.name not in cache]

    print(f'{len(cache)} cached, {len(pending)} to look up')

    try:
        for i, r in enumerate(pending, 1):
            try:
                cache[r.name] = lookup_one(r.name, api_key, r.synonyms)

            except RuntimeError as e:
                cache[r.name] = {
                    'name': r.name,
                    'kcal_per_100g': None,
                    'matched': f'error: {str(e)[:120]}',
                    'data_type': 'error',
                    'query': '',
                    'score': 0.0
                }

            # Save progress after every 10 lookups or at completion
            if i % 10 == 0 or i == len(pending):
                with open(cache_path, 'w', encoding='utf-8') as f:
                    json.dump(cache, f, ensure_ascii=False, indent=2)

                print(f'  {i}/{len(pending)} done', end='\r')

    except (RateLimit, AuthError) as e:
        print('\nStopped:', e)

    finally:
        # Preserve all results collected so far
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

    table = pd.DataFrame(list(cache.values()))

    totals = long_df.groupby('name')['grams'].sum()
    table['total_g'] = table['name'].map(totals).round(0)

    return table.sort_values(
        'total_g', ascending=False
    ).reset_index(drop=True)


def price_recipes(long_df, kcal_table, frame):
    """Total calories and calories per serving for every recipe, with completeness flags."""
    kmap = dict(zip(kcal_table['name'], kcal_table['kcal_per_100g']))
    df = long_df.copy()
    df['kcal_per_100g'] = df['name'].map(kmap)
    zero_names = df['name'].map(is_zero_kcal)
    df.loc[zero_names, 'kcal_per_100g'] = 0.0
    df['kcal'] = df['grams'] * df['kcal_per_100g'].fillna(0) / 100
    df['no_kcal'] = (df['grams'] > 0) & df['kcal_per_100g'].isna()
    df['no_weight'] = df['status'].isin(['missing_piece', 'missing_unit', 'unparsed'])
    df['assumed'] = df['status'].eq('assumed')
    out = df.groupby('Srno').agg(total_calories=('kcal', 'sum'), n_lines=('raw', 'size'),
                                 n_no_weight=('no_weight', 'sum'), n_no_kcal=('no_kcal', 'sum'),
                                 n_assumed=('assumed', 'sum')).reset_index()
    serv = frame.set_index('Srno')['Servings']
    out['servings'] = out['Srno'].map(serv)
    out['calories_per_serving'] = (out['total_calories'] / out['servings'].where(out['servings'] > 0)).round(0)
    out['total_calories'] = out['total_calories'].round(0)
    out['calories_complete'] = (out['n_no_weight'] == 0) & (out['n_no_kcal'] == 0)
    out['check'] = ''
    out.loc[out['calories_per_serving'] < 50, 'check'] = 'very low - review'
    out.loc[out['calories_per_serving'] > 1500, 'check'] = 'very high - review'
    out.loc[~(out['servings'] > 0), 'check'] = 'no servings - per-serving value missing'
    return out


def quick_test(api_key):
    """Five lookups to confirm the key works and the matches look sensible."""
    for name, syn in [('karela', 'bitter gourd|pavakkai'), ('gram flour', 'besan'), ('onion', ''),
                      ('sunflower oil', ''), ('ghee', '')]:
        r = lookup_one(name, api_key, syn)
        print(f"{name:14} -> {str(r['kcal_per_100g']):>7} kcal/100g | {r['matched'][:60]} [{r['data_type']}] score={r['score']}")
