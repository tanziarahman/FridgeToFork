"""
ingredient_grams.py - turn every ingredient line into an amount in grams (no LLM).

Colab usage:
    import ingredient_grams as ig
    long_df = ig.build_long_table(df)     # one row per ingredient line
    ig.report(long_df)                            # what is still missing a weight

All weights below are rough typical values. Edit the tables to match your cooking.
"""
import re
from collections import Counter
import pandas as pd

# ------------------------------------------------------------------ units
UNICODE_FRAC = {'½': ' 1/2', '¼': ' 1/4', '¾': ' 3/4', '⅓': ' 1/3', '⅔': ' 2/3'}

UNIT_ALIASES = {
    'cup': 'cup', 'cups': 'cup',
    'tablespoon': 'tbsp', 'tablespoons': 'tbsp', 'tbsp': 'tbsp', 'tbsps': 'tbsp', 'tbs': 'tbsp',
    'teaspoon': 'tsp', 'teaspoons': 'tsp', 'tsp': 'tsp', 'tsps': 'tsp',
    'gram': 'g', 'grams': 'g', 'g': 'g', 'gm': 'g', 'gms': 'g', 'kg': 'kg', 'kgs': 'kg',
    'ml': 'ml', 'l': 'l', 'liter': 'l', 'liters': 'l', 'litre': 'l', 'litres': 'l',
    'oz': 'oz', 'ounce': 'oz', 'ounces': 'oz', 'lb': 'lb', 'lbs': 'lb', 'pound': 'lb', 'pounds': 'lb',
    'pinch': 'pinch', 'pinches': 'pinch', 'inch': 'inch', 'inches': 'inch',
    'clove': 'clove', 'cloves': 'clove', 'sprig': 'sprig', 'sprigs': 'sprig',
    'bunch': 'bunch', 'bunches': 'bunch', 'stalk': 'stalk', 'stalks': 'stalk',
    'can': 'can', 'cans': 'can', 'tin': 'can', 'packet': 'packet', 'packets': 'packet',
    'handful': 'handful', 'slice': 'piece', 'slices': 'piece', 'piece': 'piece', 'pieces': 'piece',
}
ML_PER_UNIT = {'tsp': 4.93, 'tbsp': 14.79, 'cup': 240.0, 'ml': 1.0, 'l': 1000.0}
DIRECT_GRAMS = {'g': 1.0, 'kg': 1000.0, 'oz': 28.35, 'lb': 453.6}

# ------------------------------------------------------------------ density (g per ml), first match wins
DENSITY = [
    (('powder', 'masala', 'turmeric', 'haldi', 'amchur'), 0.5),
    (('flour', 'besan', 'atta', 'maida', 'suji', 'rava', 'semolina', 'cornflour', 'corn flour',
      'starch', 'oats', 'poha', 'sooji'), 0.5),
    (('oregano', 'mixed herbs', 'rosemary', 'thyme', 'dill', 'herbs', 'seasoning'), 0.2),
    (('muesli', 'granola', 'cornflakes', 'corn flakes', 'sev', 'soy chunk', 'soya chunk'), 0.35),
    (('khoya', 'mawa'), 0.85),
    (('chocolate',), 0.75),
    (('cranberr', 'sabudana', 'sago', 'dates'), 0.6),
    (('chilli flakes', 'chili flakes', 'zest'), 0.35),
    (('asafoetida', 'ajwain', 'kalonji', 'nigella', 'saffron', 'mace', 'nutmeg', 'yeast', 'baking soda', 'cooking soda', 'gelatin', 'cloves'), 0.6),
    (('makhana', 'bran'), 0.2),
    (('bread crumb', 'breadcrumb', 'panko'), 0.45),
    (('buttermilk', 'milk', 'curd', 'yogurt', 'yoghurt', 'water', 'juice', 'stock', 'broth', 'cream',
      'vinegar', 'sauce', 'puree', 'paste', 'lassi', 'wine', 'extract', 'essence', 'chutney', 'pulp', 'gulkand', 'tamarind', 'ice cube',
      'ketchup', 'jam', 'tabasco', 'batter', 'tahini', 'tofu'), 1.0),
    (('cheese', 'mozzarella', 'parmesan', 'cheddar', 'feta'), 0.45),
    (('oil', 'ghee', 'butter'), 0.92),
    (('sugar', 'jaggery'), 0.85),
    (('salt',), 1.2),
    (('honey', 'syrup'), 1.4),
    (('cashew', 'almond', 'badam', 'peanut', 'pistachio', 'walnut', 'raisin', 'seeds', 'sesame',
      'poppy', 'fenugreek', 'mustard', 'cumin', 'fennel', 'chia', 'flax', 'nuts'), 0.6),
    (('semiya', 'vermicelli', 'noodles', 'pasta', 'macaroni', 'spaghetti', 'penne'), 0.4),
    (('rice', 'dal', 'lentil', 'beans', 'chickpea', 'rajma', 'chana', 'moong', 'urad', 'toor',
      'masoor', 'quinoa', 'millet', 'ragi', 'bulgur', 'couscous'), 0.8),
    (('lettuce', 'leaves', 'leaf', 'coriander', 'mint', 'curry', 'spinach', 'palak', 'methi', 'parsley',
      'basil', 'cilantro', 'greens'), 0.25),
    (('broccoli', 'cauliflower', 'mushroom'), 0.35),
    (('onion', 'tomato', 'capsicum', 'kaddu', 'lauki', 'dudhi', 'chilli', 'chili', 'vegetables', 'olive', 'pepper', 'carrot', 'cabbage', 'cauliflower', 'potato', 'peas',
      'cucumber', 'brinjal', 'eggplant', 'pumpkin', 'gourd', 'corn', 'mushroom', 'paneer', 'coconut',
      'garlic', 'ginger', 'chicken', 'mutton', 'fish', 'prawn', 'egg'), 0.6),
]
DEFAULT_DENSITY = 0.7

