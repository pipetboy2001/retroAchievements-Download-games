"""
Resincroniza la fuente de descarga de una consola contra uno o varios items
nuevos de archive.org (cuando el item viejo murio, o para sumar cobertura
desde otra fuente sin perder lo que ya estaba confirmado). Genera
Data/<label>_source_override.json y Data/<label>_missing_sources.txt.

Uso:
    python scripts/sync_source.py --console SNES --item retroachievementscompatibleromsSNES
    python scripts/sync_source.py --console "TurboGrafx-16,PC Engine" \
        --item nec-pc-engine-roms-for-retroachievements --label pcengine --header-modulus 131072
    # Varios items candidatos en una corrida -- se prueban todos y se
    # mezclan los matches, nunca se pisa lo que un item anterior ya encontro:
    python scripts/sync_source.py --console "Game Boy" --item retroachievements-roms otro-item-candidato
"""

import argparse
import os
import sys

# Permite importar src/ y config.py desde la raiz del repo cuando este
# script corre desde scripts/.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.source_resync import SourceResync


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--console",
        required=True,
        help=(
            "Consola(s) tal como las devuelve get_console_from_rom_path, separadas por coma si son varias "
            "(ej: SNES, o 'TurboGrafx-16,PC Engine')"
        ),
    )
    parser.add_argument(
        "--item",
        required=True,
        nargs="+",
        help=(
            "Uno o varios identificadores de item de archive.org (ej: retroachievementscompatibleromsSNES). "
            "Con varios, se prueban todos y se mezclan los matches en el mismo override."
        ),
    )
    parser.add_argument(
        "--label",
        default=None,
        help="Nombre para los archivos de salida (Data/<label>_source_override.json). Por defecto, la primera consola.",
    )
    parser.add_argument(
        "--header-modulus",
        type=int,
        default=8192,
        help=(
            "Modulo para la regla de header-stripping de RA (8192 para SNES, "
            "131072 para PC Engine/TurboGrafx-16/SuperGrafx cartucho)"
        ),
    )
    args = parser.parse_args()

    SourceResync(console=args.console, item=args.item, label=args.label, header_modulus=args.header_modulus).run()


if __name__ == "__main__":
    main()
