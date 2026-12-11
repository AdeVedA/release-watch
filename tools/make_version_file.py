"""Fabrique le fichier de version Windows que PyInstaller embarque dans le .exe.

Sans ce fichier, l'onglet « Details » de l'explorateur Windows reste vide : ni « Nom du produit »,
ni « Version du produit ». Le numero affiche a l'ecran vient de `app/about.py` : c'est lui qui est
recopie ici, jamais un numero saisi a la main dans la recette de construction.

Module feuille : stdlib seulement. Rien de l'application n'est importe (PySide6 n'a rien a faire
dans une etape de construction) : le nom, la version et l'entreprise sont lus dans le texte de
`app/about.py`, la licence dans `pyproject.toml` (une seule source de verite).
"""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[1]
ABOUT: Path = ROOT / "app" / "about.py"
PYPROJECT: Path = ROOT / "pyproject.toml"

# Trois groupes de chiffres, rien d'autre : un numero de prepublication (« 0.3.0-rc1 ») n'a pas de
# traduction en tuple numerique Windows, et l'ecrire donnerait un champ « Version du fichier » faux.
VERSION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

# Constante du module, annotée ou non : `APP_NAME = "..."` comme `APP_VERSION: str = "..."`.
LITERAL_TEMPLATE = r'^{name}(?:\s*:\s*[^=]+)?\s*=\s*"([^"]*)"'


def read_literal(name: str) -> str:
    """Valeur de la constante `name` dans `app/about.py`, lue dans le texte du module."""
    pattern = re.compile(LITERAL_TEMPLATE.format(name=re.escape(name)), re.MULTILINE)
    match = pattern.search(ABOUT.read_text(encoding="utf-8"))
    if match is None:
        raise SystemExit(f"Constante {name} introuvable dans {ABOUT.relative_to(ROOT)}.")
    return match.group(1)


def project_version() -> str:
    """Numero de `pyproject.toml`, relu pour refuser une divergence avec `app/about.py`."""
    with PYPROJECT.open("rb") as handle:
        return str(tomllib.load(handle)["project"]["version"])


def project_license() -> str:
    """Licence de `pyproject.toml` : lue ici et nulle part ailleurs, pour ne pas avoir une
    seconde source a maintenir d'une release a l'autre."""
    with PYPROJECT.open("rb") as handle:
        return str(tomllib.load(handle)["project"]["license"])


def numeric(version: str) -> tuple[int, int, int, int]:
    """Champ Windows « Version du fichier » : quatre entiers, le dernier reste a zero."""
    match = VERSION_PATTERN.match(version)
    if match is None:
        raise SystemExit(f"Numero {version!r} attendu sous la forme x.y.z.")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)), 0)


def render(name: str, company: str, licence: str, version: str) -> str:
    """Texte de la recette de version, au format Python compris par PyInstaller 6."""
    parts = numeric(version)
    champs: list[tuple[str, str]] = [
        ("CompanyName", company),
        ("FileDescription", name),
        ("FileVersion", version),
        ("LegalCopyright", licence),
        ("OriginalFilename", f"{name}.exe"),
        ("ProductName", name),
        ("ProductVersion", version),
    ]
    lignes: list[str] = [
        "VSVersionInfo(",
        "  ffi=FixedFileInfo(",
        f"    filevers={parts},",
        f"    prodvers={parts},",
        "    mask=0x3F,",
        "    flags=0x0,",
        "    OS=0x40004,",
        "    fileType=0x1,",
        "    subtype=0x0,",
        "    date=(0, 0),",
        "  ),",
        "  kids=[",
        "    StringFileInfo([",
        '      StringTable("040904B0", [',
    ]
    lignes += [f'        StringStruct("{cle}", "{valeur}"),' for cle, valeur in champs]
    lignes += [
        "      ]),",
        "    ]),",
        '    VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),',
        "  ],",
        ")",
        "",
    ]
    return "\n".join(lignes)


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description="Fichier de version Windows pour PyInstaller.")
    parseur.add_argument("--out", type=Path, default=ROOT / "build" / "version_file.txt")
    args = parseur.parse_args(argv)

    version: str = read_literal("APP_VERSION")
    if version != project_version():
        raise SystemExit(f"app/about.py annonce {version}, pyproject.toml annonce {project_version()}.")

    name: str = read_literal("APP_NAME")
    company: str = read_literal("APP_ID_WINDOWS").split(".")[0]
    contenu: str = render(name, company, project_license(), version)

    out: Path = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(contenu, encoding="utf-8")
    print(f"{out} : produit {name}, version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
