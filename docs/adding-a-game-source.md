# Want to add a new game source?

Practical guide to adding new games to the dataset (`Data/TamperMonkeyRetroachievements.json`), whether it's a console that didn't exist yet or an archive.org repository/item with titles we're missing for a console we already have. Based on the real process used to add Nintendo DSi (5 games) and Wii/WiiWare (25 games) in 2026-11.

## Golden rule

**Never add an entry by name alone.** The dataset maps `exact hash -> download URL`. RA often has several valid revisions/hashes per game (regions, versions, patches), so "the file has the same name as the game on RA" does not prove that *this specific* dump has the hash RA expects. If the hash doesn't match, the user downloads the file but doesn't get achievements out of it — worse than not having it at all. Always hash and confirm against the API before adding.

## Step 0: get RAHasher

It's rcheevos's official hasher — don't reimplement the algorithm by hand, it varies per console and is easy to get wrong (see the `PC Engine` note in `src/core/source_resync.py::_ra_hash`, which only covers the simple cartridge rule).

```bash
curl -L -o RAHasher.zip https://github.com/RetroAchievements/RALibretro/releases/latest/download/RAHasher-x64-Windows-1.8.4.zip
```
(adjust the version/platform; Linux/macOS are also in those releases). Verify it works:
```bash
RAHasher.exe
# Usage: RAHasher [-v] [-s systempath] systemid filepath
```

## Step 1: identify candidates

You need:
- The **console name** and its **console ID** on RA: `RetroAchievementsClient(api_key).get_console_ids()` (see `src/core/retroachievements_api.py`). E.g.: Nintendo DSi = 78, Wii = 19.
- The **archive.org repository/item** with the files. It can be:
  - An item with loose files (e.g. `archive.org/download/RetroAchievementsWii`).
  - An item with a single `.zip` containing a `.zip`/ROM per game (e.g. the October 2025 DSi item) — archive.org exposes each internal file via `/download/<item>/<outer>.zip/<outer without extension>%2F<internal>` (confirm this with a `curl -I` before assuming it exists).

If you already have games from that console in the dataset, compare names against what's already there (normalizing case/parentheses/word order) to avoid re-processing what's already in.

## Step 2: hash and verify against RA

For each candidate:
1. Download it.
2. `RAHasher.exe <console_id> "file.ext"` -> gives you the RA-style MD5.
3. Fetch the real hashes for that console: `client.get_game_list(console_id, with_hashes=True)` — each game comes with its `Hashes: [...]`.
4. Compare (uppercase, with `.upper()`). If it matches a real GameID: **confirmed, it can be added**. If it doesn't match but the title does exist on RA: it's a different revision/dump, **don't add it** — it would silently break.

```python
from dotenv import load_dotenv

load_dotenv(".env")
from src.core.retroachievements_api import RetroAchievementsClient
import os

c = RetroAchievementsClient(os.getenv("API_KEY"))
games = c.get_game_list(CONSOLE_ID, with_hashes=True)
ra_hashes = {h.upper(): g for g in games for h in (g.get("Hashes") or [])}
# ra_hashes.get(my_hash.upper()) -> {"ID": ..., "Title": ...} or None
```

Discard without guilt anything that doesn't match: standalone DLC (not games with their own achievements on RA), unofficial patches/translations, revisions archive.org has but RA doesn't recognize.

## Step 3: add to the dataset

