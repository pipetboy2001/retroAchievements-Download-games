"""
Factory para crear generadores de URL según la consola/plataforma.
"""

import json
from typing import Dict, Optional
from urllib.parse import quote

from ..core.interfaces import URLGenerator

_source_override_cache: Dict[str, dict] = {}


def _load_source_override(path: str) -> dict:
    """Carga (y cachea en memoria) un Data/<consola>_source_override.json
    generado por scripts/sync_source.py -- mapea rom_path -> {"url": ...,
    "torrent": ...}, ya resuelto (de uno o varios items candidatos, ver
    SourceResync). Si no existe todavía, devuelve {} (la consola sigue
    usando su BASE_URL de siempre, sin romper nada)."""
    if path not in _source_override_cache:
        try:
            with open(path, encoding="utf-8") as f:
                _source_override_cache[path] = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            _source_override_cache[path] = {}
    return _source_override_cache[path]


def _normalize_slashes(path: str) -> str:
    """Normaliza separadores a '/' y quita un '/' inicial si existe."""
    return path.replace("\\", "/").lstrip("/")


def _encode_rel_path(path: str) -> str:
    """Codifica el path relativo preservando '/'.

    - Espacios, paréntesis y otros caracteres especiales se codifican.
    - No codifica '/', '-', '_', '.' para URLs más limpias.
    """
    return quote(path, safe="/-_.")


def _item_torrent_url(item: str) -> str:
    """URL del .torrent que archive.org genera automaticamente por item."""
    return f"https://archive.org/download/{item}/{item}_archive.torrent"


def _strip_first_segment_if_matches(path: str, segment: str) -> str:
    """Si el path comienza con 'segment/', elimina ese primer segmento.

    Útil para evitar duplicar carpetas de consola cuando la BASE_URL ya
    incluye dicha carpeta (ej. 'PlayStation 2/').
    """
    norm = _normalize_slashes(path)
    seg_lower = segment.lower()
    if norm.lower().startswith(seg_lower + "/"):
        # Quitar exactamente el primer segmento (hasta el primer '/')
        return norm.split("/", 1)[1]
    return norm


class _OverrideBackedURLGenerator(URLGenerator):
    """Base para generadores cuyo reemplazo vive en un
    Data/<consola>_source_override.json: {rom_path: {"url": ..., "torrent":
    ...}}, generado por sync_source.py/SourceResync (o a mano siguiendo el
    mismo formato) matcheando por hash real contra RA. El valor ya es la
    URL final resuelta -- no importa si salio de un zip suelto, un .7z, un
    zip anidado, o de que item -- por eso una consola puede acumular
    entradas de varias fuentes distintas en el mismo archivo sin que este
    generador necesite saber de cual vino cada una. Lo que no tiene
    entrada en el override sigue cayendo en BASE_URL.

    Subclases definen BASE_URL y OVERRIDE_FILE; `can_handle` por defecto
    compara el primer segmento del rom_path contra CONSOLE_ROOT, pero se
    puede pisar para logica distinta (ver SNESURLGenerator, SegaURLGenerator)."""

    BASE_URL = ""
    OVERRIDE_FILE = ""
    CONSOLE_ROOT = ""

    def generate_url(self, rom_path: str) -> str:
        rel = _normalize_slashes(rom_path)
        entry = _load_source_override(self.OVERRIDE_FILE).get(rel)
        return entry["url"] if entry else self.BASE_URL + _encode_rel_path(rel)

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path).split("/", 1)[0] == self.CONSOLE_ROOT

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        rel = _normalize_slashes(rom_path)
        entry = _load_source_override(self.OVERRIDE_FILE).get(rel)
        return entry.get("torrent") if entry else None


class SNESURLGenerator(_OverrideBackedURLGenerator):
    """Generador de URLs para SNES/Super Famicom.

    La colección vieja de archive.org (BASE_URL) murió. Hay una de
    reemplazo, pero con nombres/estructura distintos --
    Data/snes_source_override.json (generado por sync_source.py,
    matcheando por hash real, no por nombre) mapea rom_path -> URL ya
    resuelta en esa colección nueva. Lo que todavía no tiene match sigue
    cayendo en el BASE_URL viejo (roto, pero es justo lo que queda
    listado en Data/snes_missing_sources.txt)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_SNES-Super_Famicom/"
    OVERRIDE_FILE = "Data/snes_source_override.json"

    def can_handle(self, rom_path: str) -> bool:
        return "SNES-Super Famicom" in rom_path


class NESURLGenerator(_OverrideBackedURLGenerator):
    """Generador de URLs para NES/Famicom. BASE_URL esta access-restricted-item
    -- rota para todos. Fuente: ver Data/nes_source_override.json (item
    'retroachievements-roms', carpetas 'nes'/'famicom' -- tienen los mismos
    juegos duplicados entre si, matcheados y deduplicados por hash)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_NES-Famicom/"
    OVERRIDE_FILE = "Data/nes_source_override.json"

    def can_handle(self, rom_path: str) -> bool:
        return "NES-Famicom" in rom_path


class PSPURLGenerator(URLGenerator):
    """Generador de URLs para PlayStation Portable."""

    BASE_URL = "https://dn720005.ca.archive.org/0/items/retroachievements_collection_PlayStation_Portable/PlayStation%20Portable/"

    def generate_url(self, rom_path: str) -> str:
        # La BASE_URL ya incluye 'PlayStation%20Portable/'
        rel = _strip_first_segment_if_matches(rom_path, "PlayStation Portable")
        return self.BASE_URL + _encode_rel_path(rel)

    def can_handle(self, rom_path: str) -> bool:
        return "PlayStation Portable" in rom_path


class PS1URLGenerator(URLGenerator):
    """Generador de URLs para PlayStation 1."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_PlayStation/PlayStation/"

    def generate_url(self, rom_path: str) -> str:
        # La BASE_URL ya incluye 'PlayStation/'
        rel = _strip_first_segment_if_matches(rom_path, "PlayStation")
        return self.BASE_URL + _encode_rel_path(rel)

    def can_handle(self, rom_path: str) -> bool:
        return "PlayStation" in rom_path and "PlayStation 2" not in rom_path and "PlayStation Portable" not in rom_path


class PS2URLGenerator(URLGenerator):
    """Generador de URLs para PlayStation 2."""

    BASE_URL_A_M = "https://archive.org/download/retroachievements_collection_PlayStation_2_A-M/PlayStation%202/"
    BASE_URL_N_Z = "https://archive.org/download/retroachievements_collection_PlayStation_2_N-Z/PlayStation%202/"

    def generate_url(self, rom_path: str) -> str:
        # Quitar prefijo 'PlayStation 2/' si está presente para evitar duplicados
        rel = _strip_first_segment_if_matches(rom_path, "PlayStation 2")
        # Decidir entre A-M o N-Z basado en el nombre del archivo (primer caracter)
        game_name = rel.split("/")[-1] if "/" in rel else rel
        base = self.BASE_URL_A_M if (game_name and game_name[0].upper() < "N") else self.BASE_URL_N_Z
        return base + _encode_rel_path(rel)

    def can_handle(self, rom_path: str) -> bool:
        return "PlayStation 2" in rom_path

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        rel = _strip_first_segment_if_matches(rom_path, "PlayStation 2")
        game_name = rel.split("/")[-1] if "/" in rel else rel
        item = (
            "retroachievements_collection_PlayStation_2_A-M"
            if (game_name and game_name[0].upper() < "N")
            else "retroachievements_collection_PlayStation_2_N-Z"
        )
        return _item_torrent_url(item)


class SegaURLGenerator(_OverrideBackedURLGenerator):
    """Generador de URLs para consolas Sega (Genesis, Mega Drive, Sega CD).

    BASE_URL (v5) esta access-restricted-item -- rota para todos. Hay un
    item publico con romhacks de Sonic ('all-sonic-rom-hack-megadrive-
    genesis-myrient.-7z', un .7z con las roms sueltas adentro, sin
    comprimir en zip) cuyos matches viven en
    Data/genesis_source_override.json (generado por sync_source.py,
    matcheando por hash real contra RA), junto con los del set No-Intro
    del item 'sega-mega-drive-genesis-20210106-213105' (un .rar que
    archive.org sí indexa: .../<set>.rar/ROMs%2F<juego>.zip, un .md por
    zip; matcheados por el MD5 que trae su propio .dat No-Intro). Entre
    las dos fuentes cubre 942 de los 1131 paths del catálogo; lo que no
    tiene match sigue cayendo en BASE_URL."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    OVERRIDE_FILE = "Data/genesis_source_override.json"

    def can_handle(self, rom_path: str) -> bool:
        return any(console in rom_path for console in ["Genesis-Mega Drive", "Sega CD"])


