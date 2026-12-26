#!/usr/bin/env python3
"""Brave New World by aswheaton, written for OTG 1.16.5 (Spigot) -> OpenTerrainGenerator 26.4 (ConfigVersion 3).

Usage: convert.py <folder with the original preset> <output folder> [<folder for the full change lists>]

The original preset is the tag v0.1.1-beta of this repository. Nothing here is random: a rerun gives the same bytes.
"""
import os
import re
import sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colormap112 import colormap  # noqa: E402
import materials as M  # noqa: E402
import port_lib as P  # noqa: E402
from port_lib import note  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
FOLDER = 'Brave New World'
COLOURS = ('white', 'orange', 'magenta', 'light_blue', 'yellow', 'lime', 'pink', 'gray', 'light_gray', 'cyan', 'purple',
           'blue', 'brown', 'green', 'red', 'black')
# Block tags of OTG 1.16 (ForgeMaterials, SpigotMaterials); 26.4 does not have them.
TAGS = {'otg:stone': ['stone', 'granite', 'diorite', 'andesite'], 'otg:dirt': ['dirt', 'coarse_dirt', 'podzol'],
        'otg:stained_clay': [c + '_terracotta' for c in COLOURS]}
# OTG 1.16 read a plant name it did not know as the id of a block, in lower case.
NEW_IN_116 = {'cornflower', 'lily_of_the_valley', 'wither_rose'}
RENAMED = {'minecraft:grass': 'minecraft:short_grass'}      # Minecraft 1.20.3 renamed the plant

# The trees come from an older Minecraft where id 233 was a block of a mod; in 1.12 it is a red shulker box.
M.FLAT[(233 << 4) | 8] = None


class Reader:
    """1.16 ids, tags and 1.12 names -> 26.4.1 blocks."""

    @staticmethod
    def block(tok):
        t = tok.strip()
        if t.lower() in NEW_IN_116:
            note('blocks', f'{t} -> minecraft:{t.lower()}')
            return 'minecraft:' + t.lower()
        if not t.startswith('minecraft:'):
            return M.persistent_leaves(M.block(t))
        if t in RENAMED:
            note('blocks', f'{t} -> {RENAMED[t]}')
        return RENAMED.get(t, t)

    @classmethod
    def sources(cls, toks):
        out = []
        for t in toks:
            t = t.strip()
            if t in TAGS:
                note('blocks', f'{t} -> its 1.16 members: {", ".join(TAGS[t])}')
                got = ['minecraft:' + n for n in TAGS[t]]
            elif t.startswith('minecraft:'):
                got = [cls.block(t)]
            else:
                got = M.source(t)
            out += [x for x in got if x not in out]
        if not out:
            raise P.Skip('no source block')
        return out


def replaced_blocks(biome, value):
    """26.4 resolves the list as 1.16 did (first match, chained), so the order stays."""
    out = []
    for e in re.findall(r'\(([^()]*)\)', value or ''):
        a = [x.strip() for x in e.split(',')]
        lo, hi = (int(a[2]), int(a[3])) if len(a) == 4 else (0, 255)
        lo, hi = P.WORLD_BOTTOM if lo == 0 else lo, P.WORLD_TOP if hi >= 255 else hi
        to = Reader.block(a[1])
        for f in Reader.sources([a[0]]):
            if lo < 0 and to == 'minecraft:stone':
                out.append(f'({f},minecraft:deepslate,{lo},-1)')
                out.append(f'({f},{to},0,{hi})')
            else:
                out.append(f'({f},{to},{lo},{hi})')
    text = ','.join(out) or 'None'
    if out:
        note('replaced-blocks', f'{biome}: {value} -> {text}')
    return text


# --------------------------------------------------------------------------- mobs of 1.16.5 (BiomeMaker, DefaultBiomeFeatures)

F, X = P.FARM, P.DEFAULT_MONSTERS
RABBIT, WOLF, FOX = [('rabbit', 4, 2, 3)], [('wolf', 8, 4, 4)], [('fox', 8, 2, 4)]
DROWNED = [('drowned', 5, 1, 1)]


def mobs(creature=(), monster=X, water=(), water_ambient=(), ambient=P.BATS):
    return {'creature': list(creature), 'monster': list(monster), 'water': list(water), 'ambient': list(ambient),
            'water_ambient': list(water_ambient)}


