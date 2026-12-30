"""The report a consultant reads: one HTML page in Italian, and a plain-text summary.

Findings are grouped by what to do (correct, check, fine, acts the check does
not read) and keep the document's order inside each group, EU and Italian law
together. An outdated quote or a provision changed after the document's date
shows the provision then and now, word by word; a sentence that states a rule
as it was before an amendment shows the sentence, what changed and the passage
of the provision in force that states the rule now. Every card links to the
text in force on EUR-Lex or on Normattiva. The footer says that neither source
is the official text and credits Normattiva (CC BY 4.0).
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from html import escape
from typing import TYPE_CHECKING

from src.document_check.check import (
    GROUPS,
    VALIDITY_NOT_SAID,
    Change,
    DocumentCheck,
    Finding,
    at_provision,
)
from src.document_check.extract import Provision

if TYPE_CHECKING:
    from collections.abc import Sequence

    from src.document_check.extract import LooseQuote, Reference
    from src.document_check.official import Version

GROUP_TITLES = {
    "correggere": "Da correggere",
    "controllare": "Da controllare",
    "a_posto": "A posto",
    "non_coperto": "Atti che il controllo non legge",
}
FINE_INTRO = (
    "«Riferimento valido» vuol dire solo che la disposizione esiste nel testo ufficiale letto. "
    "«Citazione verificata» vuol dire che anche le parole citate sono quelle del testo. Date, "
    "soglie, importi e contenuto non sono controllati: un articolo che esiste può dire altro da "
    "ciò che il documento gli fa dire."
)
_SUMMARY_LABELS = {
    "correggere": "da correggere",
    "controllare": "da controllare",
    "a_posto": "a posto",
    "non_coperto": "fuori copertura",
}

_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #ffffff; color: #1b1f24; font: 16px/1.55 system-ui, -apple-system,
  "Segoe UI", Roboto, sans-serif; }
main { max-width: 880px; margin: 0 auto; padding: 32px 16px 64px; }
h1 { font-size: 1.6rem; line-height: 1.25; margin: 4px 0 8px; overflow-wrap: anywhere; }
h2 { font-size: 1.15rem; margin: 40px 0 12px; }
h3 { font-size: 1rem; margin: 0; }
.kicker { margin: 0; color: #4b5563; }
.meta { margin: 0; color: #4b5563; }
.summary { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px;
  margin-top: 24px; }
.tile { border-radius: 8px; padding: 12px 14px; border: 1px solid #d0d5dd; }
.tile strong { display: block; font-size: 1.6rem; line-height: 1.1; }
.card { border: 1px solid #d0d5dd; border-left-width: 6px; border-radius: 8px; padding: 14px 16px;
  margin: 12px 0; }
.card-head { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: baseline; }
.pill { font-size: .85rem; font-weight: 600; padding: 2px 8px; border-radius: 999px; }
.where { color: #374151; margin: 8px 0; overflow-wrap: anywhere; }
.unread { margin: 16px 0 0; padding: 10px 12px; border-radius: 8px; background: #f2f4f7;
  color: #344054; }
mark { background: #fff1b8; padding: 0 2px; border-radius: 2px; }
code { overflow-wrap: anywhere; }
blockquote { margin: 8px 0; padding: 6px 12px; border-left: 3px solid #d0d5dd; color: #374151; }
.card ul { margin: 8px 0; padding-left: 20px; }
.official { color: #374151; }
.diff { background: #f8f9fb; border-radius: 6px; padding: 10px 12px; margin: 8px 0;
  overflow-wrap: anywhere; }
.diff p { margin: 4px 0; }
del { background: #fde2e1; color: #7a271a; text-decoration: line-through; }
ins { background: #dcfae6; color: #054f31; text-decoration: none; }
a { color: #1849a9; }
table { width: 100%; border-collapse: collapse; font-size: .95rem; }
th, td { text-align: left; vertical-align: top; padding: 8px 6px; border-bottom: 1px solid #e4e7ec;
  overflow-wrap: anywhere; }
th { overflow-wrap: normal; white-space: nowrap; }
td:last-child { overflow-wrap: normal; }
footer { margin-top: 48px; color: #4b5563; font-size: .9rem; }
.correggere { border-color: #b42318; } .correggere .pill, .tile.correggere { background: #fef3f2;
  color: #912018; }
.controllare { border-color: #b54708; } .controllare .pill, .tile.controllare { background: #fffaeb;
  color: #93370d; }
.a_posto { border-color: #067647; } .a_posto .pill, .tile.a_posto { background: #ecfdf3;
  color: #05603a; }
.non_coperto { border-color: #667085; } .non_coperto .pill, .tile.non_coperto { background: #f2f4f7;
  color: #344054; }
@media (max-width: 640px) { .summary { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media print { a { color: inherit; } .card { break-inside: avoid; } }
"""