class ArcadeURLGenerator(_OverrideBackedURLGenerator):
    """Generador de URLs para Arcade.

    La colección vieja (fbnarcade-fullnonmerged, el set FBNeo full
    non-merged completo) quedó access-restricted-item: devuelve 401 para
    todos, logueado o no. El reemplazo vive en
    Data/arcade_source_override.json, apuntando al pack FBNeo del item
    'fbneo_202305' (un único fbneo.zip con una ROM .zip por juego adentro,
    plano: .../fbneo.zip/<set>.zip), más los items sueltos del Internet
    Archive 'arcade_<set>' (uno por juego, .../arcade_<set>/<set>.zip) para
    los sets que el pack FBNeo no trae. Entre las dos fuentes cubre 384 de
    los 605 sets del catálogo; el resto sigue cayendo en el BASE_URL viejo
    (roto, igual que antes de esto).

    El rom_path ya empieza con "arcade/", así que BASE_URL no lo repite
    (antes terminaba en ".../arcade/" y había que strippear el segmento).
    can_handle compara en minúscula porque los rom_path reales usan
    "arcade\\" (ej. "arcade\\sailormn.zip"), no "Arcade"."""

    BASE_URL = "https://archive.org/download/fbnarcade-fullnonmerged/"
    OVERRIDE_FILE = "Data/arcade_source_override.json"

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path).split("/", 1)[0].lower() == "arcade"


class WiiURLGenerator(URLGenerator):
    """Generador de URLs para WiiWare. Fuente: item de archive.org
    'RetroAchievementsWii' (archivos sueltos en la raiz del item, sin
    subcarpetas). Root propio ("WiiWare", no "Wii") para diferenciarlo de
    los juegos de disco (.rvz/.iso), que ahora cubre WiiDiscURLGenerator
    (mismo item, root "Wii") -- scripts/sync_wii.py matchea ambos por MD5 contra
    el .dat de RetroAchievements (UGA_RA_DATs), sin descargar ningun
    juego (mismo mecanismo que GameCube, ver dat_archive_sync.py)."""

    BASE_URL = "https://archive.org/download/RetroAchievementsWii/"

    def generate_url(self, rom_path: str) -> str:
        filename = _normalize_slashes(rom_path).split("/")[-1]
        return self.BASE_URL + _encode_rel_path(filename)

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path).split("/", 1)[0] == "WiiWare"

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url("RetroAchievementsWii")


class WiiDiscURLGenerator(URLGenerator):
    """Generador de URLs para discos de Wii (.rvz/.iso). Mismo item de
    archive.org que WiiURLGenerator (WiiWare), pero con su propio root
    ("Wii") para que la taxonomia local los liste como consolas
    separadas."""

    BASE_URL = "https://archive.org/download/RetroAchievementsWii/"

    def generate_url(self, rom_path: str) -> str:
        filename = _normalize_slashes(rom_path).split("/")[-1]
        return self.BASE_URL + _encode_rel_path(filename)

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path).split("/", 1)[0] == "Wii"

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url("RetroAchievementsWii")


class GameCubeURLGenerator(URLGenerator):
    """Generador de URLs para GameCube. Fuente: item de archive.org
    'RetroAchievementsGameCube' (archivos .rvz sueltos en la raiz del
    item, sin subcarpetas). A diferencia de Wii, estos SI estan
    verificados sin descargar: scripts/sync_gamecube.py matchea por MD5 del .rvz
    contra el .dat de RetroAchievements (UGA_RA_DATs), que trae md5 y
    ra_hash juntos por archivo."""

    BASE_URL = "https://archive.org/download/RetroAchievementsGameCube/"

    def generate_url(self, rom_path: str) -> str:
        filename = _normalize_slashes(rom_path).split("/")[-1]
        return self.BASE_URL + _encode_rel_path(filename)

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path).split("/", 1)[0] == "GameCube"

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url("RetroAchievementsGameCube")


