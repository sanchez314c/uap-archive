# Contributing

Contributions welcome. This is a public-interest research project, not a commercial product.

## Getting Set Up

1. Fork and clone
2. Follow the Quick Start in [README.md](README.md)
3. Create a branch: `git checkout -b your-feature`

## Code Style

### Python (backend/)
- Python 3.11+, type hints on all functions
- asyncpg for database queries (no ORM)
- FastAPI routers in `backend/routers/`, one file per domain
- Pydantic models in `backend/models.py`
- Format with `black`, lint with `ruff`

### TypeScript (web/)
- Next.js App Router (no pages/ directory)
- React 19 with server components by default
- Tailwind CSS 4 for styling (no CSS modules)
- Zustand for client state
- `fetch()` directly against the API, no wrapper libs

### General
- No stubs, TODOs, or placeholder code in PRs
- No console.log/print statements left in (use proper logging)
- Keep functions under 50 lines when possible
- Write descriptive commit messages (what changed and why)

## PR Process

1. One feature or fix per PR
2. Include a description of what changed and why
3. If you add a new API endpoint, add it to [API.md](API.md)
4. If you change environment variables, update `.env.example`
5. Test locally before opening

## What to Work On

Good first contributions:
- Fixing data quality issues in sighting geocoding
- Adding new document sources to the catalog
- Frontend accessibility improvements
- Performance improvements on large queries
- Additional entity types for NER extraction

## Reporting Issues

Open a GitHub issue. Include:
- What you expected
- What happened instead
- Steps to reproduce
- Browser/OS if it's a frontend issue

## Data Contributions

If you have declassified UAP documents, FOIA responses, or sighting databases you'd like included:
1. Open an issue describing the source
2. Include provenance info (where it came from, any legal constraints)
3. We'll figure out the best way to ingest it

## License

By contributing, you agree your contributions are released under the MIT license.
