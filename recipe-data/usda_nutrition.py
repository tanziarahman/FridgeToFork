"""
usda_nutrition.py - nutrients per 100 g for each ingredient (USDA FoodData Central), then per-recipe totals.
No LLM. Needs a free key from https://fdc.nal.usda.gov/api-key-signup (1,000 requests/hour per IP).

Usage (after ingredient_grams.build_long_table):
    import usda_nutrition as un
    un.quick_test(KEY)                                             # a few lookups, checks key and matching
    un.plan(long_df)                                               # how many names and how long
    nutrient_table = un.build_lookup_table(long_df, KEY, CACHE)    # looks up names not yet saved
    nutrient_table = un.backfill_nutrients(long_df, KEY, CACHE)    # adds nutrients to older saved lookups
    recipes_nutrition = un.price_recipes(long_df, nutrient_table, df)
"""
import json, os, re, time, difflib
import requests
import pandas as pd
from urllib.parse import quote

SEARCH_URL = 'https://api.nal.usda.gov/fdc/v1/foods/search'
MIN_SECONDS_BETWEEN_CALLS = 3.8          # stays under 1,000 requests per hour
SCORE_THRESHOLD = 0.55
REFERENCE_FILTER = 'Foundation,SR Legacy,Survey (FNDDS)'
REFERENCE_TYPES = {'Foundation', 'SR Legacy', 'Survey (FNDDS)'}

# key, unit, USDA nutrient numbers, name prefixes (used when the number is missing)
NUTRIENTS = [
    ('kcal',            'kcal', ('208', '957', '958'), ('Energy',)),
    ('protein_g',       'g',    ('203',),              ('Protein',)),
    ('fat_g',           'g',    ('204',),              ('Total lipid (fat)', 'Total fat')),
    ('carbs_g',         'g',    ('205',),              ('Carbohydrate, by difference',)),
    ('fiber_g',         'g',    ('291',),              ('Fiber, total dietary',)),
    ('sugars_g',        'g',    ('269', '269.3'),      ('Sugars, total', 'Total Sugars')),
    ('saturated_fat_g', 'g',    ('606',),              ('Fatty acids, total saturated',)),
    ('cholesterol_mg',  'mg',   ('601',),              ('Cholesterol',)),
    ('sodium_mg',       'mg',   ('307',),              ('Sodium',)),
    ('potassium_mg',    'mg',   ('306',),              ('Potassium',)),
    ('calcium_mg',      'mg',   ('301',),              ('Calcium',)),
    ('iron_mg',         'mg',   ('303',),              ('Iron',)),
    ('magnesium_mg',    'mg',   ('304',),              ('Magnesium',)),
    ('phosphorus_mg',   'mg',   ('305',),              ('Phosphorus',)),
    ('zinc_mg',         'mg',   ('309',),              ('Zinc',)),
    ('vitamin_c_mg',    'mg',   ('401',),              ('Vitamin C',)),
    ('vitamin_a_ug',    'ug',   ('320',),              ('Vitamin A, RAE',)),
]
KEYS = [k for k, *_ in NUTRIENTS]
COLS = [f'{k}_per_100g' for k in KEYS]             # kcal_per_100g, protein_g_per_100g, ...
MARK = 'protein_g_per_100g'                        # present only on entries that already hold nutrients
SALT_SODIUM_MG = 38758.0                           # table salt, mg of sodium per 100 g

# names that carry no calories (matched on the last word of the name) - no lookup needed
ZERO_EXACT = {'water', 'salt', 'ice', 'ice cubes', 'salt and pepper', 'black salt', 'rock salt', 'sea salt'}
ZERO_LAST_WORD = {'water', 'salt', 'ice'}

