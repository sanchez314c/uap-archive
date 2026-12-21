#!/usr/bin/env bash
set -euo pipefail

ASSET_ROOT="/media/heathen-admin/RAID/Personal-Files/UAP-Files"
LOG="/media/heathen-admin/RAID/Development/Projects/portfolio/00-ACTIVE/uap-archive/data/logs/extraction.log"
mkdir -p "$(dirname "$LOG")"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG"; }

log "=== FULL EXTRACTION START ==="
log "Asset root: $ASSET_ROOT"
log "Available space: $(df -h /media/heathen-admin/RAID | tail -1 | awk '{print $4}')"

TOTAL=0
SUCCESS=0
FAILED=0

while IFS= read -r zipfile; do
    TOTAL=$((TOTAL + 1))
    zipdir=$(dirname "$zipfile")
    zipname=$(basename "$zipfile" .zip)

    # Extract to a directory named after the ZIP, adjacent to it
    extract_dir="${zipdir}/extracted/${zipname}"

    if [ -d "$extract_dir" ] && [ "$(ls -A "$extract_dir" 2>/dev/null)" ]; then
        log "SKIP (already extracted): $zipfile → $extract_dir"
        SUCCESS=$((SUCCESS + 1))
        continue
    fi

    mkdir -p "$extract_dir"

    zipsize=$(du -sh "$zipfile" | cut -f1)
    log "EXTRACTING [$TOTAL]: $zipfile ($zipsize) → $extract_dir"

    if unzip -q -o "$zipfile" -d "$extract_dir" 2>>"$LOG"; then
        filecount=$(find "$extract_dir" -type f | wc -l)
        extractsize=$(du -sh "$extract_dir" | cut -f1)
        log "  OK: $filecount files, $extractsize extracted"
        SUCCESS=$((SUCCESS + 1))
    else
        log "  FAILED: unzip returned non-zero for $zipfile"
        FAILED=$((FAILED + 1))
    fi

    # Log remaining disk space every 5 extractions
    if [ $((TOTAL % 5)) -eq 0 ]; then
        remaining=$(df -h /media/heathen-admin/RAID | tail -1 | awk '{print $4}')
        log "  Disk remaining: $remaining"
    fi

done < <(find "$ASSET_ROOT" -name "*.zip" -type f | sort)

log "=== EXTRACTION COMPLETE ==="
log "Total: $TOTAL | Success: $SUCCESS | Failed: $FAILED"
log "Final disk usage: $(df -h /media/heathen-admin/RAID | tail -1 | awk '{print $3 " used / " $4 " free"}')"

# Count total extracted files
total_files=$(find "$ASSET_ROOT" -path "*/extracted/*" -type f 2>/dev/null | wc -l)
log "Total extracted files: $total_files"
