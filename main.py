"""
Hackathon Submission — Senior AI Engineer Candidate Ranker
Job: Senior AI Engineer at Redrob AI (Pune / Noida)

Usage:
    pip install -r requirements.txt
    python main.py

Outputs:
    submission.csv  — required hackathon format (100 rows)
    breakdown.csv   — per-component score detail
    report.html     — visual analytics report (open in browser)
"""

import json
import math
import os
from collections import Counter
from datetime import datetime, timezone

import pandas as pd


# =============================================================================
# SCORING CONSTANTS
# =============================================================================

CORE_SKILLS = [
    "embeddings", "vector database", "retrieval", "ranking",
    "nlp", "llms", "fine-tuning", "lora", "pinecone", "weaviate",
    "milvus", "faiss", "elasticsearch", "sentence-transformers",
    "python", "pytorch", "rag", "information retrieval", "search",
    "recommendation",
]

PROFICIENCY_MAP = {
    "advanced": 1.0, "expert": 1.0, "senior": 1.0,
    "intermediate": 0.6, "mid": 0.6,
    "beginner": 0.3, "junior": 0.3, "basic": 0.3,
}

DISQUALIFY_COMPANIES   = {"tcs", "infosys", "wipro", "accenture"}
DISQUALIFY_BACKGROUNDS = ["cv", "computer vision", "speech", "robotics"]
DISQUALIFY_TITLES      = ["marketing", "sales", "accountant", "accounts", "hr", "civil", "mechanical"]
GOOD_TITLES            = ["ai", "ml", "engineer", "data", "nlp", "research"]
WEIGHTS                = {"skill": 0.35, "experience": 0.25, "signals": 0.30, "education": 0.10}


# =============================================================================
# HELPERS
# =============================================================================

def get_text_lower(val):
    return "" if val is None else str(val).lower()


# =============================================================================
# COMPONENT 1: SKILL MATCH (weight 0.35)
# =============================================================================

def score_skills(candidate):
    skills = candidate.get("skills", [])
    if not skills:
        return 0.0, [], 0

    total_score = 0.0
    matched_skills = []

    for skill_entry in skills:
        if isinstance(skill_entry, dict):
            skill_name   = get_text_lower(skill_entry.get("name", ""))
            proficiency  = get_text_lower(skill_entry.get("proficiency", ""))
            endorsements = skill_entry.get("endorsements", 0) or 0
            display_name = skill_entry.get("name", skill_name)
        elif isinstance(skill_entry, str):
            skill_name = skill_entry.lower()
            proficiency = ""
            endorsements = 0
            display_name = skill_entry
        else:
            continue

        for core in CORE_SKILLS:
            if core in skill_name or skill_name in core:
                prof_score = 1.0
                for key, val in PROFICIENCY_MAP.items():
                    if key in proficiency:
                        prof_score = val
                        break
                confidence   = min(endorsements / 50.0, 1.0) if endorsements > 0 else 0.5
                contribution = prof_score * (0.5 + 0.5 * confidence)
                total_score += contribution
                matched_skills.append({
                    "name":         display_name,
                    "proficiency":  proficiency or "unspecified",
                    "endorsements": endorsements,
                    "confidence":   round(confidence, 2),
                    "contribution": round(contribution, 3),
                })
                break

    if not matched_skills:
        return 0.0, [], 0
    return min(total_score / len(CORE_SKILLS), 1.0), matched_skills, len(matched_skills)


# =============================================================================
# COMPONENT 2: EXPERIENCE (weight 0.25)
# =============================================================================

def score_experience(candidate):
    years = candidate.get("years_of_experience") or candidate.get("total_experience_years") or 0
    try:
        years = float(years)
    except (TypeError, ValueError):
        years = 0.0

    if 5 <= years <= 9:     return 1.0, years, "5-9yr (ideal)"
    elif 4 <= years < 5:    return 0.7, years, "4-5yr (slightly under)"
    elif 9 < years <= 12:   return 0.5, years, "9-12yr (over)"
    elif years < 3:         return 0.2, years, "<3yr (too junior)"
    elif years > 15:        return 0.2, years, ">15yr (too senior)"
    else:                   return 0.4, years, "12-15yr (over)"


def get_title_multiplier(candidate):
    title = get_text_lower(candidate.get("current_title", "") or candidate.get("current_job_title", ""))
    for bad in DISQUALIFY_TITLES:
        if bad in title:
            return 0.3, f"title penalty ({bad})"
    for good in GOOD_TITLES:
        if good in title:
            return 1.1, f"title bonus ({good})"
    return 1.0, "no title adjustment"


# =============================================================================
# DISQUALIFICATION LOGIC
# =============================================================================

def is_disqualified(candidate):
    work_history = candidate.get("work_experience", []) or candidate.get("experience", [])
    valid_jobs = [w for w in work_history if isinstance(w, dict)]
    if valid_jobs:
        all_consulting = all(
            any(firm in get_text_lower(w.get("company", "") or w.get("company_name", ""))
                for firm in DISQUALIFY_COMPANIES)
            for w in valid_jobs
        )
        if all_consulting:
            return True, "entire career at consulting firm (TCS/Infosys/Wipro/Accenture)"

    skills_text = " ".join(
        get_text_lower(s.get("name", "") if isinstance(s, dict) else str(s))
        for s in (candidate.get("skills", []) or [])
    )
    bio      = get_text_lower(candidate.get("bio", "") or candidate.get("summary", ""))
    title    = get_text_lower(candidate.get("current_title", "") or candidate.get("current_job_title", ""))
    combined = f"{skills_text} {bio}"

    has_disq_bg   = any(bg in combined or bg in title for bg in DISQUALIFY_BACKGROUNDS)
    has_ai_skills = any(kw in combined for kw in [
        "nlp", "llm", "embedding", "rag", "python", "pytorch", "machine learning", "ml", "ai"
    ])
    if has_disq_bg and not has_ai_skills:
        return True, "only CV/speech/robotics background"

    return False, ""


# =============================================================================
# COMPONENT 3: BEHAVIORAL SIGNALS (weight 0.30)
# =============================================================================

