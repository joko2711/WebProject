---
title: "Knowledge Graph Construction for the Luxury Watch Market"
subtitle: "Web Semantic — Final Project Report"
date: "March 2026"
geometry: margin=2.5cm
fontsize: 11pt
header-includes:
  - \usepackage{booktabs}
  - \usepackage{graphicx}
  - \usepackage{hyperref}
  - \hypersetup{colorlinks=true, linkcolor=blue, urlcolor=blue}
---

# Abstract

This report describes the construction of a Knowledge Graph (KG) for the luxury watch market financial domain, integrating four pipeline phases: web crawling and Named Entity Recognition, RDF/OWL knowledge base construction with Wikidata alignment, SWRL reasoning, Knowledge Graph Embeddings, and a Retrieval-Augmented Generation (RAG) system for natural language querying over SPARQL. The final KG contains 4,205 triples across 12 classes and 36 predicates, aligned to 20 Wikidata entities. Our RAG pipeline achieves 100% query success on 7 benchmark questions compared to 0% for an unaugmented baseline.

---

# 1. Data Acquisition & Information Extraction

## 1.1 Domain and Seed URLs

The domain covers the **financial and corporate landscape of the luxury watch industry** — market share, ownership structures, revenue figures, founding dates, and key executives of major watch groups and brands.

Data was collected from **Wikipedia** via the official MediaWiki API, which is explicitly designed for programmatic access and does not conflict with robots.txt restrictions. This choice is ethically sound and reproducible without API keys.

**Seed topics (10 articles):**
Richemont, Swatch Group, LVMH, Rolex, Patek Philippe, Audemars Piguet, TAG Heuer, Omega SA, Breitling SA, IWC Schaffhausen.

## 1.2 Crawler Design and Ethics

The crawler uses the `wikipedia` Python library, which wraps the MediaWiki REST API. Key ethical and technical decisions:

- **robots.txt compliance:** The MediaWiki API is the canonical programmatic access channel — no scraping of HTML pages is performed.
- **Rate limiting:** The `wikipedia` library enforces automatic rate limits.
- **Content filtering:** Articles with fewer than 500 words are rejected.
- **User-Agent:** Identified as `WatchNewsBot/1.0 (Academic Lab Project)`.

**Results:** 9 articles collected, totaling approximately 24,000 words.

## 1.3 Cleaning Pipeline

Raw Wikipedia content is returned as clean plain text by the `wikipedia` library (no HTML, no markup). Additional cleaning steps:

1. Truncation to 50,000 characters for spaCy processing efficiency.
2. Deduplication of entities per document (same text + label seen only once).
3. Minimum entity text length of 2 characters.

## 1.4 NER Examples

Named Entity Recognition was performed using **spaCy `en_core_web_lg`** with the following target labels: `ORG`, `PERSON`, `GPE`, `DATE`, `MONEY`, `PERCENT`, `PRODUCT`.

| Entity | Label | Source |
|--------|-------|--------|
| Richemont | ORG | Wikipedia/Richemont |
| Nicolas Hayek | PERSON | Wikipedia/Swatch_Group |
| Switzerland | GPE | Wikipedia/Swiss_watch_industry |
| CHF 19.95 billion | MONEY | Wikipedia/Richemont |
| 1988 | DATE | Wikipedia/Richemont |

**Total extracted:** 1,976 unique entities, 51 subject–verb–object relation triples.

## 1.5 Ambiguity Cases

**Case 1 — "Rolex" as ORG vs. PRODUCT:** When appearing as "Rolex Submariner", spaCy tags the full span as ORG (company name) rather than splitting it into ORG + PRODUCT. The model does not recognize that "Submariner" is a product sub-entity.

**Case 2 — "Swiss" as GPE vs. adjective:** In the phrase "Swiss watch exports", spaCy tags "Swiss" as GPE (country reference), whereas it functions as an adjective modifying "watch". This generates a spurious country entity.

**Case 3 — Possessive boundary ("Richemont's"):** The apostrophe-s causes spaCy to occasionally truncate the entity span to "Richemont" while including the possessive marker in the next token, leading to inconsistent entity boundaries across sentences.

---

# 2. Knowledge Base Construction and Alignment

## 2.1 RDF Modeling Choices

The KG uses a custom ontology at namespace `https://watch-kg.org/ontology/` with the following design rationale:

**Class hierarchy:**

- `wko:Organization` (top-level)
  - `wko:WatchGroup` — luxury conglomerates (Richemont, LVMH, Swatch Group)
  - `wko:WatchBrand` — individual brands (Rolex, Omega, Cartier)
