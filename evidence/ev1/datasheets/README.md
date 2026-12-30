# EV1 manufacturer datasheet evidence

Ten manufacturer PDFs were retrieved and checked on December 29–30, 2026. The manifest pins direct manufacturer URLs, resolved URLs, sizes, SHA-256 hashes, exact document revisions, variants, applicability limitations and security findings. The originals are **not included or licensed for public redistribution**. The repository's software license does not extend to vendor documents.

From this directory, obtain the pinned originals into a private local cache outside the repository:

```sh
python3 fetch_datasheets.py --list
python3 fetch_datasheets.py
# Explicit opt-in only for passive offline extraction of two flagged files:
python3 fetch_datasheets.py --include-review-required
```

Requires Python 3 and curl. A changed publisher file, unexpected redirect or hash mismatch is a failure, not an accepted substitute. Do not commit the retrieved PDFs or follow embedded links. The two flagged originals contain stale external file references from their publishers' document authoring tools; no JavaScript or embedded files were found in any of the ten. Static inspection is not a guarantee against malware. Use an updated, sandboxed offline PDF parser.

The data sheets cover motor drivers (DRV8256P, STSPIN820, MC33926), protection and power distribution (TPS2660, MF-R, DR-RDN20), conversion (DDR-30, R-78E), sensing (ACS724) and communications (TCAN1051HGV). Carrier-level ratings and limitations must be sourced from the linked exact Pololu module pages as applicable. These are source documents, not qualified system designs or executed validation evidence. No STEP files included.