# ------------------------------------------------------------------ grams per piece, first match wins
PIECE_G = [
    ('pearl onion', 15), ('spring onion', 15), ('green onion', 15), ('shallot', 25), ('onion', 110),
    ('sweet potato', 130), ('potato', 150), ('cherry tomato', 15), ('tomato', 120),
    ('green chilli', 5), ('green chili', 5), ('red chilli', 2), ('dry red', 2), ('dried red', 2),
    ('chilli', 5), ('chili', 5), ('curry leaf', 1), ('curry', 1),
    ('garlic', 3), ('ginger', 10), ('bay', 0.3), ('cardamom', 0.3), ('clove', 0.2),
    ('cinnamon', 3), ('star anise', 0.5), ('peppercorn', 0.05),
    ('carrot', 70), ('karela', 100), ('bitter gourd', 100), ('beetroot', 100), ('lemon', 50), ('lime', 40), ('cucumber', 200),
    ('brinjal', 150), ('eggplant', 200), ('capsicum', 120), ('bell pepper', 120),
    ('mango', 200), ('apple', 180), ('banana', 120), ('egg', 50),
    ('cashew', 1.5), ('badam', 1.2), ('almond', 1.2), ('pistachio', 0.8), ('walnut', 4), ('raisin', 0.5),
    ('chicken breast', 200), ('chicken thigh', 120), ('zucchini', 200), ('green bean', 5), ('french bean', 5),
    ('cauliflower', 500), ('button mushroom', 15), ('mushroom', 15), ('mooli', 150), ('mullangi', 150),
    ('radish', 30), ('avocado', 200), ('dates', 7), ('strawberr', 12), ('bottle gourd', 500), ('lauki', 500),
    ('broccoli', 300), ('orange', 130), ('kiwi', 70), ('prawn', 15), ('shrimp', 15), ('baby corn', 10),
    ('olive', 4), ('jalapeno', 10), ('tamarind', 20), ('kokum', 2), ('mace', 0.2), ('saffron', 0.05),
    ('basil', 0.3), ('mint', 0.3), ('coriander', 1.0), ('leaves', 0.3), ('leaf', 0.3),
    ('artichoke', 100), ('baguette', 250), ('taco shell', 12), ('bok choy', 100),
    ('bhindi', 15), ('okra', 15), ('pointed gourd', 40), ('parwal', 40), ('fig', 40), ('pomfret', 300),
    ('cabbage', 500), ('fresh coconut', 300),
    ('laung', 0.2), ('ridge gourd', 200), ('snake gourd', 200), ('iceberg lettuce', 500), ('leek', 80),
    ('amla', 20), ('watermelon', 3000), ('peach', 150), ('pav', 50), ('idli', 40), ('colocasia', 40),
    ('burger bun', 60), ('jackfruit seed', 5), ('chicken leg', 150), ('pani puri', 8), ('basa', 150),
    ('guava', 100), ('celery', 40), ('pear', 180), ('digestive', 15), ('biscuit', 15), ('turnip', 120),
    ('bread', 30), ('roti', 40), ('chapati', 40), ('tortilla', 40), ('pita', 60), ('drumstick', 40),
]
SIZE_MULT = [('extra large', 1.5), ('large', 1.3), ('big', 1.3), ('small', 0.7)]