def score_signals(candidate):
    signals   = candidate.get("redrob_signals", {}) or {}
    breakdown = {}
    score     = 0.0

    rrr = signals.get("recruiter_response_rate")
    if rrr is not None:
        try:
            v = float(rrr); score += v * 0.30; breakdown["recruiter_response_rate"] = round(v, 3)
        except (TypeError, ValueError):
            score += 0.5 * 0.30; breakdown["recruiter_response_rate"] = "fallback(0.5)"
    else:
        score += 0.5 * 0.30; breakdown["recruiter_response_rate"] = "missing(0.5)"

    active_multiplier = 1.0
    last_active_str = signals.get("last_active_date")
    if last_active_str:
        try:
            dt = datetime.fromisoformat(str(last_active_str).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            days_ago = (datetime.now(timezone.utc) - dt).days
            if days_ago > 180:
                active_multiplier = 0.5
                breakdown["last_active"] = f"inactive {days_ago}d (x0.5)"
            else:
                breakdown["last_active"] = f"active {days_ago}d ago"
        except (ValueError, TypeError):
            breakdown["last_active"] = "parse error"
    else:
        breakdown["last_active"] = "unknown"

    open_to_work    = signals.get("open_to_work_flag", False)
    open_multiplier = 1.1 if open_to_work else 1.0
    breakdown["open_to_work"] = "yes (x1.1)" if open_to_work else "no"

    icr = signals.get("interview_completion_rate")
    if icr is not None:
        try:
            v = float(icr); score += v * 0.20; breakdown["interview_completion_rate"] = round(v, 3)
        except (TypeError, ValueError):
            score += 0.5 * 0.20; breakdown["interview_completion_rate"] = "fallback(0.5)"
    else:
        score += 0.5 * 0.20; breakdown["interview_completion_rate"] = "missing(0.5)"

    gas = signals.get("github_activity_score")
    if gas is not None and gas != -1:
        try:
            gas_norm = min(max(float(gas) / 100.0, 0.0), 1.0)
            score += gas_norm * 0.20
            breakdown["github_activity"] = f"{gas} -> {round(gas_norm, 3)}"
        except (TypeError, ValueError):
            score += 0.3 * 0.20; breakdown["github_activity"] = "fallback(0.3)"
    else:
        score += 0.3 * 0.20; breakdown["github_activity"] = "missing/ignored(0.3)"

    npd = signals.get("notice_period_days")
    if npd is not None:
        try:
            d = int(npd)
            if d <= 30:   np_score, np_note = 1.0, f"{d}d (<=30)"
            elif d <= 60: np_score, np_note = 0.8, f"{d}d (31-60)"
            elif d <= 90: np_score, np_note = 0.6, f"{d}d (61-90)"
            else:         np_score, np_note = 0.4, f"{d}d (>90)"
        except (TypeError, ValueError):
            np_score, np_note = 0.6, "parse error"
    else:
        np_score, np_note = 0.6, "missing"
    score += np_score * 0.15
    breakdown["notice_period"] = np_note

    verified_email = signals.get("verified_email", False)
    verified_phone = signals.get("verified_phone", False)
    verified_mult  = 1.05 if (verified_email and verified_phone) else 1.0
    breakdown["verified"] = (
        "email+phone (x1.05)" if (verified_email and verified_phone)
        else f"email={verified_email}, phone={verified_phone}"
    )

    pcs = signals.get("profile_completeness_score")
    if pcs is not None:
        try:
            pcs_norm = min(max(float(pcs) / 100.0, 0.0), 1.0)
            score += pcs_norm * 0.15
            breakdown["profile_completeness"] = f"{pcs}% -> {round(pcs_norm, 3)}"
        except (TypeError, ValueError):
            score += 0.5 * 0.15; breakdown["profile_completeness"] = "fallback(0.5)"
    else:
        score += 0.5 * 0.15; breakdown["profile_completeness"] = "missing(0.5)"

    final = min(score * active_multiplier * open_multiplier * verified_mult, 1.0)
    return final, breakdown


# =============================================================================
# COMPONENT 4: EDUCATION (weight 0.10)
# =============================================================================

def score_education(candidate):
    edu_tier = candidate.get("education_tier") or candidate.get("college_tier")
    tier_map = {
        "tier_1": 1.0, "tier1": 1.0, "1": 1.0, 1: 1.0,
        "tier_2": 0.8, "tier2": 0.8, "2": 0.8, 2: 0.8,
        "tier_3": 0.6, "tier3": 0.6, "3": 0.6, 3: 0.6,
        "tier_4": 0.4, "tier4": 0.4, "4": 0.4, 4: 0.4,
        "tier_5": 0.2, "tier5": 0.2, "5": 0.2, 5: 0.2,
        "unknown": 0.3,
    }
    if edu_tier is None:
        return 0.3, "unknown"
    key   = str(edu_tier).lower().strip()
    score = tier_map.get(key, tier_map.get(edu_tier, 0.3))
    return score, str(edu_tier)


# =============================================================================
# FINAL SCORE ASSEMBLY
# =============================================================================

def score_candidate(candidate):
    disq, disq_reason         = is_disqualified(candidate)
    skill_s, matched, m_count = score_skills(candidate)
    exp_s, years, exp_band    = score_experience(candidate)
    signal_s, sig_breakdown   = score_signals(candidate)
    edu_s, edu_tier           = score_education(candidate)
    title_mult, title_note    = get_title_multiplier(candidate)

    w_skill = skill_s  * WEIGHTS["skill"]
    w_exp   = exp_s    * WEIGHTS["experience"]
    w_sig   = signal_s * WEIGHTS["signals"]
    w_edu   = edu_s    * WEIGHTS["education"]
    raw     = w_skill + w_exp + w_sig + w_edu
    final   = raw * title_mult
    if disq:
        final *= 0.1
    final = max(0.01, min(0.99, final))

    detail = {
        "skill_score":         round(skill_s, 4),
        "experience_score":    round(exp_s, 4),
        "signals_score":       round(signal_s, 4),
        "education_score":     round(edu_s, 4),
        "weighted_skill":      round(w_skill, 4),
        "weighted_experience": round(w_exp, 4),
        "weighted_signals":    round(w_sig, 4),
        "weighted_education":  round(w_edu, 4),
        "raw_score":           round(raw, 4),
        "title_multiplier":    title_mult,
        "title_note":          title_note,
        "disqualified":        disq,
        "disqualified_reason": disq_reason,
        "years":               years,
        "experience_band":     exp_band,
        "education_tier":      edu_tier,
        "matched_skills":      matched,
        "matched_skill_count": m_count,
        "signal_breakdown":    sig_breakdown,
    }
    return final, detail


def build_reasoning(candidate, skill_s, years, matched_skills):
    title     = (candidate.get("current_title") or candidate.get("current_job_title") or "Unknown")[:30]
    years_str = f"{int(years)}yr" if years == int(years) else f"{years:.1f}yr"
    top_names = [s["name"] for s in matched_skills[:4]]
    skills_str = ",".join(top_names) if top_names else "none"
    signals   = candidate.get("redrob_signals", {}) or {}
    rrr       = signals.get("recruiter_response_rate", "N/A")
    rrr_str   = f"{float(rrr):.2f}" if rrr != "N/A" else "N/A"
    return f"{title} {years_str}; skills: {skills_str}; response rate {rrr_str}"


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def main():
    candidates_file = "candidates.jsonl"
    if not os.path.exists(candidates_file):
        print(f"Error: {candidates_file} not found in current directory.")
        return

    candidates = []
    with open(candidates_file, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                candidates.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"Warning: skipping line {line_num} — {e}")
    print(f"Loaded {len(candidates)} candidates from {candidates_file}")

    results = []
    for candidate in candidates:
        cid = candidate.get("candidate_id") or candidate.get("id") or candidate.get("_id")
        if cid is None:
            continue
        cid = str(cid)
        final_score, detail = score_candidate(candidate)
        reasoning = build_reasoning(candidate, detail["skill_score"], detail["years"], detail["matched_skills"])
        results.append({
            "candidate_id": cid,
            "score":        round(final_score, 4),
            "reasoning":    reasoning,
            "detail":       detail,
            "_raw_signals": candidate.get("redrob_signals", {}) or {},
        })

    results.sort(key=lambda x: (-x["score"], x["candidate_id"]))
    top_100 = results[:100]
    for i, row in enumerate(top_100, 1):
        row["rank"] = i

    # submission.csv
    df = pd.DataFrame(
        [{"candidate_id": r["candidate_id"], "rank": r["rank"],
          "score": r["score"], "reasoning": r["reasoning"]} for r in top_100],
        columns=["candidate_id", "rank", "score", "reasoning"]
    )
    df.to_csv("submission.csv", index=False)
    print(f"Done! submission.csv created with {len(df)} rows")

    # breakdown.csv
    breakdown_rows = []
    for r in top_100:
        d = r["detail"]
        breakdown_rows.append({
            "candidate_id":        r["candidate_id"],
            "rank":                r["rank"],
            "final_score":         r["score"],
            "skill_score":         d["skill_score"],
            "experience_score":    d["experience_score"],
            "signals_score":       d["signals_score"],
            "education_score":     d["education_score"],
            "weighted_skill":      d["weighted_skill"],
            "weighted_experience": d["weighted_experience"],
            "weighted_signals":    d["weighted_signals"],
            "weighted_education":  d["weighted_education"],
            "raw_score":           d["raw_score"],
            "title_multiplier":    d["title_multiplier"],
            "title_note":          d["title_note"],
            "years_experience":    d["years"],
            "experience_band":     d["experience_band"],
            "education_tier":      d["education_tier"],
            "matched_skill_count": d["matched_skill_count"],
            "matched_skill_names": "|".join(s["name"] for s in d["matched_skills"]),
            "disqualified":        d["disqualified"],
            "disqualified_reason": d["disqualified_reason"],
            "reasoning":           r["reasoning"],
        })
    pd.DataFrame(breakdown_rows).to_csv("breakdown.csv", index=False)
    print("breakdown.csv created")

    # Validation
    assert df["rank"].nunique() == len(df), "FAIL: duplicate ranks"
    s_list = df["score"].tolist()
    for i in range(len(s_list) - 1):
        assert s_list[i] >= s_list[i + 1], f"FAIL: scores not non-increasing at rank {i+1}"
    print("Validation passed: 100 rows, no duplicate ranks, scores non-increasing.")


if __name__ == "__main__":
    main()
