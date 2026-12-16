"""
STEP 5-7 of the RAG pipeline: Retrieve -> Augment -> Generate.

Hybrid retrieval = semantic search (Chroma vectors) + keyword search (BM25),
merged with Reciprocal Rank Fusion. Then the best recalls are pasted into a
prompt and a free LLM (Groq or local Ollama) writes a cited safety verdict.
"""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import requests
from dotenv import load_dotenv

from ingest import COLLECTION, DATA_DIR, DB_DIR, EMBED_MODEL

load_dotenv()


# ---------------------------------------------------------------- loaders (cached)
@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=1)
def _collection():
    import chromadb
    return chromadb.PersistentClient(path=str(DB_DIR)).get_collection(COLLECTION)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@lru_cache(maxsize=1)
def _bm25():
    from rank_bm25 import BM25Okapi
    chunks = json.loads((DATA_DIR / "chunks.json").read_text(encoding="utf-8"))
    return BM25Okapi([_tokenize(c["text"]) for c in chunks]), chunks


# ---------------------------------------------------------------- 5. RETRIEVE
def retrieve(query: str, k: int = 6, min_year: int | None = None) -> list[dict]:
    """Return the top-k distinct recalls for a query using hybrid search."""
    pool = k * 5
    where = {"year": {"$gte": min_year}} if min_year else None

    # (a) semantic: finds "magnet set" when you typed "magnetic building blocks"
    qvec = _embedder().encode([query], normalize_embeddings=True).tolist()
    res = _collection().query(query_embeddings=qvec, n_results=pool, where=where)
    semantic = [
        {"id": i, "text": t, "meta": m}
        for i, t, m in zip(res["ids"][0], res["documents"][0], res["metadatas"][0])
    ]

    # (b) keyword: finds exact brand names / model numbers embeddings blur
    bm25, chunks = _bm25()
    scores = bm25.get_scores(_tokenize(query))
    top = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    keyword = [
        chunks[i] for i in top[: pool * 2]
        if scores[i] > 0 and (not min_year or chunks[i]["meta"]["year"] >= min_year)
    ][:pool]

    # (c) Reciprocal Rank Fusion: score = sum 1/(60 + rank) across both lists
    fused: dict[str, dict] = {}
    for ranked in (semantic, keyword):
        for rank, hit in enumerate(ranked):
            rid = hit["meta"]["recall_id"]  # dedupe: several chunks -> one recall
            entry = fused.setdefault(rid, {"score": 0.0, "text": hit["text"], "meta": hit["meta"]})
            entry["score"] += 1 / (60 + rank)
    return sorted(fused.values(), key=lambda h: h["score"], reverse=True)[:k]


# ---------------------------------------------------------------- 6. AUGMENT
SYSTEM_PROMPT = """You are SafeSleigh, a holiday gift-safety assistant.
You are given official U.S. CPSC recall records as CONTEXT, numbered [1], [2], ...

Rules:
- Base every factual claim about recalls ONLY on the CONTEXT and cite it like [2].
- If a context recall clearly matches the gift (same product/brand/type), say so plainly
  and tell the user exactly what to do (remedy + how to check model/UPC).
- If recalls are only similar (same product type, different brand), say it is NOT a
  confirmed match, and turn them into "what to look out for" advice.
- If nothing relevant is in the CONTEXT, say no matching recall was found. Never invent
  recall numbers, brands or dates.
- Consider the recipient's age when given (e.g. small parts, magnets and button/coin
  batteries are serious hazards for young children). Label such tips "General tip".
- Format:
  **Verdict:** one of 🟢 No recall found / 🟡 Check carefully / 🔴 Recalled product match
  **Why:** 2-4 bullets with citations
  **What to do:** 1-3 concrete steps
Keep it under 200 words, warm and festive but never vague about safety."""


def build_prompt(gift: str, age: str, hits: list[dict]) -> str:
    context = "\n\n".join(f"[{i + 1}] {h['text']}" for i, h in enumerate(hits))
    who = f"Recipient age: {age}" if age else "Recipient age: not given"
    return f"CONTEXT:\n{context}\n\nGIFT: {gift}\n{who}\n\nIs this gift affected by any recall, and is it safe?"


# ---------------------------------------------------------------- 7. GENERATE
def generate(prompt: str) -> str:
    backend = os.getenv("LLM_BACKEND", "groq").lower()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]

    if backend == "ollama":
        url = os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat"
        body = {"model": os.getenv("OLLAMA_MODEL", "llama3.2"), "messages": messages,
                "stream": False, "options": {"temperature": 0.1}}
        r = requests.post(url, json=body, timeout=300)
        r.raise_for_status()
        return r.json()["message"]["content"]

    from groq import Groq
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    out = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        messages=messages,
        temperature=0.1,  # low = factual, less creative
        max_tokens=700,
    )
    return out.choices[0].message.content


def llm_configured() -> bool:
    backend = os.getenv("LLM_BACKEND", "groq").lower()
    return backend == "ollama" or bool(os.getenv("GROQ_API_KEY"))


def check_gift(gift: str, age: str = "", k: int = 6, min_year: int | None = None) -> dict:
    """Full pipeline for one gift. Returns the answer plus the sources used."""
    query = f"{gift} {('for a ' + age + ' child') if age else ''}".strip()
    hits = retrieve(query, k=k, min_year=min_year)
    answer = generate(build_prompt(gift, age, hits)) if llm_configured() else None
    return {"answer": answer, "sources": hits}


if __name__ == "__main__":  # quick terminal test:  python rag.py "power bank"
    import sys
    q = " ".join(sys.argv[1:]) or "magnetic building blocks"
    result = check_gift(q, age="3 years")
    for i, h in enumerate(result["sources"], 1):
        print(f"[{i}] {h['meta']['date']}  {h['meta']['title']}")
    print("\n" + (result["answer"] or "(No LLM configured - set GROQ_API_KEY in .env)"))
