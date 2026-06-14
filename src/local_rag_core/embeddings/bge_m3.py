import hashlib
import random

from local_rag_core.embeddings.base import Embedder


class BgeM3Embedder(Embedder):
    """BgeM3Embedder handles embedding text using the BAAI/bge-m3 model, with a stable fallback mock."""
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        device: str = "cpu",
        force_mock: bool = False,
        allow_download: bool = False,
    ):
        from local_rag_core.config import LOCAL_RAG_EMBEDDING_BACKEND

        self.model_name = model_name
        self.device = device
        self.allow_download = allow_download
        self.model = None

        # Env-var override: LOCAL_RAG_EMBEDDING_BACKEND=mock forces mock
        if LOCAL_RAG_EMBEDDING_BACKEND == "mock":
            force_mock = True
        self.force_mock = force_mock

        if not force_mock:
            try:
                from sentence_transformers import SentenceTransformer
                self.SentenceTransformerClass = SentenceTransformer
            except ImportError:
                self.force_mock = True

    def _lazy_load(self) -> None:
        if self.model is None and not self.force_mock:
            try:
                self.model = self.SentenceTransformerClass(
                    self.model_name,
                    device=self.device,
                    local_files_only=not self.allow_download,
                )
            except Exception as e:
                # Log a warning and fallback to mock to prevent crashing
                print(f"Warning: Failed to load BGE-M3 model ({e}). Falling back to mock embeddings.")
                self.force_mock = True

    def _generate_mock_vector(self, text: str, dimension: int = 1024) -> list[float]:
        """Generates a stable, word-based mock embedding vector supporting basic semantic overlap."""
        import re
        words = re.findall(r'\w+', text.lower())
        if not words:
            words = [text]
            
        accum_vec = [0.0] * dimension
        for word in words:
            h = hashlib.sha256(word.encode("utf-8")).digest()
            seed_val = int.from_bytes(h[:4], "big")
            
            # Use localized RNG to avoid interfering with global random state
            rng = random.Random(seed_val)
            word_vec = [rng.uniform(-1.0, 1.0) for _ in range(dimension)]
            for i in range(dimension):
                accum_vec[i] += word_vec[i]
        
        # Normalize vector to unit length (L2 norm)
        norm = sum(x * x for x in accum_vec) ** 0.5
        if norm > 0:
            accum_vec = [x / norm for x in accum_vec]
        return accum_vec

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self._lazy_load()
        if self.force_mock:
            return [self._generate_mock_vector(t) for t in texts]
            
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        # Convert numpy array to float lists
        return [e.tolist() for e in embeddings]

    def embed_query(self, query: str) -> list[float]:
        self._lazy_load()
        if self.force_mock:
            return self._generate_mock_vector(query)
            
        embedding = self.model.encode(query, normalize_embeddings=True)
        return embedding.tolist()