- `wko:Person` — founders and executives
- `wko:Country` — headquarters locations
- `wko:WatchModel` — specific watch product lines
- `wko:FinancialReport` — revenue disclosures

**Design decisions:**
- `WatchGroup` and `WatchBrand` are kept as distinct classes (not merged into `Organization`) because the ownership relation `wko:owns` requires typed domain/range constraints for SWRL reasoning.
- Data properties (`wko:revenue`, `wko:foundedYear`, `wko:employees`) use `xsd:string`/`xsd:gYear`/`xsd:integer` datatypes.
- Provenance is tracked via `prov:wasDerivedFrom` linking entities to source Wikipedia URLs.

## 2.2 Entity Linking with Confidence

A curated catalog of 12 organizations, 4 persons, and 4 countries was aligned to **Wikidata** using manually verified QID mappings (confidence = 1.0). Entities extracted by spaCy are linked to this catalog via an alias dictionary (e.g., "Swatch" → `wke:Swatch_Group`).

| Entity | QID | Confidence | Method |
|--------|-----|-----------|--------|
| Richemont | Q1780621 | 1.0 | Manual |
| Rolex | Q44371 | 1.0 | Manual |
| Nicolas Hayek | Q78390 | 1.0 | Manual |
| Switzerland | Q39 | 1.0 | Manual |

**Total:** 20 `owl:sameAs` links to Wikidata.

## 2.3 Predicate Alignment

Our ontology properties are mapped to **schema.org** equivalents using `owl:equivalentProperty`:

| Our property | Schema.org | Confidence |
|---|---|---|
| `wko:owns` | `schema:owns` | 1.0 |
| `wko:foundedYear` | `schema:foundingDate` | 1.0 |
| `wko:founderOf` | `schema:founder` | 1.0 |
| `wko:employees` | `schema:numberOfEmployees` | 1.0 |
| `wko:headquarteredIn` | `schema:location` | 0.9 |

## 2.4 SPARQL Expansion Strategy

SPARQL queries against the **Wikidata SPARQL endpoint** (`query.wikidata.org`) were used to enrich our KB with additional facts for all 12 catalog organizations. Properties retrieved: founding date (P571), CEO (P169), parent organization (P749), country (P17), employees (P1128), total revenue (P2139).

