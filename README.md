# HoennB2: source code of Pokémon Sapphire, Ruby and Emerald NDS

This is the source code behind **[Pokémon Sapphire, Ruby and Emerald NDS](https://github.com/logdog2325/pokemon-ruby-sapphire-nds)**. Those games remake Hoenn inside Pokémon Black 2's engine, with Black 2's 3D overworld, Gen 5 battles and the Hoenn story. To *play*, download a patch from that page instead; this repository is for people who want to learn from the tools or reuse them in their own projects.

Everything here is a set of Python tools (plus a little C and Java) that read the Gen 3 games' data and **patch your own Black 2 dump**. No ROMs, game dumps or built games are included, and none are downloaded.

## What's inside

| Folder | What it is |
|---|---|
| `converter/` | Reads the Gen 3 maps, scripts, trainers, wild Pokémon and text from the [pret](https://github.com/pret) decompilations and writes the project's data files. |
| `b2tools/` | The builder. It makes the 3D overworld, buildings, caves and rooms (`world.py`, `models_*.py`, `terrain/`), packs the Black 2 file formats (`narc.py`, `nsbtx.py`, `sdat.py`, ...) and patches the ROM (`build_rom.py`, `patches/`). Also the automatic checkers (`*_check.py`) and the DeSmuME test harness (`emu.py`, `playtest/`). |
| `src/` | Hand-written content: field scripts (Black 2's script language), text, trainers, wild tables, sprites, 3D objects. |
| `data/` | Generated and hand-tuned data (maps, zones, music, sprites, Emerald's overlays). |
| `notes/` | Research and design notes: Black 2's map, terrain and script formats, how each system was ported, and what was learned along the way. Start with `notes/GEN5_MAPS.md`, `notes/WORLD.md`, `notes/TOOLCHAIN.md` and `notes/TESTING.md`. |
| `viewer/` | Small HTML previews of the map plans. |

Some topics others may find useful: putting a Gen 3 region onto Gen 5's map matrix and 3D terrain, Gen 5 field scripts, adding a type (Fairy) to Black 2, porting GBA songs to the DS sound format, making a Black 2 hack run on flashcarts and 3DS loaders (`b2tools/patches/antipiracy.py`: loaders only switch off Black 2's anti-piracy for the original game), checks for things real hardware rejects but DeSmuME allows (`b2tools/anim_tex_check.py`), an Omega Ruby / Alpha Sapphire-style DexNav on Black 2's touch screen (its art and per-area map snapshots in `b2tools/dexnav_art.py` and `b2tools/dexnav_snapshots.py`, its hardware budgets in `b2tools/dexnav_check.py`), and post-game wild tables that let each version complete its Pokédex alone (`converter/gen_postgame_encounters.py`, `b2tools/patches/postgame_encounters.py`).

## Building

This was built and tested only on macOS (Apple Silicon). The scripts expect the checkout at `~/Documents/GitHub/HoennB2`.

You need:
- **Your own dumps** in `roms/`: Pokémon Black 2 (USA/Europe, game code IREO) as `black2_original.nds`, Pokémon Sapphire (Rev 1) as `sapphire_rev1_original.gba`, and Pokémon Emerald as `emerald_original.gba` for the Emerald version.
- **The decompilations** in `external/`: [pokeruby](https://github.com/pret/pokeruby), [pokeemerald](https://github.com/pret/pokeemerald) and [pokebw2](https://github.com/fuddlesworth/pokebw2) (its symbol files).
- **Tools** in `tools/`: [CTRMap-CE](https://github.com/ds-pokemon-hacking/CTRMap-CE) (`CTRMap.jar`) and its CTRMapV plugin, used to write 3D models.
- Java 21, Python 3 with NumPy and Pillow, LLVM/clang for the C patches, and GNU sed. `env.sh` shows how they are put on `PATH`. py-desmume is only needed for the tests.

Then:

```sh
source env.sh
zsh b2tools/rebuild_slice.sh                          # Sapphire  -> work/rom/hoenn.nds
HOENN_VERSION=ruby zsh b2tools/rebuild_slice.sh       # Ruby      -> work/rom_ruby/hoenn.nds
HOENN_VERSION=emerald zsh b2tools/rebuild_slice.sh    # Emerald   -> work/rom_emerald/hoenn.nds
```

A full build takes about 10 to 15 minutes per version and runs the automatic checkers at the end. `b2tools/bps.py make` turns a built game into a patch.

Since v19.0 and Emerald v2.0, the games' code is built from the pokebw2 decompilation. HoennB2's own changes to that code (PokéNav, Contests, Secret Bases, Following Pokémon, the DexNav, the post-game wild tables and more) aren't in this repository, so this snapshot can't rebuild those releases on its own.

## License

The code (Python, shell, C, Java and the field scripts) is under the **MIT License** (see `LICENSE`): you can reuse it in your own projects, as long as the copyright and license notice stay with it. A credit link back here is appreciated.

The MIT License does **not** cover game content: the Pokémon games' text, maps, graphics, music and data remain the property of Nintendo, Game Freak, Creatures and The Pokémon Company. The community sprites stay under each artist's own terms (below). The artists' original sheets are not included; get them from the artists, with credit.

## Credits

- **Game Freak, Nintendo, Creatures and The Pokémon Company:** Pokémon Ruby, Sapphire, Emerald and Black 2.
- **[pret](https://github.com/pret):** the pokeruby and pokeemerald decompilations.
- **[pokebw2](https://github.com/fuddlesworth/pokebw2):** the Pokémon Black 2 / White 2 decompilation.
- **Pokémon Omega Ruby and Alpha Sapphire:** the 3D Kyogre, Groudon and Rayquaza (title screens, Emerald's Sootopolis scene), converted for the DS from your own dump at build time (nothing of it is in this repository). **Pokémon Ultra Moon:** the Mega Evolution effect.

Community sprites (the NEW sprite set), used with credit:
- **crueldude100:** Brendan's battle sprites (front and back), Emerald outfit, and their recolour to the Ruby/Sapphire outfit made for this hack.
- **Luckygirl88:** May's battle sprites (front and back), Emerald outfit, and their recolour to the Ruby/Sapphire outfit made for this hack.
- **hyo-oppa:** Brendan (overworld) and Wally (battle front).
- **Kymotonian** and **Klein Studio:** Wally (overworld).
- **Wolfang62:** Professor Birch (overworld).
- **DiegoWT:** May and Archie (overworld; originally commissioned by Zailens and Kyledove); Shelly, the Pokémon Center nurse, the Cycling Triathletes, Aroma Lady, Rich Boy, Pokémon Ranger, Devon staff and the cook (overworld).
- **joojishibuki:** Maxie's battle sprite.
- **Kimmylube** and **AzureAquarian:** Team Aqua and Team Magma grunts.
- **PurpleZaffre:** most trainer overworlds (Youngster, Twins, School Kids, Picnicker, Camper, Swimmers, Tubers, Ace Trainers, Beauty, Lady, Parasol Lady, Bird Keeper, Battle Girl, Psychics, Ninja Boy, Bug Catcher, Bug Maniac, Poké Maniac, Collector, Pokémon Breeders, Gentleman, Black Belt, Triathletes, Fisherman, Hiker, Sailor), the scientists, the Mart clerk, Mom, Gabby, Ty and Maxie.
- **izzyvicious:** Drake, Phoebe, Sidney, Courtney and the Frontier Brains (overworld).
- **brawlzilla:** Dragon Tamer, Kindler and the Experts (overworld).
- **pokelustcompany:** Hex Maniac (overworld).
- **ASalman:** 29 trainer battle sprites, made for HoennB2 (Youngster, Aroma Lady, Tubers, Ninja Boy, Gabby and Ty, Ruin Maniac, Picnicker, Fisherman, Poké Maniac, Collector, Rich Boy, Lady, Ace Trainers, Bug Maniac, Kindler, Battle Girl, Parasol Lady, Young Couple, Experts, Camper, Sailor, Dragon Tamer, Bird Keeper, Bug Catcher, Guitarist, Hex Maniac).
- Shared on our Discord, artists still to be named: Lass and Poké Fans, and recolours of some sheets above.

`src/sprites/community/incoming/CREDITS.md` lists where each sheet came from and its terms.

Mega sprites and icons (the set Boundless Black 2 uses), used with credit: the Smogon X/Y and Sun/Moon Sprite Project contributors; the Animated Pokémon Sprites pack (Lucidious89, Caruban, Regis, Rod, kayzering; built on Golisopod User's Generation 8 Pack and Luka S.J.'s Elite Battle: DX) and the "Sprites Animados" contributors; icons by Alaguesia, harveydentmd, Marin, MapleBranchWing, Larry Turbo, leParagon, magnusbanette, StarrWolf, LuigiTKO, ezerart, JordanosArt, the DS Styled Gen 7+ Repository contributors, the Pokémon Shattered Light Team, Golisopod User, UberDunsparce and Caruban; item icons by BluRosie, the hg-engine contributors and msikma (PokeSprite). Thanks to magickappy's Boundless Black 2 for showing that Mega Evolution works on Black 2 (none of its code is used).

Tools: **ds-decomp (dsd)** by AetiasHax, **CTRMap / CTRMapV** by HelloOO7, **apicula** by scurest, **DeSmuME**, **py-desmume** and **melonDS**, **Python, NumPy and Pillow**.

AI (Claude by Anthropic) was used to help code this project.

This is a non-commercial fan project. It is not affiliated with or endorsed by Nintendo, Game Freak, Creatures or The Pokémon Company. Please support the official games.
