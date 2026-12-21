# Version Pins

Packages intentionally held back from latest. Review periodically.

| Package | Pinned | Latest | Reason |
|---------|--------|--------|--------|
| eslint | ^9.39.4 | 10.x | Major version. Flat config API changes likely break eslint.config.mjs. Test migration separately. |
| @eslint/js | ^9.39.4 | 10.x | Peer dep of eslint. Must stay on same major. |
| pdfjs-dist | ^5.7.284 | 6.x | Major version. PDF viewer API changes could break /doc/[id] inline iframe + worker setup. Test separately. |

## Python (pip)

No direct deps held back. Transitive deps (nvidia-*, grpcio, starlette) managed by their parent packages. Do not bump independently.

## Last reviewed: 2026-06-08
