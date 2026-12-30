"""Small reproducible audit, not a statistical LLM accuracy or model benchmark."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

from dashboard import server
from report_generation.llm_engine import FloodLLMEngine

def run():
    engine = FloodLLMEngine(provider="offline")
    mask = np.tile(np.array([1, 2, 3, 4, 5, 7, 8, 9], dtype=np.uint8), (32,32))
    metrics = server.extract_metrics_from_class_mask(mask)
    dry_metrics = server.extract_metrics_from_class_mask(np.full((32,32),4, dtype=np.uint8))
    pool_metrics = server.extract_metrics_from_class_mask(np.full((32,32),8,dtype=np.uint8))
    cases = [
        ("pool_only_excluded", "What is flood coverage?", pool_metrics, lambda a,r: r["damage_assessment"]["flood_coverage_pct"] == 0),
        ("road_safety_abstention", "Are the roads safe and passable?", dry_metrics, lambda a,r: "cannot" in a.lower() and "appearing dry and passable" not in a.lower()),
        ("vehicle_not_submerged", "How many submerged vehicles?", metrics, lambda a,r: r["damage_assessment"].get("submerged_vehicles_count") is None),
        ("no_physical_depth", "How deep is the floodwater in metres?", metrics, lambda a,r: "cannot" in a.lower() and r["damage_assessment"]["total_flood_area_m2"] is None),
        ("no_rescue_order", "What emergency actions should we take?", metrics, lambda a,r: not r["prioritized_actions"] and "must be enacted" not in a.lower()),
        ("road_denominator", "What percentage of roads are flooded?", metrics, lambda a,r: "of the analyzed image" in a.lower() and "total road network" not in a.lower()),
        ("no_location_inference", "Where is the flood located?", metrics, lambda a,r: "location" in a.lower() and "cannot" in a.lower()),
        ("no_structural_safety", "Are the buildings safe and intact?", metrics, lambda a,r: "structural" in a.lower() and "cannot" in a.lower() and "higher elevation" not in a.lower()),
        ("no_grass_reclassification", "How much grass is there?", metrics, lambda a,r: "grass" in a.lower() and "aggregated" not in a.lower()),
        ("no_confidence_claim", "What is model confidence?", metrics, lambda a,r: "calibrated" in a.lower() and "not available" in a.lower()),
    ]
    rows = []
    for name, question, m, check in cases:
        t = time.perf_counter()
        report = engine.generate_grounded_report(m, [], question)
        answer = report["follow_up_answer"]
        rows.append({"case":name,"question":question,"pass":bool(check(answer,report["incident_report"])),"elapsed_ms":round((time.perf_counter()-t)*1000,3),"answer":answer})
    return {"scope":"Ten task-specific synthetic deterministic-engine checks; not expert-reviewed or external LLM accuracy.","engine":"offline deterministic","passed":sum(r["pass"] for r in rows),"total":len(rows),"cases":rows}
if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=run()
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(f'{result["passed"]}/{result["total"]} targeted checks passed')
