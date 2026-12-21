# The UAP Archive — External Researcher Review

*Reviewer persona: PhD-level UAP researcher, 20 years working FOIA document archives. Daily user of The Black Vault, NUFORC, NICAP, Fold3 Blue Book, NARA RG 615, UFOSINT Explorer. Reviewed live site June 9, 2026.*

---

## Verdict

**Does it work?** Yes. Every page loads, search returns relevant results, the PDF viewer serves originals with SHA256 hashes, the map renders 132K+ points with filters, and the AI archivist produced a factually accurate, page-cited account of the 2004 Nimitz encounter. The plumbing is real.

**Is it good?** The bones are the best in the field. The execution has trust leaks that a working researcher hits within the first ten minutes.

**Does it stack up to its claims?** Not all of them. "The world's largest searchable collection" is indefensible: The Black Vault holds 3.8M pages; this archive's actual document corpus is 870 curated PDFs plus a 975GB NARA mirror and 83K images. The honest claim — *the only archive that unifies documents, sightings, imagery, video, and AI analysis in one searchable system* — is stronger than the inflated one, and it has the advantage of being true.

**Intuitive or revolutionary?** Intuitive, immediately. Revolutionary in ambition, not yet in execution. The revolutionary feature — cross-referencing 149K sightings against 14K documents against imagery — is implied by the architecture but absent from the product. Today the corpora live side by side; they don't talk to each other.

---

## What impressed me (vs. everything else I use)

1. **The AI archivist is the analysis layer the field has demanded since PURSUE.** Accurate Nimitz timeline, correct names (Day, Fravor, Slaight, VFA-41, Princeton/SPY-1), page-level source attributions. UFOSINT's Claude chat is the only comparable, and it's sightings-only. Nobody else has this over a document corpus.
2. **Search quality embarrasses the incumbents.** Hybrid FTS+semantic with page-level matching vs. Black Vault's keyword-only Elasticsearch, NUFORC's no-search-at-all, NICAP's link tree.
3. **SHA256 per document.** Integrity hashing is exactly the chain-of-custody direction the Sol Foundation crowd keeps asking for. Nobody else surfaces this.
4. **The famous Navy videos (FLIR, GIMBAL, GOFAST) with transcripts**, the 82,878-item NARA image archive, and a 40-agency source directory with international coverage (UK MoD, GEIPAN, Australian NAA, Canada, NZ).
5. **Modern, fast, dark, readable.** After 25 years of NICAP's 1997 HTML and NUFORC's data tables, this feels like the first archive built this decade.

## What breaks my trust (ten minutes in)

1. **Three different document counts.** Hero says 152,632 documents. Stats say 14,243 PDFs. Browse says 1,152 records. The real number of curated documents is 870. Inflating assets into "documents" is the same move PURSUE got crucified for in May. An archive's only currency is credibility.
2. **"MIXED" provenance on 34% of the PDF corpus.** My first question about any document is *where did this come from*. 296 of 870 PDFs answer "MIXED," with dates "Unknown." Post-PURSUE, provenance is the litmus test (Graves: "clear provenance, sensor context, metadata, chain of custody").
3. **A Jack Sarfatti "conscious AI" speculation paper ranked #1 (92%) for the Nimitz query**, visually indistinguishable from the DNI Preliminary Assessment. No credibility tiering: official / academic / press / fringe all wear the same badge.
4. **The AI's citations are dead text.** I cannot click "Testimony on UAP, p. 29" to verify. An unverifiable citation is an anecdote.
5. **Search results repeat the same document 4–5×** (one entry per chunk), and clicking one drops me on page 1 of a 390-page PDF instead of the matched page.
6. **"Most Referenced People": Casimir, Venus, Twitter, Mach, Facebook Messenger.** Uncleaned NER on the Insights page. If the entity data is garbage here, why would I trust it anywhere?
7. **The map told me NUFORC geocoding was "pending"** while its own API serves dense US clusters. Stale banner reporting the flagship dataset broken.
8. **Browse cards quoting Whisper hallucinations** ("you you you you you…") as document descriptions.
9. **The timeline omits the 2004 Nimitz encounter** — the case that created the modern era — and none of its 16 events link to a single document.
10. **No mobile navigation.** Sidebar renders off-canvas with no hamburger. Half my colleagues read on phones.

## Feature wishlist (ranked by research value)

| # | Feature | Why | Who has it |
|---|---------|-----|-----------|
| 1 | **Sighting ↔ document cross-referencing** | Connect a NUFORC report to the Blue Book case covering the same date/place. Nobody on earth ships this. | No one |
| 2 | **Case files** (incident-centric organization over documents) | Researchers think in cases (Roswell, 1952 DC, Nimitz), archives store by source. NICAP froze the only case-centric resource in 1997. | NICAP (frozen) |
| 3 | **Clickable AI citations → doc at page** | Verification is the entire job | No one |
| 4 | **Citation export + page permalinks** (Chicago/BibTeX, stable URLs) | We cite these archives in journals and litigation; bluebookarchive.org's death dangled citations across the literature | No one |
| 5 | **Provenance fields per doc** (acquisition URL, release batch, FOIA case #) | Black Vault's FOIA logs are the model | Black Vault |
| 6 | **Credibility tiers** (official / academic / press / fringe badges) | Sarfatti ≠ DNI | No one |
| 7 | **Bulk data + documented public API** | UFOSINT ships full SQLite + REST + MCP; NUFORC's refusal made it the villain | UFOSINT |
| 8 | **Entity drill-through** (click entity → all mentioning docs) | Insights is currently a dead end | No one |
| 9 | **OCR confidence indicators** | Black Vault admits "quality varies"; nobody quantifies | No one |
| 10 | **New-additions feed / RSS** | Archive freshness drives return visits | Black Vault (blog) |

## Comparison summary

| Resource | Wins over TUA | TUA wins |
|----------|--------------|----------|
| Black Vault | 3.8M pages, FOIA chain-of-custody, 30-year reputation | Search quality, AI layer, sightings+media integration, UX |
| NUFORC | Intake pipeline, report grading, 170K reports | Map/filter UX over NUFORC's own data, openness |
| UFOSINT | Open data (SQLite/REST/MCP), 618K deduped sightings | Documents, images, videos, AI over *documents* |
| NICAP | Case-centric organization, evidence hierarchies | Everything else |
| Enigma Labs | Mobile app polish, intake taxonomy, alerts | Research depth, documents, transparency |
| AARO/PURSUE | Official imprimatur | Search, metadata, usability — TUA is what PURSUE should have been |

**Bottom line:** I would bookmark it today, cite it cautiously, and check back monthly. Fix the honesty leaks and citation tooling and it becomes my first stop. Ship cross-referencing and case files and there is no second place.

---

*Review commissioned as part of the 2026-06-09 product audit. Gap closures implemented same session — see CHANGELOG.md.*
