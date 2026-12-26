"""OTG 1.12 material strings -> Minecraft 26.4.1 block states.

Resolution follows OTG 1.12 (ForgeMaterialData.ofString):
  1. the whole string as a 1.12 registry name (case-insensitive, "minecraft:" optional), default state;
  2. otherwise split at the last ':' (or '.') into name and data;
  3. the name as a 1.12 registry name, then as an OTG DefaultMaterial name, then as a numeric id.
Bare stairs/dispenser/portal get data 0 (OTG 1.12 did that on purpose); other bare names get the
block's 1.12 default state. The (id, data) pair then goes through vanilla's own flattening table and
DataFixers (data/flat.tsv, dumped from the 26.4.1 server jar).

In 1.12 a source-list entry without data matched every data value of the block (MaterialSet
hashCodeWithoutBlockData), so source lists expand a bare name to every block it covered.
"""
import os
import re

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

FLAT = {}       # packed (id<<4|meta) -> canonical 26.4.1 state string
for line in open(os.path.join(DATA, 'flat.tsv')):
    p, canon, _old, _full = line.rstrip('\n').split('\t')
    FLAT[int(p)] = None if canon.startswith('INVALID') else canon

REG = {}        # 1.12 registry path -> block id
for line in open(os.path.join(DATA, 'oldnames.tsv')):
    n, p = line.rstrip('\n').split('\t')
    REG[n.split(':', 1)[1].lower()] = int(p) >> 4

DEFMAT = {}     # OTG 1.12 DefaultMaterial name -> block id
for line in open(os.path.join(DATA, 'defaultmaterial.tsv')):
    n, i = line.split()
    DEFMAT[n.lower()] = int(i)

# 1.12 getDefaultState() metadata where it is not 0, for blocks a bare name can point at.
DEFAULT_META = {
    50: 5, 75: 5, 76: 5,                      # torches: facing=up
    23: 0, 158: 2,                            # dispenser forced to 0 by OTG; dropper facing=north
    54: 2, 61: 2, 62: 2, 65: 2, 68: 2, 130: 2, 146: 2, 177: 2,   # chest, furnace, ladder, wall sign, ender chest, trapped chest, wall banner
    120: 2, 131: 2, 144: 2, 127: 2, 26: 2,    # end portal frame, tripwire hook, skull, cocoa, bed
    69: 4, 77: 4, 143: 4,                     # lever, buttons: facing=north
    64: 3, 71: 3, 193: 3, 194: 3, 195: 3, 196: 3, 197: 3,       # doors: lower half facing=north
    18: 8, 161: 8,                            # leaves: decayable, check_decay (same 26.4 state as 0)
    86: 2, 91: 2,                             # pumpkin, jack o'lantern: facing=north
}
DEFAULT_META.update({i: 2 for i in range(235, 251)})             # glazed terracotta: facing=north
# Stairs, dispenser and portal: OTG 1.12 parsed a bare name as data 0.
FORCED_ZERO = {53, 67, 108, 109, 114, 128, 134, 135, 136, 156, 163, 164, 180, 203, 23, 90}

# Blocks of 1.12 mods that are not installed, as pseudo ids above 255: {(id, data): closest vanilla 26.4.1 block}.
# Filled by the preset's own converter through register_mod_block.
MOD_BLOCKS = {}
MOD_ALIASES = {}    # misspelt mod block -> the spelling 1.12 could read


def register_mod_block(name, states, default):
    """states: {data: 26.4.1 state}; default: the data value of the bare name."""
    bid = 1000 + len(MOD_BLOCKS)
    MOD_BLOCKS[name.lower()] = (bid, default)
    for meta, st in states.items():
        FLAT[(bid << 4) | meta] = st


KEYWORDS = {'all': 'All', 'solid': 'Solid', 'nonsolid': 'NonSolid'}


class MaterialError(Exception):
    pass


def _lookup_name(name):
    n = name.lower()
    if n.startswith('minecraft:'):
        n = n[len('minecraft:'):]
    if n in REG:
        return REG[n]
    if n in DEFMAT:
        return DEFMAT[n]
    if re.fullmatch(r'\d+', n):
        i = int(n)
        if 0 <= i < 256:
            return i
    return None


