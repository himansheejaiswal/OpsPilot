
import json
import re

from ai.evidence_collector import collect_incident_evidence
from ai.ollama_client import generate_response
from ai.knowledge_engine import search_knowledge


CONFIDENCE_LEVELS = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3
}


# ==========================================
# 1. EVIDENCE REGISTER
# ==========================================

def build_evidence_register(evidence):
    """
    Assign stable references to collected evidence.

    References identify actual collected records or
    calculated summaries. They do not establish causality.
    """

    register = []

    def add_evidence(reference, category, description, timestamp=None):
        register.append({
            "reference": reference,
            "category": category,
            "description": str(description),
            "timestamp": timestamp
        })

    # Alert records
    for index, alert in enumerate(evidence.get("alerts", []), 1):
        add_evidence(
            f"A-{index:03}",
            "ALERT",
            (
                f"{alert.get('resource', 'Unknown resource')}: "
                f"{alert.get('value', 'Unknown')} "
                f"({alert.get('severity', 'Unknown severity')}). "
                f"{alert.get('message', '')}"
            ),
            alert.get("timestamp")
        )

    metrics = evidence.get("metrics", {})
    summary = metrics.get("summary", {})
    samples = metrics.get("samples", [])

    # Metric summary records
    for field in ("cpu_usage", "ram_usage", "disk_usage"):
        metric = summary.get(field, {})

        if metric.get("samples", 0) > 0:
            add_evidence(
                f"M-SUM-{field.upper()}",
                "METRIC_SUMMARY",
                (
                    f"{field}: average={metric.get('average')}%, "
                    f"minimum={metric.get('minimum')}%, "
                    f"maximum={metric.get('maximum')}%, "
                    f"samples={metric.get('samples')}."
                )
            )

    # Individual metric samples
    for index, sample in enumerate(samples, 1):
        add_evidence(
            f"M-{index:03}",
            "METRIC",
            (
                f"CPU={sample.get('cpu_usage')}, "
                f"RAM={sample.get('ram_usage')}, "
                f"Disk={sample.get('disk_usage')}"
            ),
            sample.get("timestamp")
        )

    # Application logs
    for index, log in enumerate(evidence.get("logs", []), 1):
        add_evidence(
            f"L-{index:03}",
            "LOG",
            log.get("message", json.dumps(log, default=str)),
            log.get("timestamp")
        )

    # Operational events
    for index, event in enumerate(evidence.get("events", []), 1):
        add_evidence(
            f"E-{index:03}",
            "EVENT",
            event.get("description", json.dumps(event, default=str)),
            event.get("timestamp")
        )

    return register


# ==========================================
# 2. PYTHON EVIDENCE VALIDATION
# ==========================================

def validate_evidence(evidence, evidence_register=None):
    """
    Perform deterministic evidence checks.

    Python validation is authoritative.
    """

    alerts = evidence.get("alerts", [])
    metrics = evidence.get("metrics", {})
    summary = metrics.get("summary", {})
    samples = metrics.get("samples", [])

    evidence_register = evidence_register or []

    findings = []
    warnings = []
    verified_facts = []
    missing_evidence = []

    # Check missing evidence categories
    if not alerts:
        missing_evidence.append(
            "No linked alerts were found."
        )

    if not samples:
        missing_evidence.append(
            "No metric samples were found."
        )

    if not evidence.get("logs"):
        missing_evidence.append(
            "No matching application logs were collected."
        )

    if not evidence.get("events"):
        missing_evidence.append(
            "No matching operational events were collected."
        )

    # Validate metric summaries
    for field in ("cpu_usage", "ram_usage", "disk_usage"):

        metric = summary.get(field, {})
        count = metric.get("samples", 0)

        if count == 0:
            missing_evidence.append(
                f"No verified {field} measurements are available."
            )
            continue

        verified_facts.append({
            "claim": (
                f"{field}: average={metric.get('average')}%, "
                f"minimum={metric.get('minimum')}%, "
                f"maximum={metric.get('maximum')}%, "
                f"samples={count}."
            ),
            "evidence_reference": f"M-SUM-{field.upper()}"
        })

    # Compare recorded alert values against metric history
    for index, alert in enumerate(alerts, 1):

        resource = str(alert.get("resource", "")).lower()
        value = alert.get("value")

        if value is None:
            warnings.append({
                "message": (
                    f"Alert for {resource} has no recorded value."
                ),
                "evidence_reference": f"A-{index:03}"
            })
            continue

        metric_field = None

        if "cpu" in resource:
            metric_field = "cpu_usage"

        elif "ram" in resource or "memory" in resource:
            metric_field = "ram_usage"

        elif "disk" in resource:
            metric_field = "disk_usage"

        if not metric_field:
            continue

        metric = summary.get(metric_field, {})
        maximum = metric.get("maximum")

        if maximum is None:
            warnings.append({
                "message": (
                    f"Cannot compare {resource} alert with "
                    f"{metric_field} measurements."
                ),
                "evidence_reference": f"A-{index:03}"
            })
            continue

        if value > maximum + 20:
            findings.append({
                "message": (
                    f"Alert recorded {value}% for {resource}, "
                    f"but maximum collected {metric_field} "
                    f"was {maximum}%."
                ),
                "alert_reference": f"A-{index:03}",
                "metric_reference": f"M-SUM-{metric_field.upper()}"
            })

        elif value > maximum:
            warnings.append({
                "message": (
                    f"Alert value {value}% exceeds collected "
                    f"maximum {maximum}%. Difference is within "
                    f"the 20-percentage-point tolerance."
                ),
                "evidence_reference": f"A-{index:03}"
            })

    # Confidence policy
    if (
        missing_evidence
        or findings
        or warnings
        or not alerts
        or not samples
    ):
        confidence_ceiling = "LOW"
    else:
        confidence_ceiling = "MEDIUM"

    return {
        "findings": findings,
        "warnings": warnings,
        "missing_evidence": missing_evidence,
        "verified_facts": verified_facts,
        "confidence_ceiling": confidence_ceiling
    }


