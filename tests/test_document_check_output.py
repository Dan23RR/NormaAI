"""What the report and the command line say (src/document_check/report.py, pdf.py, scripts).

Until 29 November 2026 a reference whose act was deduced from the context looked
the same, in the table of the references in order, as one with its act written
next to it; a check that read no text at all was headed "sui testi consolidati di
EUR-Lex"; one provision was "1 disposizioni"; and a document that does not exist
ended the command with a traceback.

Offline, with the stand-in for CELLAR of test_document_check.
"""

from __future__ import annotations

import importlib.util
import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader

from src.document_check import check as checks
from src.document_check.check import build_lock, check_text
from src.document_check.pdf import render_pdf
from src.document_check.report import render_html, summary_lines
from src.document_check.serialize import check_from_json, findings_to_json
from src.reports.letterhead import Letterhead
from tests.test_document_check import FakeSource

TODAY = "2026-11-29"


def _check(text: str, document: str = "nota.txt"):
    return check_text(text, FakeSource(), document=document, today=TODAY)


def _command():
    script = Path(__file__).resolve().parent.parent / "scripts" / "check_document.py"
    spec = importlib.util.spec_from_file_location("check_document_output", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ─── An act deduced from the context ─────────────────────────────────


def test_the_table_says_when_the_act_was_deduced():
    check = _check("Si applica il GDPR.\nSi veda l'art. 13.\nSi veda anche l'art. 13 del GDPR.")
    html = render_html(check)
    assert html.count("<td>Riferimento valido (atto dedotto dal contesto)</td>") == 1
    assert html.count("<td>Riferimento valido</td>") == 1
    pdf = PdfReader(io.BytesIO(render_pdf(check, Letterhead(name="Studio Rossi"))))
    text = re.sub(r"\s+", " ", " ".join(page.extract_text() for page in pdf.pages))
    assert text.count("atto dedotto dal contesto") == 1


def test_the_reports_made_from_the_stored_check_say_it_too():
    # The API makes its reports from the stored findings: until the review of 29 November
    # 2026 the note was lost on the way.
    check = _check("Si applica il GDPR.\nSi veda l'art. 13.\nSi veda anche l'art. 13 del GDPR.")
    stored = findings_to_json(check, build_lock(check))
    assert [finding["act_inferred"] for finding in stored] == [True, False]
    again = check_from_json(
        stored, document="nota.txt", checked_on=TODAY, document_date=None, lang="IT"
    )
    assert render_html(again).count("<td>Riferimento valido (atto dedotto dal contesto)</td>") == 1
    pdf = PdfReader(io.BytesIO(render_pdf(again, Letterhead(name="Studio Rossi"))))
    text = re.sub(r"\s+", " ", " ".join(page.extract_text() for page in pdf.pages))
    assert text.count("atto dedotto dal contesto") == 1


# ─── The heading and the counts ──────────────────────────────────────


def test_a_check_that_read_no_text_names_no_source():
    # The only reference is to something the check does not know: nothing was read.
    check = _check("Vale l'art. 8 della Carta dei servizi.")
    assert '<p class="meta">Controllato il 29/11/2026. Data del documento' in render_html(check)
    # With a reference it reads, the source is named as before.
    check = _check("Si veda l'art. 13 del GDPR.")
    assert "Controllato il 29/11/2026 sui testi consolidati di EUR-Lex. Data" in render_html(check)
    # A document without references is still a check on EUR-Lex.
    assert "sui testi consolidati di EUR-Lex. Data" in render_html(_check("Nessuna norma."))


def test_a_text_read_for_a_reference_left_without_act_is_named():
    # The GDPR was read to find that it has no article 114: the heading says so.
    check = _check("Si applica il GDPR.\nSi veda l'art. 114.")
    assert [finding.act for finding in check.findings] == [None]
    assert "Controllato il 29/11/2026 sui testi consolidati di EUR-Lex. Data" in render_html(check)


def test_the_table_headings_are_not_broken_letter_by_letter():
    assert "th { overflow-wrap: normal; white-space: nowrap; }" in render_html(_check("Nessuna."))


def test_one_provision_is_written_in_the_singular():
    check = _check("Si veda l'art. 13 del GDPR.")
    assert summary_lines(check)[0] == "Controllo di nota.txt (29/11/2026): 1 disposizione citata."
    assert "<p>1 disposizione registrata nel file" in render_html(check, "nota.norma-lock.json")
    check = _check("Si vedano l'art. 13 del GDPR e l'art. 50 dell'AI Act.")
    assert summary_lines(check)[0] == "Controllo di nota.txt (29/11/2026): 2 disposizioni citate."
    assert "<p>2 disposizioni registrate nel file" in render_html(check, "nota.norma-lock.json")


# ─── The command line ────────────────────────────────────────────────


def test_a_document_that_does_not_exist_is_said_in_words(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(tmp_path / "manca.docx")])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "non trovo il documento" in error and "manca.docx" in error
    assert "Traceback" not in error


