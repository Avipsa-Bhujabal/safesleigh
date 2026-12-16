# 🎅 SafeSleigh: a RAG Gift-Safety Checker

**Is the gift you're about to buy recalled, or dangerous for the child getting it?**
SafeSleigh answers that in plain English, with citations to official U.S. CPSC recall notices.

## The real problem
- The U.S. CPSC issues **300+ product recalls every year**: toys, power banks, space heaters, baby sleepers, scooters, string lights.
- Recalled products keep selling for years on resale sites and in gift exchanges, and almost nobody checks the recall database. Its keyword search is clunky: searching "magnetic tiles" won't find "magnet building set".
- The holidays are when the most products are bought for young children, and young children are the most exposed to the worst hazards (magnets, button batteries, small parts, unsafe sleepers).

SafeSleigh lets anyone describe a gift in normal words ("weighted sleep sack for my 6-month-old") and get:
🟢 / 🟡 / 🔴 verdict → reasons with [citations] → what to do, plus links to the official notices.

**Everything is free:** free public data, a free local embedding model, a free local vector DB, a free LLM (Groq free tier or Ollama on your own machine), and free hosting.

---

## Architecture

```
 CPSC Recall API ──► ingest.py ─────────────────────────────────────────────┐
 (free, no key)     1 Load → 2 Clean → 3 Chunk → 4 Embed (MiniLM, local)    │
                                                  │                         │
                                     Chroma vector DB (db/)   chunks.json (for BM25)
                                                  │                         │
 User: "magnetic tiles, age 2" ──► rag.py   5 Retrieve: vector + BM25 → RRF fusion
                                            6 Augment:  top recalls → prompt
                                            7 Generate: Groq / Ollama LLM
                                                  │
                                    app.py (Streamlit, Christmas UI) ◄── verdict + sources
```

---

## Screenshots

| Home | 🔴 Recalled product | 🟡 Check carefully | 🟢 No recall found |
|------|--------------------|--------------------|-------------------|
| ![Home screen](screenshots/home.png) | ![Red verdict](screenshots/verdict-red.png) | ![Yellow verdict](screenshots/verdict-yellow.png) | ![Green verdict](screenshots/verdict-green.png) |

---

## Step-by-step: what each step does and why

### Step 0: Setup (5 min)
```bash
cd safesleigh
python -m venv .venv
.venv\Scripts\activate        # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # Mac/Linux: cp .env.example .env
```
Get a **free** Groq key at https://console.groq.com/keys and paste it into `.env`.
*Fully offline instead:* install Ollama, run `ollama pull llama3.2`, and set `LLM_BACKEND=ollama`.

### Step 1: Load the data (`ingest.py → fetch_recalls`)
**What:** Downloads every recall since 2015 from `saferproducts.gov/RestWebServices/Recall`.
**Why:** RAG is only as good as its knowledge source. This one is official, public, updated weekly, and free.
**Detail:** It fetches one year at a time so no single request is huge.

### Step 2: Clean (`to_document`)
**What:** The API returns nested JSON (Products[], Hazards[], Remedies[]...). We flatten it into readable text and keep the useful fields (date, URL, image, hazard) as **metadata**.
**Why:** LLMs and embedding models read text, not JSON. Metadata lets us filter (for example, "only 2020+") and show nice source cards.

