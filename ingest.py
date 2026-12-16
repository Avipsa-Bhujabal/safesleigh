"""
STEP 1-4 of the RAG pipeline: Load -> Clean -> Chunk -> Embed & Store.

Pulls every product recall from the U.S. CPSC public API (free, no key),
turns each recall into searchable text chunks, embeds them with a free local
model, and saves them into a local Chroma vector database.

Run:  python ingest.py
"""
import json
import os
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

API = "https://www.saferproducts.gov/RestWebServices/Recall"
DATA_DIR = Path(__file__).parent / "data"
DB_DIR = Path(__file__).parent / "db"
COLLECTION = "recalls"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_CHARS = 900  # ~200 tokens, fits MiniLM's 256-token window
CHUNK_OVERLAP = 150


# ---------------------------------------------------------------- 1. LOAD
def fetch_recalls(since_year: int) -> list[dict]:
    """Download recalls one year at a time (keeps each response small)."""
    all_recalls = []
    for year in range(since_year, date.today().year + 1):
        params = {
            "format": "json",
            "RecallDateStart": f"{year}-01-01",
            "RecallDateEnd": f"{year}-12-31",
        }
        # The server rejects the default "python-requests" User-Agent with 403.
        r = requests.get(API, params=params, timeout=60, headers={"User-Agent": "Mozilla/5.0 SafeSleigh/1.0"})
        r.raise_for_status()
        batch = r.json()
        print(f"  {year}: {len(batch)} recalls")
        all_recalls.extend(batch)
    return all_recalls


# ---------------------------------------------------------------- 2. CLEAN
def _names(items) -> str:
    return "; ".join(i.get("Name", "").strip() for i in (items or []) if i.get("Name"))


def to_document(rec: dict) -> dict:
    """Flatten the nested API record into clean text + metadata."""
    products = rec.get("Products") or []
    product_names = _names(products)
    product_types = "; ".join(sorted({p.get("Type", "") for p in products if p.get("Type")}))
    hazards = _names(rec.get("Hazards"))
    remedies = _names(rec.get("Remedies"))
    injuries = _names(rec.get("Injuries"))
    retailers = _names(rec.get("Retailers"))
    makers = _names((rec.get("Manufacturers") or []) + (rec.get("Importers") or []))
    upcs = "; ".join(u.get("UPC", "") for u in (rec.get("ProductUPCs") or []) if u.get("UPC"))

    # A short "header" is repeated on every chunk, so even a chunk from the
    # middle of a long description still says WHAT product and WHAT hazard.
    header = (
        f"RECALL {rec.get('RecallNumber')} ({(rec.get('RecallDate') or '')[:10]}): {rec.get('Title', '')}\n"
        f"Product: {product_names} | Category: {product_types}\n"
        f"Hazard: {hazards}"
    )
    body = "\n".join(
        part
        for part in [
            f"Description: {rec.get('Description', '')}",
            f"Injuries/incidents: {injuries}" if injuries else "",
            f"Remedy: {remedies}" if remedies else "",
            f"Sold at: {retailers}" if retailers else "",
            f"Company: {makers}" if makers else "",
            f"UPC codes: {upcs}" if upcs else "",
            f"Consumer contact: {rec.get('ConsumerContact', '')}",
        ]
        if part
    )
    image = (rec.get("Images") or [{}])[0].get("URL", "")
    return {
        "id": str(rec.get("RecallID")),
        "header": header,
        "body": body,
        "metadata": {  # Chroma metadata must be str/int/float/bool (no None)
            "recall_number": str(rec.get("RecallNumber") or ""),
            "title": rec.get("Title") or "",
            "date": (rec.get("RecallDate") or "")[:10],
            "year": int((rec.get("RecallDate") or "0000")[:4] or 0),
            "url": rec.get("URL") or "",
            "image": image or "",
            "hazard": hazards[:500],
            "remedy": remedies[:300],
            "category": product_types[:200],
        },
    }


# ---------------------------------------------------------------- 3. CHUNK
def chunk(doc: dict) -> list[tuple[str, str, dict]]:
    """Split the body into overlapping windows, each prefixed by the header."""
    body = doc["body"]
    pieces, start = [], 0
    while start < len(body):
        end = min(start + CHUNK_CHARS, len(body))
        if end < len(body):  # don't cut a word in half
            space = body.rfind(" ", start, end)
            end = space if space > start else end
        pieces.append(body[start:end])
        if end >= len(body):
            break
        start = end - CHUNK_OVERLAP
    return [
        (f"{doc['id']}-{i}", f"{doc['header']}\n{p}", {**doc["metadata"], "recall_id": doc["id"]})
        for i, p in enumerate(pieces or [""])
    ]


# ---------------------------------------------------------------- 4. EMBED + STORE
def build_index(chunks: list[tuple[str, str, dict]]) -> None:
    import chromadb
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(EMBED_MODEL)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    try:
        client.delete_collection(COLLECTION)  # rebuild from scratch each run
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    B = 256
    for i in range(0, len(chunks), B):
        batch = chunks[i : i + B]
        texts = [c[1] for c in batch]
        vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        col.add(
            ids=[c[0] for c in batch],
            documents=texts,
            metadatas=[c[2] for c in batch],
            embeddings=vecs.tolist(),
        )
        print(f"  embedded {min(i + B, len(chunks))}/{len(chunks)}")


def main():
    since = int(os.getenv("RECALLS_SINCE_YEAR", "2015"))
    DATA_DIR.mkdir(exist_ok=True)
    print(f"1/4 Downloading CPSC recalls since {since}...")
    recalls = fetch_recalls(since)
    (DATA_DIR / "recalls_raw.json").write_text(json.dumps(recalls), encoding="utf-8")

    print("2/4 Cleaning records...")
    docs = [to_document(r) for r in recalls if r.get("RecallID")]

    print("3/4 Chunking...")
    chunks = [c for d in docs for c in chunk(d)]
    # Save chunks too: the BM25 keyword index in rag.py is built from this file.
    (DATA_DIR / "chunks.json").write_text(
        json.dumps([{"id": i, "text": t, "meta": m} for i, t, m in chunks]), encoding="utf-8"
    )
    print(f"   {len(docs)} recalls -> {len(chunks)} chunks")

    print("4/4 Embedding + storing in Chroma (first run downloads a ~90MB model)...")
    build_index(chunks)
    print("Done! Now run:  streamlit run app.py")


if __name__ == "__main__":
    main()
