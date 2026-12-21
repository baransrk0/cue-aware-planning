"""Similarity search over task instructions. Sentence-BERT when downloaded (scripts/get_models.sh), else TF-IDF."""
from __future__ import annotations

from pathlib import Path

import numpy as np

SBERT = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "minilm"


class MiniLM:
    """all-MiniLM-L6-v2 through ONNX Runtime: mean pooling and L2 normalisation, no PyTorch needed."""

    def __init__(self, folder: Path = MODEL_DIR):
        import onnxruntime
        from tokenizers import Tokenizer
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.net = onnxruntime.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])

    def __call__(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._one(t) for t in texts])

    def _one(self, text: str) -> np.ndarray:
        enc = self.tok.encode(text)
        n = min(sum(enc.attention_mask), 256)  # drops padding stored in the tokenizer file
        ids = np.array([enc.ids[:n]], np.int64)
        h = self.net.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids)})[0]
        v = h[0].mean(0)
        return v / np.linalg.norm(v)


class Retriever:
    def __init__(self, texts: list[str], kind: str = "auto"):
        if kind == "auto":
            kind = "sbert" if (MODEL_DIR / "model.onnx").exists() else "tfidf"
        self.kind = kind
        if kind == "sbert":
            self.encode = MiniLM()
        if self.kind == "tfidf":
            from sklearn.feature_extraction.text import TfidfVectorizer
            v = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(texts)
            self.encode = lambda t: v.transform(t).toarray()
        self.emb = self.encode(texts)

    def top(self, query: str, m: int) -> list[int]:
        sims = self.emb @ self.encode([query])[0]
        return [int(i) for i in np.argsort(-sims, kind="stable")[:m]]

    def diverse(self, m: int) -> list[int]:
        """One example per k-means cluster, nearest to its centre (Auto-CoT)."""
        from sklearn.cluster import KMeans
        km = KMeans(m, random_state=0, n_init=10).fit(self.emb)
        return [int(np.argmin(((self.emb - c) ** 2).sum(1))) for c in km.cluster_centers_]
