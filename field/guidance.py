"""Offline, section-bounded retrieval. Only indexed clauses may become actions."""
from pathlib import Path
from collections import Counter
import datetime
import json
import math
import re
import uuid

SOURCES = json.loads((Path(__file__).resolve().parents[1] / "knowledge_base/reviewed.json").read_text())


def tokens(s):
    return set(re.findall("[a-z]+", s.lower())) - set("a an of the through in on or by to is and for".split())


def chunks():
    for doc in SOURCES:
        for key, terms, text in doc["clauses"]:
            yield dict(citation_tag=f"[{key}]", source_doc=doc["source"], section=doc["section"],
                       url=doc["url"], content=text, terms=terms)


def retrieve(query, k=3):
    rows = list(chunks())
    bags = [tokens(row["terms"] + " " + row["content"]) for row in rows]
    freq = Counter(t for bag in bags for t in bag)
    q = tokens(query)
    ranked = []
    for row, bag in zip(rows, bags):
        hits = q & bag
        if hits:
            score = sum(math.log((len(rows)+1)/freq[t]) for t in sorted(hits))
            ranked.append(dict(row, score=score, similarity_score=len(hits)/len(q),
                               snippet=row["content"] + " — " + row["url"]))
    return sorted(ranked, key=lambda r: -r["score"])[:k]


def actions(rows):
    return [dict(priority_level="General guidance", action_title=row["section"],
                 action_details=row["content"], citation=row["citation_tag"] + " " + row["url"])
            for row in rows]


def faithful(action, retrieved):
    return action in actions(retrieved) and action in actions(chunks())


def sitrep(visual, metrics):
    scene, objects = visual["scene"], visual["detections"]
    contact = objects.get("contact_status", "unavailable")
    risks = [d["label"] for d in objects["items"] if d["at_risk"]]
    roads = metrics["roads"]["flooded_road_coverage_pct"]
    buildings = metrics["buildings"]["flooded_building_count"]
    query = ["warning"]
    if roads:
        query.append("driving road")
    if buildings:
        query.append("building power")
    if scene["water_fraction"]:
        query.append("moving current")
    if scene["severity"] == "high":
        query.append("shelter")
    for label in risks:
        query.append("pedestrian person" if label == "person" else "vehicle car")
    rows = retrieve(" ".join(query))
    items = [a for a in actions(rows) if faithful(a, rows)]
    risk_counts = ", ".join(f"{risks.count(label)} {label}" for label in sorted(set(risks)))
    flag_summary = "unavailable" if contact == "unavailable" else risk_counts or "none above threshold"
    fraction = scene["water_fraction"]
    coverage = "unavailable" if fraction is None else f"{100*fraction:.2f}%"
    text = (f"Experimental image analysis ({metrics['model_used']}). Water or flooded road pixels {coverage}. "
            f"Flooded building regions {buildings}. Flooded road pixels {roads}%. "
            f"Detector {objects['status']} ({objects.get('scope', 'no class information')}). "
            f"Unvalidated contact heuristic {contact}. Possible flags {flag_summary}. "
            f"Scene depth {scene['depth']}. Severity {scene['severity']}. Confidence {scene['confidence']}. "
            + scene["method"])
    report = dict(report_id=uuid.uuid4().hex[:10], timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  severity_classification=dict(severity_tier=scene["severity"], severity_score=None, confidence=scene["confidence"],
                                               triage_summary=text),
                  damage_assessment=dict(flood_coverage_pct=metrics["damage_summary"]["flood_coverage_pct"],
                    flooded_buildings_count=buildings, flooded_road_pct=roads,
                    non_flooded_buildings_count=metrics["buildings"]["non_flooded_building_count"],
                    possible_contacts=len(risks) if contact != "unavailable" else "unavailable"),
                  prioritized_actions=items, retrieved_citations=[a["citation"] for a in items])
    md = "## Draft SITREP\n" + text + "\n\n### General public guidance\n" + "\n".join(
        "- " + a["action_details"] + " " + a["citation"] for a in items)
    return dict(incident_report=report, markdown_rendered=md, retrieved_protocols=rows)
