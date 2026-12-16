"""Count the parity scoreboard rows per option (interim for commons C1)."""
import re
import sys

STATUSES = ["MATCH", "MISSING", "Not a goal", "User's stack", "N/A"]
OPTIONS = ["stock", "mini", "own", "home"]
TOTAL = 138
ID = re.compile(r"^[A-Z]{1,3}[0-9]+$")


def count(text):
    counts = {o: {s: 0 for s in STATUSES} for o in OPTIONS}
    seen, errors = set(), []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 9 or not ID.match(cells[0]):
            continue
        if cells[0] in seen:
            errors.append("duplicate id " + cells[0])
        seen.add(cells[0])
        for opt, status in zip(OPTIONS, cells[3:7]):
            if status not in STATUSES:
                errors.append("unknown status %r on %s" % (status, cells[0]))
            else:
                counts[opt][status] += 1
    return counts, len(seen), errors


def block(counts, total):
    rows = ["| Status | Stock | Local Mini | Own | Home |", "|---|---|---|---|---|"]
    for s in STATUSES:
        rows.append("| %s | %s |" % (s, " | ".join(str(counts[o][s]) for o in OPTIONS)))
    rows.append("| Total | %s |" % " | ".join([str(total)] * 4))
    return "\n".join(rows)


def main(argv):
    mode, path = argv[1], argv[2]
    text = open(path, encoding="utf-8").read()
    counts, total, errors = count(text)
    if total != TOTAL:
        errors.append("total %d, want %d" % (total, TOTAL))
    m = re.search(r"(<!-- counts:start -->\n)(.*?)(\n<!-- counts:end -->)", text, re.S)
    if not m:
        errors.append("counts markers missing")
    elif mode == "--write" and not errors:
        open(path, "w", encoding="utf-8").write(text[:m.start(2)] + block(counts, total) + text[m.end(2):])
    elif mode == "--check" and m.group(2).strip() != block(counts, total):
        errors.append("counts block is stale: run bash scripts/parity-count.sh --write")
    if errors:
        print("FAIL parity-count " + "; ".join(errors[:5]))
        return 1
    print("PASS parity-count stock=%d mini=%d own=%d home=%d total=%d" % (
        counts["stock"]["MATCH"], counts["mini"]["MATCH"], counts["own"]["MATCH"], counts["home"]["MATCH"], total))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