# ==========================================
# 3. KNOWLEDGE SEARCH
# ==========================================

def build_knowledge_query(evidence):

    incident = evidence.get("incident", {})
    alerts = evidence.get("alerts", [])
    metrics = evidence.get("metrics", {}).get("summary", {})

    query_parts = [
        str(incident.get("title", "")),
        str(incident.get("description", "")),
        str(incident.get("primary_resource", "")),
        str(incident.get("severity", ""))
    ]

    for alert in alerts:
        query_parts.append(str(alert.get("resource", "")))
        query_parts.append(str(alert.get("message", "")))

    for field, values in metrics.items():
        query_parts.append(str(field))

        if isinstance(values, dict):
            query_parts.append(str(values.get("maximum", "")))

    for log in evidence.get("logs", []):
        query_parts.append(str(log.get("message", "")))

    for event in evidence.get("events", []):
        query_parts.append(str(event.get("description", "")))

    return " ".join(
        part for part in query_parts if part.strip()
    )


def retrieve_incident_knowledge(evidence):
    """
    Retrieve general operational guidance.

    Knowledge is never treated as incident-specific proof.
    """

    query = build_knowledge_query(evidence)

    try:
        result = search_knowledge(query, top_k=3)

        if not result.get("success"):
            return {
                "success": False,
                "query": query,
                "total_matches": 0,
                "results": [],
                "error": result.get(
                    "error",
                    "Knowledge retrieval failed."
                )
            }

        return result

    except Exception as error:
        return {
            "success": False,
            "query": query,
            "total_matches": 0,
            "results": [],
            "error": str(error)
        }


# ==========================================
# 4. CONFIDENCE ENFORCEMENT
# ==========================================

def enforce_confidence(ai_result, confidence_ceiling):

    match = re.search(
        r"CONFIDENCE\s*:\s*(LOW|MEDIUM|HIGH)",
        ai_result,
        re.IGNORECASE
    )

    ai_confidence = (
        match.group(1).upper() if match else "LOW"
    )

    allowed_level = CONFIDENCE_LEVELS[confidence_ceiling]
    ai_level = CONFIDENCE_LEVELS[ai_confidence]

    final_level = (
        ai_confidence
        if ai_level <= allowed_level
        else confidence_ceiling
    )

    return {
        "ai_confidence": ai_confidence,
        "confidence_ceiling": confidence_ceiling,
        "final_confidence": final_level
    }


def explain_confidence(validation, evidence):
    """
    Generate a deterministic explanation of confidence.
    """

    reasons = []

    if validation["findings"]:
        reasons.append(
            "Contradictory evidence was detected."
        )

    if validation["warnings"]:
        reasons.append(
            "One or more evidence validation warnings exist."
        )

    if validation["missing_evidence"]:
        reasons.append(
            "Some expected evidence is missing."
        )

    if not evidence.get("logs"):
        reasons.append(
            "No matching logs were collected."
        )

    if not evidence.get("events"):
        reasons.append(
            "No matching operational events were collected."
        )

    if not reasons:
        reasons.append(
            "No contradictions or missing evidence were detected "
            "by the current validation checks. This does not prove "
            "that the identified cause is correct."
        )

    return reasons