# Indian / regional names -> a query USDA understands. Edit freely; check the review table.
QUERY_ALIASES = {
    'besan': 'chickpea flour', 'gram flour': 'chickpea flour', 'atta': 'wheat flour, whole-grain',
    'whole wheat flour': 'wheat flour, whole-grain', 'maida': 'wheat flour, white, all-purpose',
    'all purpose flour': 'wheat flour, white, all-purpose', 'sooji': 'semolina', 'rava': 'semolina',
    'ghee': 'butter oil, anhydrous', 'curd': 'yogurt, plain', 'dahi': 'yogurt, plain', 'yogurt': 'yogurt, plain',
    'jeera': 'spices, cumin seed', 'cumin seeds': 'spices, cumin seed', 'turmeric powder': 'spices, turmeric, ground',
    'haldi': 'spices, turmeric, ground', 'coriander powder': 'spices, coriander seed',
    'toor dal': 'pigeon peas, mature seeds, raw', 'tur dal': 'pigeon peas, mature seeds, raw',
    'arhar dal': 'pigeon peas, mature seeds, raw', 'moong dal': 'mung beans, mature seeds, raw',
    'chana dal': 'chickpeas, mature seeds, raw', 'rice': 'rice, white, long-grain, regular, raw',
    'idli rice': 'rice, white, long-grain, regular, raw', 'milk': 'milk, whole, 3.25% milkfat',
    'coconut milk': 'nuts, coconut milk, canned', 'chicken': 'chicken, broilers or fryers, meat only, raw',
    'sugar': 'sugars, granulated', 'sunflower oil': 'oil, sunflower', 'karela': 'bitter gourd',
    'onion': 'onions, raw', 'tomato': 'tomatoes, red, ripe, raw', 'potato': 'potatoes, raw',
    'garlic': 'garlic, raw', 'ginger': 'ginger root, raw', 'brinjal': 'eggplant, raw',
    'beetroot': 'beets, raw', 'shrimp': 'crustaceans, shrimp, raw',
}
# values typed in by hand (win over the API): name -> {column: value}. Example:
#   OVERRIDES['paneer'] = {'kcal_per_100g': 300, 'protein_g_per_100g': 18, 'fat_g_per_100g': 22, 'carbs_g_per_100g': 3}
OVERRIDES = {}

DROP_WORDS = {'fresh', 'ripe', 'large', 'small', 'medium', 'big', 'chopped', 'sliced', 'diced', 'grated',
              'boiled', 'finely', 'whole'}
# foods that look similar by name but are a different thing (unless the ingredient name says so too)
PENALTY_WORDS = {'meatless', 'imitation', 'substitute', 'analog', 'analogue', 'buttermilk', 'dirty', 'baby',
                 'babyfood', 'restaurant', 'infant', 'formula', 'dehydrated'}


class RateLimit(Exception): pass
class AuthError(Exception): pass


# ------------------------------------------------------------------ reading nutrients from a USDA food
_TO_G = {'G': 1.0, 'MG': 1e-3, 'UG': 1e-6}
_TARGET_G = {'g': 1.0, 'mg': 1e-3, 'ug': 1e-6}


def _entry_fields(n):
    nested = n.get('nutrient') or {}
    number = str(n.get('nutrientNumber') or nested.get('number') or '')
    name = str(n.get('nutrientName') or nested.get('name') or '')
    unit = str(n.get('unitName') or nested.get('unitName') or '')
    unit = unit.replace('\u00b5', 'U').replace('\u03bc', 'U').upper()
    value = n.get('value', n.get('amount'))
    return number, name, unit, value


def _to_unit(value, unit, target):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if target == 'kcal':
        return v if unit == 'KCAL' else None            # energy in kJ is skipped
    if unit not in _TO_G:
        return None
    return v * _TO_G[unit] / _TARGET_G[target]


def extract_nutrients(food):
    """All the nutrients above, per 100 g, in the units of the column names. None when USDA has no value."""
    entries = [_entry_fields(n) for n in food.get('foodNutrients', [])]
    out = {}
    for key, target, numbers, prefixes in NUTRIENTS:
        val = None
        for number, name, unit, value in entries:            # USDA's own nutrient number first
            if number in numbers:
                val = _to_unit(value, unit, target)
                if val is not None:
                    break
        if val is None:
            for number, name, unit, value in entries:        # then the nutrient name
                if any(name.startswith(p) for p in prefixes):
                    val = _to_unit(value, unit, target)
                    if val is not None:
                        break
        out[f'{key}_per_100g'] = None if val is None else round(val, 3)
    return out


# ------------------------------------------------------------------ searching USDA
_last_call = 0.0
_FILTER_OK = True          # set to False automatically if USDA rejects the dataType filter
_KEY_IN_HEADER = True      # the key is sent as a header so it never shows up in error messages


def _clean_query(q):
    q = re.sub(r"[^\w ,'\-]", ' ', q).replace('_', ' ')     # drop / & ( ) and other symbols
    q = re.sub(r'(^|\s)-+(?=\s|$)', ' ', q)                  # lone dashes, e.g. 'water -'
    return re.sub(r'\s+', ' ', q).strip(' -,')


def _build_url(query, data_types, page_size, api_key=None):
    parts = [f'query={quote(_clean_query(query), safe="")}', f'pageSize={page_size}']
    if data_types:                                   # spaces as %20, commas and brackets left alone
        parts.append('dataType=' + quote(data_types, safe=',()'))
    if api_key:
        parts.append(f'api_key={quote(api_key, safe="")}')
    return SEARCH_URL + '?' + '&'.join(parts)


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
            raise AuthError('USDA rejected the API key - check your FDC_API_KEY')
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
    if any(w in dt and w not in qt for w in PENALTY_WORDS):
        sc -= 0.3
    return sc


