# DOI Resolver Test Cases

This file contains a curated set of DOIs to test the DOI Resolver application.

The goal is to cover different types of scholarly objects and edge cases:
- journal articles
- datasets and software
- preprints
- biomedical records
- version relationships
- retractions / status changes
- identifier richness

DOIs are persistent identifiers used to uniquely identify research outputs such as articles, datasets, and software. :contentReference[oaicite:0]{index=0}

---

## 🧪 Core Test Set (Use These First)

### 1. Standard journal article (Crossref baseline)
DOI: `10.1038/nature12373`

Expected:
- clean metadata
- authors list
- journal info
- publication year
- possible references

Purpose:
- baseline correctness test
- verify standard metadata extraction

---

### 2. Biomedical article (PMC / Europe PMC mapping)
DOI: `10.1093/nar/gkab1014`

Expected:
- biomedical metadata
- possible PMC / PubMed links
- structured author affiliations

Purpose:
- test domain-specific enrichment
- test multiple identifiers (PMID/PMCID)

---

### 3. Software / dataset (DataCite / Zenodo)
DOI: `10.5281/zenodo.3727209`

Expected:
- type = software or dataset
- different metadata structure vs article
- creators instead of authors
- repository-style metadata

Purpose:
- test non-article handling
- test DataCite-style schema differences

---

### 4. Versioned dataset / relationships
DOI: `10.11578/dc.20190911.1`

Expected:
- related identifiers (isVersionOf / isDerivedFrom)
- multiple DOIs connected
- version chain behavior

Purpose:
- test relationship handling
- test graph-like DOI linking

---

### 5. Preprint DOI (arXiv)
DOI: `10.48550/arXiv.1706.03762`

Expected:
- preprint metadata
- minimal publisher structure
- possible differences vs journal article

Purpose:
- test non-publisher DOI
- test preprint vs article differences

---

### 6. Retracted article (status handling)
DOI: `10.1016/S0140-6736(20)31180-6`

Expected:
- retraction status
- conflict between sources possible
- warning indicators

Purpose:
- test status handling
- test conflict visualization
- test provenance importance

---

## 🔍 Additional Test Cases

### 7. Modern open-access article
DOI: `10.1038/s41598-021-96049-5`

Expected:
- OA status (via Unpaywall)
- publisher metadata
- multiple identifiers

Purpose:
- test OA detection
- test Unpaywall integration

---

### 8. Different publisher schema (Wiley)
DOI: `10.1002/smll.201703838`

Expected:
- slightly different metadata structure
- possible differences in author formatting

Purpose:
- test schema variation across publishers

---

## ⚠️ Edge Case Ideas (Optional Future Tests)

Use these patterns when expanding test coverage:

- DOI with missing abstract
- DOI with no authors returned
- DOI that exists in one source but not others
- DOI with multiple author name variants
- DOI with conflicting publication years
- DOI with multiple organization variants

---

## 🤖 Instructions for Codex / Testing

Use these DOIs to:

1. Create automated test cases for:
   - DOI normalization
   - connector responses
   - merge logic
   - comparison logic

2. For each DOI:
   - call all enabled connectors
   - store raw responses
   - verify normalized output structure
   - verify identifiers extraction
   - verify authors and organizations are parsed
   - verify provenance is stored

3. Validate:
   - no crashes when a source fails
   - partial results are returned
   - comparison logic runs for all fields
   - identifiers are grouped correctly

4. Optional:
   - snapshot test merged JSON output
   - snapshot test comparison results

---

## ✅ Minimal Test Set (for quick runs)

Use only these 4 for fast testing:
