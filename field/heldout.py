import json
from pathlib import Path
from field.eval_guidance import CASES
from field.guidance import retrieve, actions, faithful, chunks


def evaluate():
    cases = json.loads(Path("evidence/heldout.json").read_text())
    assert not CASES.keys() & cases.keys()
    ids = {r["citation_tag"][1:-1] for r in chunks()}
    recall = {1: [], 3: []}
    results = {}
    support = []
    relevant = []
    abstain = []
    for q, gold in cases.items():
        assert set(gold) <= ids
        rows = retrieve(q)
        returned = [r["citation_tag"][1:-1] for r in rows]
        emitted = [a for a in actions(rows) if faithful(a, rows)]
        results[q] = dict(returned=returned, emitted=emitted)
        if gold:
            for k in recall:
                recall[k].append(len(set(returned[:k]) & set(gold)) / len(gold))
        else:
            abstain.append(not emitted)
        for a in emitted:
            support.append(faithful(a, rows))
            relevant.append(a["citation"].split()[0][1:-1] in gold)
    return dict(recall={k: sum(v)/len(v) for k, v in recall.items()},
                actions=len(support), exact_matches=sum(support), gold_relevant=sum(relevant),
                negative_abstentions=sum(abstain), negative_count=len(abstain), results=results)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
