"""
RAG Pipeline — NL→SPARQL with self-repair
Usage: python src/rag/rag_pipeline.py
"""
import httpx, json, re, subprocess, time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path
from rdflib import Graph

ROOT    = Path(__file__).parent.parent.parent
KG_DIR  = ROOT / "kg_artifacts"
OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(exist_ok=True)

OLLAMA_URL  = "http://localhost:11434/api/generate"
MODEL       = "llama3.2:3b"
LLM_TIMEOUT = 180

g = Graph()
g.parse(str(KG_DIR / "reasoned.nt"), format="nt")
print(f"✅ KG loaded: {len(g)} triples")

# ── Ensure Ollama running ────────────────────────────────────
try:
    httpx.post(OLLAMA_URL, json={"model": MODEL, "prompt": "hi", "stream": False}, timeout=5)
except Exception:
    subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
print("✅ Ollama ready")

# ── Prompts ──────────────────────────────────────────────────
PREFIXES = """\
PREFIX wko: <https://watch-kg.org/ontology/>
PREFIX wke: <https://watch-kg.org/entity/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>"""

RAG_SYSTEM = f"""\
SPARQL expert. Watch KG schema:
{PREFIXES}
Classes: wko:WatchGroup wko:WatchBrand wko:Person wko:Country
Props: wko:owns(Group→Brand) wko:headquarteredIn wko:founderOf wko:foundedYear wko:revenue wko:employees
Entities: wke:Richemont wke:LVMH wke:Swatch_Group wke:Rolex wke:Omega_SA wke:TAG_Heuer wke:Cartier wke:Switzerland
Example: Q:brands of LVMH → SELECT ?l WHERE{{wke:LVMH wko:owns ?b.?b rdfs:label ?l}}
Output ONLY ```sparql...``` block."""

BASELINE_SYSTEM = """\
You are a SPARQL expert. Generate a SPARQL SELECT query for the question.
Output ONLY the query in a ```sparql ... ``` block.
"""

# ── Helpers ──────────────────────────────────────────────────
def call_llm(prompt: str) -> str:
    r = httpx.post(OLLAMA_URL,
        json={"model": MODEL, "prompt": prompt, "stream": False},
        timeout=LLM_TIMEOUT)
    r.raise_for_status()
    return r.json()["response"].strip()

def extract_sparql(text: str) -> str:
    m = re.search(r"```sparql\s*([\s\S]+?)```", text, re.IGNORECASE)
    if m: return m.group(1).strip()
    m = re.search(r"```([\s\S]+?)```", text)
    if m: return m.group(1).strip()
    # Try to salvage SELECT ... block
    m = re.search(r"(PREFIX[\s\S]+?SELECT[\s\S]+?})", text)
    if m: return m.group(1).strip()
    return text.strip()

def sanitize_sparql(query: str) -> str:
    """Fix common LLM SPARQL mistakes."""
    # Remove FILTER outside WHERE clause
    query = re.sub(r"\}\s*\nFILTER\([^)]+\)", "}", query)
    # Ensure prefixes are present if query uses wko:/wke:
    if ("wko:" in query or "wke:" in query) and "PREFIX wko:" not in query:
        query = PREFIXES + "\n" + query
    return query

def execute_sparql(query: str):
    try:
        results = list(g.query(query))
        return results, None
    except Exception as e:
        return None, str(e)[:150]

# ── RAG with self-repair ─────────────────────────────────────
def rag_query(question: str, with_schema: bool, max_retries: int = 3):
    system = RAG_SYSTEM if with_schema else BASELINE_SYSTEM
    prompt = f"{system}\n\nQuestion: {question}\n\nSPARQL:"
    history = []
    results = []

    for attempt in range(1, max_retries + 1):
        raw    = call_llm(prompt)
        sparql = sanitize_sparql(extract_sparql(raw))
        results, error = execute_sparql(sparql)

        if error:
            status = f"ERROR: {error[:60]}"
            history.append({"attempt": attempt, "status": status, "sparql": sparql})
            prompt += (
                f"\n\nAttempt {attempt} FAILED with error:\n{error}\n\n"
                f"Fix the query. Remember to start with the PREFIX lines. "
                f"Output ONLY corrected SPARQL in ```sparql ... ``` block."
            )
        elif not results:
            status = "EMPTY"
            history.append({"attempt": attempt, "status": status, "sparql": sparql})
            prompt += (
                f"\n\nAttempt {attempt} returned 0 results.\n"
                f"Previous query:\n```sparql\n{sparql}\n```\n\n"
                f"Tips: use wke:Richemont (not 'Richemont'), "
                f"use wko:owns to get brand URIs, use rdfs:label for names. "
                f"Output ONLY corrected SPARQL in ```sparql ... ``` block."
            )
        else:
            status = f"OK ({len(results)} rows)"
            history.append({"attempt": attempt, "status": status, "sparql": sparql})
            return sparql, results, history

    return sparql, results or [], history

