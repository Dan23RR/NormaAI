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
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.document_check import extract
from src.document_check.check import at_provision, check_text, recheck
from src.document_check.official import CellarTextSource, TextUnavailableError
from src.document_check.report import render_html, render_recheck_html
from src.document_check.validity import UNREACHABLE
from tests.documents_support import FakeSource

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
    assert source.validity(act, "2026-12-28").state == UNREACHABLE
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


# ─── When the official sources do not answer ─────────────────────────


class _Offline:
    """Neither CELLAR nor Normattiva answers, and nothing is in the cache."""

    italian = None

    def versions(self, celex: str) -> list[object]:
        raise TextUnavailableError("CELLAR non ha risposto")


def _run(command, source: object, *args: str) -> int:
    with patch.object(command, "default_source", return_value=source):
        return command.main(list(args))


def _note(tmp_path: Path) -> tuple[Path, Path]:
    note = tmp_path / "nota.txt"
    note.write_text("Vedi l'art. 13 del GDPR.", encoding="utf-8")
    return note, tmp_path / "nota.norma-lock.json"


def test_without_a_network_the_file_of_the_provisions_is_not_emptied(command, tmp_path, capsys):
    """Until 29 December 2026 a check without a network wrote an empty one over the good one,
    and the re-check said "niente da ricontrollare"."""
    note, lock = _note(tmp_path)
    assert _run(command, FakeSource(), str(note)) == 0
    good = lock.read_text(encoding="utf-8")
    assert len(json.loads(good)["dipendenze"]) == 1
    capsys.readouterr()
    assert _run(command, _Offline(), str(note)) == 0
    assert lock.read_text(encoding="utf-8") == good
    out = capsys.readouterr().out
    assert "controlla la connessione a internet" in out and "non ho riscritto" in out
    # The network may be there, and Normattiva answer with an error (seen on 29 December 2026).
    assert "sono EUR-Lex o Normattiva a non rispondere" in out


def test_without_a_network_no_empty_file_is_written(command, tmp_path, capsys):
    note, lock = _note(tmp_path)
    assert _run(command, _Offline(), str(note)) == 0
    assert not lock.exists()
    assert "nessun file" in capsys.readouterr().out
    html = (tmp_path / "nota.controllo.html").read_text(encoding="utf-8")
    assert "Sorveglianza" not in html and "sui testi consolidati" not in html


def test_a_reference_taken_out_of_the_document_leaves_the_file(command, tmp_path):
    """The older file is kept only for the texts that could not be read today."""
    note, lock = _note(tmp_path)
    _run(command, FakeSource(), str(note))
    note.write_text("Vedi l'art. 50 dell'AI Act.", encoding="utf-8")
    _run(command, FakeSource(), str(note))
    assert [e["nome"] for e in json.loads(lock.read_text(encoding="utf-8"))["dipendenze"]] == [
        "AI Act"
    ]


def test_an_older_list_of_versions_is_said_where_it_is_read(tmp_path):
    """The outcome is on the last list that CELLAR gave: the table and the top say the day."""
    source = FakeSource()
    source.stale = {"32016R0679": "2026-11-20"}  # type: ignore[attr-defined]
    check = check_text("Vedi l'art. 13 del GDPR.", source, today="2026-12-29")
    html = render_html(check)
    assert "Riferimento valido (testo letto il 20/11/2026)" in html
    assert "Oggi EUR-Lex o Normattiva non hanno risposto: 1 riferimento è controllato" in html
    fresh = render_html(check_text("Vedi l'art. 13 del GDPR.", FakeSource(), today="2026-12-29"))
    assert "testo letto il" not in fresh and "non hanno risposto" not in fresh


