"""Smoke tests: the app loads, the checks pass, every module imports, the
catalogs compile, the shipped catalog matches its source and the static files
the package names are found."""

import importlib
import pkgutil
import shutil
import subprocess
from pathlib import Path

import pytest
from django.apps import apps
from django.contrib.staticfiles import finders
from django.core.management import call_command

import codenerix_extensions

PACKAGE_DIR = Path(codenerix_extensions.__file__).parent

# Every module of the package: a module deleted or added by mistake shows here
MODULES = [
    "codenerix_extensions.files",
    "codenerix_extensions.files.models",
    "codenerix_extensions.files.views",
    "codenerix_extensions.helpers",
    "codenerix_extensions.validators",
    "codenerix_extensions.views",
]

# Languages that ship a compiled catalog; en is the source language
COMPILED = ["es"]

GETTEXT = shutil.which("msgfmt") is not None and shutil.which("msgunfmt") is not None

# The package's own scripts, and the crypto-js files cryptography.js says it needs
STATIC_FILES = [
    "codenerix_extensions/js/codenerix_extensions.js",
    "codenerix_extensions/js/cryptography.js",
    "codenerix_extensions/js/websocket.js",
    "codenerix_extensions/lib/crypto-js/core.js",
    "codenerix_extensions/lib/crypto-js/sha256.js",
    "codenerix_extensions/lib/crypto-js/enc-base64.js",
    "codenerix_extensions/lib/crypto-js/cipher-core.js",
    "codenerix_extensions/lib/crypto-js/aes.js",
    "codenerix_extensions/lib/reconnecting-websocket/reconnecting-websocket.js",
]


def _modules() -> list[str]:
    infos = pkgutil.walk_packages([str(PACKAGE_DIR)], prefix="codenerix_extensions.")
    return sorted(info.name for info in infos)


def _catalogs() -> list[Path]:
    return sorted(PACKAGE_DIR.glob("locale/*/LC_MESSAGES/*.po"))


def test_app_is_installed() -> None:
    assert apps.get_app_config("codenerix_extensions").name == "codenerix_extensions"


# Django 6.1's model checks query the database backend
@pytest.mark.django_db
def test_system_checks_are_clean() -> None:
    call_command("check", fail_level="WARNING")


@pytest.mark.django_db
def test_no_missing_migrations() -> None:
    call_command("makemigrations", "codenerix_extensions", "--check", "--dry-run", verbosity=0)


def test_every_module_is_found() -> None:
    # Also guards the parametrization below against walking the wrong directory
    assert _modules() == MODULES


@pytest.mark.parametrize("name", _modules())
def test_module_imports(name: str) -> None:
    importlib.import_module(name)


@pytest.mark.skipif(shutil.which("msgfmt") is None, reason="gettext (msgfmt) not installed")
@pytest.mark.parametrize("po", _catalogs(), ids=lambda p: p.parts[-3])
def test_catalog_compiles(po: Path, tmp_path: Path) -> None:
    subprocess.run(
        ["msgfmt", "--check", "-o", str(tmp_path / "django.mo"), str(po)],
        check=True,
    )


def test_compiled_catalogs_are_the_expected_ones() -> None:
    shipped = sorted(mo.parts[-3] for mo in PACKAGE_DIR.glob("locale/*/LC_MESSAGES/django.mo"))
    assert shipped == COMPILED


def _entries(mo: Path, out: Path) -> list[str]:
    # msgunfmt writes the entries sorted; the first one is the header, which
    # holds dates and names that a rebuild changes
    subprocess.run(["msgunfmt", "-o", str(out), str(mo)], check=True)
    return out.read_text(encoding="utf-8").split("\n\n")[1:]


@pytest.mark.skipif(not GETTEXT, reason="gettext (msgfmt, msgunfmt) not installed")
@pytest.mark.parametrize("lang", COMPILED)
def test_shipped_catalog_matches_its_source(lang: str, tmp_path: Path) -> None:
    messages = PACKAGE_DIR / "locale" / lang / "LC_MESSAGES"
    fresh = tmp_path / "fresh.mo"
    subprocess.run(["msgfmt", "-o", str(fresh), str(messages / "django.po")], check=True)
    shipped = _entries(messages / "django.mo", tmp_path / "shipped.po")
    assert shipped
    assert shipped == _entries(fresh, tmp_path / "fresh.po")


@pytest.mark.parametrize("name", STATIC_FILES)
def test_static_file_is_found(name: str) -> None:
    assert finders.find(name) is not None