_FOOTER = (
    "Il controllo confronta il documento con i testi consolidati di EUR-Lex, che sono "
    "documentazione: fanno fede solo i testi pubblicati nella Gazzetta ufficiale dell'Unione "
    "europea. I riferimenti sono trovati in automatico e uno scritto in modo insolito può sfuggire. "
    "Sentenze e linee guida delle autorità non sono lette. Non è un parere legale."
)
# What Normattiva says of its own texts (dati.normattiva.it, "Avviso legale") and
# the licence of its open data since 1 January 2026 ("Dati disponibili").
_FOOTER_ITALIAN = (
    "Le norme italiane sono lette su Normattiva, articolo per articolo. I testi di Normattiva non "
    "hanno carattere di ufficialità: l'unico testo ufficiale è quello pubblicato nella Gazzetta "
    "Ufficiale, che prevale in caso di discordanza. Una sentenza della Corte costituzionale può "
    "non cambiare il testo su Normattiva ed essere riportata solo nelle note sotto l'articolo: il "
    "controllo segnala gli articoli che ne hanno una, non la applica al testo."
)
# How much of the last wording of a repealed article a card shows.
_LAST_TEXT_CHARS = 1200
_NORMATTIVA_CREDIT = (
    '<p>Testi italiani: <a href="https://www.normattiva.it/">Normattiva</a>, dati aperti di '
    '<a href="https://dati.normattiva.it/">dati.normattiva.it</a>, licenza '
    '<a href="https://creativecommons.org/licenses/by/4.0/deed.it">Creative Commons CC BY 4.0</a>; '
    "riportati senza le note e i segni redazionali.</p>"
)


def _italian_date(iso: str | None) -> str:
    if not iso:
        return "non indicata"
    year, month, day = iso.split("-")
    return f"{day}/{month}/{year}"


def diff_html(before: str, after: str) -> str:
    """Word-level differences: removed words in <del>, added words in <ins>."""
    a, b = before.split(), after.split()
    parts: list[str] = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            words = a[i1:i2]
            if len(words) > 40:
                words = [*words[:15], "…", *words[-15:]]
            parts.append(escape(" ".join(words)))
            continue
        if op in ("delete", "replace"):
            parts.append(f"<del>{escape(' '.join(a[i1:i2]))}</del>")
        if op in ("insert", "replace"):
            parts.append(f"<ins>{escape(' '.join(b[j1:j2]))}</ins>")
    return " ".join(parts)


def _highlight(context: str, raw: str) -> str:
    tokens = raw.split()
    if tokens:
        m = re.search(r"\s+".join(map(re.escape, tokens)), context)
        if m:
            return (
                escape(context[: m.start()])
                + f"<mark>{escape(m.group(0))}</mark>"
                + escape(context[m.end() :])
            )
    return escape(context)


def _title(finding: Finding) -> str:
    provision = finding.provision.cited if finding.provision else finding.reference.raw
    return f"{finding.act_name}, {provision}"


def _diff_block(before: str, after: str, old: Version | None, new: Version | None) -> str:
    old_label = old.label if old else "testo precedente"
    new_label = new.label if new else "testo vigente"
    return (
        '<div class="diff">'
        f"<p><strong>Differenze tra il {escape(old_label)} e il {escape(new_label)}</strong></p>"
        f"<p>{diff_html(before, after)}</p></div>"
    )


def _official_label(finding: Finding) -> str:
    """ "Testo ufficiale", or for a statement the provision and version the passage is from."""
    if not finding.rule or finding.provision is None:
        return "Testo ufficiale"
    article = Provision(finding.provision.key).label
    version = f" ({finding.version.label})" if finding.version else ""
    return f"Testo vigente dell'{article}{version}"


def where(ref: Reference) -> str:
    """Where a reference is, as the reader of the document finds it: the line of the body,
    or the part of the document outside it ("nota a piè di pagina 2"), which Word shows
    without line numbers."""
    return ref.part.label if ref.part is not None else f"riga {ref.line}"


