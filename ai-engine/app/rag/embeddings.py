from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from app.schemas import RepoFileInput

EMBEDDING_DIM = 384
TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}")


@dataclass
class CodeChunk:
    file_path: str
    symbol_name: str
    start_line: int
    end_line: int
    content: str
    embedding: list[float]


def compute_local_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic 384-d signed feature-hashing embedding for fast local semantic code search."""
    vec = [0.0] * dim
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def chunk_repository_files(files: list[RepoFileInput], chunk_lines: int = 45, overlap: int = 8) -> list[CodeChunk]:
    chunks: list[CodeChunk] = []
    for f in files:
        lines = f.content.splitlines()
        if not lines:
            continue
        step = max(1, chunk_lines - overlap)
        for i in range(0, len(lines), step):
            slice_lines = lines[i : i + chunk_lines]
            text = "\n".join(slice_lines)
            if not text.strip():
                continue
            chunks.append(
                CodeChunk(
                    file_path=f.path,
                    symbol_name=f"{f.path}:{i + 1}-{i + len(slice_lines)}",
                    start_line=i + 1,
                    end_line=i + len(slice_lines),
                    content=text,
                    embedding=compute_local_embedding(f"{f.path}\n{text}"),
                )
            )
    return chunks


def semantic_search(query: str, chunks: list[CodeChunk], top_k: int = 6) -> list[tuple[CodeChunk, float]]:
    q_vec = compute_local_embedding(query)
    scored = [(chunk, cosine_similarity(q_vec, chunk.embedding)) for chunk in chunks]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]
