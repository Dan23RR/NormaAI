# Contributing to NormaAI

Thank you for your interest in contributing to NormaAI! This document provides guidelines for contributing to the project.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/YOUR_USERNAME/NormaAI.git`
3. Create a feature branch: `git checkout -b feature/your-feature-name`
4. Set up the development environment (see README.md)

## Development Setup

```bash
# Install backend dependencies
poetry install

# Install frontend dependencies
cd frontend && npm ci && cd ..

# Configure environment. In .env set at least POSTGRES_PASSWORD (and the same
# password in DATABASE_URL and DATABASE_URL_SYNC), GRAFANA_PASSWORD, APP_SECRET_KEY.
# Locally docker-compose.override.yml publishes Postgres on 5433, Redis on 6380
# and Qdrant on 6335: use those ports in .env.
cp .env.example .env

# Start infrastructure
docker compose up -d postgres qdrant redis

# Generate JWT keys
openssl genrsa -out jwt_private.pem 2048
openssl rsa -in jwt_private.pem -pubout -out jwt_public.pem

# Initialize database
poetry run alembic upgrade head

# Run the server
poetry run uvicorn src.api.main:app --reload
```

## Code Standards

### Python (Backend)

- **Formatter:** ruff format (line length 100)
- **Linter:** ruff check
- **Type checker:** mypy (`strict = true` in `pyproject.toml`; CI blocks only on the ten modules of its strict gate, see `.github/workflows/ci.yml`)
- **Docstrings:** Required for all public modules, classes, and functions
- **Tests:** pytest with async support

```bash
# Check your code before committing
ruff check src/ tests/
ruff format src/ tests/
mypy src/ --ignore-missing-imports --no-strict-optional
pytest tests/ -v --cov=src
```

### TypeScript (Frontend)

- **Framework:** Next.js 16 with App Router, next-intl (Italian and English)
- **Style:** Tailwind CSS
- **Type checking:** strict TypeScript
- **Tests:** vitest

```bash
cd frontend
npx tsc --noEmit
npx vitest run
npm run build
```

## Submitting Changes

1. Ensure all tests pass locally
2. Write clear, descriptive commit messages
3. Push to your fork and open a Pull Request
4. Describe what your PR does and why
5. Link any related issues

### Commit Messages

Use conventional commit style:

- `feat: add CSRD Article 29 threshold detection`
- `fix: correct EUR-Lex SPARQL query for amendments`
- `docs: update API endpoint documentation`
- `test: add integration tests for gap analysis`
- `refactor: extract LLM retry logic into shared module`

## Areas for Contribution

We welcome contributions in these areas:

- **New EU frameworks:** Adding support for additional regulatory frameworks
- **Retrieval quality:** Improving hybrid search accuracy and chunking strategies
- **Frontend:** Dashboard components, visualizations, UX improvements
- **Testing:** Expanding test coverage, adding integration tests
- **Documentation:** API docs, usage examples, regulatory guides
- **Localization:** Improving i18n support (currently Italian and English; every key of `frontend/messages/it.json` must exist in `en.json`)
- **Performance:** Caching, query optimization, batch processing

## Known debts

Found in the review of 28 December 2026 and left as they are:

- `_link_acts`, in `src/document_check/extract.py`, is one function of more than 700 lines. Its tests
  are many, but it is hard to change for anybody who did not write it.
- About 620 lines of Python are never used by the product: `src/agents/workflow_presets_loader.py` and
  `src/nlp/chunking/parent_retriever.py`. Another 650, in `src/nlp/processing/`, read the documents
  uploaded for the answers, a function that is closed: the pipeline builds their processor when it
  starts and `GET /processors` says which engines are there, but only the tests give it a document.
  `normaai_test_framework/` is not used either. The scheduler (`src/crawler/scheduler.py`) starts only when
  `ACQUISITION_SCHEDULER_ENABLED` is on, and then updates nothing.
- `docling` brings more than 50 packages and about 850 MB, for that closed function. The document check
  alone needs only `requirements-check.txt`.
- `langchain`, `passlib`, `factory-boy` and `arize-phoenix` are declared and never imported.
- The type check that can stop the CI covers ten modules, none of them in `src/document_check/`.
- The CI does not check the format of `scripts/` and `alembic/`.

## Reporting Issues

When filing an issue, include:

- A clear title and description
- Steps to reproduce (if applicable)
- Expected vs actual behavior
- Python/Node version and OS

## Code of Conduct

Be respectful and constructive. We're building tools to help companies navigate complex regulations - collaboration and clarity matter.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
