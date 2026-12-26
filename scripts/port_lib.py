"""Shared part of the converters: OTG 1.12 / 1.16 preset text -> OpenTerrainGenerator 26.4 (ConfigVersion 3).

The world grows downwards from Y 0 to Y -64. Everything that reached the old bottom continues there with the same
number of attempts per layer; what is above Y 0 keeps its height.
"""
import math
import os
import re
from collections import OrderedDict

import materials as M

WORLD_TOP, WORLD_BOTTOM = 319, -64
DOWN = 64               # blocks between the old and the new bottom
REACHED_BOTTOM = 12     # a range starting at or below this height belonged to the bottom of the old world
BAND = 8                # stone turns into deepslate in a noisy band Y -8..8
DEEP_ORE = {'minecraft:%s_ore' % n: 'minecraft:deepslate_%s_ore' % n
            for n in ('coal', 'iron', 'gold', 'redstone', 'lapis', 'diamond', 'emerald')}
PLANT_NAMES = {'allium', 'azurebluet', 'blueorchid', 'brownmushroom', 'dandelion', 'deadbush', 'doubletallgrass',
               'fern', 'largefern', 'lilac', 'orangetulip', 'oxeyedaisy', 'peony', 'pinktulip', 'poppy',
               'redmushroom', 'redtulip', 'rosebush', 'sunflower', 'tallgrass', 'whitetulip'}
VANILLA_TREES = {'tree', 'bigtree', 'birch', 'tallbirch', 'forest', 'taiga1', 'taiga2', 'hugetaiga1', 'hugetaiga2',
                 'acacia', 'darkoak', 'jungletree', 'swamptree', 'cocoatree', 'hugemushroom', 'hugeredmushroom',
                 'hugebrownmushroom', 'groundbush'}

changes = {}


def note(cat, text):
    lines = changes.setdefault(cat, [])
    if text not in lines:
        lines.append(text)


