"""The command (scripts/check_document.py) with a file received from somebody else.

A lock file and a .docx may come from anybody. Until 28 December 2026 a lock file could name
a file outside the cache and put a script in the report, and a .docx of 78 KB kept the
command busy for more than a minute.
"""

from __future__ import annotations

import builtins
import importlib.util
import json
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.document_check import extract
from src.document_check.official import CellarTextSource, TextUnavailableError
from src.document_check.report import render_recheck_html

ROOT = Path(__file__).resolve().parent.parent
ENTRY = {
    "fonte": "eurlex",
    "atto": "32016R0679",
    "nome": "GDPR",
    "versione": "02016R0679-20160504",
    "articolo": "Articolo 33",
    "chiave": "art:33",
    "lingua": "IT",
    "impronta": "0" * 64,
    "testo": "Testo",
    "riferimenti": ["art. 33 del GDPR"],
}


@pytest.fixture
def command():
    script = ROOT / "scripts" / "check_document.py"
    spec = importlib.util.spec_from_file_location("check_document_command", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _lock(**changes: object) -> dict[str, object]:
    entry = {**ENTRY, **{k: v for k, v in changes.items() if k in ENTRY}}
    lock: dict[str, object] = {
        "documento": "informativa.txt",
        "controllato_il": "2026-12-28",
        "data_documento": None,
        "lingua": "IT",
        "dipendenze": [entry],
    }
    lock.update({k: v for k, v in changes.items() if k in lock})
    return lock


# ─── The lock file ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    "act",
    [
        "32016R0679",
        "32012R0648R(02)",
        "12016E/TXT".replace("/", "_"),
        "urn:nir:stato:decreto.legislativo:2003-06-30;196",
        "urn:nir:stato:regio.decreto:1942-03-16;262:2",
    ],
)
def test_a_lock_file_of_the_command_is_read(command, act):
    assert command._is_a_lock(_lock(atto=act))
    assert command._is_a_lock(_lock(controllato_il=None))


@pytest.mark.parametrize(
    "changes",
    [
        {"atto": "../vittima/abc"},
        {"atto": "..\\vittima\\abc"},
        {"atto": "C:/vittima/abc"},
        {"atto": "\\\\server\\cartella\\abc"},
        {"atto": "urn:nir:stato:legge:2025;132/../../abc"},
        {"atto": ""},
        {"controllato_il": "2026-12-28<img src=x onerror=alert(1)>"},
        {"controllato_il": 20261228},
    ],
)
def test_a_lock_file_that_names_anything_else_is_refused(command, tmp_path, capsys, changes):
    path = tmp_path / "ricevuto.norma-lock.json"
    path.write_text(json.dumps(_lock(**changes)), encoding="utf-8")
    source = MagicMock()
    with (
        patch.object(command, "default_source", return_value=source),
        pytest.raises(SystemExit) as stopped,
    ):
        command.main(["--ricontrolla", str(path), "--cache", str(tmp_path / "cache")])
    assert stopped.value.code == 2
    assert "non è un file delle disposizioni" in capsys.readouterr().err
    source.versions.assert_not_called()


@pytest.mark.parametrize("act", ["../vittima/abc", "..\\vittima\\abc", "C:/abc", ""])
def test_the_cache_writes_only_the_files_of_an_act(tmp_path, act):
    """Whoever calls it: the names of the files are built from the act."""
    (tmp_path / "vittima").mkdir()
    client = MagicMock()
    source = CellarTextSource(tmp_path / "cache", client)
    with pytest.raises(TextUnavailableError):
        source.versions(act)
    client.list_consolidated_celex.assert_not_called()
    assert list((tmp_path / "vittima").iterdir()) == []


def test_the_date_of_the_first_check_is_never_markup():
    lock = _lock(controllato_il="2026-12-28<script>alert(1)</script>")
    html = render_recheck_html(lock, [], "2026-12-28")
    assert "<script>alert(1)</script>" not in html


# ─── The document ────────────────────────────────────────────────────


def _docx(path: Path, body: bytes) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", body)
    return path


def test_a_docx_that_unpacks_to_far_more_is_not_opened(command, tmp_path, capsys):
    path = _docx(tmp_path / "bomba.docx", b"<w:p/>" * 1_000_000)
    assert path.stat().st_size < 100_000
    with (
        patch("src.document_check.docx_text.read_docx") as read,
        patch.object(command, "default_source", return_value=MagicMock()),
        pytest.raises(SystemExit) as stopped,
    ):
        command.main([str(path), "--cache", str(tmp_path / "cache")])
    assert stopped.value.code == 2
    assert "si espande troppo" in capsys.readouterr().err
    read.assert_not_called()


def test_a_docx_with_many_pictures_is_read(tmp_path):
    """The command has a higher limit than the API: the file is on the disk of the user."""
    from src.document_check import service

    assert extract.MAX_UNPACKED > service._DOCX_MAX_UNPACKED


def test_a_missing_package_is_said_by_its_name(command, tmp_path, capsys):
    """Until 28 December 2026 the command said that the file was not a valid PDF."""
    path = tmp_path / "nota.pdf"
    path.write_bytes(b"%PDF-1.4\n")
    real = builtins.__import__

    def without_pypdf(name, *args, **kwargs):
        if name.split(".")[0] == "pypdf":
            raise ModuleNotFoundError("No module named 'pypdf'", name="pypdf")
        return real(name, *args, **kwargs)

    with (
        patch.object(builtins, "__import__", without_pypdf),
        patch.object(command, "default_source", return_value=MagicMock()),
        pytest.raises(SystemExit) as stopped,
    ):
        command.main([str(path), "--cache", str(tmp_path / "cache")])
    assert stopped.value.code == 2
    assert "serve il pacchetto Python pypdf" in capsys.readouterr().err
