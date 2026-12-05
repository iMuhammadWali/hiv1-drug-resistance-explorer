# Backend

Python / FastAPI service for the HIV-1 Drug Resistance Explorer. The pipeline
is built one module per step (see [Progress](#progress)) and served by `app/main.py`.
The frontend in `../frontend` is finished and only needs this one endpoint.

## `POST /analyze`

Request:

```json
{ "fasta": ">patient_001\nCCTCAGGTC..." }
```

Success (`200`): an `AnalysisResponse`, exactly as typed in
`../frontend/src/domain/types.ts`.

Failure (`4xx`): `{ "detail": "<message a person can read>" }`. The UI shows it as written.

## What it does

```
FASTA text
  -> validate (one record with a header, DNA only, mixed bases flagged up to 10%,
               300-10,000 nt; full rules at the top of app/pipeline/fasta.py)
  -> align to the HXB2 RT reference
  -> trim the protease overhang, keep RT codons
  -> translate and compare with the reference protein  -> mutations
  -> score each drug from the rule set                  -> drugs
  -> JSON
```

## Progress

| Step | Module | Demo |
|---|---|---|
| 1. Validate | `app/pipeline/fasta.py` | `python -m app.demo validate <fasta>` |
| 2. Translate | `app/pipeline/translate.py` | `python -m app.demo translate <fasta>` |
| 3. Align | `app/pipeline/align.py` | `python -m app.demo align <fasta>` or `align --toy` |
| 4. QC | `app/pipeline/qc.py` | `python -m app.demo qc <fasta>` |
| 5. Mutations | `app/pipeline/mutations.py` | `python -m app.demo mutations <fasta>` |
| 6. Score | `app/pipeline/score.py` | `python -m app.demo score <fasta>` |
| 7. Analyze | `app/pipeline/analyze.py` | `python -m app.demo analyze <fasta>` (prints the JSON) |
| 8. API | `app/main.py` | `uvicorn app.main:app --reload --port 8000` |

## Layout

```
backend/
├── app/
│   ├── pipeline/      pure analysis steps, one module each, no I/O
│   ├── demo/          CLI that prints each step in colour (rich)
│   ├── main.py        the FastAPI app: POST /analyze, GET /health
│   ├── reference.py   loads data/reference.json
│   └── rules.py       loads data/rules.json
├── data/
│   ├── reference.json HXB2 (K03455.1) PR and RT, protein and nucleotides
│   └── rules.json     HIVDB 10.2 penalty scores for 3TC, FTC, TDF, EFV, NVP
├── scripts/
│   ├── build_reference.py   rebuilds reference.json from NCBI, checking landmarks
│   └── build_rules.py       rebuilds rules.json from the HIVDB algorithm XML
├── samples/
│   ├── stanford/      real Stanford HIVdb sequences, unchanged
│   └── altered/       copies changed on purpose: errors, and patient_001
└── tests/             pytest, one file per pipeline module
```

To rebuild the data: `.venv\Scripts\python -m scripts.build_reference` and
`.venv\Scripts\python -m scripts.build_rules`.

## Setup and run

From `backend/` (Windows shown; on macOS/Linux use `.venv/bin/python`):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python -m app.demo translate samples/stanford/AF088093.fasta
```

Run the API (the frontend's `.env.local` already points at port 8000):

```
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

## Notes

- Scores come from `data/rules.json` (HIVDB 10.2), not from the frontend's
  `../frontend/src/domain/rules.json`, which holds placeholder values in a flat
  shape that cannot express HIVDB's MAX groups, combinations or mixture rule.
- `sequence.nucleotides` holds one codon per RT position from `codonOffset`
  (inserted codons left out, a deleted one as `---`); `mutation.ntIndex` is an
  offset into it.
- CORS allows the Vite dev origin (`http://localhost:5173` and `127.0.0.1:5173`).
- Requests over 1 MB get 413. Nothing is written to disk.
- Frontend side: set `VITE_API_URL` in `frontend/.env.local`.
