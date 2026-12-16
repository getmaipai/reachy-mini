"""Match a sweep of view fingerprints against known places."""
import numpy as np


def normalize(vectors):
    """Scale every row to length one. A zero row stays zero."""
    matrix = np.asarray(vectors, dtype=float)
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    safe = np.where(lengths == 0.0, 1.0, lengths)
    return matrix / safe


def sweep_score(query, known):
    """Return the mean over query views of the best cosine match in the known views."""
    q = normalize(query)
    k = normalize(known)
    best = (q @ k.T).max(axis=1)
    return float(best.mean())


def rank_places(query, places):
    """Score the query against every place and return name and score pairs, highest first."""
    if not places:
        raise ValueError("There are no places to compare against. Add at least one place to the database.")
    scored = [(name, sweep_score(query, views)) for name, views in places.items()]
    return sorted(scored, key=lambda pair: pair[1], reverse=True)


def decide(ranked, accept=0.6, margin=0.05):
    """Turn a ranked list into a verdict: new, known with a name, or unsure with the top name."""
    if not ranked:
        return ("new", None)
    top_name, top_score = ranked[0]
    if top_score < accept:
        return ("new", None)
    if len(ranked) == 1:
        return ("known", top_name)
    second_score = ranked[1][1]
    if top_score - second_score >= margin:
        return ("known", top_name)
    return ("unsure", top_name)


def evaluate(database, queries, accept=0.6, margin=0.05):
    """Count right, wrong, unsure, missed and new_right outcomes over the queries."""
    counts = {"right": 0, "wrong": 0, "unsure": 0, "missed": 0, "new_right": 0}
    for true_place, query in queries:
        verdict, name = decide(rank_places(query, database), accept=accept, margin=margin)
        if verdict == "known" and name == true_place:
            counts["right"] += 1
        elif verdict == "known":
            counts["wrong"] += 1
        elif verdict == "unsure":
            counts["unsure"] += 1
        elif true_place is None:
            counts["new_right"] += 1
        else:
            counts["missed"] += 1
    return counts


def table(results):
    """Render model results as a markdown table, one row per model."""
    lines = [
        "| Model | Right | Wrong | Unsure | Missed | New right |",
        "|---|---|---|---|---|---|",
    ]
    for model, counts in results.items():
        lines.append(
            f"| {model} | {counts['right']} | {counts['wrong']} | {counts['unsure']} "
            f"| {counts['missed']} | {counts['new_right']} |"
        )
    return "\n".join(lines)