# ==========================================
# 5. BUILD EXPLAINABILITY REPORT
# ==========================================

def build_explainability(
    evidence,
    validation,
    register,
    knowledge,
    confidence
):

    knowledge_references = []

    for index, item in enumerate(knowledge.get("results", []), 1):
        knowledge_references.append({
            "reference": f"K-{index:03}",
            "title": item.get("title", "Untitled"),
            "source": item.get("source", "Unknown"),
            "similarity_score": item.get("similarity_score", 0)
        })

    return {
        "evidence_register": register,
        "verified_facts": validation["verified_facts"],
        "contradictions": validation["findings"],
        "warnings": validation["warnings"],
        "missing_evidence": validation["missing_evidence"],
        "knowledge_references": knowledge_references,
        "confidence": confidence,
        "confidence_reasons": explain_confidence(
            validation, evidence
        ),
        "root_cause_established": False,
        "explanation": (
            "No technical root cause is automatically established "
            "by the current evidence validation rules."
        )
    }


# ==========================================
# 6. BUILD AUTHORITATIVE RCA REPORT
# ==========================================

def build_authoritative_analysis(
    evidence,
    validation,
    knowledge,
    ai_result,
    confidence,
    explainability
):

    incident = evidence["incident"]
    report = []

    report.append("OPS PILOT - EXPLAINABLE ROOT CAUSE ANALYSIS")
    report.append("=" * 48)

    report.append("\nINCIDENT:")
    report.append(f"Incident ID: {incident['incident_id']}")
    report.append(f"Resource: {incident['primary_resource']}")
    report.append(f"Severity: {incident['severity']}")
    report.append(f"Status: {incident['status']}")

    report.append("\nVERIFIED FACTS:")

    for fact in validation["verified_facts"]:
        report.append(
            f"- [{fact['evidence_reference']}] {fact['claim']}"
        )

    if not validation["verified_facts"]:
        report.append("- No verified metric facts available.")

    report.append("\nEVIDENCE REGISTER:")

    for item in explainability["evidence_register"]:
        report.append(
            f"- [{item['reference']}] {item['category']}: "
            f"{item['description']}"
        )

    if not explainability["evidence_register"]:
        report.append("- No evidence records available.")

    report.append("\nCONTRADICTORY EVIDENCE:")

    for item in validation["findings"]:
        report.append(
            f"- [{item['alert_reference']}] compared with "
            f"[{item['metric_reference']}]: {item['message']}"
        )

    if not validation["findings"]:
        report.append("- No contradictions detected.")

    report.append("\nEVIDENCE WARNINGS:")

    for item in validation["warnings"]:
        report.append(
            f"- [{item['evidence_reference']}] {item['message']}"
        )

    if not validation["warnings"]:
        report.append("- No validation warnings.")

    report.append("\nMISSING EVIDENCE:")

    if validation["missing_evidence"]:
        report.extend(
            f"- {item}"
            for item in validation["missing_evidence"]
        )
    else:
        report.append("- No expected evidence categories missing.")

    report.append("\nRETRIEVED KNOWLEDGE:")

    if knowledge.get("results"):
        for index, item in enumerate(knowledge["results"], 1):
            report.append(
                f"\n[K-{index:03}] {item['title']} "
                f"(Source: {item['source']}, "
                f"Similarity: {item['similarity_score']})"
            )
            report.append(item.get("content", ""))

    else:
        report.append("- No relevant operational guidance retrieved.")

    report.append(
        "\nKnowledge references are general guidance, "
        "not verified incident evidence."
    )

    report.append("\nROOT CAUSE ASSESSMENT:")
    report.append(
        "Not established. Current evidence does not confirm "
        "a technical root cause."
    )

    report.append("\nCONFIDENCE:")
    report.append(confidence["final_confidence"])

    report.append("\nWHY THIS CONFIDENCE LEVEL?")

    for reason in explainability["confidence_reasons"]:
        report.append(f"- {reason}")

    report.append("\nCONFIDENCE ENFORCEMENT:")
    report.append(
        f"AI confidence: {confidence['ai_confidence']}"
    )
    report.append(
        f"Python ceiling: {confidence['confidence_ceiling']}"
    )
    report.append(
        f"Final enforced confidence: {confidence['final_confidence']}"
    )

    report.append("\nAI-GENERATED HYPOTHESES (NOT VERIFIED):")
    report.append(
        "AI-generated narrative is excluded from the authoritative "
        "report to prevent unsupported conclusions from being "
        "presented as incident findings."
    )
    report.append(
        "Refer to the verified facts, evidence register, and "
        "knowledge-based investigation guidance above."
    )

    return "\n".join(report)


# ==========================================
# 7. MAIN RCA ENGINE
# ==========================================

def analyze_incident(incident_id):

    # Step 1: Collect evidence
    evidence = collect_incident_evidence(incident_id)

    if not evidence.get("success"):
        return evidence

    # Step 2: Build evidence references
    register = build_evidence_register(evidence)

    # Step 3: Validate evidence
    validation = validate_evidence(evidence, register)

    # Step 4: Retrieve knowledge
    knowledge = retrieve_incident_knowledge(evidence)

    # Step 5: Prepare AI input
    prompt_data = {
        "evidence_register": register,
        "incident": evidence["incident"],
        "alerts": evidence["alerts"],
        "metric_summary": evidence["metrics"]["summary"],
        "metric_samples": evidence["metrics"]["samples"],
        "logs": evidence["logs"],
        "events": evidence["events"],
        "evidence_counts": evidence["evidence_counts"],
        "python_validation": validation,
        "retrieved_knowledge": knowledge
    }

    prompt = f"""
You are the investigation assistant for OpsPilot.

Analyze the supplied incident data and retrieved knowledge.

STRICT RULES:

1. Alert values are recorded alert data, not independently
   verified measurements.
2. Never invent logs, events, processes or system behaviour.
3. Never invent supporting evidence.
4. A discrepancy is not proof of a root cause.
5. Do not claim causality without direct supporting evidence.
6. Do not describe missing information as proof.
7. Retrieved knowledge is general guidance, not incident proof.
8. Clearly distinguish hypotheses from verified facts.
9. Do not claim a metric is high without a supplied threshold.
10. Do not claim a possible cause actually occurred.
11. Do not suggest arbitrary shell commands.
12. Do not recommend destructive or automatic remediation.
13. Suggest investigation steps rather than unverified fixes.
14. If evidence is insufficient, state that the root cause
    cannot be established.
15. Use only evidence references present in the evidence register.
16. Metric summary references identify calculated summaries,
    not individual raw metric samples.
17. Do not treat missing logs or events as proof of a cause.

Return these headings:

POSSIBLE CAUSES:
SUPPORTING EVIDENCE:
ALTERNATIVE HYPOTHESES:
KNOWLEDGE-BASED INVESTIGATION:
NEXT INVESTIGATION:
CONFIDENCE: LOW / MEDIUM / HIGH

Any evidence reference you mention must correspond to a
reference supplied in the evidence register.

Do not create new evidence references.

Python validation is authoritative.

INCIDENT DATA:
{json.dumps(prompt_data, indent=2, default=str)}
"""

    # Step 6: Generate local AI analysis
    ai_result = generate_response(prompt)

    if ai_result.startswith("ERROR:"):
        return {
            "success": False,
            "error": ai_result,
            "incident_id": incident_id,
            "python_validation": validation,
            "knowledge_retrieval": knowledge
        }

    # Step 7: Enforce confidence
    confidence = enforce_confidence(
        ai_result,
        validation["confidence_ceiling"]
    )

    # Step 8: Build explainability data
    explainability = build_explainability(
        evidence,
        validation,
        register,
        knowledge,
        confidence
    )

    # Step 9: Build final report
    final_analysis = build_authoritative_analysis(
        evidence,
        validation,
        knowledge,
        ai_result,
        confidence,
        explainability
    )

    return {
        "success": True,
        "incident_id": incident_id,
        "incident": evidence["incident"],
        "python_validation": validation,
        "confidence": confidence,
        "explainability": explainability,
        "evidence_counts": evidence["evidence_counts"],
        "knowledge_retrieval": {
            "success": knowledge.get("success", False),
            "query": knowledge.get("query", ""),
            "total_matches": knowledge.get("total_matches", 0),
            "retrieval_method": knowledge.get(
                "retrieval_method",
                "TF-IDF + Cosine Similarity"
            ),
            "results": [
                {
                    "title": item.get("title"),
                    "source": item.get("source"),
                    "similarity_score": item.get("similarity_score")
                }
                for item in knowledge.get("results", [])
            ]
        },
        "rca_analysis": final_analysis,
        "analysis_engine": "Ollama - qwen2.5:1.5b"
    }
