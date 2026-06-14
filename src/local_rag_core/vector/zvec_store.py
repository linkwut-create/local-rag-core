import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any

from local_rag_core.config import ZVEC_DIR
from local_rag_core.vector.base import VectorStore

# Try importing official zvec library
try:
    import zvec
    HAS_ZVEC = True
except ImportError:
    zvec = None
    HAS_ZVEC = False

class SimpleFlatVectorStore(VectorStore):
    """Fallback in-process vector store using pure-Python cosine similarity."""
    
    def __init__(self, base_dir: Path = ZVEC_DIR):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_pack_file(self, pack_id: str) -> Path:
        pack_dir = self.base_dir / pack_id
        pack_dir.mkdir(parents=True, exist_ok=True)
        return pack_dir / "index_fallback.json"

    def _load_pack_data(self, pack_id: str) -> dict[str, list]:
        file_path = self._get_pack_file(pack_id)
        if file_path.exists():
            try:
                with open(file_path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"ids": [], "vectors": [], "metadata": []}

    def _save_pack_data(self, pack_id: str, data: dict[str, list]) -> None:
        file_path = self._get_pack_file(pack_id)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def add(
        self, 
        pack_id: str, 
        ids: list[str], 
        vectors: list[list[float]], 
        metadata: list[dict[str, Any]] | None = None
    ) -> None:
        data = self._load_pack_data(pack_id)
        if metadata is None:
            metadata = [{} for _ in ids]
            
        for chunk_id, vec, meta in zip(ids, vectors, metadata):
            # De-duplicate: if chunk_id already exists, replace it
            if chunk_id in data["ids"]:
                idx = data["ids"].index(chunk_id)
                data["vectors"][idx] = vec
                data["metadata"][idx] = meta
            else:
                data["ids"].append(chunk_id)
                data["vectors"].append(vec)
                data["metadata"].append(meta)
                
        self._save_pack_data(pack_id, data)

    def search(
        self, 
        query_vector: list[float], 
        limit: int = 8,
        scope_packs: list[str] | None = None
    ) -> list[tuple[str, float]]:
        # Find which packs to search
        packs_to_search = []
        if scope_packs is not None:
            packs_to_search = scope_packs
        else:
            # Search all registered directories
            packs_to_search = [p.name for p in self.base_dir.iterdir() if p.is_dir()]

        candidates: list[tuple[str, float]] = []
        
        # Helper to compute cosine similarity
        q_norm = math.sqrt(sum(q * q for q in query_vector))
        if q_norm == 0:
            return []

        for pack_id in packs_to_search:
            data = self._load_pack_data(pack_id)
            for chunk_id, vec in zip(data["ids"], data["vectors"]):
                v_norm = math.sqrt(sum(x * x for x in vec))
                if v_norm == 0:
                    continue
                dot_product = sum(q * v for q, v in zip(query_vector, vec))
                similarity = dot_product / (q_norm * v_norm)
                candidates.append((chunk_id, similarity))

        # Sort descending by similarity score
        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates[:limit]

    def delete(self, pack_id: str, ids: list[str]) -> None:
        if not ids:
            return
        data = self._load_pack_data(pack_id)
        ids_to_delete = set(ids)
        retained = [
            (chunk_id, vector, metadata)
            for chunk_id, vector, metadata in zip(
                data["ids"], data["vectors"], data["metadata"]
            )
            if chunk_id not in ids_to_delete
        ]
        data["ids"] = [item[0] for item in retained]
        data["vectors"] = [item[1] for item in retained]
        data["metadata"] = [item[2] for item in retained]
        self._save_pack_data(pack_id, data)

    def delete_pack(self, pack_id: str) -> None:
        pack_dir = self.base_dir / pack_id
        if pack_dir.exists():
            shutil.rmtree(pack_dir, ignore_errors=True)

    def health(self) -> bool:
        return True


class ZvecStore(VectorStore):
    """VectorStore implementation wrapping the embedded Zvec engine, with fallback support."""
    
    def __init__(self, base_dir: Path = ZVEC_DIR):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Fallback to SimpleFlatVectorStore if official library is not installed
        if not HAS_ZVEC:
            self.delegate = SimpleFlatVectorStore(base_dir)
        else:
            self.delegate = None

    @staticmethod
    def _encode_id(chunk_id: str) -> str:
        return hashlib.blake2b(
            chunk_id.encode("utf-8"),
            digest_size=16,
        ).hexdigest()

    def add(
        self, 
        pack_id: str, 
        ids: list[str], 
        vectors: list[list[float]], 
        metadata: list[dict[str, Any]] | None = None
    ) -> None:
        if self.delegate:
            self.delegate.add(pack_id, ids, vectors, metadata)
            return

        if not ids:
            return

        dimension = len(vectors[0])
        pack_dir = self.base_dir / pack_id

        schema = zvec.CollectionSchema(
            name=pack_id,
            fields=zvec.FieldSchema(
                name="chunk_id",
                data_type=zvec.DataType.STRING,
            ),
            vectors=zvec.VectorSchema(
                name="embedding",
                data_type=zvec.DataType.VECTOR_FP32,
                dimension=dimension
            )
        )

        if pack_dir.exists():
            collection = zvec.open(path=str(pack_dir))
        else:
            collection = zvec.create_and_open(
                path=str(pack_dir),
                schema=schema,
            )
        
        docs = [
            zvec.Doc(
                id=self._encode_id(chunk_id),
                vectors={"embedding": vector},
                fields={"chunk_id": chunk_id},
            )
            for chunk_id, vector in zip(ids, vectors)
        ]
            
        collection.upsert(docs)
        collection.optimize()

    def search(
        self, 
        query_vector: list[float], 
        limit: int = 8,
        scope_packs: list[str] | None = None
    ) -> list[tuple[str, float]]:
        if self.delegate:
            return self.delegate.search(query_vector, limit, scope_packs)

        # Retrieve matching packs
        packs_to_search = []
        if scope_packs is not None:
            packs_to_search = scope_packs
        else:
            packs_to_search = [p.name for p in self.base_dir.iterdir() if p.is_dir()]

        results: list[tuple[str, float]] = []
        for pack_id in packs_to_search:
            pack_dir = self.base_dir / pack_id
            if not pack_dir.exists():
                continue
            
            try:
                # We open the index in read-only mode if exists
                collection = zvec.open(path=str(pack_dir))
                hits = collection.query(
                    zvec.Query(
                        field_name="embedding",
                        vector=query_vector,
                    ),
                    topk=limit,
                    output_fields=["chunk_id"],
                )
                for hit in hits:
                    results.append((hit.fields["chunk_id"], float(hit.score)))
            except Exception:
                # If pack index is empty or broken, skip it gracefully
                pass

        # Sort all results descending by score
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    def delete(self, pack_id: str, ids: list[str]) -> None:
        if not ids:
            return
        if self.delegate:
            self.delegate.delete(pack_id, ids)
            return

        pack_dir = self.base_dir / pack_id
        if not pack_dir.exists():
            return
        collection = zvec.open(path=str(pack_dir))
        collection.delete([self._encode_id(chunk_id) for chunk_id in ids])

    def delete_pack(self, pack_id: str) -> None:
        if self.delegate:
            self.delegate.delete_pack(pack_id)
            return

        pack_dir = self.base_dir / pack_id
        if pack_dir.exists():
            shutil.rmtree(pack_dir, ignore_errors=True)

    def health(self) -> bool:
        if self.delegate:
            return self.delegate.health()
        return HAS_ZVEC