`Data/TamperMonkeyRetroachievements.json` format: `{ "<GameID>": [ { "<UPPERCASE_HASH>": "<rom_path>" } ] }`. The `rom_path` is free-form (it's not a URL yet), but follow the convention: `"<Console>/<Game folder>/<original filename>"`. The root folder (`<Console>`) is what `get_console_from_rom_path` (`src/core/rom_info.py`) uses to group/display the console — if it's a new name, make sure it works well (the fallback capitalizes space-separated words; a single squashed word like `wiiware` needs an explicit alias in `rom_info.py`'s `aliases` dict, same as we added `'wiiware': 'WiiWare'`).

Don't write by hand above 2-3 entries — a small script that builds the dict and does `json.dump(..., ensure_ascii=False, indent=2)` while preserving the rest of the file avoids reformatting the whole JSON (check `git diff --stat` afterward: if it says "thousands of lines changed" instead of a few dozen, something over-reformatted it).

## Step 4: URLGenerator (`src/factories/url_factory.py`)

If the new root folder doesn't match any existing `can_handle()`, it falls through to `DefaultURLGenerator` (the old `retroachievements_collection_v5` collection) and the link will be broken. Add a new generator **before** `DefaultURLGenerator` in `URLGeneratorFactory._generators`. Three patterns depending on the source:

- **Replacing a dead/restricted source for a console that already has hashes in the dataset** (the common case — `v5`, SNES's old collection, etc. are `access-restricted-item`): don't hand-build URLs. Run `python scripts/sync_source.py --console "<Console>" --item <item1> [item2 ...]` (`SourceResync`) — it downloads each candidate, hashes it RA-style, and matches against hashes already in `Data/TamperMonkeyRetroachievements.json`, writing `Data/<label>_source_override.json` as `{rom_path: {"url": ..., "torrent": ...}}`. You can pass **several items in one run** (or run it again later with a different item) — it merges with whatever's already in the override file, it never drops a match a prior source already confirmed. Then add a generator subclassing `_OverrideBackedURLGenerator` with just `BASE_URL` (the old fallback) and `OVERRIDE_FILE`; `can_handle` defaults to comparing the root folder against `CONSOLE_ROOT`, override it for anything fancier (see `SNESURLGenerator`, `SegaURLGenerator`). No `generate_url`/`generate_torrent_url` to write — the base class resolves both straight from the override entry, regardless of which item or archive structure (flat file, nested zip, `.7z`) produced it.
- **Item with loose files, same name as the `rom_path`, brand-new console with nothing in the dataset yet** (e.g. `WiiURLGenerator`): `can_handle` checks the root folder, `generate_url` builds `BASE_URL + filename`.
- **A handful of specific games / item with an odd structure (nested zip, etc.)** (e.g. `DSiOctober2025URLGenerator`): a `rom_path -> real name` dict with exact matching. Doesn't contaminate existing generators or require new parsing logic.

Add an `assert` to the smoke check (`if __name__ == "__main__":` at the end of the file) with at least one case from the new source, and run:
```bash
python -m src.factories.url_factory
python -m src.core.rom_info
```

`api/index.py` imports `URLGeneratorFactory` directly (`from src.factories.url_factory import URLGeneratorFactory`) — **no need to duplicate anything there** (if you ever see that it does, it's because someone broke that consolidation, not a new rule to follow).

### Torrent mirror (optional)

Using `sync_source.py`/`_OverrideBackedURLGenerator` (first pattern above)? Nothing to do — `SourceResync` already stores the item's torrent URL alongside each match in the override file.

Writing a generator by hand (the other two patterns)? archive.org auto-generates a `<item>_archive.torrent` for most items, but several of the existing collections (`v5`, NES, PSP, PS1, Arcade) are `access-restricted-item` — blocked for everyone, logged in or not, torrent included. Check before assuming the new item has one:

```bash
curl -s "https://archive.org/metadata/<item>" | python -c "
import json, sys
d = json.load(sys.stdin)
print('restricted:', d.get('metadata', {}).get('access-restricted-item'))
print('torrent files:', [f['name'] for f in d.get('files', []) if f['name'].endswith('.torrent')])
"
```

If `restricted` is falsy and a `_archive.torrent` is listed, override `generate_torrent_url()` in the new generator (see `WiiURLGenerator` for the simple case, `PS2URLGenerator` for one that picks between several items) using the `_item_torrent_url(item)` helper. If it's restricted or has no torrent, leave the default (`None`) — don't add anything.

## Step 5: images and achievements (metadata)

The cover art/achievements shown on `/` come from `Data/retroachievements_metadata.json`, generated by `scripts/sync_games_metadata.py` — **it doesn't update itself**, you have to run it after touching the dataset:

```bash
python scripts/sync_games_metadata.py
```

It matches by normalized console name against RA's real `Name`. If your new console doesn't match on its own (e.g. `WiiWare` vs `Wii` on RA — they're not the same string even normalized), add it to `MANUAL_CONSOLE_ALIASES` in `src/core/games_metadata_sync.py`:
```python
MANUAL_CONSOLE_ALIASES = {
    ...
    "WiiWare": "Wii",  # RA has no separate console for WiiWare
}
```
Without this, the games make it into the dataset but show up with no cover art and no achievement count (exactly the bug that motivated this guide).

## Step 6: end-to-end verification

Don't assume anything works without testing it end to end:
```python
from src.core.data_manager import RetroAchievementsDataManager
from src.factories.url_factory import URLGeneratorFactory
import requests

dm = RetroAchievementsDataManager()
dm.reload_data()
rom_path = dm.find_hash("THE_HASH_IN_UPPERCASE")
url = URLGeneratorFactory.generate_url(rom_path)
assert requests.head(url, allow_redirects=True, timeout=20).status_code == 200
```
And run the existing smoke checks to confirm you didn't break anything: `python -m src.core.rom_info`, `python -m src.core.source_resync`, `python -m src.core.link_checker`, `python -m src.factories.url_factory`.

## One console, several sources (e.g. Nintendo DSi)

It's normal to end up with more than one repository for the same console over time (the old `v5` collection, a new item covering gaps, etc.). There's no need to unify them:

- If the new games **don't overlap** with what you already have (different GameID), just add their hashes to the dataset with their own `rom_path` and, if the URL doesn't follow an existing generator's pattern, add a new one (Step 4). The old games keep resolving with their usual generator — untouched.
- If there **is overlap** (same game, same/better living source), then a resync like `scripts/sync_source.py` (see that script) makes sense — it replaces the source URL without touching the hash.
- If two sources for the *same nominal console* end up being conceptually different things (e.g. Wii discs vs WiiWare downloadable), split them into different roots (`Wii` vs `WiiWare`) instead of forcing them to coexist under the same name — that way each one can have its own `URLGenerator` and there's no ambiguity in `get_console_from_rom_path`.
