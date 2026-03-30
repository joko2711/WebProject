# Watch Market News — Knowledge Graph Pipeline

> **Web Semantic course project** — Full pipeline from web crawling to RAG over RDF/SPARQL
> Domain: Luxury watch market financial news

## Pipeline Overview

```
Phase 1: Web Crawling      → data/crawler_output.jsonl
Phase 2: NER + Relations   → data/extracted_knowledge.csv
Phase 3: KG Construction   → kg_artifacts/expanded.nt
Phase 4: SWRL Reasoning    → kg_artifacts/reasoned.nt
Phase 5: KGE Training      → data/train|valid|test.txt
Phase 6: RAG (NL→SPARQL)   → outputs/rag_evaluation.json
```

## Repository Structure

```
watch_market_news/
├── notebooks/
│   ├── 01_crawling.ipynb          # Phase 1: Wikipedia API crawler
│   ├── 02_ner_extraction.ipynb    # Phase 2: spaCy NER + relation extraction
│   ├── 03_kg_construction.ipynb   # Phase 3: RDF graph + ontology + alignment
│   ├── 04_reasoning.ipynb         # Phase 4: SWRL rules + HermiT reasoner
│   ├── 05_kge.ipynb               # Phase 5: TransE + DistMult embeddings
│   └── 06_rag.ipynb               # Phase 6: NL→SPARQL RAG pipeline
├── src/
│   └── rag/
│       └── rag_pipeline.py        # Full RAG batch evaluation script
├── data/
│   ├── crawler_output.jsonl       # Crawled Wikipedia articles
│   ├── extracted_knowledge.csv    # NER entities
│   ├── extracted_relations.csv    # Extracted relations
│   ├── train.txt                  # KGE training split
│   ├── valid.txt                  # KGE validation split
│   └── test.txt                   # KGE test split
├── kg_artifacts/
│   ├── ontology.ttl               # OWL ontology (watch domain)
│   ├── kg.ttl                     # Initial RDF knowledge graph
│   ├── alignment.ttl              # Wikidata owl:sameAs alignments
│   ├── expanded.nt                # KB after SPARQL expansion
│   ├── reasoned.nt                # KB after SWRL reasoning
│   └── kb_stats.txt               # Knowledge base statistics
├── outputs/
│   ├── family.owl                 # Family ontology (SWRL demo)
│   ├── rag_evaluation.json        # RAG evaluation results
│   ├── rag_evaluation.png         # Baseline vs RAG comparison plot
│   ├── kge_tsne.png               # t-SNE entity embedding visualization
│   ├── kge_training_loss.png      # KGE training curves
│   └── kge_size_sensitivity.png   # KGE size sensitivity analysis
├── reports/
│   └── final_report.pdf           # Final project report
├── requirements.txt
└── .gitignore
```

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd watch_market_news

# Create a virtual environment
python -m venv venv
source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_lg

# Install Ollama (for RAG phase)
brew install ollama          # macOS
ollama pull llama3.2:3b
```

## Running Each Module

### Phase 1 — Web Crawling

```bash
# Via notebook (recommended)
jupyter notebook notebooks/01_crawling.ipynb

# Or as script
python phase1_crawler.py
```

Output: `data/crawler_output.jsonl` (9 Wikipedia articles, ~24k words)

### Phase 2 — NER + Relation Extraction

```bash
jupyter notebook notebooks/02_ner_extraction.ipynb
# or
python phase2_extractor.py
```

Output: `data/extracted_knowledge.csv` (1976 entities), `data/extracted_relations.csv` (51 relations)

### Phase 3 — Knowledge Graph Construction

```bash
jupyter notebook notebooks/03_kg_construction.ipynb
```

Output: `kg_artifacts/ontology.ttl`, `kg_artifacts/expanded.nt` (4176 triples, 20 Wikidata alignments)

### Phase 4 — SWRL Reasoning

**Requires Java:** `brew install openjdk` then `export PATH="/usr/local/opt/openjdk/bin:$PATH"`

```bash
jupyter notebook notebooks/04_reasoning.ipynb
```

Output: `kg_artifacts/reasoned.nt` (4205 triples after inference)

### Phase 5 — Knowledge Graph Embeddings

```bash
jupyter notebook notebooks/05_kge.ipynb
```

Output: `data/train.txt`, `data/valid.txt`, `data/test.txt`, KGE plots in `outputs/`

### Phase 6 — RAG (NL→SPARQL)

**Requires Ollama:** `ollama serve` + `ollama pull llama3.2:3b`

```bash
# Interactive demo (one question, ~60s)
jupyter notebook notebooks/06_rag.ipynb

# Full evaluation (7 questions × baseline + RAG)
python src/rag/rag_pipeline.py
```

Output: `outputs/rag_evaluation.json`, `outputs/rag_evaluation.png`

## RAG Demo

The RAG pipeline translates natural language questions to SPARQL queries:

```
Question: "Which watch brands does Richemont own?"
   ↓ LLM (llama3.2:3b) + schema context
SPARQL: SELECT ?b WHERE { wke:Richemont wko:owns ?b }
   ↓ rdflib execution
Answer: IWC Schaffhausen, Jaeger LeCoultre, Cartier, Audemars Piguet, Vhernier
```

Self-repair: if a query fails or returns empty, the error is fed back to the LLM for correction (up to 3 attempts).

**RAG vs Baseline results:**

| Metric | Baseline (no schema) | RAG (with schema) |
|--------|---------------------|-------------------|
| Success rate | 0% | 100% |
| Avg rows returned | 0 | 5.3 |

## Hardware Requirements

| Phase | RAM | Time |
|-------|-----|------|
| Phase 1-2 | 4 GB | < 2 min |
| Phase 3 | 2 GB | < 1 min |
| Phase 4 | 4 GB + Java | < 1 min |
| Phase 5 | 2 GB | ~5 min |
| Phase 6 (RAG) | 8 GB (Ollama) | ~60s/question |

Model: llama3.2:3b (2.0 GB) — tested on Apple Silicon M-series and Intel Mac.

## Screenshots

### KGE — t-SNE Entity Embeddings
![t-SNE](outputs/kge_tsne.png)

### RAG — Baseline vs RAG Evaluation
![RAG Evaluation](outputs/rag_evaluation.png)