SNOW = mobs([('rabbit', 10, 2, 3), ('polar_bear', 1, 1, 2)], P.without(X, 'skeleton') + [('skeleton', 20, 4, 4), ('stray', 80, 4, 4)])
DESERT = mobs(RABBIT, P.without(X, 'zombie', 'zombie_villager') + [('zombie', 19, 4, 4), ('zombie_villager', 1, 1, 1), ('husk', 80, 4, 4)])
TAIGA = mobs(F + WOLF + RABBIT + FOX)
OLD_TAIGA = mobs(F + WOLF + RABBIT + FOX, P.without(X, 'zombie', 'zombie_villager') + [('zombie', 100, 4, 4), ('zombie_villager', 25, 1, 1)])
HILLS = mobs(F + [('llama', 5, 4, 6)])
CHICKEN = [('chicken', 10, 4, 4)]
JUNGLE = mobs(F + CHICKEN + [('parrot', 40, 1, 2), ('panda', 1, 1, 2)], X + [('ocelot', 2, 1, 3)])
SAVANNA = mobs(F + [('horse', 1, 2, 6), ('donkey', 1, 1, 1)])
FOREST = mobs(F + [('wolf', 5, 4, 4)])
RIVER = lambda drowned: mobs((), X + [('drowned', drowned, 1, 1)], [('squid', 2, 1, 4)], [('salmon', 5, 1, 5)])
BADLANDS, MUSHROOM = mobs(), mobs([('mooshroom', 8, 4, 8)], [])
PLAINS = mobs(F + [('horse', 5, 2, 6), ('donkey', 1, 1, 3)])


def ocean(squid, fish, animals=()):
    return mobs(animals, X + DROWNED, squid, fish)


COD, SALMON = lambda w: [('cod', w, 3, 6)], [('salmon', 15, 1, 5)]
FROZEN = ocean([('squid', 1, 1, 4)], SALMON, [('polar_bear', 1, 1, 2)])
COLD = ocean([('squid', 3, 1, 4)], COD(15) + SALMON)
TROPICAL = [('tropical_fish', 25, 8, 8)]
WARM = ocean([('squid', 10, 4, 4), ('dolphin', 2, 1, 2)], [('pufferfish', 15, 1, 3)] + TROPICAL)
MOBS_116 = {
    'Beach': mobs([('turtle', 5, 2, 5)]), 'Cold Beach': mobs(), 'Stone Beach': mobs(),
    'River': RIVER(100), 'FrozenRiver': RIVER(1), 'Plains': PLAINS, 'Sunflower Plains': PLAINS,
    'Desert': DESERT, 'DesertHills': DESERT, 'Desert M': DESERT, 'Forest': FOREST, 'ForestHills': FOREST,
    'Flower Forest': mobs(F + RABBIT), 'Roofed Forest': mobs(F), 'Roofed Forest M': mobs(F),
    'Taiga': TAIGA, 'TaigaHills': TAIGA, 'Taiga M': TAIGA, 'Cold Taiga': TAIGA, 'Cold Taiga Hills': TAIGA, 'Cold Taiga M': TAIGA,
    'Mega Taiga': OLD_TAIGA, 'Mega Taiga Hills': OLD_TAIGA, 'Mega Spruce Taiga': TAIGA, 'Mega Spruce Taiga Hills': TAIGA,
    'Swampland': mobs(F, X + [('slime', 1, 1, 1)]), 'Swampland M': mobs(F, X + [('slime', 1, 1, 1)]),
    'Ice Plains': SNOW, 'Ice Mountains': SNOW, 'Ice Plains Spikes': SNOW,
    'MushroomIsland': MUSHROOM, 'MushroomIslandShore': MUSHROOM,
    'Extreme Hills': HILLS, 'Extreme Hills+': HILLS, 'Extreme Hills Edge': HILLS, 'Extreme Hills M': HILLS, 'Extreme Hills+ M': HILLS,
    'Jungle': JUNGLE, 'JungleHills': JUNGLE, 'Jungle M': JUNGLE, 'JungleEdge': mobs(F + CHICKEN), 'JungleEdge M': mobs(F + CHICKEN),
    'Savanna': SAVANNA, 'Savanna M': SAVANNA, 'Savanna Plateau M': SAVANNA,
    'Savanna Plateau': mobs(SAVANNA['creature'] + [('llama', 8, 4, 4)]),
    'Mesa': BADLANDS, 'Mesa Plateau': BADLANDS, 'Mesa Plateau F': BADLANDS, 'Mesa Plateau M': BADLANDS,
    'Mesa Plateau F M': BADLANDS, 'Mesa (Bryce)': BADLANDS,
    'Hell': mobs([('strider', 60, 1, 2)], [('ghast', 50, 4, 4), ('zombified_piglin', 100, 4, 4), ('magma_cube', 2, 4, 4),
                                          ('enderman', 1, 4, 4), ('piglin', 15, 4, 4)], ambient=()),
    'Sky': mobs((), [('enderman', 10, 4, 4)], ambient=()), 'The Void': mobs((), (), ambient=()),
    'minecraft:ocean': ocean([('squid', 1, 1, 4), ('dolphin', 1, 1, 2)], COD(10)),
    'minecraft:deep_ocean': ocean([('squid', 1, 1, 4), ('dolphin', 1, 1, 2)], COD(10)),
    'minecraft:cold_ocean': COLD, 'minecraft:deep_cold_ocean': COLD, 'minecraft:frozen_ocean': FROZEN,
    'minecraft:deep_frozen_ocean': FROZEN, 'minecraft:warm_ocean': WARM,
    'minecraft:deep_warm_ocean': ocean([('squid', 5, 1, 4), ('dolphin', 2, 1, 2)], TROPICAL),
    'minecraft:lukewarm_ocean': ocean([('squid', 10, 1, 2), ('dolphin', 2, 1, 2)], COD(15) + [('pufferfish', 5, 1, 3)] + TROPICAL),
    'minecraft:deep_lukewarm_ocean': ocean([('squid', 8, 1, 4), ('dolphin', 2, 1, 2)], COD(8) + [('pufferfish', 5, 1, 3)] + TROPICAL),
}
SPAWN_KEYS = (('monster', 'SpawnMonsters'), ('creature', 'SpawnCreatures'), ('water', 'SpawnWaterCreatures'),
              ('ambient', 'SpawnAmbientCreatures'), ('water_ambient', 'SpawnWaterAmbientCreatures'))