def _pick(query, foods):
    best, best_score = None, 0.0
    for f in foods:
        if extract_nutrients(f)['kcal_per_100g'] is None:
            continue
        sc = _score(query, f)
        if sc > best_score:
            best, best_score = f, sc
    return best, best_score


# ------------------------------------------------------------------ one ingredient name
def is_zero_kcal(name):
    n = name.strip(' -')
    return n in ZERO_EXACT or (bool(n) and n.split(' ')[-1] in ZERO_LAST_WORD)


def _zero_entry(name):
    vals = {c: 0.0 for c in COLS}
    if name.strip(' -').split(' ')[-1] == 'salt':
        vals['sodium_mg_per_100g'] = SALT_SODIUM_MG      # salt has no calories but a lot of sodium
    return vals


def _singular(w):
    if w.endswith('oes') and len(w) > 4:
        return w[:-2]
    if w.endswith('ies') and len(w) > 4:
        return w[:-3] + 'y'
    if w.endswith('s') and not w.endswith(('ss', 'us', 'is')) and len(w) > 3:
        return w[:-1]
    return w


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
    parts = name.split()
    if parts:                                         # 'brinjals' -> 'brinjal'
        parts[-1] = _singular(parts[-1])
        singular = ' '.join(parts)
        add(QUERY_ALIASES.get(singular, singular))
    for syn in [s for s in synonyms.split('|') if s][:2]:
        add(QUERY_ALIASES.get(syn, syn))
    return qs


def _result(name, food, query, score):
    r = {'name': name, 'matched': food['description'], 'data_type': food.get('dataType'),
         'query': query, 'score': round(score, 2), 'fdc_id': food.get('fdcId')}
    r.update(extract_nutrients(food))
    return r


def lookup_one(name, api_key, synonyms=''):
    """Return one cache entry for an ingredient name (nutrients per 100 g, the matched USDA food, a score)."""
    base = {'name': name, 'fdc_id': None, 'score': 0.0, 'query': ''}
    if name in OVERRIDES:
        e = dict(base, matched='manual override', data_type='manual', score=1.0)
        e.update({c: None for c in COLS}); e.update(OVERRIDES[name]); return e
    if is_zero_kcal(name):
        e = dict(base, matched='no calories', data_type='rule', score=1.0)
        e.update(_zero_entry(name)); return e
    qs = candidate_queries(name, synonyms)
    for q in qs:                                         # reference databases first
        food, sc = _pick(q, _search(q, api_key, REFERENCE_FILTER))
        if food and sc >= SCORE_THRESHOLD:
            return _result(name, food, q, sc)
    food, sc = _pick(qs[0], _search(qs[0], api_key))     # last resort: all data types incl. branded
    if food and sc >= SCORE_THRESHOLD + 0.1:
        return _result(name, food, qs[0], sc)
    e = dict(base, matched='', data_type='', query=qs[0])
    e.update({c: None for c in COLS}); return e


# ------------------------------------------------------------------ the saved lookups
def _load_cache(path):
    return json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {}


def _save_cache(cache, path):
    tmp = path + '.tmp'                                   # write to a temp file first, so a stop cannot leave a half file
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False)
    os.replace(tmp, path)


def _synonyms_by_name(long_df):
    s = long_df[long_df['synonyms'] != '']
    if s.empty:
        return {}
    return s.groupby('name')['synonyms'].agg(lambda x: x.value_counts().index[0]).to_dict()


def _names_to_lookup(long_df, min_lines=3, min_total_g=100):
    used = long_df[long_df['grams'] > 0]
    agg = used.groupby('name').agg(lines=('grams', 'size'), total_g=('grams', 'sum')).reset_index()
    agg = agg[(agg['lines'] >= min_lines) | (agg['total_g'] >= min_total_g)]
    agg['synonyms'] = agg['name'].map(_synonyms_by_name(long_df)).fillna('')
    return agg.sort_values('total_g', ascending=False)


def table_from_cache(long_df, cache_path):
    """The saved lookups as a table: one row per ingredient name, nutrients per 100 g, heaviest first."""
    cache = _load_cache(cache_path)
    table = pd.DataFrame(list(cache.values()))
    for c in ['name', 'matched', 'score', 'data_type', 'query', 'fdc_id'] + COLS:
        if c not in table.columns:
            table[c] = None
    table['total_g'] = table['name'].map(long_df.groupby('name')['grams'].sum()).round(0)
    order = ['name'] + COLS + ['matched', 'score', 'data_type', 'query', 'fdc_id', 'total_g']
    return table[order].sort_values('total_g', ascending=False).reset_index(drop=True)