def where_title(ref: Reference) -> str:
    """``where``, at the start of a sentence: "Riga 4", "Nota a piè di pagina 2"."""
    text = where(ref)
    return text[:1].upper() + text[1:]


def where_column(findings: Sequence[Finding]) -> tuple[str, list[str]]:
    """The heading and the cells of the column that says where each finding is: the line
    numbers alone, unless one of them is outside the body."""
    if any(f.reference.part is not None for f in findings):
        return "Dove", [where(f.reference) for f in findings]
    return "Riga", [str(f.reference.line) for f in findings]


LOOSE_QUOTES_TITLE = "Passi tra virgolette non giudicati"
LOOSE_QUOTES_INTRO = (
    "Il controllo confronta una citazione di almeno 20 caratteri e quattro parole, vicina al suo "
    "riferimento. Questi passi non sono stati confrontati con un testo ufficiale, oppure non ci "
    "sono e non sembrano parole di una norma: il motivo è accanto a ciascuno. Se sono parole di "
    "una norma, vanno controllati a mano."
)


def loose_quote_line(quote: LooseQuote) -> str:
    """ "Riga 12 (nessun riferimento accanto): «...»", the first words of a long quote."""
    place = quote.part.label if quote.part is not None else f"riga {quote.line}"
    words = quote.text if len(quote.text) <= 160 else quote.text[:160].rsplit(" ", 1)[0] + " [...]"
    return f"{place[:1].upper()}{place[1:]} ({quote.why}): «{words}»"


def loose_quotes_line(quotes: Sequence[LooseQuote]) -> str:
    """How many quotes were not judged, in one sentence ("" when all were)."""
    if not quotes:
        return ""
    one = len(quotes) == 1
    return (
        f"{len(quotes)} {'passo' if one else 'passi'} tra virgolette non "
        f"{'giudicato' if one else 'giudicati'}: {'il motivo è' if one else 'i motivi sono'} nel "
        "rapporto."
    )


def unread_line(unread: Sequence[str]) -> str:
    """What the check did not read, in one sentence ("" when it read everything)."""
    return f"Non ho letto: {', '.join(unread)}." if unread else ""


UNREAD_ADVICE = "I riferimenti di legge scritti lì non sono controllati."


def older_answers_line(findings: Sequence[Finding]) -> str:
    """That some references were checked on an older answer of the official source, because it
    did not answer today ("" when it answered)."""
    days = [f.read_on for f in findings if f.read_on]
    if not days:
        return ""
    how_many = (
        "1 riferimento è controllato"
        if len(days) == 1
        else (f"{len(days)} riferimenti sono controllati")
    )
    oldest = _italian_date(min(days))
    return (
        f"Oggi EUR-Lex o Normattiva non hanno risposto: {how_many} su testi letti prima "
        f"({'il' if len(set(days)) == 1 else 'i più vecchi il'} {oldest}). Una modifica più "
        "recente non si vede: rilancia il controllo."
    )


def validity_not_said_line(findings: Sequence[Finding]) -> str:
    """That CELLAR did not say whether the act of some references called fine is still in force
    ("" when it did)."""
    found = [f for f in findings if f.status.group == "a_posto" and VALIDITY_NOT_SAID in f.notes]
    if not found:
        return ""
    one = len(found) == 1
    return (
        f"Per {len(found)} {'riferimento' if one else 'riferimenti'} a posto EUR-Lex non ha detto se "
        "l'atto è ancora in vigore: l'articolo di un atto abrogato può sembrare valido. Rilancia "
        "il controllo, oppure guarda l'atto su EUR-Lex."
    )


def link_text(finding: Finding) -> str:
    """The words of the link to the official text. Of an act of the Union no longer in force,
    or of an article that is gone, it opens the last text that has the provision."""
    if finding.act and not finding.act.eu:
        return "Testo vigente su Normattiva"
    return f"{'Testo vigente' if finding.version else 'Ultimo testo'} su EUR-Lex"


