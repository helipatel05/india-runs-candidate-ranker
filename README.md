# Senior AI Engineer — Candidate Ranker
**Hackathon Submission · Redrob AI**

Reads candidates.jsonl, scores every candidate using a 4-component weighted formula, and outputs the top 100 ranked candidates.

---

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

### Outputs

| File | Description |
|---|---|
| `submission.csv` | ✅ Required hackathon format — 100 rows |
| `breakdown.csv` | Score component detail per candidate |
| `report.html` | Visual analytics report (open in browser) |

---

## Scoring Formula

```
raw_score  = (skill × 0.35) + (experience × 0.25) + (signals × 0.30) + (education × 0.10)
final_score = raw_score × title_multiplier
final_score = final_score × 0.1       # if disqualified
final_score = clamp(final_score, 0.01, 0.99)
```

---

## Component 1 — Skill Match (weight 0.35)

Each candidate skill is matched against 20 core skills required for the role:

> embeddings, vector database, retrieval, ranking, NLP, LLMs, fine-tuning, LoRA, Pinecone, Weaviate, Milvus, FAISS, Elasticsearch, sentence-transformers, Python, PyTorch, RAG, information retrieval, search, recommendation

Per matched skill:
```
contribution = proficiency_score × (0.5 + 0.5 × confidence)
confidence   = min(endorsements / 50, 1.0)   # default 0.5 if unknown
```

Proficiency levels: `advanced/expert/senior = 1.0`, `intermediate/mid = 0.6`, `beginner/junior/basic = 0.3`

Final skill score = sum(contributions) / 20, capped at 1.0.

---

## Component 2 — Experience (weight 0.25)

| Years | Score | Band |
|---|---|---|
| 5 – 9 yr | 1.0 | Ideal |
| 4 – 5 yr | 0.7 | Slightly under |
| 9 – 12 yr | 0.5 | Over |
| 12 – 15 yr | 0.4 | Over |
| < 3 yr | 0.2 | Too junior |
| > 15 yr | 0.2 | Too senior |

Title multiplier applied after combining components:

| Current title contains | Multiplier |
|---|---|
| Marketing / Sales / HR / Civil / Mechanical | ×0.3 |
| AI / ML / Engineer / Data / NLP / Research | ×1.1 |
| Anything else | ×1.0 |

---

## Component 3 — Behavioral Signals (weight 0.30)

| Signal | Sub-weight | Notes |
|---|---|---|
| recruiter_response_rate | 0.30 | 0–1 float; fallback 0.5 if missing |
| interview_completion_rate | 0.20 | 0–1 float; fallback 0.5 if missing |
| github_activity_score | 0.20 | Normalised /100; ignored if -1 |
| notice_period_days | 0.15 | ≤30d=1.0, 31–60=0.8, 61–90=0.6, >90=0.4 |
| profile_completeness_score | 0.15 | Normalised /100; fallback 0.5 |

Multipliers applied after summing:

| Condition | Multiplier |
|---|---|
| last_active_date > 180 days ago | ×0.5 |
| open_to_work_flag = true | ×1.1 |
| verified_email AND verified_phone | ×1.05 |

---

## Component 4 — Education (weight 0.10)

| Tier | Score |
|---|---|
| Tier 1 | 1.0 |
| Tier 2 | 0.8 |
| Tier 3 | 0.6 |
| Tier 4 | 0.4 |
| Tier 5 | 0.2 |
| Unknown | 0.3 |

---

## Disqualification Rules

A candidate is not removed from ranking but their score is multiplied by 0.1, pushing them to the bottom:

1. **Consulting-only career** — entire work history at TCS, Infosys, Wipro, or Accenture.
2. **Wrong domain** — bio/skills contain CV / computer vision / speech / robotics with no AI/ML skills (NLP, LLM, embedding, RAG, PyTorch, etc.).

---

## Reasoning String Format

Each row in submission.csv includes a one-line reasoning:
```
<current_title> <X>yr; skills: <top4_skills>; response rate <rrr>
```
Example:
```
Senior ML Engineer 7yr; skills: python,llms,rag,embeddings; response rate 0.87
```

---

## Output Files

### submission.csv
| Column | Type | Description |
|---|---|---|
| candidate_id | string | Candidate identifier |
| rank | int | 1–100, no duplicates |
| score | float | Final score (non-increasing, 0.01–0.99) |
| reasoning | string | One-line explanation |

### breakdown.csv
All columns from submission.csv plus per-component raw scores, weighted scores, title multiplier, experience band, education tier, matched skill names, and disqualification status.

### report.html
Open in any browser. Contains:
- KPI stats bar (top score, P10/P25/P50 cutoffs, average, disqualified count)
- Executive summary with 5 insight cards + recruiter action items
- Top 10 candidate cards (avatar, radar chart, skill tags, availability)
- Score distribution histogram (P10/P25/P50 threshold lines)
- Experience distribution bar chart (ideal band highlighted)
- Core skill frequency chart (Top 10 share overlaid)
- Behavioral signals heatmap — Top 25 candidates
- Full 100-row ranked table with score bars and signal breakdown

---

## Design Decisions

**Why signals get 0.30 (highest weight)?**
Signals are real-time behavioral data — response rate, interview completion, notice period — that directly predict hiring velocity. A technically strong candidate who never responds is a poor hire; signals filter for reachability.

**Why experience is capped at 0.2 for extremes (<3yr and >15yr)?**
The role requires someone who can independently lead an AI/search system. Under 3 years rarely has production-system ownership; over 15 years is likely over-scoped for a hands-on individual-contributor role.

**Why disqualified candidates get ×0.1 (not dropped)?**
Strict removal could cause ranking gaps or edge cases if fewer than 100 non-disqualified candidates exist. Multiplying by 0.1 keeps them in the pool but ensures they only surface if the pool is thin.

**Why endorsements feed into confidence (not a standalone score)?**
Endorsements are noisy signals — someone with 2 endorsements and expert-level real usage is stronger than someone with 80 endorsements and "basic" proficiency. Confidence modulates weight rather than directly inflating scores.

---

## Requirements

```
pandas
python-docx
```

Python 3.8+ required.