def plan(long_df, min_lines=3, min_total_g=100):
    used = long_df[long_df['grams'] > 0]
    todo = _names_to_lookup(long_df, min_lines, min_total_g)
    todo = todo[~todo['name'].map(is_zero_kcal)]
    covered = used[used['name'].isin(todo['name'])]['grams'].sum() / used['grams'].sum()
    print(f'{used["name"].nunique()} distinct ingredient names with a weight; {len(todo)} to look up '
          f'(they hold {100 * covered:.1f}% of all grams).')
    print(f'Roughly {len(todo) * 1.5 * MIN_SECONDS_BETWEEN_CALLS / 60:.0f} minutes at the safe request rate '
          f'(about 1-2 requests per name).')


def build_lookup_table(long_df, api_key, cache_path='kcal_cache.json', min_lines=3, min_total_g=100):
    """Look up every name once; results are saved, so the cell can be run again after a stop."""
    cache = _load_cache(cache_path)
    todo = _names_to_lookup(long_df, min_lines, min_total_g)
    pending = [r for r in todo.itertuples() if r.name not in cache]
    print(f'{len(cache)} saved, {len(pending)} to look up')
    try:
        for i, r in enumerate(pending, 1):
            try:
                cache[r.name] = lookup_one(r.name, api_key, r.synonyms)
            except RuntimeError as e:                      # a single bad request: record it and carry on
                cache[r.name] = dict(name=r.name, fdc_id=None, score=0.0, query='', data_type='error',
                                     matched=f'error: {str(e)[:120]}', **{c: None for c in COLS})
            if i % 10 == 0 or i == len(pending):
                _save_cache(cache, cache_path)
                print(f'  {i}/{len(pending)} done', end='\r')
    except (RateLimit, AuthError) as e:
        print('\nStopped:', e)
    finally:
        _save_cache(cache, cache_path)
    return table_from_cache(long_df, cache_path)


def backfill_nutrients(long_df, api_key, cache_path='kcal_cache.json'):
    """Older saved lookups hold only calories. Search again with the saved query and read all the nutrients."""
    cache = _load_cache(cache_path)
    for name, e in cache.items():                         # entries that need no search
        if MARK in e:
            continue
        if e.get('data_type') == 'rule':
            e.update(_zero_entry(name))
        elif e.get('data_type') in ('manual', 'error', '') or e.get('kcal_per_100g') is None:
            e.update({c: e.get(c) for c in COLS})
    pending = [n for n, e in cache.items() if MARK not in e]
    print(f'{len(pending)} saved lookups to complete with protein, carbs, fat and minerals')
    failed = 0
    try:
        for i, name in enumerate(pending, 1):
            e = cache[name]
            try:
                foods = _search(e['query'], api_key, None if e.get('data_type') == 'Branded' else REFERENCE_FILTER)
                food = next((f for f in foods if f.get('description') == e.get('matched')), None)
                if food is None and e.get('data_type') != 'Branded':
                    foods = _search(e['query'], api_key)
                    food = next((f for f in foods if f.get('description') == e.get('matched')), None)
            except RuntimeError:
                food = None
            if food is None:                               # not found again: keep the calories, mark it
                failed += 1
                e.update({c: (e.get(c) if c == 'kcal_per_100g' else None) for c in COLS})
                e['matched'] = e.get('matched', '')
            else:
                e.update(extract_nutrients(food)); e['fdc_id'] = food.get('fdcId')
            if i % 10 == 0 or i == len(pending):
                _save_cache(cache, cache_path)
                print(f'  {i}/{len(pending)} done', end='\r')
    except (RateLimit, AuthError) as e:
        print('\nStopped:', e, '- run the same cell again to continue')
    finally:
        _save_cache(cache, cache_path)
    if failed:
        print(f'\n{failed} saved matches were not found again; they keep their calories but have no other nutrients')
    return table_from_cache(long_df, cache_path)


def refresh_names(long_df, names, api_key, cache_path='kcal_cache.json'):
    """Forget the saved match for these names and look them up again (after changing QUERY_ALIASES)."""
    cache = _load_cache(cache_path)
    syn = _synonyms_by_name(long_df)
    try:
        for name in names:
            try:
                cache[name] = lookup_one(name, api_key, syn.get(name, ''))
            except RuntimeError as e:
                cache[name] = dict(name=name, fdc_id=None, score=0.0, query='', data_type='error',
                                   matched=f'error: {str(e)[:120]}', **{c: None for c in COLS})
    except (RateLimit, AuthError) as e:
        print('Stopped:', e)
    finally:
        _save_cache(cache, cache_path)
    return table_from_cache(long_df, cache_path)


