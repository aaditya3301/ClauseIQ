# ClauseIQ

An LLM-powered document query system. It processes large documents, retrieves relevant clauses, and generates accurate answers for insurance, legal, HR, and compliance use cases.

## Features

* PDF and DOCX document processing
* Semantic search using embeddings
* Context-aware answers using OpenAI
* Clause-level source traceability
* Pinecone vector database with in-memory fallback
* FastAPI-based scalable backend

## Tech Stack

* **Backend:** FastAPI
* **LLM:** OpenAI GPT
* **Embeddings:** Sentence Transformers
* **Vector Database:** Pinecone
* **Document Processing:** PyPDF2, python-docx

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/aaditya3301/ClauseIQ.git
cd ClauseIQ
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file:

```env
OPENAI_API_KEY=your_openai_api_key
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=gcp-starter
API_TOKEN=your_generated_api_token
```

Pinecone is optional. The system uses in-memory storage if it is not configured. Generate your own API token, set it in the environment, and keep credentials out of Git.

### 4. Run the application

```bash
python main.py
```

API URL:

```text
http://localhost:8001
```

## API Endpoint

```http
POST /hackrx/run
```

## Example Request

```bash
curl -X POST "http://localhost:8001/hackrx/run" \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "documents": "https://example.com/policy.pdf",
    "questions": [
      "What is the grace period for premium payment?",
      "What is the waiting period for pre-existing diseases?"
    ]
  }'
```

## Architecture

```text
Document
   ↓
Text Extraction
   ↓
Chunking and Embeddings
   ↓
Vector Search
   ↓
LLM Response
```

Recommended production command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```
