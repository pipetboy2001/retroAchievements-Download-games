"""
Resincroniza la fuente de descarga de una consola contra uno o varios items
nuevos de archive.org, cuando el item viejo murio y el/los nuevo(s) tienen
una estructura de carpetas/nombres distinta.

No alcanza con comparar nombres de archivo (la nomenclatura puede diferir
entre colecciones) ni con el MD5 que expone la metadata de archive.org (es
el hash del .zip, no el de la ROM que RetroAchievements espera). Por eso
este script descarga cada candidato, lo descomprime, calcula el hash al
estilo RetroAchievements sobre la ROM de adentro, y matchea contra los
hashes que ya tenemos en Data/TamperMonkeyRetroachievements.json. Lo que no
matchea queda listado aparte para resolver a mano.

El override queda {rom_path: {"url": ..., "torrent": ...}} -- la URL final
ya resuelta, no el nombre de archivo -- para poder acumular matches de
varios items distintos sin que el URLGenerator necesite saber de cual vino
cada uno. Cada corrida mezcla con lo que ya habia en el archivo: una fuente
nueva nunca borra un match que otra fuente ya habia confirmado antes.
"""

import hashlib
import io
import json
import os
import sys
import time
import zipfile
from typing import Dict, List, Optional, Tuple, Union

import requests

import config

from .rom_info import extract_game_name, get_console_from_rom_path

MAX_ATTEMPTS = 3  # shortcut: reintentos fijos sin backoff, igual que el resto de los sync scripts
REQUEST_TIMEOUT = 30


def _safe_console_text(text: str) -> str:
    try:
        encoding = sys.stdout.encoding or "utf-8"
        return text.encode(encoding, errors="replace").decode(encoding)
    except Exception:
        return text


def _ra_hash(data: bytes, header_modulus: int = 8192) -> str:
    """Hash estilo RetroAchievements: MD5, salvo que el tamano sea 512 bytes
    mas que un multiplo de `header_modulus` (header de copiadora), en cuyo
    caso se ignoran los primeros 512 bytes. La regla (confirmada en
    docs.retroachievements.org) es igual en espiritu para varias consolas
    pero el modulo cambia: SNES/Super Famicom usa 8KB (8192), PC Engine/
    TurboGrafx-16/SuperGrafx (cartucho) usa 128KB (131072)."""
    if len(data) % header_modulus == 512:
        data = data[512:]
    return hashlib.md5(data).hexdigest()


def _get_with_retries(url: str, **kwargs) -> requests.Response:
    last_error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT, **kwargs)
            if response.status_code == 200:
                return response
            last_error = f"status {response.status_code}"
        except requests.RequestException as e:
            last_error = f"error de red ({e})"
        if attempt < MAX_ATTEMPTS:
            time.sleep(1)
    raise RuntimeError(f"{url}: {last_error} (despues de {MAX_ATTEMPTS} intentos)")


def item_download_url(item: str, filename: str) -> str:
    """URL de descarga de un archivo suelto en la raiz de un item de archive.org."""
    return f"https://archive.org/download/{item}/{requests.utils.quote(filename, safe='')}"


def item_torrent_url(item: str) -> str:
    """URL del .torrent que archive.org genera automaticamente por item."""
    return f"https://archive.org/download/{item}/{item}_archive.torrent"


