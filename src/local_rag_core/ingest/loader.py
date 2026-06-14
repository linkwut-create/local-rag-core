from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class Document(ABC):
    """Represents a loaded text segment or file with metadata."""
    def __init__(self, text: str, metadata: dict[str, Any]):
        self.text = text
        self.metadata = metadata

class BaseLoader(ABC):
    """Abstract base class for all document loaders."""
    @abstractmethod
    def load(self, file_path: Path) -> list[Document]:
        """Loads a file and parses it into a list of Document objects."""
        pass