class DSiOctober2025URLGenerator(URLGenerator):
    """5 juegos de Nintendo DSi que la coleccion v5 no tiene (RA no los
    reconocia todavia cuando se armo v5). Fuente: item de archive.org
    'retro-achievements-nintendo-dsi-october-25-2025', un unico .zip con un
    .zip por juego adentro. Hashes verificados con RAHasher contra
    GetGameList(78) antes de agregarlos -- el resto de Nintendo DSi sigue
    cayendo en DefaultURLGenerator, sin tocar.

    archive.org expone cada archivo interno via /download/<item>/<outer>.zip/
    <outer sin extension>%2F<interno>.zip (confirmado: responde 302 al
    contenido real del zip interno, no al listado HTML)."""

    ITEM = "retro-achievements-nintendo-dsi-october-25-2025"
    OUTER_ZIP = "RetroAchievements Nintendo dsi (October 25 2025).zip"
    BASE_URL = f"https://archive.org/download/{ITEM}/{quote(OUTER_ZIP, safe='')}/"

    INNER_FILES = {
        "Nintendo DSi/99 Moves/99 Moves (Europe) (En,Fr,De,Es,It).zip": "99 Moves (Europe) (En,Fr,De,Es,It).zip",
        "Nintendo DSi/1001 Blockbusters/1001 Blockbusters (Europe).zip": "1001 Blockbusters (Europe).zip",
        (
            "Nintendo DSi/Airport Mania - First Flight/"
            "Airport Mania - First Flight (Europe, Australia) (En,Fr,De,Es,It,Nl).zip"
        ): "Airport Mania - First Flight (Europe, Australia) (En,Fr,De,Es,It,Nl).zip",
        "Nintendo DSi/Kappa's Trail, A/Kappa's Trail, A (USA).zip": "Kappa's Trail, A (USA).zip",
        "Nintendo DSi/Mario Calculator/Mario Calculator (USA) (En,Fr,Es).zip": "Mario Calculator (USA) (En,Fr,Es).zip",
    }

    def generate_url(self, rom_path: str) -> str:
        rel = _normalize_slashes(rom_path)
        inner = self.INNER_FILES[rel]
        outer_folder = self.OUTER_ZIP.rsplit(".zip", 1)[0]
        return self.BASE_URL + quote(f"{outer_folder}/{inner}", safe="")

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path) in self.INNER_FILES

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url(self.ITEM)


class DSiShop202404URLGenerator(URLGenerator):
    """5 juegos mas de Nintendo DSi que ni la coleccion v5 ni el item de
    octubre 2025 traen. Fuente: item 'dsi-shop_202404', con los .nds sueltos
    bajo 'DSiWare Roms Archive/<puntos>/' (las carpetas son el precio original
    en DSi Points, no una categoria tecnica: hay que mapear juego -> carpeta).
    Hashes verificados con RAHasher contra GetGameList(78); de los 26 .nds del
    item, 18 dan un hash que RA reconoce y solo estos 5 faltaban en el dataset
    (Judge y Pucca todavia no tienen set de logros en RA, pero el hash es el que
    RA espera: cuando salga el set la descarga ya sirve). El resto de Nintendo
    DSi sigue cayendo donde ya caia, sin tocar."""

    ITEM = "dsi-shop_202404"
    BASE_URL = f"https://archive.org/download/{ITEM}/DSiWare%20Roms%20Archive/"

    INNER_FILES = {
        "Nintendo DSi/Animal Crossing Calculator/Animal Crossing Calculator (USA).nds": (
            "200pts/Animal Crossing Calculator (USA).nds"
        ),
        (
            "Nintendo DSi/Game & Watch - Mario's Cement Factory/"
            "Game & Watch - Mario's Cement Factory (USA, Europe).nds"
        ): "200pts/Game & Watch - Mario's Cement Factory (USA, Europe).nds",
        "Nintendo DSi/Game & Watch - Judge/Game & Watch - Judge (USA, Europe).nds": (
            "200pts/Game & Watch - Judge (USA, Europe).nds"
        ),
        "Nintendo DSi/Bomberman Blitz/Bomberman Blitz (USA).nds": "500pts/Bomberman Blitz (USA).nds",
        "Nintendo DSi/Pucca - Noodle Rush/Pucca - Noodle Rush (Europe).nds": (
            "500pts/Pucca - Noodle Rush (Europe).nds"
        ),
    }

    def generate_url(self, rom_path: str) -> str:
        return self.BASE_URL + _encode_rel_path(self.INNER_FILES[_normalize_slashes(rom_path)])

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path) in self.INNER_FILES

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url(self.ITEM)


