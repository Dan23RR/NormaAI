"""The page at ``/`` of the API: what this is, and where the documentation is."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from src.config import get_settings

router = APIRouter(include_in_schema=False)

# The links to the interactive docs, which production does not serve.
_DOCS_LINKS = """<p><a href="/docs">API docs</a> | <a href="/redoc">ReDoc</a></p>
"""

LANDING_HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NormaAI API</title>
</head>
<body>
<h1>NormaAI API</h1>
<p>An open-source prototype. It checks the legal references of a document against the texts in
force, and answers questions on a corpus of EU acts.</p>
{_DOCS_LINKS}<p><a href="https://normaai.org">normaai.org</a> |
<a href="https://github.com/Dan23RR/NormaAI">Code</a></p>
</body>
</html>"""


@router.get("/", response_class=HTMLResponse)
async def landing_page():
    """Serve the page (without the docs links in production)."""
    if get_settings().api_docs_enabled:
        return HTMLResponse(content=LANDING_HTML)
    return HTMLResponse(content=LANDING_HTML.replace(_DOCS_LINKS, ""))
