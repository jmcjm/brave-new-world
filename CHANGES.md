# Brave New World for OpenTerrainGenerator 26.4

The preset of aswheaton, converted for OpenTerrainGenerator 0.8 on Minecraft 26.4.1. It was written for OTG 1.12.2 and
updated by its author to OTG 1.16.5 in September 2021 (commit `89faf20`). This port starts from the author's last
release, the tag `v0.1.1-beta` of October 2021, which is one commit newer than the `master` branch and turns ore
generation on.

It is a port, not a new version: no new underground biomes, structures, plants, mobs or ore kinds, and one new biome, the
rim of the mountain lakes (see "Water levels").

World type: **Brave New World**. Preset folder: `Brave New World`. Id of its biomes: `brave_new_world`.

Install: copy `DimensionPresets` and `WorldPresets` into `config/OpenTerrainGenerator`.

**Needs OTG 0.8.** The preset leaves the snow to `BetterSnowFall: true`, which lays a single layer in OTG 0.7 and nothing on
grass or stone in OTG 0.6.

## What changes the look

- **Depth.** The world reaches from Y -64 to 319. Below Y 0 it is deepslate. Every `Ore`, `Liquid`, `SmallLake`,
  `UnderGroundLake` and `Dungeon` line that reached the old bottom continues to the new one with the same number of
  attempts per layer.
- **Ores** are those of the original: coal, iron, gold, redstone, lapis, diamond and, in the mountains, emerald, plus the
  ore in its rocks (`we-CoalRock`, `we-IronRock` and so on). Below Y 0 they are deepslate ores. Copper and the large
  ore veins of new Minecraft stay out.
- **Caves** are OTG's own caves as before, not the noise caves of new Minecraft. They continue to Y -56 with the same
  number of cave starts per layer (`CaveRarity` 7 -> 13), thickest at the bottom. The lava level moved from Y 10 to
  Y -54.
- **Isles and borders.** 1.16 placed an isle or border biome only if the lists `IsleBiomes` and `BorderBiomes` of the
  world named it. 26.4 does not look at these lists, so `IsleInBiomes` and `BorderInBiomes` are empty for the 16 biomes
  where 1.16 placed nothing.
- **Borders** also grow at the corners of a biome (`ImprovedBiomeBorders: true`). OTG 1.16 had no such setting and always did that.
- **Water levels.** In the original the water of `ForestHills` (Y 79) and `Mountain Lake` (Y 111) ended in standing
  walls, up to 16 blocks high, wherever a river or a lower neighbour cut into it. Since version 0.3:
  - `ForestHills` has the water level of the world, 63. The lakes in its hollows are now forest.
  - `Mountain Lake` lies deeper, has the level 108 and a wooded rim, the new biome `Mountain Lake Rim`, that holds its
    water. It is the only biome that the original does not have.
- **Snow** is that of the original, `BetterSnowFall: true`: the colder, the deeper, up to 8 layers. Air now cools more slowly with height, so
  the snow gets deeper more slowly on the way up, and `BiomeTemperature` of the mountain biomes is lower and their snow
  line stays where it was (for example Y 124 in `Mountains`). Their grass colour is written out and did not change.
- **Trees.** Leaves that are more than 6 blocks from a log, or that 1.12 marked as not decaying, are persistent.
  Otherwise the big trees would lose them within minutes.
- **Mobs** are the spawn lists of 1.16.5, written out.

## Translated

- `otg:stone`, `otg:dirt` and `otg:stained_clay` were block tags of OTG 1.16. 26.4 does not have them, so the blocks are
  written out.
- `minecraft:grass` (the plant) is now `minecraft:short_grass`.
- `Cornflower` in `Mountain Meadow` is `minecraft:cornflower`. OTG 1.16 read a plant name that it did not know as the
  id of a block.
- Volatility, fracture and average height have the scale of `ConfigVersion: 3`; the terrain formula is that of 1.16.
- Objects have 26.4.1 blocks. The numbers of the BO2 trees were read with their meaning in 1.12.

## Left out

- `CustomObject(UseWorld)` in 61 biomes and `Fossil(1.156)` in 5: OTG 1.16 placed nothing for them either.
- 61 blocks `233.8` in the tree `hugebirch2`. That number belonged to a mod of an older Minecraft; read as 1.12 it
  would hang red shulker boxes in the tree.

## Converting again

    git worktree add ../bnw-1.16 v0.1.1-beta
    python3 scripts/convert.py ../bnw-1.16 <output folder> <folder for the full lists of changes>

The third argument writes every single change, one line each.