class DSiDigitalCollectionURLGenerator(URLGenerator):
    """Los ultimos 5 juegos de Nintendo DSi con set de logros que faltaban
    (ningun otro item los tenia). Fuente: item 'theentirenintendoDSidigitalcollection'
    (1072 .zip sueltos en la raiz del item, no restringido). Hashes verificados
    con RAHasher contra GetGameList(78); de cada juego entra solo la region cuyo
    hash RA reconoce, las demas se descartan.

    Ojo: en este set los zips de los dumps del eShop traen el contenido como un
    unico archivo llamado '00000000' sin extension (es un SRL valido -- de ahi
    sale el hash correcto), hay que renombrarlo a .nds para que lo cargue el
    emulador. Picdun y X-Scape si traen el .nds con su nombre."""

    ITEM = "theentirenintendoDSidigitalcollection"
    BASE_URL = f"https://archive.org/download/{ITEM}/"

    # El archivo en el item se llama igual que el ultimo segmento del rom_path.
    ROM_PATHS = frozenset(
        {
            "Nintendo DSi/Animal Crossing Clock/Animal Crossing Clock (Europe, Australia) (En,Fr,De,Es,It).zip",
            "Nintendo DSi/Bird & Beans/Bird & Beans (USA) (En,Fr,Es).zip",
            "Nintendo DSi/Date or Ditch/Date Or Ditch (Europe, Australia).zip",
            "Nintendo DSi/GO Series - Picdun/GO Series - Picdun (Europe) (Rev 1).zip",
            "Nintendo DSi/GO Series - Picdun/GO Series - Picdun (USA) (Rev 1).zip",
            "Nintendo DSi/X-Scape/X-Scape (USA).zip",
        }
    )

    def generate_url(self, rom_path: str) -> str:
        filename = _normalize_slashes(rom_path).rsplit("/", 1)[-1]
        return self.BASE_URL + quote(filename, safe="")

    def can_handle(self, rom_path: str) -> bool:
        return _normalize_slashes(rom_path) in self.ROM_PATHS

    def generate_torrent_url(self, rom_path: str) -> Optional[str]:
        return _item_torrent_url(self.ITEM)


class GameBoyAdvanceURLGenerator(_OverrideBackedURLGenerator):
    """Fuente: ver Data/gba_source_override.json (item 'retroachievements-roms',
    no restringido -- 851/851 verificados contra RA)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Game Boy Advance"
    OVERRIDE_FILE = "Data/gba_source_override.json"


class GameBoyColorURLGenerator(_OverrideBackedURLGenerator):
    """Fuente: ver Data/gbc_source_override.json (mismo item que GBA, 933/935 verificados)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Game Boy Color"
    OVERRIDE_FILE = "Data/gbc_source_override.json"


class GameBoyURLGenerator(_OverrideBackedURLGenerator):
    """Fuente: ver Data/gb_source_override.json (mismo item que GBA/GBC, 948/1769
    verificados -- el resto son probablemente hacks/traducciones que RA no
    reconoce, no hay fuente unica que cubra todo Game Boy todavia)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Game Boy"
    OVERRIDE_FILE = "Data/gb_source_override.json"


class N64URLGenerator(_OverrideBackedURLGenerator):
    """Generador de URLs para Nintendo 64. No tenia generador propio --
    todo N64 caia en BASE_URL (v5), access-restricted-item, rota para
    todos. Fuente: ver Data/nintendo_64_source_override.json (romhacks de
    Super Mario 64, item 'sm64-ra'). Un puñado de variantes (ej. los 5
    personajes de 'Super Melee Adventure 64') comparten un unico zip
    intermedio con los 5 .z64 adentro -- el usuario elige el correcto a
    mano, igual que si descargara el romset completo."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Nintendo 64"
    OVERRIDE_FILE = "Data/nintendo_64_source_override.json"


