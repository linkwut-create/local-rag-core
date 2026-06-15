# Browser Extension Integration

Browser extensions connect to local-rag-core via HTTP API (not MCP).
The HTTP API allows both read and write operations with token authentication.

## API Endpoints Used

| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/health` | GET | None | Check system status |
| `/search` | POST | None | Retrieve relevant context before summarization |
| `/packs` | GET | None | List available packs |
| `/chunks/{id}` | GET | None | Get full page content by chunk ID |
| `/packs/build` | POST | Token | Ingest a new web page as a pack |
| `/packs/import` | POST | Token | Import a pre-built pack archive |

## Integration Flow

### 1. Pre-Summarization Context Retrieval

Before summarizing a web page, the extension queries local-rag-core for
related previously-saved content:

```
POST /search
{
  "query": "<page title + key sentences>",
  "limit": 5,
  "mode": "hybrid",
  "scope_packs": ["browser_saved"],
  "rerank": "bge"
}
```

This returns relevant chunks from previously saved pages, helping maintain
consistency across reading sessions.

### 2. Saving a Web Page

The user explicitly triggers "Save to local-rag-core". The extension:

1. Extracts main content (via Readability or similar)
2. Saves content as Markdown to a temporary directory
3. Calls the build API:

```
POST /packs/build
Authorization: X-Local-RAG-Token <token>
{
  "pack_id": "browser_saved",
  "source_dir": "/path/to/temp/page_content",
  "name": "Browser Saved Pages",
  "domain": "web",
  "description": "Pages saved from browser"
}
```

### 3. Temporary vs Permanent

- **Temporary page context**: The current page being read. The extension
  extracts text locally for immediate summarization without persisting.
- **Permanent pack**: User explicitly saves a page. Stored in
  `browser_saved` pack with full indexing.

### 4. Content Attribution

All retrieved chunks carry:
- `source_type`: "pack"
- `pack_id`: "browser_saved"
- `chunk_id`: content-hash stable ID
- `source_path`: original URL
- `score`: relevance score

## Security Rules

1. Never auto-save pages. User must explicitly trigger "Save".
2. Never index pages from sensitive domains (banking, email, etc.).
   Extension checks domain against blocklist before saving.
3. Write token is stored in extension settings, never hardcoded.
4. HTTP API runs on `127.0.0.1:8000` — not exposed to network.

## Configuration

```javascript
// Extension settings
{
  "localRagApiUrl": "http://127.0.0.1:8000",
  "localRagToken": "<your-local-rag-token>",
  "autoContextRetrieval": true,
  "sensitiveDomainPatterns": [
    "bank", "mail", "login", "oauth", "payment"
  ]
}
```

## Startup

```bash
# Start the HTTP API server
cd C:\Users\Zero\local-rag-core
set LOCAL_RAG_API_TOKEN=<your-token>
set LOCAL_RAG_ALLOWED_ROOTS=C:\Users\Zero\browser_pages
uvicorn local_rag_core.interfaces.api:app --host 127.0.0.1 --port 8000
```