def _card(finding: Finding) -> str:
    ref = finding.reference
    parts = [
        f'<article class="card {finding.status.group}">',
        '<div class="card-head">',
        f'<span class="pill">{escape(finding.status.label)}</span>',
        f"<h3>{escape(_title(finding))}</h3></div>",
        f'<p class="where">{escape(where_title(ref))}: {_highlight(ref.context, ref.raw)}</p>',
    ]
    if finding.shows_quotes:
        for quote in ref.quotes:
            parts.append(f"<blockquote>Nel documento: «{escape(quote)}»</blockquote>")
    parts.append("<ul>" + "".join(f"<li>{escape(m)}</li>" for m in finding.messages) + "</ul>")
    if finding.official_quote:
        parts.append(
            f'<p class="official">{escape(_official_label(finding))}: '
            f"«{escape(finding.official_quote)}»</p>"
        )
    if finding.altered_quote and finding.official_quote:
        parts.append(
            '<div class="diff">'
            "<p><strong>Differenze tra la citazione nel documento e il testo ufficiale</strong></p>"
            f"<p>{diff_html(finding.altered_quote, finding.official_quote)}</p></div>"
        )
    text_now = finding.after_text
    if finding.before and text_now:
        parts.append(_diff_block(finding.before, text_now, finding.before_version, finding.version))
    elif finding.before:
        # A repealed article, or the words of a repealed comma: there is no text in
        # force to compare with, only the last one.
        label = finding.before_version.label if finding.before_version else "testo precedente"
        last = finding.before
        if len(last) > _LAST_TEXT_CHARS:
            last = last[:_LAST_TEXT_CHARS].rsplit(" ", 1)[0] + " [...]"
        lines = "<br>".join(escape(line) for line in last.split("\n"))
        parts.append(
            f'<div class="diff"><p><strong>Ultimo testo: {escape(label)}</strong></p>'
            f"<p>{lines}</p></div>"
        )
    if finding.url:
        parts.append(f'<p><a href="{escape(finding.url)}">{link_text(finding)}</a></p>')
    parts.append("</article>")
    return "".join(parts)


def _linked_title(finding: Finding) -> str:
    """The provision, linked to the text that was read when there is one."""
    title = escape(_title(finding))
    return f'<a href="{escape(finding.url)}">{title}</a>' if finding.url else title


def outcome(finding: Finding) -> str:
    """The outcome of a finding in a table, with the note that its act was deduced.

    "Riferimento valido" says the provision exists in the act: when the document does not
    write that act next to the reference, the reader has to see that it was deduced.
    """
    notes = list(finding.notes)
    if finding.reference.act_inferred and finding.act is not None:
        notes.insert(0, "atto dedotto dal contesto")
    if finding.read_on:
        notes.append(f"testo letto il {_italian_date(finding.read_on)}")
    return f"{finding.status.label} ({'; '.join(notes)})" if notes else finding.status.label