class PokemonMiniURLGenerator(_OverrideBackedURLGenerator):
    """La coleccion compartida v5 esta access-restricted-item en
    archive.org -- bloqueada para todos. Fuente: ver
    Data/pokemon_mini_source_override.json (item
    'Retroachievements-collection-nintendo-pokemon-mini_202502')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Pokemon Mini"
    OVERRIDE_FILE = "Data/pokemon_mini_source_override.json"


class GameGearURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio -- todo Game Gear caia en BASE_URL (v5),
    access-restricted-item. Fuente: ver Data/gamegear_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Game Gear"
    OVERRIDE_FILE = "Data/gamegear_source_override.json"


class PCEngineURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio -- todo PC Engine/TurboGrafx-16 caia en
    BASE_URL (v5), access-restricted-item. Fuente: ver
    Data/pcengine_source_override.json (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "PC Engine-TurboGrafx-16"
    OVERRIDE_FILE = "Data/pcengine_source_override.json"


class Atari2600URLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/atari2600_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Atari 2600"
    OVERRIDE_FILE = "Data/atari2600_source_override.json"


class Sega32XURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/sega32x_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "32X"
    OVERRIDE_FILE = "Data/sega32x_source_override.json"


class NeoGeoPocketURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/ngp_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Neo Geo Pocket"
    OVERRIDE_FILE = "Data/ngp_source_override.json"


class MSXURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/msx_source_override.json
    (item 'retroachievements-roms', carpeta 'msx2')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "MSX"
    OVERRIDE_FILE = "Data/msx_source_override.json"


class AmstradCPCURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/amstradcpc_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Amstrad CPC"
    OVERRIDE_FILE = "Data/amstradcpc_source_override.json"


class MasterSystemURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/mastersystem_source_override.json
    (item 'retroachievements-roms', carpeta 'sms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Master System"
    OVERRIDE_FILE = "Data/mastersystem_source_override.json"


class SG1000URLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/sg1000_source_override.json
    (item 'retroachievements-roms')."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "SG-1000"
    OVERRIDE_FILE = "Data/sg1000_source_override.json"


class ArduboyURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/arduboy_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Arduboy"
    OVERRIDE_FILE = "Data/arduboy_source_override.json"


class FamicomDiskSystemURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio ni ningun juego en el dataset todavia --
    todos los de este PR son nuevos. Fuente: ver
    Data/famicom_disk_system_source_override.json (item Myrient de 31
    consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Famicom Disk System"
    OVERRIDE_FILE = "Data/famicom_disk_system_source_override.json"


class WataraSupervisionURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver
    Data/watara_supervision_source_override.json (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Watara Supervision"
    OVERRIDE_FILE = "Data/watara_supervision_source_override.json"


class Wasm4URLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/wasm4_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "WASM-4"
    OVERRIDE_FILE = "Data/wasm4_source_override.json"


class UzeboxURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/uzebox_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Uzebox"
    OVERRIDE_FILE = "Data/uzebox_source_override.json"


class ColecoVisionURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/colecovision_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "ColecoVision"
    OVERRIDE_FILE = "Data/colecovision_source_override.json"


class Atari7800URLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/atari7800_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Atari 7800"
    OVERRIDE_FILE = "Data/atari7800_source_override.json"


class AtariLynxURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/atarilynx_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Atari Lynx"
    OVERRIDE_FILE = "Data/atarilynx_source_override.json"


class VirtualBoyURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/virtualboy_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Virtual Boy"
    OVERRIDE_FILE = "Data/virtualboy_source_override.json"


class IntellivisionURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/intellivision_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Intellivision"
    OVERRIDE_FILE = "Data/intellivision_source_override.json"


class VectrexURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/vectrex_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Vectrex"
    OVERRIDE_FILE = "Data/vectrex_source_override.json"


class MegaDuckURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/megaduck_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Mega Duck"
    OVERRIDE_FILE = "Data/megaduck_source_override.json"


class WonderSwanURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/wonderswan_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "WonderSwan"
    OVERRIDE_FILE = "Data/wonderswan_source_override.json"


class AtariJaguarURLGenerator(_OverrideBackedURLGenerator):
    """No tenia generador propio. Fuente: ver Data/atarijaguar_source_override.json
    (item Myrient de 31 consolas)."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"
    CONSOLE_ROOT = "Atari Jaguar"
    OVERRIDE_FILE = "Data/atarijaguar_source_override.json"


class DefaultURLGenerator(URLGenerator):
    """Generador de URLs por defecto."""

    BASE_URL = "https://archive.org/download/retroachievements_collection_v5/"

    def generate_url(self, rom_path: str) -> str:
        rel = _normalize_slashes(rom_path)
        return self.BASE_URL + _encode_rel_path(rel)

    def can_handle(self, rom_path: str) -> bool:
        return True  # Siempre puede manejar como fallback


class URLGeneratorFactory:
    """Factory para crear generadores de URL."""

    _generators = [
        SNESURLGenerator(),
        NESURLGenerator(),
        PSPURLGenerator(),
        PS1URLGenerator(),
        PS2URLGenerator(),
        SegaURLGenerator(),
        ArcadeURLGenerator(),
        WiiURLGenerator(),
        WiiDiscURLGenerator(),
        GameCubeURLGenerator(),
        DSiOctober2025URLGenerator(),
        DSiShop202404URLGenerator(),
        DSiDigitalCollectionURLGenerator(),
        N64URLGenerator(),
        PokemonMiniURLGenerator(),
        GameBoyAdvanceURLGenerator(),
        GameBoyColorURLGenerator(),
        GameBoyURLGenerator(),
        GameGearURLGenerator(),
        PCEngineURLGenerator(),
        Atari2600URLGenerator(),
        Sega32XURLGenerator(),
        NeoGeoPocketURLGenerator(),
        MSXURLGenerator(),
        AmstradCPCURLGenerator(),
        MasterSystemURLGenerator(),
        SG1000URLGenerator(),
        ArduboyURLGenerator(),
        FamicomDiskSystemURLGenerator(),
        WataraSupervisionURLGenerator(),
        Wasm4URLGenerator(),
        UzeboxURLGenerator(),
        ColecoVisionURLGenerator(),
        Atari7800URLGenerator(),
        AtariLynxURLGenerator(),
        VirtualBoyURLGenerator(),
        IntellivisionURLGenerator(),
        VectrexURLGenerator(),
        MegaDuckURLGenerator(),
        WonderSwanURLGenerator(),
        AtariJaguarURLGenerator(),
        DefaultURLGenerator(),  # Debe ir al final como fallback
    ]

    @classmethod
    def get_generator(cls, rom_path: str) -> URLGenerator:
        """Obtiene el generador apropiado para la ROM."""
        for generator in cls._generators:
            if generator.can_handle(rom_path):
                return generator
        return cls._generators[-1]  # Retorna el generador por defecto

    @classmethod
    def generate_url(cls, rom_path: str) -> str:
        """Genera la URL de descarga para una ROM."""
        generator = cls.get_generator(rom_path)
        return generator.generate_url(rom_path)

    @classmethod
    def generate_torrent_url(cls, rom_path: str) -> Optional[str]:
        """URL del .torrent, si la fuente de esta ROM tiene uno usable."""
        generator = cls.get_generator(rom_path)
        return generator.generate_torrent_url(rom_path)


