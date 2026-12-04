# HIV-1 Drug Resistance Explorer

Educational tool. Takes an HIV-1 reverse transcriptase (RT) nucleotide sequence
in FASTA format and reports which antiretrovirals the virus is likely resistant
to, and why. **Not for clinical use.**

| Folder | What | Read first |
|---|---|---|
| [`frontend/`](frontend/) | React + Vite + TypeScript UI. Finished. | [`frontend/PRODUCT.md`](frontend/PRODUCT.md): scope, design, decisions |
| [`backend/`](backend/) | Python / FastAPI analysis service. In progress. | [`backend/README.md`](backend/README.md): API contract, pipeline, setup |

The two meet at one endpoint, `POST /analyze`, whose response shape is defined
in [`frontend/src/domain/types.ts`](frontend/src/domain/types.ts). The drug list
and penalties live in [`frontend/src/domain/rules.json`](frontend/src/domain/rules.json)
and are shared by both sides.

## Run

```
cd frontend && npm install && npm run dev        # http://localhost:5173
cd backend  && python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.txt
```