def legacy_alias(t):
    """OTG 1.12 MaterialHelper.readMaterial rewrote these names before any lookup (Spigot/TC heritage)."""
    low = t.lower()
    if low == 'snow':
        return 'SNOW_LAYER:0'
    if low.startswith('snow:'):
        return t.upper().replace('SNOW:', 'SNOW_LAYER:')
    if low == 'water':
        return 'FLOWING_WATER'
    if low == 'lava':
        return 'FLOWING_LAVA'
    return t


def parse(token):
    """Return (block id, meta or None) as OTG 1.12 read the string."""
    t = legacy_alias(token.strip())
    if not t:
        raise MaterialError('empty material')
    t = MOD_ALIASES.get(t.lower(), t)
    whole = t.lower()
    if whole in MOD_BLOCKS:
        return MOD_BLOCKS[whole][0], None
    head, _, tail = whole.rpartition(':')
    if head in MOD_BLOCKS and tail.isdigit():
        return MOD_BLOCKS[head][0], int(tail)
    if whole.startswith('minecraft:'):
        whole = whole[len('minecraft:'):]
    if whole in REG:
        return REG[whole], None
    idx = t.rfind(':')
    if idx == -1:
        idx = t.rfind('.')
    name, data = t, None
    if idx != -1:
        try:
            data = int(t[idx + 1:])
            name = t[:idx]
        except ValueError:
            name, data = t, None
    bid = _lookup_name(name)
    if bid is None:
        raise MaterialError('unknown 1.12 block: ' + token)
    return bid, data


def packed_of(bid, meta):
    if meta is None and bid >= 1000:
        meta = next(d for b, d in MOD_BLOCKS.values() if b == bid)
    if meta is None:
        meta = 0 if bid in FORCED_ZERO else DEFAULT_META.get(bid, 0)
    if not 0 <= meta < 16:
        raise MaterialError('data out of range')
    return (bid << 4) | meta


WALL_NO_SIDES = re.compile(r'^(minecraft:[a-z_]*_wall)\[east=none,north=none,south=none,up=false,waterlogged=false,west=none\]$')


def state_of(packed):
    """The 26.4.1 state for a packed 1.12 (id, meta), or None."""
    s = FLAT.get(packed)
    if s is None:
        return None
    # The flattening table writes 1.12 walls with no post and no sides, which draws nothing in 26.4;
    # 1.12 computed the post and sides from the neighbours. The bare id is 26.4's default (post on).
    m = WALL_NO_SIDES.match(s)
    return m.group(1) if m else s


def block(token):
    """A material that is placed: one 26.4.1 state string."""
    if token.strip().lower() in KEYWORDS:
        raise MaterialError('keyword where a block is needed: ' + token)
    bid, meta = parse(token)
    s = state_of(packed_of(bid, meta))
    if s is None:
        raise MaterialError('no 26.4.1 block for ' + token)
    return s


LEAVES_BARE = re.compile(r'^(minecraft:[a-z_]+_leaves)$')


def persistent_leaves(state):
    """Decayable 1.12 leaves as persistent 26.4 leaves (unchanged for any other state)."""
    m = LEAVES_BARE.match(state)
    return m.group(1) + '[distance=7,persistent=true,waterlogged=false]' if m else state


def is_decayable_leaves(state):
    return LEAVES_BARE.match(state) is not None


def source(token):
    """A material in a source or check list: every 26.4.1 block id the 1.12 entry matched."""
    k = token.strip().lower()
    if k in KEYWORDS:
        return [KEYWORDS[k]]
    bid, meta = parse(token)
    if meta is not None:
        s = FLAT.get(packed_of(bid, meta))
        if s is None:
            raise MaterialError('no 26.4.1 block for ' + token)
        return [s.split('[')[0]]
    out = []
    for m in range(16):
        s = FLAT.get((bid << 4) | m)
        if s is None:
            continue
        n = s.split('[')[0]
        if n == 'minecraft:air' and bid != 0:
            continue
        if n not in out:
            out.append(n)
    if not out:
        raise MaterialError('no 26.4.1 block for ' + token)
    return out


def source_of_id(bid, meta):
    """Every 26.4.1 block id behind a 1.12 (id, data or None)."""
    out = []
    for m in (range(16) if meta is None else [meta]):
        s = state_of((bid << 4) | m)
        n = s.split('[')[0] if s else None
        if n and n not in out and (n != 'minecraft:air' or bid == 0):
            out.append(n)
    return out
