from pathlib import Path

from local_rag_core.ingest.loader import BaseLoader, Document


class TextLoader(BaseLoader):
    """Loads plain text files as a single Document."""
    def load(self, file_path: Path) -> list[Document]:
        file_path = Path(file_path).resolve()
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
            
        with open(file_path, encoding="utf-8", errors="replace") as f:
            text = f.read()
            
        metadata = {
            "source_path": str(file_path),
            "title": file_path.name,
            "file_type": "txt"
        }
        return [Document(text=text, metadata=metadata)]
