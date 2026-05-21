BACKEND_PORT ?= 47143

.PHONY: catalog index-nara ocr chunk video-process transcribe embed companion sightings backend frontend all

catalog:
	python3 scripts/01_catalog.py

index-nara:
	python3 scripts/01b_index_nara.py

ocr:
	python3 scripts/02_ocr.py

chunk:
	python3 scripts/03_chunk.py

video-process:
	python3 scripts/04_video_process.py

transcribe:
	python3 scripts/05_video_transcribe.py

embed:
	python3 scripts/09_embed.py

companion:
	python3 scripts/07_companion_gen.py

sightings:
	python3 scripts/10_ingest_sightings.py

backend:
	python3 -m uvicorn backend.main:app --host 0.0.0.0 --port $(BACKEND_PORT) --reload

frontend:
	cd web && npm run dev

all: catalog index-nara ocr chunk video-process embed companion sightings