def refresh_unmatched(long_df, api_key, cache_path='kcal_cache.json'):
    """Try again every name that found no match or failed."""
    cache = _load_cache(cache_path)
    names = [n for n, e in cache.items() if e.get('kcal_per_100g') is None]
    print(f'trying {len(names)} unmatched names again')
    return refresh_names(long_df, names, api_key, cache_path)


# ------------------------------------------------------------------ recipe totals
def recipe_columns():
    """The columns of price_recipes() that are worth adding to the recipe table."""
    return (['total_calories', 'calories_per_serving']
            + [f'{k}_per_serving' for k in KEYS if k != 'kcal']       # per serving
            + [f'{k}_total' for k in KEYS if k != 'kcal']             # whole recipe
            + ['calories_complete', 'check', 'macro_check'])


def price_recipes(long_df, table, frame):
    """Totals for the whole recipe and per serving for every nutrient, with completeness flags."""
    per100 = table.drop_duplicates('name').set_index('name').reindex(columns=COLS)
    df = long_df.join(per100, on='name')
    for n in [x for x in df['name'].unique() if is_zero_kcal(x)]:        # water, salt, ice
        mask = df['name'] == n
        for c, v in _zero_entry(n).items():
            df.loc[mask, c] = v
    grams = df['grams']
    df['no_kcal'] = (grams > 0) & df['kcal_per_100g'].isna()
    df['no_weight'] = df['status'].isin(['missing_piece', 'missing_unit', 'unparsed'])
    df['assumed'] = df['status'].eq('assumed')
    named = {}
    for c in COLS:
        df['amt_' + c] = grams * df[c].fillna(0) / 100                  # a missing value counts as zero
        named['tot_' + c] = ('amt_' + c, 'sum')
    named.update(n_lines=('raw', 'size'), n_no_weight=('no_weight', 'sum'),
                 n_no_kcal=('no_kcal', 'sum'), n_assumed=('assumed', 'sum'))
    out = df.groupby('Srno').agg(**named).reset_index()
    out['servings'] = out['Srno'].map(frame.set_index('Srno')['Servings'])
    den = out['servings'].where(out['servings'] > 0)
    out['total_calories'] = out['tot_kcal_per_100g'].round(0)
    out['calories_per_serving'] = (out['tot_kcal_per_100g'] / den).round(0)
    for k, target, *_ in NUTRIENTS:
        if k != 'kcal':
            digits = 0 if k == 'vitamin_a_ug' else 1
            out[f'{k}_per_serving'] = (out[f'tot_{k}_per_100g'] / den).round(digits)
            out[f'{k}_total'] = out[f'tot_{k}_per_100g'].round(digits)
    out['calories_complete'] = (out['n_no_weight'] == 0) & (out['n_no_kcal'] == 0)
    cps = out['calories_per_serving']
    out['check'] = ''
    out.loc[cps < 50, 'check'] = 'very low - review'
    out.loc[cps > 1500, 'check'] = 'very high - review'
    out.loc[~(out['servings'] > 0), 'check'] = 'no servings - per-serving value missing'
    from_macros = 4 * out['protein_g_per_serving'] + 4 * out['carbs_g_per_serving'] + 9 * out['fat_g_per_serving']
    out['macro_check'] = ''                                              # calories should be close to 4P + 4C + 9F
    out.loc[cps >= 50, 'macro_check'] = 'ok'
    out.loc[(cps >= 50) & ((from_macros - cps).abs() / cps > 0.30), 'macro_check'] = 'mismatch - review'
    out = out.drop(columns=[c for c in out.columns if c.startswith('tot_')])
    return out


def quick_test(api_key):
    """Five lookups to confirm the key works and the matches look sensible."""
    for name, syn in [('karela', 'bitter gourd|pavakkai'), ('gram flour', 'besan'), ('onion', ''),
                      ('sunflower oil', ''), ('ghee', ''), ('chicken', '')]:
        r = lookup_one(name, api_key, syn)
        print(f"{name:14} kcal={str(r['kcal_per_100g']):>6} protein={str(r['protein_g_per_100g']):>6} "
              f"carbs={str(r['carbs_g_per_100g']):>6} fat={str(r['fat_g_per_100g']):>6} | {r['matched'][:48]} [{r['data_type']}]")
