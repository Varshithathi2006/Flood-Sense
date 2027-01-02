import json
from field.guidance import retrieve, actions, faithful

CASES = {
    "pedestrian crossing a current": ["MH-210"],
    "vehicle on a road": ["MH-212"],
    "swimming in fast water": ["MH-211"],
    "electrical power and wet floors": ["MH-214", "MH-216"],
    "food contamination": ["MH-213"],
    "radio warning": ["IN-alert"],
    "family evacuation supplies": ["IN-shelter", "IN-kit"],
    "car and person": ["MH-212", "MH-210"],
    "papers and medicines": ["IN-kit"],
}


def evaluate():
    counts = {1: [], 3: []}
    supported = []
    hits = {}
    for q, gold in CASES.items():
        rows = retrieve(q)
        hits[q] = [r["citation_tag"][1:-1] for r in rows]
        for k in counts:
            counts[k].append(len(set(gold) & set(hits[q][:k])) / len(gold))
        supported.extend(faithful(a, rows) for a in actions(rows))
    return dict(recall={k: sum(v)/len(v) for k, v in counts.items()}, actions=len(supported),
                exact_support=sum(supported)/len(supported), retrieved=hits)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
