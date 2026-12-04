# Backend

Python / FastAPI service for the HIV-1 Drug Resistance Explorer. Not written yet.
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
  -> validate (one record with a header, DNA only, mixed bases flagged up to 5%,
               300-10,000 nt; full rules at the top of app/fasta.py)
  -> align to the HXB2 RT reference
  -> trim the protease overhang, keep RT codons
  -> translate and compare with the reference protein  -> mutations
  -> score each drug from the rule set                  -> drugs
  -> JSON
```

## Notes

- Use the same rule set as the frontend: `../frontend/src/domain/rules.json`.
  The scoring reference is `../frontend/src/domain/scoring.ts`.
- `sequence.nucleotides` must start at `codonOffset` and be a multiple of 3.
  `mutation.ntIndex` is an offset into that trimmed string.
- Allow the Vite dev origin (`http://localhost:5173`) in CORS.
- Frontend side: set `VITE_API_URL` in `frontend/.env.local`.
