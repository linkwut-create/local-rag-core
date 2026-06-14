from abc import ABC, abstractmethod


class Embedder(ABC):
    """Abstract base class representing a text embedding generator."""
    
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Computes embeddings for a list of document texts."""
        pass

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Computes the embedding for a single search query."""
        pass