def mob_lists(biomes, name, seen=()):
    s = biomes[name][0]
    own = {k: P.own_mobs(s.get(key.lower())) for k, key in SPAWN_KEYS}
    p = s.get('inheritmobsbiomename', '')
    if not p:
        return own
    if p in biomes and p != name and p not in seen:
        parent = mob_lists(biomes, p, seen + (name,))
    elif p in MOBS_116:
        parent = MOBS_116[p]
    else:
        note('mobs', f'{name}: InheritMobsBiomeName "{p}" names no biome')
        return own
    return {k: P.merge(own[k], parent[k]) for k in own}


# --------------------------------------------------------------------------- biomes

COPIED = ('SkyColor', 'WaterColor', 'GrassColor', 'GrassColorModifier', 'FoliageColor', 'FogColor', 'FogDensity', 'WaterFogColor',
          'MoodSound', 'MoodSoundDelay', 'MoodSearchRange', 'MoodOffset')
STRUCTURES = ('StrongholdsEnabled', 'WoodlandMansionsEnabled', 'OceanMonumentsEnabled', 'NetherFortressesEnabled', 'VillageType',
              'MineshaftType', 'RareBuildingType', 'BuriedTreasureEnabled', 'ShipWreckEnabled', 'ShipWreckBeachedEnabled',
              'PillagerOutpostEnabled', 'BastionRemnantEnabled', 'NetherFossilEnabled', 'EndCityEnabled', 'RuinedPortalType',
              'OceanRuinsType')


def repair_water(biomes, files, borders):
    """Water ends in a standing wall where a neighbour with a lower level has no ground."""
    biomes['ForestHills'][0].update(useworldwaterlevel='true', waterlevelmax='63')
    lake, _, _ = biomes['Mountain Lake']
    lake.update(biomeheight='-0.6', biomevolatility='0.15', waterlevelmax='108')
    mountains, functions, invalid = biomes['Mountains']
    rim = {**mountains, **{k: lake[k] for k in lake if k.startswith('volatility') or k in ('smoothradius', 'waterlevelmax')}}
    # The rim has the level of the lake: where the shore is low, the lake goes on into it and ends at its slope.
    rim.update(biomeheight='0.9', biomevolatility='0.15', biomeisborder='Mountain Lake', biomesizewhenborder='9', isleinbiome='',
               biomerarity='100', biomecolor='#4B7061')
    biomes['Mountain Lake Rim'] = rim, functions, invalid
    files['Mountain Lake Rim'] = os.path.join(os.path.dirname(files['Mountain Lake']), 'Mountain Lake Rim.bc')
    borders.add('Mountain Lake Rim')


