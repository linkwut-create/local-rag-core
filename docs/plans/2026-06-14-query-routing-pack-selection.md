# Implementation Plan: Query Routing & Automatic Pack Selection (v0.7.0)

This plan outlines the design and implementation tasks to add query routing and automatic pack selection to `local-rag-core`.

---

## 1. Goal
Automatically determine which registered packs are relevant to a user's search query when the user does not specify a strict search scope (`scope_packs` is `None`). This reduces retrieval noise, improves search speed, and provides better context relevance for code assistants.

---

## 2. Design

1. **Pack Metadata Registry**:
   - Fetch all enabled packs from the SQLite database.
   - For each pack, extract the `pack_id`, `name`, `domain`, and `description`.
   
2. **Query Routing Heuristics**:
   - **Keyword overlap**: If any token in the query matches the pack's `domain` or `name` words, select the pack immediately.
   - **Semantic similarity**: Compute the embedding vector of the query and the pack's description string (cached in memory). If the cosine similarity exceeds a threshold (e.g. `0.35`), select the pack.

3. **Routing Integration**:
   - Integrate the router into `RetrieverService.search()`.
   - If the user calls search with `scope_packs=None`, automatically route the query.
   - If any packs are selected by the router, restrict the search scope to those packs. Otherwise, fall back to searching all packs (to avoid zero-recall).

---

## 3. Step-by-Step Implementation Tasks

### Task 1: Create `QueryRouter` class
- **File**: Create `src/local_rag_core/retrieve/router.py`.
- **Logic**: Fetch packs, check keywords, compute semantic similarities, and cache embeddings.

### Task 2: Write Unit Tests for `QueryRouter`
- **File**: Create `tests/test_router.py`.
- **Test cases**:
  - Routing query with keyword overlap (e.g., query "fastapi background" routes to `fastapi_docs`).
  - Routing query with semantic overlap (e.g., query "web framework endpoints" routes to `fastapi_docs` based on description).
  - No matching packs (returns empty list).

### Task 3: Integrate `QueryRouter` into `RetrieverService`
- **File**: Modify `src/local_rag_core/retrieve/hybrid.py`.
- **Logic**: Instantiate `QueryRouter` in `__init__`, and call it inside `search` if `scope_packs` is `None`.

### Task 4: Add Integration Tests for Routed Search
- **File**: Create/Append to `tests/test_hybrid_search.py`.
- **Test cases**:
  - Test searching without specifying `scope_packs` correctly routes and returns only relevant pack documents.

---

## 4. Verification Checkpoints

1. Run `pytest tests/test_router.py` to verify unit routing logic.
2. Run `pytest tests/test_hybrid_search.py` to verify retriever integration.
3. Run the full suite using `pytest` to guarantee zero regressions.
