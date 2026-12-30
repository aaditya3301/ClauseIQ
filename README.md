# ClauseIQ

Search a document, ask questions and check the original passages. The browser interface and JSON API run together in one Python process. Supports text-based PDFs, DOCX (including tables), UTF-8 text and HTML.

[Install on Ubuntu or Amazon EC2](DEPLOYMENT_GUIDE.md)

## Choose a mode

- **Local search** runs without a provider key. Word overlap weighted by document frequency ranks passages. The first result is a verbatim excerpt. No generated answers or external vector database.
- **AI answers** requires GEMINI_API_KEY. The default Vertex AI express mode ranks passages locally and sends the question and up to five passages to Gemini. For short documents this may include the entire text. Use GEMINI_PROVIDER=developer only with a Gemini Developer API key. That option also sends all passages for semantic embeddings. Each submission repeats this work and can incur API charges. Only use documents approved for this processing.

Passages stay separate per request. There is no application database. The retrieval score measures similarity, not correctness. Review the cited source text, especially for consequential decisions. Scanned PDFs require OCR first.

## Local start

Use Python 3.12. From a Bash shell in the repository run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf '%s\n' "$API_TOKEN"  # private terminal only
python main.py
```

Open http://127.0.0.1:8001 and enter the generated token. For a persistent configuration copy .env.example to .env and set a long random API_TOKEN there instead of exporting it. Keep secrets out of version control. Restart after changes.

Try a TXT file containing “Either party may terminate with 30 days of written notice.” Ask “How many days of notice are required?” Expand the result to inspect the passage.

## API v2

GET /health reports token configuration and mode. It does not check provider billing or availability. GET /docs lists routes. Both POST routes require a bearer token.

```bash
curl --fail-with-body -H "Authorization: Bearer $API_TOKEN" \
  --data-binary @terms.pdf -H "Content-Type: application/pdf" \
  'http://127.0.0.1:8001/api/v1/upload?filename=terms.pdf&question=What%20notice%20is%20required'
```

POST /api/v1/query accepts JSON with a single HTTPS URL in "documents" and a list of 1–10 strings in "questions". Set DOCUMENT_HOSTS to a comma-separated list of exact trusted hostnames you control to enable URL retrieval. Redirects are disabled. Uploads work with the default empty list.

Responses contain mode, answers, processing_time in seconds, relevance_scores and sources grouped by question. Each source includes a location and text. Migrate old clients to these routes and fields. Earlier routes and shared indexes are retired.

Limits per request include 5 MiB per file, 200 PDF pages, 300 passages and 500 characters per question. Only use trusted files. Run tests with `python -m unittest -v`. Provider tests use simulated responses.