def write_changes(path):
    os.makedirs(path, exist_ok=True)
    for cat, lines in sorted(changes.items()):
        with open(os.path.join(path, cat + '.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        print(f'{cat}: {len(lines)}')


def split_args(s):
    """Comma split that keeps (...) and [...] together, as OTG's StringHelper does."""
    out, depth, cur = [], 0, ''
    for c in s:
        if c in '([':
            depth += 1
        elif c in ')]':
            depth -= 1
        if c == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += c
    if cur.strip() or out:
        out.append(cur.strip())
    while out and out[-1] == '':
        out.pop()
    return out


def read_config(path):
    """({lower-case key: value}, last one wins; [(function, args, raw line)]; [lines OTG flagged INVALID])."""
    settings, funcs, invalid, flagged = OrderedDict(), [], [], False
    for raw in open(path, encoding='latin-1'):
        s = raw.strip()
        if not s:
            continue
        if s.startswith('#'):
            flagged = s.startswith('## INVALID')
            continue
        m = re.match(r'^([A-Za-z][A-Za-z0-9]*)\((.*)\)$', s)
        if flagged:
            flagged = False
            invalid.append(s)
        elif m:
            funcs.append((m.group(1), split_args(m.group(2)), s))
        elif ':' in s:
            k, v = s.split(':', 1)
            settings[k.strip().lower()] = v.strip()
    return settings, funcs, invalid


def fmt(x):
    if isinstance(x, float):
        x = round(x, 6)
        return str(int(x)) + '.0' if x == int(x) else repr(x)
    return str(x)


def legacy_scale(v):
    """OTG 1.12/1.16: Volatility and Fracture are stored offset by one, negative values as a reciprocal."""
    return 1.0 / (abs(v) + 1.0) if v < 0 else v + 1.0


def colour(v):
    v = v.strip()
    return '0x' + v.lstrip('#').upper() if v.startswith('#') else '0x' + v[2:].upper()


# OTG 1.12 forced the noise to air in its last cells, Y 240..255. 26.4 does that at Y 288..319, so mountains that hit
# the old ceiling would grow by up to 50 blocks. These values, fitted with a model of the 1.12 formula, stop them
# within 2 blocks of the old height and change nothing below Y 232. Cells of 8 blocks: {cell above Y 0: value}.
CEILING_112 = {30: -4.0, 31: -8.0, 32: -14.0}
ABOVE_CEILING = -1000.0


def chc(value, ceiling=False):
    """33 entries from Y 0 (missing ones are 0) -> 49 entries from Y -64; the lowest cell continues to the bottom."""
    vals = [float(x) for x in value.split(',') if x.strip()]
    vals = (vals + [0.0] * 33)[:33]
    # The old world ended at the last cell; the new cells above it take the more negative end of the list.
    tail = min(vals[32], vals[31])
    if ceiling:
        vals = [v + CEILING_112.get(i, 0.0) for i, v in enumerate(vals)]
        tail = ABOVE_CEILING
    return ', '.join(repr(x) for x in [vals[0]] * 8 + vals + [tail] * 8)


# --------------------------------------------------------------------------- resources

class Skip(Exception):
    pass


class Resources:
    """Converts the resource lines of one biome. The reader supplies block() and sources()."""

    def __init__(self, reader, objects, ores_disabled=False):
        self.reader = reader
        self.ores_disabled = ores_disabled
        self.objects = {o.lower() for o in objects}

    def deeper(self, lo, hi, freq, rar, extra=DOWN):
        """(min, frequency, rarity) for a range continued `extra` blocks down at the same attempts per layer."""
        attempts = freq * rar / 100.0 * (hi - lo + 1 + extra) / (hi - lo + 1)
        f = max(1, math.ceil(attempts - 1e-9)) if rar >= 99.999 else max(freq, math.ceil(attempts - 1e-9))
        return lo - extra, f, attempts / f * 100.0

    def ore(self, name, a, raw):
        block = self.reader.block(a[0])
        size, freq, rar, lo, hi = int(a[1]), min(int(a[2]), 100), float(a[3]), int(a[4]), min(int(a[5]), 255)
        src = self.reader.sources(a[6:])
        line = lambda b, f, r, l, h, s: f'Ore({b},{size},{f},{fmt(float(r))},{l},{h},{",".join(s)})'
        stone = 'minecraft:stone' in src
        if lo > REACHED_BOTTOM or not stone or block == 'minecraft:stone':
            return [line(block, freq, rar, lo, hi, src)]
        if block in DEEP_ORE and self.ores_disabled:
            # DisableOreGen of 26.4 does not know the deepslate ores and would place them.
            note('ores', f'{raw} -> no deepslate line, the preset has DisableOreGen: true')
            return [line(block, freq, rar, lo, hi, src)]
        if block in DEEP_ORE:
            # Two lines that overlap in the band, so that stone and deepslate there both get their share.
            _, f1, r1 = self.deeper(lo, hi, freq, rar, lo + BAND)
            layers = BAND - (lo - DOWN) + 1
            attempts = freq * rar / 100.0 * layers / (hi - lo + 1)
            f2 = math.ceil(attempts - 1e-9)
            note('ores', f'{raw} -> Y {-BAND}..{hi} in stone and Y {lo - DOWN}..{BAND} in deepslate, '
                         f'{fmt(freq * rar / 100.0 / (hi - lo + 1))} attempts per layer as before')
            return [line(block, f1, r1, -BAND, hi, src),
                    line(DEEP_ORE[block], f2, attempts / f2 * 100.0, lo - DOWN, BAND,
                         ['minecraft:deepslate'] + [b for b in src if b != 'minecraft:stone'])]
        nlo, f, r = self.deeper(lo, hi, freq, rar)
        note('ores', f'{raw} -> Y {nlo}..{hi} in stone and deepslate, same attempts per layer')
        return [line(block, f, r, nlo, hi, src + ['minecraft:deepslate'])]

    def ranged(self, lo, hi, freq, rar, raw):
        """A resource without its own deepslate form: extended, moved or left alone."""
        hi = min(hi, 255)
        if lo > REACHED_BOTTOM:
            return lo, hi, freq, rar
        if hi <= 16:
            note('resources', f'{raw} -> Y {lo - DOWN}..{hi - DOWN} (it filled the bottom of the old world)')
            return lo - DOWN, hi - DOWN, freq, rar
        nlo, f, r = self.deeper(lo, hi, freq, rar)
        note('resources', f'{raw} -> Y {nlo}..{hi}, same attempts per layer')
        return nlo, hi, f, r

    def convert(self, biome, funcs):
        out = []
        for fname, a, raw in funcs:
            try:
                out += self.one(biome, fname[0].upper() + fname[1:], a, raw)
            except (Skip, M.MaterialError, ValueError, IndexError) as e:
                note('dropped-lines', f'{biome}: {raw} -- {e}')
        return out

    def plant(self, tok):
        return tok.strip() if tok.strip().lower() in PLANT_NAMES else self.reader.block(tok)

    def one(self, biome, fn, a, raw):
        b, s = self.reader.block, lambda t: ','.join(self.reader.sources(t))
        if fn == 'Ore':
            return self.ore(biome, a, raw)
        if fn == 'UnderWaterOre':
            if not a[4:]:
                raise Skip('no source block')
            return [f'UnderWaterOre({b(a[0])},{int(a[1])},{int(a[2])},{a[3]},{s(a[4:])})']
        if fn == 'Liquid':
            lo, hi, f, r = self.ranged(int(a[3]), int(a[4]), int(a[1]), float(a[2]), raw)
            src = self.reader.sources(a[5:])
            if lo < 0 and 'minecraft:stone' in src:
                src = src + ['minecraft:deepslate']
            return [f'Liquid({b(a[0])},{f},{fmt(r)},{lo},{hi},{",".join(src)})']
        if fn == 'SmallLake':
            lo, hi, f, r = self.ranged(int(a[3]), int(a[4]), int(a[1]), float(a[2]), raw)
            return [f'SmallLake({b(a[0])},{f},{fmt(r)},{lo},{hi})']
        if fn == 'UnderGroundLake':
            lo, hi, f, r = self.ranged(int(a[4]), int(a[5]), int(a[2]), float(a[3]), raw)
            return [f'UnderGroundLake({a[0]},{a[1]},{f},{fmt(r)},{lo},{hi})']
        if fn == 'Dungeon':
            args = a if len(a) >= 4 else ['1'] + a
            lo, hi, f, r = self.ranged(int(args[2]), int(args[3]), int(args[0]), float(args[1]), raw)
            return [f'Dungeon({f},{fmt(r)},{lo},{hi})']
        if fn == 'Fossil':
            return [f'Fossil({a[0]})']
        if fn in ('Reed', 'Cactus', 'Boulder'):
            return [f'{fn}({b(a[0])},{a[1]},{a[2]},{int(a[3])},{min(int(a[4]), 255)},{s(a[5:])})']
        if fn == 'Plant':
            return [f'Plant({self.plant(a[0])},{a[1]},{a[2]},{int(a[3])},{min(int(a[4]), 255)},{s(a[5:])})']
        if fn == 'Grass':
            return [f'Grass({self.plant(a[0])},{a[1]},{a[2]},{a[3]},{s(a[4:])})']
        if fn == 'AboveWaterRes':
            return [f'AboveWaterRes({b(a[0])},{a[1]},{a[2]})']
        if fn == 'SurfacePatch':
            return [f'SurfacePatch({b(a[0])},{self.plant(a[1])},{int(a[2])},{int(a[3])},{s(a[4:])})']
        if fn == 'Well':
            return [f'Well({b(a[0])},{b(a[1])},{b(a[2])},{a[3]},{a[4]},{int(a[5])},{int(a[6])},{s(a[7:])})']
        if fn == 'IceSpike':
            return [f'IceSpike({b(a[0])},{a[1]},{a[2]},{a[3]},{int(a[4])},{int(a[5])},{s(a[6:])})']
        if fn == 'Registry':
            return [f'Registry({",".join(a)})']
        if fn == 'CustomObject':
            if [x.lower() for x in a] == ['useworld']:
                raise Skip('UseWorld placed nothing in the original version')
            have = [x for x in a if x.lower() in self.objects]
            self.missing(biome, a, have)
            if not have:
                raise Skip('none of its objects is in the preset')
            return [f'CustomObject({",".join(have)})']
        if fn == 'CustomStructure':
            have = [x for i in range(0, len(a) - 1, 2) for x in a[i:i + 2] if a[i].lower() in self.objects]
            self.missing(biome, a[::2], have[::2])
            if not have:
                raise Skip('none of its objects is in the preset')
            return [f'CustomStructure({",".join(have)})']
        if fn == 'Tree':
            pairs = [(a[i], a[i + 1]) for i in range(1, len(a) - 1, 2)]
            have = [p for p in pairs if p[0].lower() in VANILLA_TREES or p[0].lower() in self.objects]
            self.missing(biome, [p[0] for p in pairs], [p[0] for p in have])
            if not have:
                raise Skip('none of its trees is in the preset')
            return [f'Tree({a[0]},{",".join(x for p in have for x in p)})']
        raise Skip('unknown resource')

    def missing(self, biome, wanted, have):
        gone = [x for x in wanted if x not in have]
        if gone:
            note('objects-missing', f'{biome}: {", ".join(gone)}')


# --------------------------------------------------------------------------- objects

LEAVES = re.compile(r'^minecraft:[a-z_]+_leaves(\[|$)')
LOGS = re.compile(r'^minecraft:[a-z_]*(_log|_wood)(\[|$)')
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
FULL_BLOCK = re.compile(r'^minecraft:([a-z_]+_(leaves|log|wood|planks|ore|terracotta|wool)|stone|granite|diorite|'
                        r'andesite|dirt|coarse_dirt|podzol|grass_block|cobblestone|mossy_cobblestone|sand|gravel)(\[|$)')


def split_state(state):
    if '[' not in state:
        return state, {}
    n, p = state[:-1].split('[', 1)
    return n, dict(kv.split('=', 1) for kv in p.split(','))


def finish_states(name, states):
    """What 1.12 worked out from neighbours and 26.4 stores in the block: leaf decay and the top face of vines."""
    dist = {p for p, st in states.items() if LOGS.match(st)}
    front = list(dist)
    for _ in range(6):
        nxt = []
        for x, y, z in front:
            for dx, dy, dz in SIDES:
                q = (x + dx, y + dy, z + dz)
                if q not in dist and LEAVES.match(states.get(q, '')):
                    dist.add(q)
                    nxt.append(q)
        front = nxt
    far = vines = 0
    for (x, y, z), st in list(states.items()):
        if M.is_decayable_leaves(st) and (x, y, z) not in dist:
            states[(x, y, z)] = M.persistent_leaves(st)
            far += 1
        elif st.startswith('minecraft:vine['):
            n, p = split_state(st)
            up = 'true' if FULL_BLOCK.match(states.get((x, y + 1, z), '')) else 'false'
            if p['up'] != up:
                p['up'] = up
                states[(x, y, z)] = n + '[' + ','.join(f'{k}={p[k]}' for k in sorted(p)) + ']'
                vines += 1
    if far:
        note('objects', f'{name}: {far} leaves more than 6 blocks from a log -> persistent (26.4 leaves there rot)')
    if vines:
        note('objects', f'{name}: {vines} vines without a top face (no full block above them)')


def block_state(pos, tok, tokens):
    bid, meta = M.parse(tok)
    if bid == 175 and meta is not None and meta >= 8:
        # The upper half of a 1.12 double plant takes its species from the lower half.
        below = tokens.get((pos[0], pos[1] - 1, pos[2]))
        if below is None or M.parse(below)[0] != 175:
            raise M.MaterialError('upper half of a double plant without its lower half')
        return M.block(below).split('[')[0] + '[half=upper]'
    st = M.state_of(M.packed_of(bid, meta))
    if st is None:
        raise M.MaterialError('no 26.4.1 block for ' + tok)
    return st


def object_states(name, tokens):
    states = {}
    for pos, tok in tokens.items():
        try:
            states[pos] = block_state(pos, tok, tokens)
        except M.MaterialError as e:
            note('objects-dropped', f'{name}: block {tok} -- {e}')
    finish_states(name, states)
    return states


def list_of(name, toks):
    out = []
    for t in toks:
        try:
            out += [x for x in M.source(t) if x not in out]
        except M.MaterialError:
            note('objects-dropped', f'{name}: list entry {t} (not a block 1.12 knew)')
    return out


def convert_bo3(src, dst, name):
    parsed, tokens = [], OrderedDict()
    for raw in open(src, encoding='latin-1').read().splitlines():
        m = re.match(r'^\s*Block\((-?\d+),(-?\d+),(-?\d+),([^,()]+)\)\s*$', raw)
        if m:
            pos = tuple(int(m.group(i)) for i in (1, 2, 3))
            tokens[pos] = m.group(4).strip()
            parsed.append((pos, raw))
        else:
            parsed.append((None, raw))
    states, done, out = object_states(name, tokens), set(), []
    for pos, raw in parsed:
        s = raw.strip()
        if pos is not None:
            if pos in states and pos not in done:
                done.add(pos)
                out.append(f'Block({pos[0]},{pos[1]},{pos[2]},{states[pos]})')
            continue
        m = re.match(r'^(BlockCheck|BlockCheckNot)\((-?\d+),(-?\d+),(-?\d+),(.*)\)$', s)
        if m:
            out.append(f'{m.group(1)}({m.group(2)},{m.group(3)},{m.group(4)},{",".join(list_of(name, split_args(m.group(5))))})')
        elif s.startswith(('SourceBlocks:', 'ExtrudeThroughBlocks:')):
            k, v = s.split(':', 1)
            out.append(f'{k}: ' + ','.join(list_of(name, split_args(v))))
        else:
            out.append(raw.rstrip())
    save(dst, out)


def convert_bo2(src, dst, name):
    """BO2 blocks are written x,z,y:id.data."""
    head, tokens = [], OrderedDict()
    for raw in open(src, encoding='latin-1').read().splitlines():
        s = raw.strip()
        m = re.match(r'^(-?\d+),(-?\d+),(-?\d+)[:=](.+)$', s)
        if m:
            tokens[(int(m.group(1)), int(m.group(3)), int(m.group(2)))] = m.group(4).strip()
        elif s.lower().startswith('spawnonblocktype='):
            head.append('spawnOnBlockType=' + ','.join(list_of(name, split_args(s.split('=', 1)[1]))))
        elif s:
            head.append(s)
    states = object_states(name, tokens)
    save(dst, head + [f'{x},{z},{y}:{st}' for (x, y, z), st in states.items()])


def save(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


def convert_objects(src, dst):
    for root, _, files in os.walk(src):
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(root, f), src)
            conv = {'.bo3': convert_bo3, '.bo2': convert_bo2}[os.path.splitext(f)[1].lower()]
            conv(os.path.join(root, f), os.path.join(dst, rel), rel)


def object_names(src):
    return [os.path.splitext(f)[0] for _, _, files in os.walk(src) for f in files]


# --------------------------------------------------------------------------- mobs

DEFAULT_MONSTERS = [('spider', 100, 4, 4), ('zombie', 95, 4, 4), ('zombie_villager', 5, 1, 1), ('skeleton', 100, 4, 4),
                    ('creeper', 100, 4, 4), ('slime', 100, 4, 4), ('enderman', 10, 1, 4), ('witch', 5, 1, 1)]
FARM = [('sheep', 12, 4, 4), ('pig', 10, 4, 4), ('chicken', 10, 4, 4), ('cow', 8, 4, 4)]
BATS = [('bat', 10, 8, 8)]
KINDS = ('monster', 'creature', 'water', 'ambient', 'water_ambient')


def without(mobs, *names):
    return [m for m in mobs if m[0] not in names]


def mob_json(mobs):
    return '[' + ', '.join('{"mob": "minecraft:%s", "weight": %d, "min": %d, "max": %d}' % m for m in mobs) + ']'


def merge(own, parent):
    """1.12/1.16 mergeMobs: the parent adds only creatures the biome does not list itself."""
    have = {m[0] for m in own}
    return own + [m for m in parent if m[0] not in have]


def own_mobs(value):
    out = []
    for e in re.findall(r'\{([^}]*)\}', value or ''):
        d = dict((k.strip(' "'), v.strip(' "')) for k, v in (kv.split(':', 1) for kv in e.split(', ')))
        n = d['mob'].lower().replace('minecraft:', '').replace(' ', '_')
        n = {'pig_zombie': 'zombified_piglin', 'zombie_pigman': 'zombified_piglin'}.get(n, n)
        out.append((n, int(d['weight']), int(d['min']), int(d['max'])))
    return out


# --------------------------------------------------------------------------- snow

def snow_temperature(biome, value):
    """Up to 1.17 the air cooled by 0.05 per 30 blocks above Y 64, now by 0.05 per 40 blocks above Y 80. The
    temperature of a biome that is only cold on its mountains is moved so that its snow line stays where it was."""
    t = float(value)
    line = 64 + (t - 0.15) * 600
    if t <= 0.15 or line > 255:
        return value
    new = 0.15 + max(line - 80, 0.1) / 800
    note('climate', f'{biome}: BiomeTemperature {value} -> {new:.4f}, which keeps its snow line at Y {line:.0f}')
    return f'{new:.4f}'


def snow(world):
    """The vanilla feature lays one layer. With BetterSnowFall OTG lays up to 8 itself, but only in biomes without it."""
    return [] if world['bettersnowfall'] == 'true' else ['Registry(minecraft:freeze_top_layer,TOP_LAYER_MODIFICATION)']


# --------------------------------------------------------------------------- caves

def cave_settings(s, put, lava):
    """OTG's own caves continued to the new bottom with the average density per layer they had below the sea level.

    The start height is skewed towards the lowest layer. The skew now reaches down to the new bottom, so CaveRarity
    has to rise with the number of layers. Keeping the old caves at Y 8..63 at full strength instead would take twice
    the rarity and hollow out a quarter of the deepslate (measured), against a tenth at the old bottom."""
    lo, hi, rarity = int(s['caveminaltitude']), int(s['cavemaxaltitude']), int(s['caverarity'])

    def per_layer(low):
        n = hi - low + 1
        return sum(sum(1.0 / k for k in range(y - low + 1, n + 1)) / n for y in range(low, 64)) / (64 - low)
    new = round(rarity * per_layer(lo) / per_layer(lo - DOWN))
    note('world', f'Caves: CaveMinAltitude {lo} -> {lo - DOWN}, CaveRarity {rarity} -> {new}: as many cave starts per layer '
                  f'between the bottom and Y 63 as before')
    put('UseModernCaves', 'false')
    put('CavesEnabled', s.get('cavesenabled', 'true'))
    put('CaveRarity', new)
    put('CaveFrequency', s['cavefrequency'])
    put('CaveMinAltitude', lo - DOWN)
    put('CaveMaxAltitude', hi)
    for k in ('IndividualCaveRarity', 'CaveSystemFrequency', 'CaveSystemPocketChance', 'CaveSystemPocketMinSize',
              'CaveSystemPocketMaxSize'):
        put(k, s[k.lower()])
    put('EvenCaveDistribution', s.get('evencavedistribution', s.get('evencavedistrubution')))
    put('CarverLavaBlock', 'minecraft:lava')
    put('CarverLavaBlockHeight', lava)
    ravines = int(s['ravinerarity']) > 0 and s.get('ravinesenabled', 'true') == 'true'
    put('RavinesEnabled', str(ravines).lower())
    if ravines:
        for k in ('RavineRarity', 'RavineMinAltitude', 'RavineMaxAltitude', 'RavineMinLength', 'RavineMaxLength', 'RavineDepth'):
            put(k, s[k.lower()])
    put('OreVeinsEnabled', 'false')


def terrain_formula(s, put):
    """The column formula of OTG 1.12 and 1.16 in the terms of 26.4."""
    put('WorldHeightScaleBits', s['worldheightscalebits'])
    put('WorldHeightCapBits', s['worldheightcapbits'])
    put('FractureHorizontal', fmt(legacy_scale(float(s['fracturehorizontal']))))
    put('FractureVertical', fmt(legacy_scale(float(s['fracturevertical']))))
    put('ContinentalCurve', 'Legacy')
    put('ContinentalScale', 0.2)
    put('BaseHeightFraction', 0.46875)
    put('BiomeHeightWeight', 0.125)
    put('ContinentalHeightWeight', 0.25)
    put('FalloffSteepness', 6.0)
    put('NoiseAmplitude', 1.0)


def terrain_biome(s, put, ceiling=False):
    put('BiomeHeight', s['biomeheight'])
    put('BiomeVolatility', s['biomevolatility'])
    put('SmoothRadius', s['smoothradius'])
    put('CustomHeightControlSmoothRadius', s.get('customheightcontrolsmoothradius', '2'))
    put('PeakFactor', fmt(float(s.get('maxaverageheight', '0')) + 1.0))
    put('ValleyFactor', fmt(float(s.get('maxaveragedepth', '0')) + 1.0))
    put('Volatility1', fmt(legacy_scale(float(s.get('volatility1', '0')))))
    put('Volatility2', fmt(legacy_scale(float(s.get('volatility2', '0')))))
    put('VolatilityWeight1', fmt((float(s.get('volatilityweight1', '0.5')) - 0.5) * 24.0))
    put('VolatilityWeight2', fmt((0.5 - float(s.get('volatilityweight2', '0.45'))) * 24.0))
    put('DisableBiomeHeight', s.get('disablebiomeheight', 'false'))
    put('CustomHeightControl', chc(s.get('customheightcontrol', ''),
                                   ceiling and s.get('disablebiomeheight') != 'true'))


STRUCTURES_AFTER_112 = ('BuriedTreasureEnabled', 'OceanRuinsEnabled', 'PillagerOutpostsEnabled', 'BastionRemnantsEnabled',
                        'NetherFossilsEnabled', 'EndCitiesEnabled', 'RuinedPortalsEnabled', 'ShipwrecksEnabled')


def world_preset(path, display, description, folder, dimensions=()):
    q = lambda t: '"' + t.replace('\\', '\\\\').replace('"', '\\"') + '"'
    o = ['Version: 1', 'MajorVersion: 0', 'MinorVersion: 1', f'DisplayName: {q(display)}', f'Description: {q(description)}',
         'Overworld:', f'  PresetFolderName: {q(folder)}']
    if dimensions:
        o.append('Dimensions:')
        for d, portal in dimensions:
            o += [f'- PresetFolderName: {q(d)}', f'  PortalBlocks: {q(portal)}']
    save(path, o + ['Settings:', '  GenerateStructures: true', '  BonusChest: false'])
