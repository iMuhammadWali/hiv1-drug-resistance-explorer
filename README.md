# HIV-1 Drug Resistance Explorer

Educational tool. Takes an HIV-1 reverse transcriptase (RT) nucleotide sequence
in FASTA format and reports which antiretrovirals the virus is likely resistant
to, and why. **Not for clinical use.**

| Folder | What | Read first |
|---|---|---|
| [`frontend/`](frontend/) | React + Vite + TypeScript UI. Finished. | [`frontend/PRODUCT.md`](frontend/PRODUCT.md): scope, design, decisions |
| [`backend/`](backend/) | Python / FastAPI analysis service. | [`backend/README.md`](backend/README.md): API contract, pipeline, setup |

The two meet at one endpoint, `POST /analyze`, whose response shape is defined
in [`frontend/src/domain/types.ts`](frontend/src/domain/types.ts). Drug scores
come from the backend (Stanford HIVDB 10.2 rules in
[`backend/data/rules.json`](backend/data/rules.json)); the UI computes none.

## Run

From the repository root, in PowerShell:

```
.\start.ps1          # sets up anything missing, starts both servers, opens http://localhost:5173
.\start.ps1 -Stop    # stops both servers
```

The first run creates `backend\.venv`, installs the Python and npm packages and
creates `frontend\.env.local`. If PowerShell refuses to run scripts, use
`powershell -ExecutionPolicy Bypass -File .\start.ps1` once.