# ------------------------------------------------------------------ parsing
def split_items(text):
    """Split on commas that are not inside parentheses."""
    items, depth, cur = [], 0, ''
    for ch in text:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth = max(0, depth - 1)
        if ch == ',' and depth == 0:
            items.append(cur.strip()); cur = ''
        else:
            cur += ch
    if cur.strip():
        items.append(cur.strip())
    merged = []
    for it in items:                      # a lowercase fragment is a note such as 'drained'
        if merged and it and it[0].islower():
            merged[-1] += ', ' + it
        else:
            merged.append(it)
    return merged


NUM = r'(?:\d+\s+\d+/\d+|\d+\s*-\s*\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)'
QTY_RE = re.compile(rf'^({NUM})(?:\s*(?:to|-)\s*({NUM}))?\s*(.*)$')


def _num(s):
    s = s.strip()
    m = re.fullmatch(r'(\d+)\s*[- ]\s*(\d+)/(\d+)', s)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3])
    m = re.fullmatch(r'(\d+)/(\d+)', s)
    if m:
        return int(m[1]) / int(m[2])
    return float(s)


def _clean(s):
    return re.sub(r'\s+', ' ', s).strip()


def parse_line(line):
    """'2 teaspoons Cumin seeds (Jeera) - roasted' -> dict(name, synonyms, qty, unit, note)"""
    for k, v in UNICODE_FRAC.items():
        line = line.replace(k, v)
    line = re.sub(rf'^\s*({NUM})\s+-\s+({NUM})(?=\s)', r'\1-\2', line)   # '2 - 3 x' -> '2-3 x'
    text, note = line, ''
    if ' - ' in text:
        text, note = text.split(' - ', 1)
    text, note = _clean(text.lower()), _clean(note.lower())

    qty, unit, rest = None, None, text
    m = QTY_RE.match(text)
    if m:
        qty = _num(m.group(1))
        if m.group(2):
            qty = (qty + _num(m.group(2))) / 2          # ranges like 2-3 or 2 to 3 -> average
        rest = m.group(3).strip()
        first, _, remainder = rest.partition(' ')
        if first in UNIT_ALIASES:
            unit = UNIT_ALIASES[first]
            rest = remainder.strip()
            if rest.startswith('of '):
                rest = rest[3:]
            if not rest:                                 # e.g. '4 cloves' (the spice itself)
                rest, unit = first, 'piece'
        else:
            unit = 'piece'

    synonyms = []
    for grp in re.findall(r'\((.*?)\)', rest):
        synonyms += [s.strip() for s in re.split(r'[/,]', grp) if s.strip()]
    name = _clean(re.sub(r'\(.*?\)', '', rest)).split(',')[0].strip()
    if not name and synonyms:                      # e.g. '2 (Pearl Onions)'
        name = synonyms[0]
    return {'name': name, 'synonyms': '|'.join(synonyms), 'qty': qty, 'unit': unit, 'note': note}


# ------------------------------------------------------------------ grams
def _first(rules, name):
    for keys, val in rules:
        if any(k in name for k in keys):
            return val
    return None


def _piece_weight(name):
    for key, g in PIECE_G:
        if key in name:
            mult = next((m for k, m in SIZE_MULT if k in name), 1.0)
            return g * mult
    return None


def _piece_weight_any(p):
    """Try the main name first, then the bracketed names, e.g. 'laung (cloves)'."""
    w = _piece_weight(p['name'])
    if w is None and p['synonyms']:
        w = _piece_weight(p['synonyms'].replace('|', ' '))
    return w


def _density_any(p):
    d = _first(DENSITY, p['name'])
    if d is None and p['synonyms']:
        d = _first(DENSITY, p['synonyms'].replace('|', ' '))
    return d