def main():
    files = {}
    for root, _, fs in os.walk(os.path.join(SRC, 'WorldBiomes')):
        for f in fs:
            files[f[:-3]] = os.path.join(root, f)
    biomes = {n: P.read_config(p) for n, p in sorted(files.items())}
    out = os.path.join(OUT, 'DimensionPresets', FOLDER)
    objects = os.path.join(SRC, 'WorldObjects')
    world, wfuncs, _ = P.read_config(os.path.join(SRC, 'WorldConfig.ini'))
    res = P.Resources(Reader, P.object_names(objects), ores_disabled=world['disableoregen'] == 'true')

    isles, borders = ({x.strip() for x in world[k].split(',')} for k in ('islebiomes', 'borderbiomes'))
    repair_water(biomes, files, borders)

    def names(owner, value):
        have = []
        for n in (x.strip() for x in (value or '').split(',')):
            if n in biomes and n not in have:
                have.append(n)
            elif n and n not in biomes:
                note('biome-names', f'{owner}: "{n}" is not a biome of this preset (1.16 ignored it)')
        return ', '.join(have)

    for name, (s, funcs, invalid) in biomes.items():
        o = []
        put = lambda k, v: o.append(f'{k}: {v}')
        put('ConfigVersion', 3)
        put('BiomeType', 'OVERWORLD')
        tags = [t.strip() for t in s['biomedicttags'].split(',') if t.strip()]
        put('BiomeTags', ', '.join(OrderedDict.fromkeys(tags)))
        put('BiomeSize', s['biomesize'])
        put('BiomeRarity', s['biomerarity'])
        put('BiomeMapColor', P.colour(s['biomecolor']))
        put('RiverBiome', names(name, s['riverbiome']))
        for key, listed, what in (('isleinbiome', isles, 'IsleBiomes'), ('biomeisborder', borders, 'BorderBiomes')):
            if names(name, s[key]) and name not in listed:
                note('isles-borders', f'{name}: not in {what} of the world, so 1.16 never placed it in {names(name, s[key])}')
        # 26.4 does not look at the IsleBiomes and BorderBiomes lists of the world; 1.16 placed only biomes listed there.
        put('IsleInBiomes', names(name, s['isleinbiome']) if name in isles else '')
        put('BiomeSizeWhenIsle', s['biomesizewhenisle'])
        put('BiomeRarityWhenIsle', s['biomeraritywhenisle'])
        put('BorderInBiomes', names(name, s['biomeisborder']) if name in borders else '')
        put('OnlyBorderNear', names(name, s['onlybordernear']))
        put('NotBorderNear', names(name, s['notbordernear']))
        put('BiomeSizeWhenBorder', s['biomesizewhenborder'])
        P.terrain_biome(s, put)
        for k in ('StoneBlock', 'SurfaceBlock', 'GroundBlock', 'UnderWaterSurfaceBlock'):
            put(k, Reader.block(s[k.lower()]))
        put('SurfaceAndGroundControl', s['surfaceandgroundcontrol'])
        put('ReplacedBlocks', replaced_blocks(name, s['replacedblocks']))
        put('UseWorldWaterLevel', s['useworldwaterlevel'])
        put('WaterLevelMax', s['waterlevelmax'])
        put('WaterLevelMin', P.WORLD_BOTTOM)
        for k in ('WaterBlock', 'IceBlock', 'PackedIceBlock', 'SnowBlock', 'CooledLavaBlock'):
            put(k, Reader.block(s[k.lower()]))
        temperature = P.snow_temperature(name, s['biometemperature'])
        put('BiomeTemperature', temperature)
        put('UseFrozenOceanTemperature', s['usefrozenoceantemperature'])
        put('BiomeWetness', s['biomewetness'])
        for k in COPIED:
            v = s[k.lower()]
            if temperature != s['biometemperature'] and k in ('GrassColor', 'FoliageColor') and v.upper() == '#FFFFFF':
                # 26.4 looks white up in the colormap at the biome's temperature, so the colour is written out.
                v = f'#{colormap(k[:-5].lower(), float(s["biometemperature"]), float(s["biomewetness"])):06X}'
            put(k, P.colour(v) if v.startswith('#') else v)
        for line in invalid:
            note('dropped-lines', f'{name}: {line} -- flagged INVALID by OTG 1.16')
        o += res.convert(name, funcs) + P.snow(world)
        for k in STRUCTURES:
            put(k, s[k.lower()])
        lists = mob_lists(biomes, name)
        for k, key in SPAWN_KEYS:
            put(key, P.mob_json(lists[k]))
        P.save(os.path.join(out, 'Biomes', os.path.relpath(files[name], os.path.join(SRC, 'WorldBiomes'))), o)

    write_world(out, world, wfuncs, names)
    P.convert_objects(objects, os.path.join(out, 'Objects'))
    P.world_preset(os.path.join(OUT, 'WorldPresets', FOLDER + '.yaml'), FOLDER, world['description'], FOLDER)
    if len(sys.argv) > 3:
        P.write_changes(sys.argv[3])