class SourceResync:
    """Orquesta el resync de la fuente de descarga de una consola contra uno
    o varios items candidatos de archive.org."""

    # Extensiones de ROM cruda que se hashean directo, sin descomprimir.
    RAW_EXTENSIONS = (".pce", ".sgx", ".sfc", ".smc", ".nes", ".bin", ".gb", ".gbc", ".gba")

    def __init__(self, console: str, item: Union[str, List[str]], label: str = None, header_modulus: int = 8192):
        # `console` puede ser una sola consola o varias separadas por coma
        # (ej: "TurboGrafx-16,PC Engine" -- dos valores distintos de
        # get_console_from_rom_path que en la practica son la misma
        # plataforma, por un merge viejo de datos con folders distintos).
        self.consoles = [c.strip() for c in console.split(",")]
        # Uno o varios items candidatos -- se prueban todos en una corrida y
        # se mezclan los matches, nunca se pisan entre si.
        self.items = [item] if isinstance(item, str) else list(item)
        file_label = (label or self.consoles[0]).lower().replace(" ", "_")
        self.override_file = f"Data/{file_label}_source_override.json"
        self.missing_file = f"Data/{file_label}_missing_sources.txt"
        self.header_modulus = header_modulus

    def _cache_file_for(self, item: str) -> str:
        # Cache de resumen (hash por archivo ya calculado) por item -- el
        # job puede tardar bastante (un archivo por request a archive.org) y
        # cortarse a mitad de camino, esto evita perder el progreso ya
        # hecho. Por item, no por consola/label: si el mismo item ya se
        # hasheo para otra corrida, no repite el trabajo.
        return f"Data/.{item.replace('/', '_')}_hash_cache.json"

    def _fetch_item_files(self, item: str) -> List[Tuple[str, int]]:
        """Devuelve [(nombre, tamano)] de los archivos descargables de `item`
        (.zip, o ROMs crudas sin comprimir)."""
        response = _get_with_retries(f"https://archive.org/metadata/{item}")
        data = response.json()
        return [
            (f["name"], int(f.get("size", 0)))
            for f in data.get("files", [])
            if f.get("name", "").lower().endswith((".zip",) + self.RAW_EXTENSIONS)
        ]

    def _hash_candidate(self, item: str, filename: str) -> Optional[str]:
        """Descarga un archivo de `item` y devuelve el hash estilo RA de la
        ROM. Si es .zip, extrae el archivo mas grande de adentro; si no, ya
        es la ROM cruda. None si algo sale mal (zip corrupto, vacio, etc. --
        se reporta y se sigue)."""
        url = item_download_url(item, filename)
        try:
            content = _get_with_retries(url).content
            if filename.lower().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    infos = [i for i in zf.infolist() if not i.is_dir()]
                    if not infos:
                        return None
                    largest = max(infos, key=lambda i: i.file_size)
                    rom_bytes = zf.read(largest)
            else:
                rom_bytes = content
        except (RuntimeError, zipfile.BadZipFile) as e:
            print(f"  [!] {_safe_console_text(filename)}: {e}")
            return None
        return _ra_hash(rom_bytes, self.header_modulus)

    def _load_our_hashes(self) -> Dict[str, str]:
        """{hash: rom_path} de todas las entradas de las consolas pedidas en
        Data/TamperMonkeyRetroachievements.json."""
        with open(config.JSON_FILE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        ours: Dict[str, str] = {}
        for game_id, versions in data.items():
            for entry in versions:
                for hash_value, rom_path in entry.items():
                    if get_console_from_rom_path(rom_path) in self.consoles:
                        ours[hash_value.upper()] = rom_path
        return ours

    def _load_existing_override(self) -> Dict[str, dict]:
        try:
            with open(self.override_file, encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def run(self):
        consoles_label = ", ".join(self.consoles)
        our_hashes = self._load_our_hashes()
        print(f"{len(our_hashes)} hashes de {consoles_label} en nuestra base.")

        # hash -> (item, filename) de todo lo encontrado en esta corrida, a
        # traves de todos los items candidatos (se acumula, no se pisa).
        found: Dict[str, Tuple[str, str]] = {}

        for item in self.items:
            print(f"\nResync contra el item '{item}' de archive.org...")
            files = self._fetch_item_files(item)
            print(f"{len(files)} archivos en el item. Descargando y hasheando...")

            cache_file = self._cache_file_for(item)
            cache: Dict[str, str] = {}
            if os.path.exists(cache_file):
                with open(cache_file, encoding="utf-8") as f:
                    cache = json.load(f)
                print(f"Retomando desde cache: {len(cache)}/{len(files)} ya hasheados.")

            for i, (filename, _size) in enumerate(files, start=1):
                if filename in cache:
                    continue
                print(f"[{i}/{len(files)}] {_safe_console_text(filename)}")
                h = self._hash_candidate(item, filename) or ""
                cache[filename] = h
                if i % 20 == 0:
                    with open(cache_file, "w", encoding="utf-8") as f:
                        json.dump(cache, f)

            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(cache, f)

            for filename, h in cache.items():
                if h:
                    found[h.upper()] = (item, filename)

            self.write_outputs(found, our_hashes, partial=True)

        self.write_outputs(found, our_hashes, partial=False)

    def write_outputs(self, found: Dict[str, Tuple[str, str]], our_hashes: Dict[str, str] = None, partial: bool = True):
        """Arma override_file/missing_file mezclando lo que ya hubiera en el
        override con los matches de esta corrida (`found`). Una fuente nueva
        nunca borra lo que otra ya habia confirmado -- si esta corrida no la
        vuelve a encontrar, la entrada vieja se mantiene igual."""
        if our_hashes is None:
            our_hashes = self._load_our_hashes()

        override = self._load_existing_override()
        for hash_value, rom_path in our_hashes.items():
            match = found.get(hash_value)
            if match:
                item, filename = match
                override[rom_path] = {
                    "url": item_download_url(item, filename),
                    "torrent": item_torrent_url(item),
                }

        missing = [
            (extract_game_name(rom_path), rom_path, hash_value)
            for hash_value, rom_path in our_hashes.items()
            if rom_path not in override
        ]

        os.makedirs("Data", exist_ok=True)
        with open(self.override_file, "w", encoding="utf-8") as f:
            json.dump(override, f, ensure_ascii=False, indent=2, sort_keys=True)

        missing.sort(key=lambda x: x[0].lower())
        with open(self.missing_file, "w", encoding="utf-8") as f:
            for name, rom_path, hash_value in missing:
                f.write(f"{name}\t{rom_path}\t{hash_value}\n")

        total = len(our_hashes)
        matched = len(override)
        pct = (matched / total * 100) if total else 0
        label = "PARCIAL -- resync todavia corriendo" if partial else "final"
        print(f"\n[{label}] {matched}/{total} hashes con match ({pct:.1f}%).")
        print(f"Override: {self.override_file}")
        partial_note = " -- incluye lo todavia no hasheado" if partial else ""
        print(f"Faltantes: {self.missing_file} ({len(missing)}{partial_note})")


if __name__ == "__main__":
    assert _ra_hash(b"x" * 8192) == hashlib.md5(b"x" * 8192).hexdigest()
    headered = b"h" * 512 + b"x" * 8192
    assert _ra_hash(headered) == hashlib.md5(b"x" * 8192).hexdigest()

    # write_outputs: una fuente nueva nunca borra lo que otra ya confirmo.
    import shutil
    import tempfile

    tmpdir = tempfile.mkdtemp()
    cwd = os.getcwd()
    os.chdir(tmpdir)
    try:
        os.makedirs("Data", exist_ok=True)
        resync = SourceResync(console="TestConsole", item=["itemA", "itemB"], label="test_console")
        our_hashes = {"HASH1": "TestConsole/Game1/Game1.zip", "HASH2": "TestConsole/Game2/Game2.zip"}
        resync.write_outputs({"HASH1": ("itemA", "Game1.zip")}, our_hashes, partial=True)
        resync.write_outputs({"HASH2": ("itemB", "Game2.zip")}, our_hashes, partial=False)
        with open(resync.override_file, encoding="utf-8") as f:
            override = json.load(f)
        assert set(override.keys()) == set(our_hashes.values()), override
        assert override["TestConsole/Game1/Game1.zip"]["url"] == item_download_url("itemA", "Game1.zip")
        assert override["TestConsole/Game2/Game2.zip"]["url"] == item_download_url("itemB", "Game2.zip")
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmpdir, ignore_errors=True)

    print("source_resync smoke check: OK")