# ── Evaluation ───────────────────────────────────────────────
QUESTIONS = [
    ("Q1", "Which watch brands does Richemont own?"),
    ("Q2", "What year was Omega SA founded?"),
    ("Q3", "Who founded the Swatch Group?"),
    ("Q4", "Which brands are headquartered in Switzerland?"),
    ("Q5", "What is the revenue of Rolex?"),
    ("Q6", "List all watch groups and the brands they own."),
    ("Q7", "How many employees does LVMH have?"),
]

eval_results = []

for qid, question in QUESTIONS:
    print(f"\n[{qid}] {question}")

    sp_b, res_b, hist_b = rag_query(question, with_schema=False, max_retries=2)
    sp_r, res_r, hist_r = rag_query(question, with_schema=True,  max_retries=3)

    def fmt(rows):
        return [" | ".join(str(v).split("/")[-1].replace("_"," ") for v in row) for row in rows[:5]]

    print(f"  Baseline: {'✅' if res_b else '❌'} {len(res_b)} rows  ({hist_b[-1]['status']})")
    print(f"  RAG     : {'✅' if res_r else '❌'} {len(res_r)} rows  ({hist_r[-1]['status']})")

    eval_results.append({
        "id": qid, "question": question,
        "base_success": bool(res_b), "base_rows": len(res_b),
        "base_attempts": len(hist_b), "base_sparql": sp_b, "base_results": fmt(res_b),
        "rag_success":  bool(res_r), "rag_rows":  len(res_r),
        "rag_attempts": len(hist_r), "rag_sparql": sp_r, "rag_results": fmt(res_r),
        "rag_history": hist_r,
    })

with open(OUT_DIR / "rag_evaluation.json", "w") as f:
    json.dump(eval_results, f, indent=2, ensure_ascii=False)
print(f"\n💾 rag_evaluation.json saved")

# ── Plot ─────────────────────────────────────────────────────
df = pd.DataFrame(eval_results)
fig, axes = plt.subplots(1, 2, figsize=(10, 4))

rates = [df["base_success"].mean()*100, df["rag_success"].mean()*100]
axes[0].bar(["Baseline\n(no schema)", "RAG\n(with schema)"], rates,
            color=["#e74c3c", "#2ecc71"], width=0.4, edgecolor="white")
axes[0].set_ylim(0, 115)
axes[0].set_title("Query Success Rate (%)")
for i, v in enumerate(rates):
    axes[0].text(i, v+2, f"{v:.0f}%", ha="center", fontweight="bold")

x = range(len(QUESTIONS))
qids = [q[0] for q in QUESTIONS]
axes[1].bar([xi-0.2 for xi in x], df["base_rows"], width=0.35, label="Baseline", color="#e74c3c", alpha=0.8)
axes[1].bar([xi+0.2 for xi in x], df["rag_rows"],  width=0.35, label="RAG",      color="#2ecc71", alpha=0.8)
axes[1].set_xticks(list(x)); axes[1].set_xticklabels(qids)
axes[1].set_title("Rows Returned per Question"); axes[1].legend()
plt.tight_layout()
plt.savefig(str(OUT_DIR / "rag_evaluation.png"), dpi=150)
print("💾 rag_evaluation.png saved")

print(f"\n{'='*55}")
print(f"Baseline success rate : {df['base_success'].mean()*100:.0f}%")
print(f"RAG      success rate : {df['rag_success'].mean()*100:.0f}%")
print(f"Avg RAG attempts      : {df['rag_attempts'].mean():.1f}")
print(f"{'='*55}")