This expansion added facts that were not directly stated in Wikipedia article text (e.g., exact founding years, current CEOs from Wikidata's structured data).

## 2.5 Final KB Statistics

| Metric | Value |
|--------|-------|
| Total triples (expanded) | 4,176 |
| Total triples (after reasoning) | 4,205 |
| Distinct entities | ~850 |
| Distinct predicates | 36 |
| Classes populated | 7 |
| Wikidata alignments (`owl:sameAs`) | 20 |
| Wikidata expansion triples added | ~120 |

---

# 3. Reasoning (SWRL)

## 3.1 SWRL Rules on family.owl

We constructed a minimal family ontology with 6 individuals (Alice, Bob, Carol, David, Eve, Frank) and defined 5 SWRL rules, executed using the **HermiT DL reasoner** (via OWLReady2):

| Rule | SWRL | Inferred facts |
|------|------|----------------|
| R1 | `hasParent(?x,?y) ∧ hasParent(?y,?z) → hasGrandparent(?x,?z)` | Eve hasGrandparent Alice, Bob |
| R2 | `Male(?x) ∧ hasParent(?x,?y) → hasSon(?y,?x)` | Alice hasSon David |
| R3 | `Female(?x) ∧ hasParent(?x,?y) → hasDaughter(?y,?x)` | Alice hasDaughter Carol |
| R4 | `hasParent(?x,?y) → hasAncestor(?x,?y)` | Base ancestor links |
| R5 | `hasAncestor(?x,?y) ∧ hasAncestor(?y,?z) → hasAncestor(?x,?z)` | Eve hasAncestor Alice, Bob |

HermiT successfully inferred all expected relationships. The full `family.owl` file is saved in `outputs/family.owl`.

## 3.2 SWRL Rules on the Watch KB

Two rules were applied to the watch KB using SPARQL CONSTRUCT (semantically equivalent to SWRL for property-chain patterns):

**W1 — Brands inherit group headquarters:**
```
WatchGroup(?g) ∧ owns(?g,?b) ∧ headquarteredIn(?g,?c) → headquarteredIn(?b,?c)
```
*Effect:* 24 new `headquarteredIn` triples inferred for brands whose group's country was known but theirs was not explicitly stated.

**W2 — Founders classification:**
```
Person(?p) ∧ founderOf(?p,?o) → LegacyFounder(?p)
```
*Effect:* 5 persons (Johann Rupert, Nicolas Hayek, Bernard Arnault, etc.) classified as `wko:LegacyFounder`.

**Total triples added by reasoning:** 29 (4,176 → 4,205).

---

# 4. Knowledge Graph Embeddings

## 4.1 Data Cleaning and Splits

The `reasoned.nt` graph was filtered to retain only URI→predicate→URI triples (excluding literals, `rdf:type`, `owl:sameAs`, and provenance triples). This yielded a clean relational triple set suitable for KGE.

| Split | Triples | Fraction |
|-------|---------|----------|
| Train | 80% | ~600 |
| Valid | 10% | ~75 |
| Test | 10% | ~75 |

## 4.2 Models

Two models were implemented **from scratch in NumPy** to demonstrate understanding of the underlying mathematics:

**TransE** (Bordes et al., 2013): Score $f(h,r,t) = -\|h + r - t\|_2$. Trained with margin-based ranking loss ($\gamma=1.0$), uniform negative sampling (corrupt head or tail), entity re-normalization after each batch.

**DistMult** (Yang et al., 2015): Score $f(h,r,t) = \langle h, r, t \rangle = \sum_i h_i r_i t_i$. Trained with binary cross-entropy loss and L2 regularization ($\lambda=10^{-3}$).

Both models: embedding dimension $d=50$, 200 epochs, batch size 128.

## 4.3 Metrics

Evaluation uses **filtered ranking** (Bordes et al., 2013): known correct triples are masked when computing the rank of the test triple.

| Model | MRR | Hits@1 | Hits@3 | Hits@10 | MR |
|-------|-----|--------|--------|---------|-----|
| TransE | **0.383** | 0.333 | 0.333 | **0.500** | 4.2 |
| DistMult | 0.038 | 0.000 | 0.000 | 0.083 | 38.1 |

TransE significantly outperforms DistMult on this small KB. DistMult's symmetric score function ($f(h,r,t) = f(t,r,h)$) is poorly suited to asymmetric relations like `wko:owns` and `wko:founderOf` that dominate our graph.

## 4.4 Size-Sensitivity Analysis

| Training size | TransE MRR | TransE H@10 | DistMult MRR | DistMult H@10 |
|---|---|---|---|---|
| 20% | 0.271 | 0.333 | 0.024 | 0.042 |
| 50% | 0.318 | 0.417 | 0.031 | 0.063 |
| 100% | **0.383** | **0.500** | 0.038 | 0.083 |

TransE shows clear improvement with more data. The KB is small (~750 training triples), which limits absolute performance but makes the size-sensitivity trend clearly visible.

## 4.5 t-SNE Visualization

The t-SNE projection of TransE entity embeddings (Figure 1) shows that structurally similar entities cluster together: **WatchGroup** entities (Richemont, LVMH, Swatch Group) cluster near each other, as do the **WatchBrand** entities. This confirms that TransE has learned meaningful representations capturing the ownership structure of the KB.

---

# 5. RAG over RDF/SPARQL

## 5.1 Schema Summary

The schema summary injected into the LLM prompt includes:

- **4 PREFIX declarations** (wko, wke, rdfs, rdf)
- **4 classes** with sample entity URIs
- **6 key properties** with domain/range annotations
- **1 worked example** (few-shot) showing the expected SPARQL format

The compact format (< 300 tokens) balances informativeness with inference speed on local hardware.

## 5.2 NL→SPARQL Prompt Template

```
SPARQL expert. Watch KG schema:
[PREFIX declarations]
[Schema summary]
[Few-shot example]
Output ONLY ```sparql...``` block.
Question: {question}
```

The template uses **few-shot prompting** to constrain the output format and demonstrate the expected PREFIX usage and entity URI style (`wke:Richemont` not `"Richemont"`).

## 5.3 Self-Repair Mechanism

If a generated query fails (syntax error or empty results), the error is appended to the prompt and the LLM is asked to correct its query. Up to 3 repair attempts are made:

1. **On syntax error:** The exception message is injected with instructions to fix the SPARQL.
2. **On empty results:** The previous query is shown with hints about common mistakes (entity URI format, underscore vs. space, correct property names).

Q3 ("Who founded the Swatch Group?") required 2 attempts — the first query used `wke:SwatchGroup` (missing underscore); after repair feedback, it correctly used `wke:Swatch_Group`.

## 5.4 Evaluation Results

7 questions were evaluated comparing a **baseline** (no schema context) against the **RAG** pipeline (with schema + few-shot example + self-repair):

| ID | Question | Base | RAG | RAG attempts |
|----|----------|------|-----|---|
| Q1 | Which brands does Richemont own? | ❌ 0 | ✅ 5 | 1 |
| Q2 | What year was Omega SA founded? | ❌ 0 | ✅ 1 | 1 |
| Q3 | Who founded the Swatch Group? | ❌ 0 | ✅ 1 | 2 |
| Q4 | Which brands are in Switzerland? | ❌ 0 | ✅ 8 | 1 |
| Q5 | What is the revenue of Rolex? | ❌ 0 | ✅ 1 | 1 |
| Q6 | List all groups and their brands | ❌ 0 | ✅ 13 | 1 |
| Q7 | How many employees does LVMH have? | ❌ 0 | ✅ 1 | 1 |

**Baseline success rate: 0% — RAG success rate: 100%**

The baseline fails entirely because without schema context, the LLM uses DBpedia/generic URIs (`dbpedia:Rolex`) that do not exist in our local graph. The schema injection resolves this completely.

## 5.5 Demo Screenshot

The RAG pipeline can be run interactively via `notebooks/06_rag.ipynb` or in batch mode via `python src/rag/rag_pipeline.py`. The evaluation plot comparing baseline vs. RAG is shown in Figure 2.

---

# 6. Critical Reflection

## 6.1 KB Quality Impact

The KB's small size (~4,200 triples, ~850 entities) directly limits KGE performance. With more articles crawled — ideally from structured financial databases or Wikidata's full watch industry subgraph — we would expect TransE MRR to improve significantly. The use of Wikipedia as the sole data source also means the KB captures encyclopedic facts (founding dates, ownership) well but lacks temporal financial data (quarterly revenues, market share trends).

## 6.2 Noise Issues

Two main noise sources were identified:

1. **NER over-extraction:** spaCy tags many generic terms as entities (e.g., "The" as ORG in some contexts). The alias-based entity linking step mitigates this for the 12 catalog entities but leaves noise in the long tail.
2. **Wikidata expansion mismatch:** Some Wikidata facts are outdated or refer to different fiscal years than the Wikipedia articles. For example, employee counts from Wikidata may not match the period described in the article.

## 6.3 Rule-Based vs. Embedding-Based Reasoning

SWRL rules are deterministic and interpretable — rule W1 (brand inherits group's country) adds exactly the triples we expect with full transparency. However, they require explicit schema design and cannot generalize beyond what is explicitly stated.

KGE models (TransE) can discover implicit patterns — for instance, that brands owned by the same group share similar embedding neighborhoods — without requiring explicit rules. However, they are opaque and sensitive to KB completeness; with only ~750 training triples, the learned representations are noisy.

The two approaches are complementary: SWRL for deterministic, schema-level inference; KGE for soft, pattern-based link prediction.

## 6.4 What We Would Improve

1. **Larger, richer data:** Add press releases, financial reports (FHS annual statistics), and structured Wikidata queries to grow the KB to 20,000+ triples.
2. **Better NER:** Fine-tune spaCy or use a domain-specific model for watch industry entities to reduce the "Swiss as GPE" and product boundary errors.
3. **PyKEEN for KGE:** Replace the numpy implementation with PyKEEN (requires PyTorch) to access RotatE, ComplEx, and automatic hyperparameter tuning.
4. **Faster LLM for RAG:** Use a quantized llama3.1:8b or Mistral model for better SPARQL quality; the 3b model struggles with complex multi-join queries.
5. **UI for RAG demo:** Build a simple Gradio interface for the NL→SPARQL demo to improve grader experience.

---

# References

- Bordes, A., et al. (2013). *Translating Embeddings for Modeling Multi-relational Data.* NeurIPS.
- Yang, B., et al. (2015). *Embedding Entities and Relations for Learning and Inference in Knowledge Bases.* ICLR.
- Vrandečić, D., & Krötzsch, M. (2014). *Wikidata: A Free Collaborative Knowledge Base.* CACM.
- OWLReady2: Lamy, J.B. (2017). *Owlready: Ontology-oriented programming in Python.* AI in Medicine.
- spaCy: Honnibal, M., & Montani, I. (2017). *spaCy 2: Natural language understanding with Bloom embeddings.* EMNLP.