### Step 3: Chunk (`chunk`)
**What:** Splits long descriptions into ~900-character windows with 150 characters of overlap, and **repeats a short header** (recall #, product, hazard) on every chunk.
**Why:** The embedding model only reads ~256 tokens, so longer text gets cut off. The overlap keeps a sentence that straddles a boundary from being lost. The repeated header (called a *contextual chunk header*) means a chunk from the middle of a description still knows *which product* it belongs to. Explaining that in an interview makes you stand out.

### Step 4: Embed and store (`build_index`)
**What:** `all-MiniLM-L6-v2` turns each chunk into a 384-number vector, and the vectors go into **ChromaDB** (cosine similarity).
**Why:** Vectors put texts with similar *meaning* close together, so "magnetic tiles" finds "magnet building set". The model runs locally, so it's free and private.

### Step 5: Retrieve with hybrid search (`rag.py → retrieve`)
**What:** We search twice and merge the results:
1. **Semantic search** (Chroma) is good at meaning and synonyms.
2. **BM25 keyword search** is good at exact brand names, model numbers, and UPCs, which embeddings tend to blur.
3. **Reciprocal Rank Fusion (RRF):** `score = Σ 1/(60 + rank)` merges both ranked lists without having to calibrate their scores.
4. **Dedupe** by recall ID, because one recall can produce several chunks.

**Why:** Pure vector RAG often misses "HALO HAL-PBK-0060". Hybrid search is what production RAG systems use.

### Step 6: Augment (`build_prompt` + `SYSTEM_PROMPT`)
**What:** The top recalls are numbered `[1]…[k]` and pasted into the prompt with the gift and the age.
**Why:** The system prompt is the anti-hallucination contract: use only the context, cite `[n]`, say "no match" when there is none, and tell a confirmed match apart from a merely similar product.

### Step 7: Generate (`generate`)
**What:** Calls Llama 3.3 70B on Groq (free tier) or a local Ollama model, at `temperature=0.1` for factual output.
**Why:** The backend is switchable through `.env`, so the project runs with zero cost and even fully offline.

### Step 8: UI (`app.py`)
Streamlit app with a snowfall theme:
- **🎁 Check one gift:** verdict plus evidence cards (product photo, hazard, remedy, link to the official notice).
- **📜 Scan my whole gift list:** paste your Christmas list and every gift is checked in turn.
- Without an API key, it still shows the matching recalls (retrieval-only mode).

### Run it
```bash
python ingest.py              # builds the knowledge base (a few minutes, first time only)
python rag.py "power bank"    # terminal test
streamlit run app.py          # the app opens at http://localhost:8501
```

---

## Step 9: Evaluate it (do this, it's what separates good projects from tutorials)
Make a small test set in `eval.csv`: 20 gifts you *know* were recalled (pick them from cpsc.gov) plus 10 you know were not.
Measure:
- **Retrieval Hit@5:** is the correct recall in the top 5 sources?
- **Verdict accuracy:** did it say 🔴 for recalled gifts and 🟢/🟡 for safe ones?
- **Hallucinated citations:** any recall number in the answer that isn't in the context? (A simple regex check is enough.)

Compare **vector-only vs. hybrid** retrieval and put the numbers in your README. "Hybrid search improved Hit@5 from X% to Y%" is a strong resume line.

## Step 10: Deploy for free
- **Streamlit Community Cloud** (share.streamlit.io): push to GitHub, add `GROQ_API_KEY` under *Secrets*. Commit the `db/` and `data/` folders, or run `ingest.py` on first start.
- Or **Hugging Face Spaces** (Streamlit SDK).

## Ideas to extend it (pick 1–2)
- 📷 **Photo of the barcode/label → UPC lookup** (OCR with `pytesseract`).
- 🔔 **Weekly re-ingest + alert**: "a gift on your saved list was just recalled".
- 🌍 Add EU Safety Gate and Health Canada recalls for multi-country coverage.
- ⚖️ A **re-ranker** (`cross-encoder/ms-marco-MiniLM-L-6-v2`) after RRF for sharper top results.

## Resume bullet
> Built **SafeSleigh**, a hybrid-search RAG assistant (ChromaDB + BM25 with RRF, MiniLM embeddings, Llama 3.3) over 3,000+ official CPSC recall records that turns plain-language gift descriptions into cited safety verdicts. Includes a batch gift-list scanner and runs at zero cost.

*Disclaimer: an information tool, not an official safety authority. Always confirm on cpsc.gov.*