if __name__ == "__main__":  # pragma: no cover
    url = URLGeneratorFactory.generate_url("Nintendo DSi/Mario Calculator/Mario Calculator (USA) (En,Fr,Es).zip")
    assert url == (
        "https://archive.org/download/retro-achievements-nintendo-dsi-october-25-2025/"
        "RetroAchievements%20Nintendo%20dsi%20%28October%2025%202025%29.zip/"
        "RetroAchievements%20Nintendo%20dsi%20%28October%2025%202025%29%2F"
        "Mario%20Calculator%20%28USA%29%20%28En%2CFr%2CEs%29.zip"
    )
    assert URLGeneratorFactory.generate_url(
        "Nintendo DSi/Bomberman Blitz/Bomberman Blitz (USA).nds"
    ) == "https://archive.org/download/dsi-shop_202404/DSiWare%20Roms%20Archive/500pts/Bomberman%20Blitz%20%28USA%29.nds"
    assert (
        URLGeneratorFactory.generate_torrent_url("Nintendo DSi/Bomberman Blitz/Bomberman Blitz (USA).nds")
        == "https://archive.org/download/dsi-shop_202404/dsi-shop_202404_archive.torrent"
    )

    assert URLGeneratorFactory.generate_url("Nintendo DSi/X-Scape/X-Scape (USA).zip") == (
        "https://archive.org/download/theentirenintendoDSidigitalcollection/X-Scape%20%28USA%29.zip"
    )

    # Otros rom_path de Nintendo DSi no matcheados siguen cayendo en el fallback de siempre.
    assert "retroachievements_collection_v5" in URLGeneratorFactory.generate_url(
        "Nintendo DSi/Shantae - Risky's Revenge/Shantae - Risky's Revenge (USA).zip"
    )

    assert (
        URLGeneratorFactory.generate_url("WiiWare/Cave Story/Cave Story (USA) (v258) (WiiWare).wad")
        == "https://archive.org/download/RetroAchievementsWii/Cave%20Story%20%28USA%29%20%28v258%29%20%28WiiWare%29.wad"
    )

    assert (
        URLGeneratorFactory.generate_url("Wii/Boom Blox (USA) (En,Fr,Es).rvz")
        == "https://archive.org/download/RetroAchievementsWii/Boom%20Blox%20%28USA%29%20%28En%2CFr%2CEs%29.rvz"
    )

    # Torrent: solo disponible para las fuentes cuyo item en archive.org no
    # esta access-restricted (confirmado a mano, ver docs/adding-a-game-source.md).
    assert (
        URLGeneratorFactory.generate_torrent_url("Wii/Boom Blox (USA) (En,Fr,Es).rvz")
        == "https://archive.org/download/RetroAchievementsWii/RetroAchievementsWii_archive.torrent"
    )
    assert URLGeneratorFactory.generate_torrent_url("Genesis-Mega Drive/Sonic.zip") is None
    assert (
        URLGeneratorFactory.generate_torrent_url(
            "Nintendo DSi/Shantae - Risky's Revenge/Shantae - Risky's Revenge (USA).zip"
        )
        is None
    )

    assert URLGeneratorFactory.generate_url("Pokemon Mini/Pichu Bros. mini/Pichu Bros. Mini (Japan).zip") == (
        "https://archive.org/download/Retroachievements-collection-nintendo-pokemon-mini_202502/"
        "Nintendo%20-%20Pokemon%20Mini.zip/Pichu%20Bros.%20Mini%20%28Japan%29.min"
    )
    # Sin match en el override (ej. revision distinta) sigue cayendo en v5 (roto, sin empeorar nada).
    assert "retroachievements_collection_v5" in URLGeneratorFactory.generate_url(
        "Pokemon Mini/Pokemon Party mini/Pokemon Party Mini (Japan).zip"
    )

    assert URLGeneratorFactory.generate_url(
        "Genesis-Mega Drive/~Hack~ Sonic the Hedgehog - Megamix/Sonic - Mega Mix v3.0 by Team Megamix (S1 Hack).zip"
    ) == (
        "https://archive.org/download/all-sonic-rom-hack-megadrive-genesis-myrient.-7z/"
        "All%20Sonic%20ROM%20HACK%20%28Megadrive%20-%20Genesis%29%20-%20Myrient.7z/"
        "Sonic%201%20-%20Megamix%20%28v3.0%29%20%28Team%20Megamix%29%20%28Hack%29.md"
    )

    assert URLGeneratorFactory.generate_url(
        "Nintendo 64/~Hack~ Doki Doki Mario 64/Super Mario 64 (U) [!] [Hack] [Doki Doki Mario 64].zip"
    ) == (
        "https://archive.org/download/sm64-ra/SM64%20RA.zip/"
        "Doki%20Doki%20Mario%2064%20%282018%29%20%5Bby%20Kaze%20Emanuar%5D.zip"
    )

    # Game Boy Advance: puede venir de cualquiera de los items registrados en
    # Data/gba_source_override.json (varias fuentes posibles, ver _OverrideBackedURLGenerator).
    assert URLGeneratorFactory.generate_url(
        "Game Boy Advance/3-In-1 Pack - Risk + Battleship + Clue/3-In-1 Pack Risk + Battleship + Clue.gba"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "Game Boy Color/007 - The World Is Not Enough/007 - The World is Not Enough (U) [C][!].zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "Game Boy/3 Choume no Tama - Tama and Friends - 3 Choume Obake Panic!!/"
        "3 Choume no Tama Tama and Friends - 3 Choume Obake Panic!!.gb"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Game Gear/5 in One FunPak/5 in One FunPak.gg").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url("PC Engine-TurboGrafx-16/1943 Kai/1943 Kai (J) [a1].zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "Atari 2600/3-D Tic-Tac-Toe/3-D Tic-Tac-Toe (1978) (Atari) [!].zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "32X/After Burner Complete/After Burner Complete ~ After Burner (Japan, USA).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "Neo Geo Pocket/Cool Boarders Pocket/Cool Boarders Pocket (W).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("MSX/Aleste/Aleste (1988) (Compile) (J).zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "NES-Famicom/Championship Rally | Exciting Rally/Championship Rally  Exciting Rally.nes"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "Amstrad CPC/Ikari Warriors/Ikari Warriors (UK) (1986) [a3].zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Master System/20 em 1/20-em-1 (B) [!].zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "SG-1000/007 James Bond/007 James Bond (Japan) (Othello Multivision).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Arduboy/1944 - Return to Midway/Nineteen44.zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "Famicom Disk System/Apple Town Monogatari/"
        "Apple Town Story - Little Computer People (Japan) [T-En by BlackPaladin v1.0] [n].fds"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Watara Supervision/Alien/Alien (USA, Europe).zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url("WASM-4/2048/2048.zip").startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Uzebox/2048/2048.zip").startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "ColecoVision/Alcazar - The Forgotten Fortress/Alcazar - The Forgotten Fortress (USA).col"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Atari 7800/Alien Brigade/Alien Brigade (1990) (Atari) [!].zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url("Atari Lynx/Baseball Heroes/Baseball Heroes (USA, Europe).zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "Virtual Boy/Galactic Pinball/Galactic Pinball (Japan, USA).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url(
        "Intellivision/Advanced Dungeons & Dragons - Cloudy Mountain/"
        "Adventure (AD&D - Cloudy Mountain) (1982) (Mattel).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Vectrex/Armor Attack/Armor..Attack (World).zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url("Mega Duck/2nd Space/2nd Space (World).zip").startswith(
        "https://archive.org/download/"
    )

    assert URLGeneratorFactory.generate_url(
        "WonderSwan/Cardinal Sins/"
        "Cardinal Sins - Recycle Edition (World) (Ja) (v1.02) (WonderWitch) (Aftermarket) (Unl).zip"
    ).startswith("https://archive.org/download/")

    assert URLGeneratorFactory.generate_url("Atari Jaguar/Alien vs. Predator/Alien vs Predator (World).j64").startswith(
        "https://archive.org/download/"
    )

    print("url_factory smoke check: OK")
