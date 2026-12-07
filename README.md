# Redhill Ask

**A grounded question-answering assistant that cites its sources.**
Case Study 86 · CO3 · RAG Question-Answering Assistant · Redhill Cooperative Dairy Federation

Upload PDF or TXT documents, ask a question, and get a short answer where every fact carries a numbered
citation `[1]`. Click a citation to see the exact passage with **document, page and section**. If the
documents do not contain the answer, the assistant says so instead of guessing.

**Team, Group 1:** Mahesh Rajpurohit · Kirthish Shetty · Akash Chauhan · Yash Joshi

---

## Features

- **Verified citations.** Every `[n]` is checked against the chunks that were actually retrieved. Invented or missing citations get a red warning. Different citation styles (`[Source 1]`, `[1, 2]`, `[1-3]`) are normalised automatically.
- **"Not in the documents" behaviour.** Out-of-scope questions are declined politely, with no guessing.
- **Version-aware retrieval.** Documents of the same series (for example *Payment Circular*) are grouped. Current questions prefer the newest circular; "last year" or "previous" questions prefer the older one.
- **Choose your AI model.** Groq, OpenAI, Google Gemini, Anthropic Claude, or any OpenAI-compatible custom endpoint (Ollama, LM Studio, vLLM). Every provider has a *Custom model* option and a *Test connection* button.
- **Session-only keys.** The provider, model and any key you paste are kept in `sessionStorage` and disappear when the tab closes.
- **Server default.** One default Groq key and model live in the `.env` file. Pick Groq, leave the key box empty, and it just works. The default key never reaches the browser.
- **Test lab.** One click generates 30 answerable + 10 unanswerable questions. Edit them, run all, and get an automatic pass or fail with a reason, a manual verdict, a failure cause (retrieval miss, prompt problem, model error), stats cards and a CSV export.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows: copy .env.example .env
# edit .env and set GROQ_API_KEY=gsk_...   (free key: https://console.groq.com)

python run.py
```

Open **http://127.0.0.1:8000**. Interactive API docs are at **/docs**.

On first open in a tab, the app asks which provider and model to use. Groq is preselected with the
default from `.env`, so you can click **Save & start** straight away.

## Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | *(empty)* | Default key, used when Groq is chosen and no key is pasted in the UI |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Default Groq model |
| `TOP_K` | `5` | Chunks retrieved per question (adjustable in the UI) |
| `MAX_UPLOAD_MB` | `15` | Upload size limit per file |
| `LOG_LEVEL` | `INFO` | Logging level |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Server address |
| `CORS_ORIGINS` | *(empty)* | Comma-separated origins, only if the frontend is hosted elsewhere |

Never commit `.env` (it is already in `.gitignore`).

## Using the app

1. **Assistant page.** Sample dairy by-laws and circulars are preloaded. Drop your own PDF or TXT files in the Library panel. Ask a question, then click the blue citation numbers to jump to the source passage.
2. **Test lab page.** Press *Generate 30 + 10 questions*, edit if needed, press *Run all*, review each row, and export the CSV test sheet.
3. **Header files.** For version handling on your own documents, add `Series: Payment Circular` and `Date: 2025-04-01` lines at the top of the first page (or put the date in the file name). TXT files can mark pages with `[[Page 2]]`.

## Project structure

```
app/
  main.py            application factory (wires store, routes, static frontend)
  config.py          settings loaded from .env
  schemas.py         request / response models
  api/routes.py      HTTP endpoints; builds the LLM for each request
  core/              framework-free logic
    ingest.py        PDF/TXT extraction, metadata, version tagging, chunking
    retrieval.py     BM25 + version-aware re-ranking
    prompts.py       system prompt (citation and refusal rules)
    llm.py           clients for Groq, OpenAI, Gemini, Claude and custom endpoints
    citations.py     citation normalisation, refusal detection, verification
    rag.py           pipeline: retrieve -> prompt -> generate -> verify
    store.py         document store, JSON persistence, index rebuild
    testlab.py       test-question generation
data/sample/         sample dairy by-laws and circulars
frontend/            index.html (assistant), tests.html (test lab), css/, js/
tests/               pytest unit and API tests
docs/                project documentation
```

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Server status and default model |
| GET | `/api/providers` | Providers, model lists and the server default |
| POST | `/api/llm/test` | Check the chosen provider, key and model |
| GET / POST | `/api/documents` | List / upload documents |
| POST | `/api/documents/sample` | Reload the sample documents |
| DELETE | `/api/documents/{id}` | Remove a document |
| POST | `/api/ask` | Ask a question, returns answer, citations and sources |
| POST | `/api/tests/generate` | Generate the 30 + 10 test questions |

The chosen model is sent per request in the headers `X-LLM-Provider`, `X-LLM-Model`, `X-LLM-Key`
and `X-LLM-Base-URL`. Without them the server uses the Groq default from `.env`.

## Tests and Docker

```bash
pip install -r requirements-dev.txt
pytest

docker build -t redhill-ask .
docker run --env-file .env -p 8000:8000 redhill-ask
```

## Security notes

- Keys pasted in the browser travel to the server in request headers. Use **HTTPS** if you deploy this beyond localhost.
- The *Custom* provider lets the server call any URL you type. Restrict it (or remove it) before exposing the app publicly.
- There are no user logins; this is a project demo, not a multi-tenant service.

## Troubleshooting

| Problem | Fix |
|---|---|
| "No API key for Groq" | Set `GROQ_API_KEY` in `.env` and restart, or paste a key in the Model window |
| A model name is rejected | Choose *Custom model...* and type the provider's current model name |
| `429` / rate-limit messages | The app retries automatically; on free tiers, run fewer questions at a time |
| PDF upload fails with "no text layer" | The PDF is a scan; use a text-based PDF (OCR is not included) |
| Answers always decline | Check that documents are loaded in the Library panel and try a larger top-k |

## Limitations

- Retrieval is BM25 (keywords), not semantic search, so a paraphrased question can miss the right passage.
- The document store is a JSON file with an in-memory index, which is fine for a federation-sized corpus but not for very large ones.
- Citation checking proves that a cited source exists, not that the sentence is true. That is why the Test lab includes a manual review column.