def test_a_re_check_on_an_older_list_does_not_say_unchanged(command, tmp_path):
    note, lock = _note(tmp_path)
    _run(command, FakeSource(), str(note))
    written = json.loads(lock.read_text(encoding="utf-8"))
    assert [change.code for change in recheck(written, FakeSource())] == ["invariato"]
    source = FakeSource()
    source.stale = {"32016R0679": "2026-11-20"}  # type: ignore[attr-defined]
    [change] = recheck(written, source)
    assert change.code == "non_disponibile" and "20/11/2026" in change.message


# ─── What the report tells the reader to do ──────────────────────────


def test_the_command_of_the_re_check_has_the_path_of_the_file(command, tmp_path):
    folder = tmp_path / "note interne"
    folder.mkdir()
    note = folder / "nota.txt"
    note.write_text("Vedi l'art. 13 del GDPR.", encoding="utf-8")
    _run(command, FakeSource(), str(note))
    html = (folder / "nota.controllo.html").read_text(encoding="utf-8")
    path = str(folder / "nota.norma-lock.json")
    assert f"--ricontrolla &quot;{path}&quot;" in html


def _command_with(command, monkeypatch, python: Path, on_path: Path | None) -> str:
    monkeypatch.setattr(command.sys, "executable", str(python))
    monkeypatch.setattr(command.shutil, "which", lambda name: on_path and str(on_path))
    return command._recheck_command(Path("nota.norma-lock.json"))


def test_the_command_of_the_re_check_names_a_python_that_has_the_packages(
    command, tmp_path, monkeypatch
):
    """Until 29 December 2026 it said "python" for any Python outside the folder: for who had
    called another one by its path, the command did not work."""
    monkeypatch.chdir(tmp_path)
    called = tmp_path.parent / "altrove" / "python.exe"
    # In the folder: from the folder.
    here = _command_with(command, monkeypatch, tmp_path / ".venv" / "Scripts" / "python.exe", None)
    assert here.startswith(f"{Path('.venv') / 'Scripts' / 'python'} ")
    # The one that "python" calls.
    assert _command_with(command, monkeypatch, called, called).startswith("python ")
    # Any other: the whole path, also when "python" calls another one.
    whole = f"{called.with_suffix('')} "
    assert _command_with(command, monkeypatch, called, None).startswith(whole)
    assert _command_with(command, monkeypatch, called, tmp_path / "python.exe").startswith(whole)


@pytest.mark.parametrize(("system", "start"), [("nt", "& "), ("posix", "")])
def test_a_python_whose_path_has_a_space_can_be_run(command, monkeypatch, system, start):
    """PowerShell only prints a path between quotation marks, unless "&" is before it."""
    python = Path.cwd().parent / "i miei programmi" / "python.exe"
    monkeypatch.setattr(command, "os", SimpleNamespace(name=system))
    shown = _command_with(command, monkeypatch, python, None)
    assert shown.startswith(f'{start}"{python.with_suffix("")}" ')


def test_the_report_says_which_text_was_registered(tmp_path):
    """Not "il testo di oggi" when EUR-Lex did not answer and an older one was read."""
    source = FakeSource()
    source.stale = {"32016R0679": "2026-11-20"}  # type: ignore[attr-defined]
    older = check_text("Vedi l'art. 13 del GDPR.", source, today="2026-12-29")
    html = render_html(older, lock_name="nota.norma-lock.json")
    assert "con il testo che il controllo ha letto" in html and "testo di oggi" not in html
    fresh = check_text("Vedi l'art. 13 del GDPR.", FakeSource(), today="2026-12-29")
    assert "con il testo di oggi" in render_html(fresh, lock_name="nota.norma-lock.json")


@pytest.mark.parametrize(
    ("key", "end"),
    [
        ("art:33", "#art_33"),
        ("art:19bis", "#art_19a"),
        ("art:19a", "#art_19a"),
        ("annex:III", "#anx_III"),
        ("recital:47", "#rct_47"),
        (None, ""),
    ],
)
def test_a_link_to_eur_lex_opens_at_the_article(key, end):
    page = "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32016R0679"
    assert at_provision(page, key) == page + end
