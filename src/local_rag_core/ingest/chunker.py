import datetime
import hashlib

from local_rag_core.ingest.loader import Document
from local_rag_core.schemas import Chunk


def count_tokens(text: str) -> int:
    """Estimates or counts the number of tokens in a text string."""
    try:
        import tiktoken
        encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))
    except ImportError:
        # Fallback token estimation (1 token approx. 1 CJK char or 1.3 words)
        cjk_chars = 0
        for char in text:
            if '\u4e00' <= char <= '\u9fff' or '\u3040' <= char <= '\u30ff':
                cjk_chars += 1
        words = text.split()
        return cjk_chars + int(len(words) * 1.3)

class Chunker:
    def __init__(self, min_chunk_size: int = 500, max_chunk_size: int = 1000):
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size

    def chunk_document(self, doc: Document, pack_id: str, source_type: str) -> list[Chunk]:
        """Chunks a single document into smaller text blocks with metadata preserved."""
        text = doc.text
        paragraphs = text.split("\n\n")
        
        chunks_text: list[str] = []
        current_block: list[str] = []
        current_tokens = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
                
            para_tokens = count_tokens(para)
            
            # If a single paragraph is larger than max_chunk_size, recursively split it
            if para_tokens > self.max_chunk_size:
                # Flush existing block first
                if current_block:
                    chunks_text.append("\n\n".join(current_block))
                    current_block = []
                    current_tokens = 0
                
                # Split paragraph by sentences
                sentences = self._split_sentences(para)
                for sentence in sentences:
                    sentence_tokens = count_tokens(sentence)
                    if sentence_tokens > self.max_chunk_size:
                        # Character level split for extremely long sentence
                        sub_chunks = self._char_split(sentence)
                        chunks_text.extend(sub_chunks)
                    elif current_tokens + sentence_tokens > self.max_chunk_size:
                        chunks_text.append("\n\n".join(current_block))
                        current_block = [sentence]
                        current_tokens = sentence_tokens
                    else:
                        current_block.append(sentence)
                        current_tokens += sentence_tokens
            elif current_tokens + para_tokens > self.max_chunk_size:
                # Flush block and start new one
                chunks_text.append("\n\n".join(current_block))
                current_block = [para]
                current_tokens = para_tokens
            else:
                current_block.append(para)
                current_tokens += para_tokens
                
        if current_block:
            chunks_text.append("\n\n".join(current_block))
            
        now = datetime.datetime.now(datetime.UTC).isoformat()
        
        result_chunks: list[Chunk] = []
        for chunk_text in chunks_text:
            chunk_text = chunk_text.strip()
            if not chunk_text:
                continue
                
            # Keep identical text from different files as separate attributed chunks.
            checksum = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
            identity = "\0".join(
                [
                    str(doc.metadata.get("source_path") or ""),
                    str(doc.metadata.get("section") or ""),
                    chunk_text,
                ]
            )
            identity_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            chunk_id = f"{pack_id}:{identity_hash[:16]}"
            
            tok_count = count_tokens(chunk_text)
            
            chunk_obj = Chunk(
                chunk_id=chunk_id,
                pack_id=pack_id,
                source_type=source_type,
                title=doc.metadata.get("title"),
                text=chunk_text,
                source_path=doc.metadata.get("source_path"),
                url=doc.metadata.get("url"),
                page=doc.metadata.get("page"),
                section=doc.metadata.get("section"),
                language=doc.metadata.get("language"),
                token_count=tok_count,
                checksum=checksum,
                created_at=now
            )
            result_chunks.append(chunk_obj)
            
        return result_chunks

    def _split_sentences(self, text: str) -> list[str]:
        import re
        # Split text by sentence terminators (. ? ! 。 ？ ！)
        sentence_endings = re.compile(r'([^.?!。？！]+[.?!。？！]*)')
        matches = sentence_endings.findall(text)
        if not matches:
            return [text]
        return [m.strip() for m in matches if m.strip()]

    def _char_split(self, text: str) -> list[str]:
        # Fallback character level splitter (approx 2 chars per token)
        char_limit = self.max_chunk_size * 2
        sub_chunks = []
        for i in range(0, len(text), char_limit):
            sub_chunks.append(text[i:i+char_limit])
        return sub_chunks