WORLD_COPIED = ('BiomeMode', 'GenerationDepth', 'BiomeRarityScale', 'OldGroupRarity', 'LandRarity', 'LandSize', 'LandFuzzy',
                'ForceLandAtSpawn', 'OceanBiomeSize', 'DefaultOceanBiome', 'DefaultWarmOceanBiome', 'DefaultLukewarmOceanBiome',
                'DefaultColdOceanBiome', 'DefaultFrozenOceanBiome', 'FrozenOcean', 'OceanFreezingTemperature', 'RiversEnabled',
                'RandomRivers', 'RiverRarity', 'RiverSize')
WORLD_COPIED_2 = ('RemoveSurfaceStone', 'BedrockBlock', 'DisableBedrock', 'CeilingBedrock', 'FlatBedrock', 'WaterLevelMax',
                  'WaterBlock', 'IceBlock', 'CooledLavaBlock', 'BetterSnowFall', 'DisableOreGen', 'VillagesEnabled',
                  'MineshaftsEnabled', 'StrongholdsEnabled', 'RareBuildingsEnabled', 'WoodlandsMansionsEnabled',
                  'OceanMonumentsEnabled', 'NetherFortressesEnabled') + P.STRUCTURES_AFTER_112 + (
                  'CustomStructureType', 'UseOldBO3StructureRarity', 'MaximumCustomStructureRadius', 'DecorationBoundsCheck')
WORLD_COPIED_3 = ('PortalBlocks', 'PortalColor', 'PortalMob', 'PortalIgnitionSource', 'HasSkylight', 'HasCeiling', 'UltraWarm',
                  'Natural', 'CoordinateScale', 'PiglinSafe', 'BedWorks', 'RespawnAnchorWorks', 'HasRaids', 'InfiniBurn',
                  'EffectsLocation', 'AmbientLight', 'OverrideGameRules')


def write_world(out, s, funcs, names):
    o = []
    put = lambda k, v: o.append(f'{k}: {v}')
    put('ConfigVersion', 3)
    put('SettingsMode', s['settingsmode'])
    put('DisplayName', FOLDER)
    put('RegistryName', 'brave_new_world')
    put('Author', s['author'])
    put('Description', s['description'])
    put('MajorVersion', 0)
    put('MinorVersion', 3)
    put('SelectableInWorldCreation', 'false')
    put('WorldFog', P.colour(s['worldfog']))
    for k in WORLD_COPIED:
        put(k, s[k.lower()])
    put('OldLandRarity', 'true')
    for fn, a, _ in funcs:
        if fn == 'BiomeGroup':
            o.append(f'BiomeGroup({a[0]}, {a[1]}, {a[2]}, {names("WorldConfig.ini", ",".join(a[3:]))})')
    for k in ('IsleBiomes', 'BorderBiomes'):
        put(k, names('WorldConfig.ini', s[k.lower()]))
    # OTG 1.16 had no such setting and always counted the corners.
    put('ImprovedBiomeBorders', 'true')
    P.terrain_formula(s, put)
    for k in WORLD_COPIED_2:
        put(k, s[k.lower()])
    put('WaterLevelMin', P.WORLD_BOTTOM)
    P.cave_settings(s, put, lava=int(s['carverlavablockheight']) - P.DOWN)
    for k in WORLD_COPIED_3:
        put(k, s[k.lower()])
    put('MinY', P.WORLD_BOTTOM)
    put('Height', 384)
    put('LogicalHeight', 384)
    P.save(os.path.join(out, 'DimensionPresetConfig.ini'), o)


main()
