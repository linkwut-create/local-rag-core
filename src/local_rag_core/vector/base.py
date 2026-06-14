from abc import ABC, abstractmethod
from typing import Any


class VectorStore(ABC):
    """Abstract base class representing a local vector database index."""
    
    @abstractmethod
    def add(
        self, 
        pack_id: str, 
        ids: list[str], 
        vectors: list[list[float]], 
        metadata: list[dict[str, Any]] | None = None
    ) -> None:
        """Adds a list of embeddings associated with chunk IDs and pack IDs to the store."""
        pass

    @abstractmethod
    def search(
        self, 
        query_vector: list[float], 
        limit: int = 8,
        scope_packs: list[str] | None = None
    ) -> list[tuple[str, float]]:
        """Searches for nearest neighbor vectors, returning a list of tuples containing (chunk_id, similarity_score)."""
        pass

    @abstractmethod
    def delete(self, pack_id: str, ids: list[str]) -> None:
        """Deletes selected chunk vectors from a pack."""
        pass

    @abstractmethod
    def delete_pack(self, pack_id: str) -> None:
        """Deletes all vectors and indexes belonging to a specific pack."""
        pass

    @abstractmethod
    def health(self) -> bool:
        """Returns True if the vector store is healthy and operational."""
        pass
