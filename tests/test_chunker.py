from local_rag_core.ingest.chunker import Chunker, count_tokens
from local_rag_core.ingest.loader import Document


def test_count_tokens():
    assert count_tokens("hello") == 1
    assert count_tokens("hello world") == 2

def test_chunker_basic():
    # Large max_chunk_size (50) groups small paragraphs together
    chunker_group = Chunker(min_chunk_size=10, max_chunk_size=50)
    doc = Document(
        text="This is paragraph 1.\n\nThis is paragraph 2.",
        metadata={"title": "Test Doc", "source_path": "test.txt", "section": "Intro"}
    )
    
    chunks_group = chunker_group.chunk_document(doc, pack_id="test_pack", source_type="private")
    assert len(chunks_group) == 1
    assert chunks_group[0].text == "This is paragraph 1.\n\nThis is paragraph 2."

    # Small max_chunk_size (8) forces them to split into separate chunks
    chunker_split = Chunker(min_chunk_size=2, max_chunk_size=8)
    chunks_split = chunker_split.chunk_document(doc, pack_id="test_pack", source_type="private")
    assert len(chunks_split) == 2
    assert chunks_split[0].text == "This is paragraph 1."
    assert chunks_split[1].text == "This is paragraph 2."

def test_chunker_long_paragraph_splits():
    # max_chunk_size = 15 tokens
    chunker = Chunker(min_chunk_size=5, max_chunk_size=15)
    long_text = "This is a sentence. This is another sentence. Here is a third one. And a fourth."
    
    doc = Document(text=long_text, metadata={"title": "Long"})
    chunks = chunker.chunk_document(doc, pack_id="test_pack", source_type="pack")
    
    assert len(chunks) > 1
    # Check that sentences are grouped but not exceeding the limit
    for chunk in chunks:
        assert count_tokens(chunk.text) <= 15
        assert chunk.source_type == "pack"