def test_a_format_the_check_does_not_read_is_said_in_words(tmp_path, capsys):
    sheet = tmp_path / "tabella.xlsx"
    sheet.write_bytes(b"PK")
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(sheet)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "Formato non supportato: .xlsx" in error and "Formati letti: .docx, .pdf" in error


def test_a_lock_file_that_is_missing_or_broken_is_said_in_words(tmp_path, capsys):
    command = _command()
    with pytest.raises(SystemExit):
        command.main(["--ricontrolla", str(tmp_path / "manca.norma-lock.json")])
    assert "non trovo il file delle disposizioni" in capsys.readouterr().err
    broken = tmp_path / "rotto.norma-lock.json"
    broken.write_text("non è json", encoding="utf-8")
    with pytest.raises(SystemExit):
        command.main(["--ricontrolla", str(broken)])
    assert "non è un file delle disposizioni" in capsys.readouterr().err


@pytest.mark.parametrize(
    "content",
    [
        "[]",
        '"ciao"',
        "{}",
        '{"dipendenze": "nessuna"}',
        '{"dipendenze": [{"nome": "GDPR", "articolo": "Art. 13", "chiave": "art:13"}]}',
    ],
)
def test_a_file_that_is_json_and_no_lock_file_is_said_in_words(tmp_path, capsys, content):
    # Until the review of 29 November 2026 these ended with a traceback, and an empty
    # object with a report of four zeros.
    lock = tmp_path / "altro.norma-lock.json"
    lock.write_text(content, encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        _command().main(["--ricontrolla", str(lock)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "non è un file delle disposizioni" in error and "Traceback" not in error
    assert not (tmp_path / "altro.ricontrollo.html").exists()


def test_a_lock_file_without_provisions_says_there_is_nothing_to_check(tmp_path, capsys):
    lock = tmp_path / "vuoto.norma-lock.json"
    lock.write_text('{"documento": "vuoto.txt", "dipendenze": []}', encoding="utf-8")
    assert _command().main(["--ricontrolla", str(lock)]) == 0
    assert "nessuna disposizione: niente da ricontrollare" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["finto.docx", "finto.pdf"])
def test_a_file_that_is_not_what_its_name_says_is_said_in_words(tmp_path, capsys, name):
    broken = tmp_path / name
    broken.write_bytes(b"questo non e' il file che dice di essere")
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(broken)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "non riesco a leggere" in error and name in error and "Traceback" not in error


def test_a_report_in_a_folder_that_does_not_exist_stops_before_the_check(tmp_path, capsys):
    document = tmp_path / "nota.txt"
    document.write_text("Si veda l'art. 13 del GDPR.", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(document), "--report", str(tmp_path / "manca" / "report.html")])
    assert stopped.value.code == 2
    assert "la cartella" in capsys.readouterr().err
    # Nothing was written: not even the lock file next to the document.
    assert not (tmp_path / "nota.norma-lock.json").exists()


def test_a_date_written_wrong_is_said_in_one_line(tmp_path, capsys):
    # It came after the four lines of "usage:".
    document = tmp_path / "nota.txt"
    document.write_text("Si veda l'art. 13 del GDPR.", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(document), "--data", "15/03/2026"])
    assert stopped.value.code == 2
    assert capsys.readouterr().err.strip() == (
        "check_document.py: --data vuole una data AAAA-MM-GG, per esempio 2026-03-01"
    )


def test_the_pdf_reader_adds_no_lines_of_its_own(tmp_path, capsys, caplog):
    # "invalid pdf header" and "EOF marker not found" came before the line that says it.
    broken = tmp_path / "finto.pdf"
    broken.write_bytes(b"Nota: questo non e' un PDF")
    with pytest.raises(SystemExit):
        _command().main([str(broken)])
    assert [record for record in caplog.records if record.name.startswith("pypdf")] == []
    error = capsys.readouterr().err
    assert error.count("\n") == 1 and "non sembra un file .pdf valido" in error


def test_a_spreadsheet_named_as_a_word_file_is_said_in_words(tmp_path, capsys):
    # The Word reader refuses it with a ValueError of its own: it was taken for a format
    # the check does not read, and its English words were shown.
    sheet = tmp_path / "foglio.docx"
    with zipfile.ZipFile(sheet, "w") as package:
        package.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.sheet.main+xml"/></Types>',
        )
        package.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        package.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
        )
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(sheet)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "non sembra un file .docx valido" in error and "is not a Word file" not in error


# ─── The site's words for an outcome ─────────────────────────────────


@pytest.mark.parametrize("lang", ["it", "en"])
def test_the_site_has_a_label_for_every_outcome(lang):
    """Without one, the English page shows the server's Italian label (labels.ts)."""
    messages = Path(__file__).resolve().parent.parent / "frontend" / "messages" / f"{lang}.json"
    labels = json.loads(messages.read_text(encoding="utf-8"))["controlla"]["status"]
    codes = {s.code for s in vars(checks).values() if isinstance(s, checks.Status)}
    assert len(codes) > 20
    assert codes <= set(labels)