def _no_amount(p, servings):
    """Lines like 'Salt - to taste' or 'Sunflower Oil - as required'."""
    name, note = p['name'], p['note']
    text = f'{name} {note}'
    if any(w in name for w in ('oil', 'ghee', 'butter')) and 'buttermilk' not in name:
        if 'deep fry' in text or 'deep-fry' in text or 'frying' in text:
            return 30.0, 'assumed'
        return (28.0 if servings > 4 else 14.0), 'assumed'
    if any(w in name for w in ('sugar', 'honey', 'jaggery', 'syrup')):
        return 5.0, 'assumed'
    if any(w in name for w in ('cashew', 'almond', 'badam', 'pistachio', 'raisin', 'walnut', 'nuts')):
        return 10.0, 'assumed'
    if name == 'milk' or name.endswith(' milk'):
        return 30.0, 'assumed'
    if 'cream' in name:
        return 15.0, 'assumed'
    return 0.0, 'zero'


def to_grams(p, servings):
    """Return (grams, status). Status: ok | assumed | zero | default_density | missing_piece | missing_unit | unparsed"""
    q, u, name = p['qty'], p['unit'], p['name']
    if not name:
        return 0.0, 'unparsed'
    if q is None:
        return _no_amount(p, servings)
    if u in DIRECT_GRAMS:
        return q * DIRECT_GRAMS[u], 'ok'
    if u in ML_PER_UNIT:
        dens = _density_any(p)
        status = 'ok' if dens is not None else 'default_density'
        return q * ML_PER_UNIT[u] * (dens if dens is not None else DEFAULT_DENSITY), status
    if u == 'pinch':
        return q * 0.3, 'ok'
    if u == 'handful':
        return q * 25.0, 'assumed'
    if u == 'sprig':
        return q * 1.0, 'ok'
    if u == 'can':
        return q * 400.0, 'assumed'
    if u == 'stalk':
        w = 40.0 if 'celery' in name else 2.0
        return q * w, 'assumed'
    if u == 'bunch':
        return q * 40.0, 'assumed'
    if u == 'inch':
        return q * (6.0 if 'ginger' in name else 3.0), 'assumed'
    if u == 'clove' and 'garlic' in name:
        return q * 3.0, 'ok'
    if u in ('piece', 'clove'):
        w = _piece_weight_any(p)
        if 'onion' in name and any(k in p['note'] for k in ('sambar', 'shallot', 'pearl')):
            w = 15                                       # small sambar / pearl onions
        if w is None:
            if any(k in name for k in ('salt', 'powder', 'masala', 'seasoning', 'spice', 'asafoetida', 'stone flower', 'cumin', 'ice cube')):
                return 0.0, 'zero'                       # a counted pinch-type item: negligible
            return 0.0, 'missing_piece'
        return q * w, 'ok'
    return 0.0, 'missing_unit'                      # e.g. packet


# ------------------------------------------------------------------ table + report
def build_long_table(frame):
    """One row per ingredient line of every recipe, with grams and a status."""
    rows = []
    for rec in frame[['Srno', 'Servings', 'Ingredients']].itertuples(index=False):
        servings = int(rec.Servings) if pd.notna(rec.Servings) else 0
        for i, line in enumerate(split_items(str(rec.Ingredients)), 1):
            p = parse_line(line)
            g, status = to_grams(p, servings)
            rows.append({'Srno': rec.Srno, 'line_no': i, 'raw': line, 'name': p['name'],
                         'synonyms': p['synonyms'], 'qty': p['qty'], 'unit': p['unit'],
                         'grams': round(g, 1), 'status': status})
    return pd.DataFrame(rows)


def report(long_df, top=25):
    n = len(long_df)
    print(f'{n} ingredient lines in {long_df["Srno"].nunique()} recipes\n')
    print((long_df['status'].value_counts().to_frame('lines')
           .assign(percent=lambda d: (100 * d['lines'] / n).round(1))), '\n')
    for status, title in [('missing_piece', 'Counted items with no weight yet (add to PIECE_G)'),
                          ('missing_unit', 'Lines with a unit I cannot convert'),
                          ('default_density', 'Cup/spoon lines using the default density (add to DENSITY)')]:
        sub = long_df[long_df['status'] == status]
        if len(sub):
            print(f'{title} - {len(sub)} lines, most common names:')
            print(sub['name'].value_counts().head(top).to_string(), '\n')
    sub = long_df[long_df['status'] == 'unparsed']
    if len(sub):
        print(f'Lines I could not read (empty name) - {len(sub)} lines, examples:')
        print(sub['raw'].head(15).to_string(), '\n')
    bad = long_df[long_df['status'].isin(['missing_piece', 'missing_unit', 'unparsed'])]['Srno'].nunique()
    print(f'Recipes with at least one line I could not weigh: {bad} of {long_df["Srno"].nunique()}')
