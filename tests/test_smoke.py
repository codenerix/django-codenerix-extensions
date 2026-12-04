"""Smoke tests: the app loads, the checks pass, every module imports, the
catalogs compile and the static files the package names are found."""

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

# Imports Crypto (pycryptodome), which no requirement of the package provides
SKIP_MODULES = {"codenerix_extensions.lib.cryptography"}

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
    return sorted(info.name for info in infos if info.name not in SKIP_MODULES)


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
    # Guards the parametrization below against walking the wrong directory
    assert "codenerix_extensions.helpers" in _modules()
    assert "codenerix_extensions.files.models" in _modules()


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


@pytest.mark.parametrize("name", STATIC_FILES)
def test_static_file_is_found(name: str) -> None:
    assert finders.find(name) is not None