def _fine_table(findings: list[Finding]) -> str:
    heading, cells = where_column(findings)
    rows = "".join(
        "<tr>"
        f"<td>{escape(cell)}</td>"
        f"<td>{escape(f.reference.raw)}</td>"
        f"<td>{_linked_title(f)}</td>"
        f"<td>{escape(outcome(f))}</td>"
        "</tr>"
        for f, cell in zip(findings, cells, strict=True)
    )
    return (
        f"<table><thead><tr><th>{heading}</th><th>Nel documento</th><th>Norma</th><th>Esito</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def _not_read_table(findings: list[Finding]) -> str:
    heading, cells = where_column(findings)
    rows = "".join(
        "<tr>"
        f"<td>{escape(cell)}</td>"
        f"<td>{escape(f.reference.raw)}</td>"
        f"<td>{_linked_title(f)}</td>"
        f"<td>{escape(' '.join(f.messages))}</td>"
        "</tr>"
        for f, cell in zip(findings, cells, strict=True)
    )
    return (
        f"<table><thead><tr><th>{heading}</th><th>Nel documento</th><th>Norma</th><th>Perché</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def _page(title: str, body: str) -> str:
    footer = f"<p>{escape(_FOOTER)}</p><p>{escape(_FOOTER_ITALIAN)}</p>{_NORMATTIVA_CREDIT}"
    return (
        '<!doctype html><html lang="it"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{_CSS}</style></head>"
        f"<body><main>{body}<footer>{footer}</footer></main></body></html>"
    )


def _sources(check: DocumentCheck) -> str:
    """The texts a check was made on: "sui testi consolidati di EUR-Lex e ..."."""
    italian = any(f.act and not f.act.eu and f.version for f in check.findings)
    # ``read_in``: the act read for a reference that ended up without act.
    eu = any(
        (f.act and f.act.eu and f.version) or (f.read_in and f.read_in.eu) for f in check.findings
    )
    italian = italian or any(f.read_in and not f.read_in.eu for f in check.findings)
    if not eu and not italian:
        # No reference with an act the check reads: no text was read, and none is named,
        # unless the document has no reference at all (the check is on EUR-Lex by default).
        eu = not check.findings
    names = [
        *(["sui testi consolidati di EUR-Lex"] if eu else []),
        *(["sui testi vigenti di Normattiva"] if italian else []),
    ]
    return " e ".join(names)


def checked_line(check: DocumentCheck) -> str:
    """ "Controllato il 29/11/2026 sui testi consolidati di EUR-Lex.": when, and on what texts."""
    sources = _sources(check)
    return f"Controllato il {_italian_date(check.checked_on)}{f' {sources}' if sources else ''}."


def render_html(
    check: DocumentCheck, lock_name: str | None = None, recheck_command: str | None = None
) -> str:
    """The report of a document check.

    ``lock_name``: the file with the provisions cited, and ``recheck_command`` the command
    that checks it again, as the reader has to write it.
    """
    groups = {name: check.group(name) for name in GROUPS}
    tiles = "".join(
        f'<div class="tile {name}"><strong>{len(groups[name])}</strong>'
        f"<span>{_SUMMARY_LABELS[name]}</span></div>"
        for name in GROUPS
    )
    body = [
        '<header><p class="kicker">NormaAI, controllo del documento</p>',
        f"<h1>{escape(check.document or 'Documento')}</h1>",
        f'<p class="meta">{checked_line(check)} '
        f"Data del documento: {_italian_date(check.document_date)}.</p></header>",
        f'<section class="summary" aria-label="Riepilogo">{tiles}</section>',
    ]
    for line in (older_answers_line(check.findings), validity_not_said_line(check.findings)):
        if line:
            body.append(f'<p class="unread">{escape(line)}</p>')
    if check.unread:
        body.append(f'<p class="unread">{escape(unread_line(check.unread))} {UNREAD_ADVICE}</p>')
    if check.loose_quotes:
        body.append(
            f'<p class="unread">{escape(loose_quotes_line(check.loose_quotes))} '
            '<a href="#non-confrontati">Quali sono</a></p>'
        )
    if not check.findings:
        body.append("<p>Nel documento non ho trovato riferimenti ad articoli di legge.</p>")
    for name in ("correggere", "controllare"):
        if groups[name]:
            body.append(f"<section><h2>{GROUP_TITLES[name]}</h2>")
            body.extend(_card(f) for f in groups[name])
            body.append("</section>")
    if groups["a_posto"]:
        body.append(
            f"<section><h2>{GROUP_TITLES['a_posto']}</h2><p>{escape(FINE_INTRO)}</p>"
            f"{_fine_table(groups['a_posto'])}</section>"
        )
    if groups["non_coperto"]:
        body.append(
            f"<section><h2>{GROUP_TITLES['non_coperto']}</h2>"
            "<p>Il controllo legge le norme UE e, su Normattiva, leggi, decreti legislativi, "
            "decreti-legge, d.P.R., codici e Costituzione: questi riferimenti vanno controllati a "
            f"mano.</p>{_not_read_table(groups['non_coperto'])}</section>"
        )
    if check.loose_quotes:
        items = "".join(f"<li>{escape(loose_quote_line(q))}</li>" for q in check.loose_quotes)
        body.append(
            f'<section id="non-confrontati"><h2>{LOOSE_QUOTES_TITLE}</h2>'
            f"<p>{escape(LOOSE_QUOTES_INTRO)}</p><ul>{items}</ul></section>"
        )
    if check.own_articles:
        items = "".join(
            f"<li>{escape(where_title(ref))}: {escape(ref.raw)}</li>" for ref in check.own_articles
        )
        body.append(
            "<section><h2>Articoli del documento, non controllati</h2>"
            "<p>Questi riferimenti sono ad articoli del documento stesso (un contratto, delle "
            "condizioni generali), non di una legge: non sono confrontati con i testi ufficiali "
            f"e non sono sorvegliati.</p><ul>{items}</ul></section>"
        )
    if lock_name:
        watched = len({(f.act.key, f.article.key) for f in check.findings if f.act and f.article})
        registered = (
            "1 disposizione registrata" if watched == 1 else f"{watched} disposizioni registrate"
        )
        command = recheck_command or f"python scripts/check_document.py --ricontrolla {lock_name}"
        older = older_answers_line(check.findings)
        body.append(
            "<section><h2>Sorveglianza</h2>"
            f"<p>{registered} nel file <code>{escape(lock_name)}</code>, con il testo "
            f"{'che il controllo ha letto' if older else 'di oggi'}. Per sapere più avanti quali "
            "sono cambiate: "
            f"<code>{escape(command)}</code>.</p>"
            "</section>"
        )
    return _page(f"Controllo: {check.document}", "".join(body))


_CHANGE_TITLES = {
    "cambiato": "Cambiato",
    "soppresso": "Non c'è più",
    "non_disponibile": "Non controllato",
    "invariato": "Invariato",
}
_CHANGE_GROUPS = {
    "cambiato": "correggere",
    "soppresso": "correggere",
    "non_disponibile": "controllare",
    "invariato": "a_posto",
}


def render_recheck_html(lock: dict[str, object], changes: list[Change], today: str) -> str:
    """The report of a re-check: which provisions of a document changed since its lock file."""
    document = str(lock.get("documento") or "Documento")
    first_check = _italian_date(str(lock.get("controllato_il") or "") or None)
    counts = {code: sum(c.code == code for c in changes) for code in _CHANGE_TITLES}
    tiles = "".join(
        f'<div class="tile {_CHANGE_GROUPS[code]}"><strong>{counts[code]}</strong>'
        f"<span>{_CHANGE_TITLES[code].lower()}</span></div>"
        for code in _CHANGE_TITLES
    )
    body = [
        '<header><p class="kicker">NormaAI, ricontrollo delle disposizioni citate</p>',
        f"<h1>{escape(document)}</h1>",
        f'<p class="meta">Primo controllo il {escape(first_check)}; ricontrollo il '
        f"{_italian_date(today)}.</p></header>",
        f'<section class="summary" aria-label="Riepilogo">{tiles}</section>',
    ]
    for change in changes:
        entry = change.entry
        group = _CHANGE_GROUPS[change.code]
        refs = "; ".join(str(r) for r in entry.get("riferimenti", []))
        parts = [
            f'<article class="card {group}"><div class="card-head">',
            f'<span class="pill">{escape(_CHANGE_TITLES[change.code])}</span>',
            f"<h3>{escape(str(entry.get('nome')))}, {escape(str(entry.get('articolo')))}</h3></div>",
            f'<p class="where">Nel documento: {escape(refs)}</p>',
            f"<ul><li>{escape(change.message)}</li></ul>",
        ]
        if change.before and change.after:
            old_label = f"testo del {first_check}"
            parts.append(
                '<div class="diff">'
                f"<p><strong>Differenze tra il {escape(old_label)} e il "
                f"{escape(change.version.label if change.version else 'testo vigente')}</strong></p>"
                f"<p>{diff_html(change.before, change.after)}</p></div>"
            )
        if change.version:
            italian = entry.get("fonte") == "normattiva"
            url = change.version.url(str(entry.get("lingua") or "IT"))
            url = url if italian else at_provision(url, str(entry.get("chiave") or ""))
            where = "su Normattiva" if italian else "su EUR-Lex"
            parts.append(f'<p><a href="{escape(url)}">Testo vigente {where}</a></p>')
        parts.append("</article>")
        body.append("".join(parts))
    return _page(f"Ricontrollo: {document}", "".join(body))


def summary_lines(check: DocumentCheck) -> list[str]:
    """A short plain-text summary for the terminal.

    Statements (a sentence that states a rule as it was before an amendment)
    are counted apart from the provisions cited, and their lines quote the
    words that state the old rule.
    """
    counts = {name: len(check.group(name)) for name in GROUPS}
    statements = sum(1 for f in check.findings if f.rule)
    cited = len(check.findings) - statements
    head = (
        f"Controllo di {check.document or 'documento'} ({_italian_date(check.checked_on)}): "
        f"{'1 disposizione citata' if cited == 1 else f'{cited} disposizioni citate'}"
    )
    if statements:
        noun = "affermazione" if statements == 1 else "affermazioni"
        head += f", {statements} {noun} su norme cambiate"
    lines = [head + ".", ", ".join(f"{counts[n]} {_SUMMARY_LABELS[n]}" for n in GROUPS) + "."]
    for f in check.findings:
        if f.status.group in ("correggere", "controllare"):
            words = f" («{f.reference.raw}»)" if f.rule else ""
            lines.append(f"- {where(f.reference)}, {_title(f)}: {f.status.label}{words}")
    for line in (older_answers_line(check.findings), validity_not_said_line(check.findings)):
        if line:
            lines.append(line)
    if check.unread:
        lines.append(unread_line(check.unread))
    if check.loose_quotes:
        lines.append(loose_quotes_line(check.loose_quotes))
    return lines
