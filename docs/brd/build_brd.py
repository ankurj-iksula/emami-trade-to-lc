"""Merge the BRD row files, check them, and write BRD.xlsx, BRD_LINES.md and the generated parts of BRD.md.

Run: python -X utf8 docs/brd/build_brd.py   (from the repo root, with openpyxl installed)
The row files in docs/brd/rows/ are the source of truth. The workbook, BRD_LINES.md and the blocks between
the SUMMARY, QUESTIONS and CONFLICTS markers in BRD.md are generated. docs/OPEN_QUESTIONS.md is written by
hand and checked here: every open question appears in it exactly once, with the same default as its rows.
"""

import json
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# Folder of this script.
HERE = Path(__file__).parent
# Row files, in the order the BRD shows them.
PARTS = ["steps_1_3.json", "steps_4_6.json", "step_5.json", "proposal.json"]
# Allowed values for the enumerated columns.
KINDS = {"Objective", "Manual step replaced", "Document", "Field", "Requirement", "Exclusion", "Assumption", "Project term"}
# Allowed build flags.
IN_BUILD = {"Yes", "No", "Not a build item"}
# The list of open questions with the default the build follows for each.
OPEN_QUESTIONS = HERE.parent / "OPEN_QUESTIONS.md"
# Each open question's default is an assumption of the row that raises it, starting with this text.
DEFAULT = re.compile(r"^Default for (\S+): (.+)$", re.S)
# A sentence in a conflict text that says which source the build follows.
WINS = re.compile(r"\b(wins?|[Bb]uild follows|are built|stands|includes it|Read together|allows either form|Not resolved here)\b")
# An open question id inside free text.
QID = re.compile(r"\b(Q-S[1-6]-[A-Z]\d\d-\d|Q-P-[MX]\d\d-\d|Q1[0-7]|Q[1-9])\b")
# A source must name a row, a decision, the process map or a client document.
SOURCE = re.compile(r"(S[1-6]-[OWDFAXM]\d\d|P-[MX]\d\d|D\d\d|PM |process map|scope|proposal|LC details|Q88|SWIFT|contract|v10|Import Contract|tracker|quote|vendor test report)", re.I)


# Non-ASCII typography found in copied scope text, and its ASCII form.
ASCII_FORM = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
              "\u2192": "to", "\u00b1": "+/-", "\u00b3": "3", "\u2026": "...", "\u00a0": " ", "\u2022": "-"}


def plain(value):
    """Turn every string inside a row into ASCII, replacing typography with its plain form."""
    if isinstance(value, str):
        return "".join(ASCII_FORM.get(ch, ch) for ch in value)
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    return value


def load_rows() -> list[dict]:
    """Load every row file and order rows as in the skeleton."""
    skeleton = json.loads((HERE / "rows" / "skeleton.json").read_text(encoding="utf-8"))
    rows = {}
    for part in PARTS:
        for row in json.loads((HERE / "rows" / part).read_text(encoding="utf-8")):
            rows[row["id"]] = plain(row)
    missing = [s["id"] for s in skeleton if s["id"] not in rows]
    if missing:
        sys.exit(f"missing rows: {missing}")
    return [rows[s["id"]] for s in skeleton]


def problems_of(row: dict) -> list[str]:
    """Return every rule the row breaks."""
    found = []
    text = json.dumps(row, ensure_ascii=False)
    if any(ord(ch) > 127 for ch in text):
        found.append("non-ASCII character")
    if row.get("kind") not in KINDS:
        found.append(f"kind {row.get('kind')!r}")
    if row.get("in_build") not in IN_BUILD:
        found.append(f"in_build {row.get('in_build')!r}")
    if row.get("in_build") == "Yes" and not row.get("acceptance_criteria"):
        found.append("in build but no acceptance criterion")
    for rule in row.get("business_rules", []):
        if not SOURCE.search(rule.get("source", "")):
            found.append(f"rule without a usable source: {rule.get('rule', '')[:60]}")
    if re.search(r"\b(TBC|TBD|to be confirmed)\b", text, re.I):
        found.append("placeholder text")
    defaults = defaults_in(row)
    for q in row.get("open_questions", []):
        if q["id"] not in defaults:
            found.append(f"open question {q['id']} has no 'Default for {q['id']}:' assumption")
    return found


def defaults_in(row: dict) -> dict[str, str]:
    """Return the defaults a row states, by question id."""
    found = {}
    for item in row.get("assumptions", []):
        match = DEFAULT.match(item)
        if match:
            found[match.group(1)] = match.group(2)
    return found


def first_sentence(text: str) -> str:
    """Return the first sentence of a text, or the first two when the first is too short to stand alone."""
    parts = re.split(r"(?<=\.)\s+(?=[A-Z])", text.strip())
    return " ".join(parts[:2]) if len(parts[0]) < 60 else parts[0]


def cell(text: str) -> str:
    """Make text safe for one markdown table cell."""
    return str(text).replace("|", "/").replace("\n", " ")


def read_open_questions(questions: dict[str, dict]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Read docs/OPEN_QUESTIONS.md: return (question id, section heading, short question) in file order, and every mismatch with the rows."""
    if not OPEN_QUESTIONS.exists():
        return [], [f"{OPEN_QUESTIONS.name} is missing"]
    order, problems, heading = [], [], ""
    for line in OPEN_QUESTIONS.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
        match = re.match(r"^\| (Q[^ |]*) \| ([^|]*) \| ([^|]*) \| (Yes|No) \|", line)
        if not match:
            continue
        qid, short, default, blocking = match.groups()
        order.append((qid, heading, short.strip()))
        q = questions.get(qid)
        if not q:
            problems.append(f"{qid} is in {OPEN_QUESTIONS.name} but no row raises it")
            continue
        if default.strip() != cell(q.get("default", "")):
            problems.append(f"{qid}: the default in {OPEN_QUESTIONS.name} differs from the rows")
        if (blocking == "Yes") != bool(q.get("blocking")):
            problems.append(f"{qid}: the blocking flag in {OPEN_QUESTIONS.name} differs from the rows")
    ids = [qid for qid, _, _ in order]
    problems += [f"{qid} appears {ids.count(qid)} times in {OPEN_QUESTIONS.name}" for qid in sorted(set(ids)) if ids.count(qid) > 1]
    problems += [f"{qid} is missing from {OPEN_QUESTIONS.name}" for qid in questions if qid not in ids]
    return order, problems


def questions_of(rows: list[dict]) -> dict[str, dict]:
    """Collect open questions by id, with the rows that raise them."""
    found = {}
    for row in rows:
        for q in row.get("open_questions", []):
            entry = found.setdefault(q["id"], {**q, "rows": []})
            entry["rows"].append(row["id"])
            entry["blocking"] = entry.get("blocking") or q.get("blocking")
            entry.setdefault("default", defaults_in(row).get(q["id"], ""))
    return found


def joined(items, key=None) -> str:
    """Turn a list (of strings or dicts) into numbered lines for one cell."""
    lines = []
    for n, item in enumerate(items or [], 1):
        if isinstance(item, dict):
            item = key(item) if key else "; ".join(f"{k}: {v}" for k, v in item.items())
        lines.append(f"{n}. {item}")
    return "\n".join(lines)


COLUMNS = [
    ("ID", 10, lambda r: r["id"]),
    ("Step", 6, lambda r: r["step"] or "Prop."),
    ("Scope column", 16, lambda r: r["scope_column"]),
    ("Scope line (as written)", 38, lambda r: r["scope_line"] + (f"\n[{r['field_note']}]" if r.get("field_note") else "")),
    ("Kind", 14, lambda r: r["kind"]),
    ("In build", 9, lambda r: r["in_build"]),
    ("Priority", 8, lambda r: r.get("priority", "")),
    ("Requirement", 45, lambda r: r.get("requirement", "")),
    ("Business rules (source)", 55, lambda r: joined(r.get("business_rules"), lambda x: f"{x['rule']} ({x['source']})")),
    ("Exceptions and handling", 50, lambda r: joined(r.get("exceptions"), lambda x: f"{x['case']} - {x['handling']}")),
    ("Acceptance criteria", 60, lambda r: joined(r.get("acceptance_criteria"))),
    ("Exclusions", 30, lambda r: joined(r.get("exclusions"))),
    ("Assumptions", 30, lambda r: joined(r.get("assumptions"))),
    ("Open questions", 40, lambda r: joined(r.get("open_questions"), lambda x: f"{x['id']}: {x['question']}")),
    ("Covered by / uses", 14, lambda r: ", ".join(r.get("covered_by") or [])),
    ("Conflicts", 35, lambda r: r.get("conflicts", "")),
    ("From Emami's documents", 40, lambda r: r.get("client_doc_notes", "")),
]


def sheet(wb, title, headers, rows):
    """Write one formatted sheet with a frozen header and filters."""
    ws = wb.create_sheet(title)
    ws.append([h for h, _ in headers])
    for row in rows:
        ws.append(row)
    for i, (_, width) in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="3C3835")
    for line in ws.iter_rows(min_row=2):
        for cell in line:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2" if title == "BRD lines" else "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def write_workbook(rows, questions, path):
    """Write the BRD workbook: lines, open questions, conflicts, counts."""
    wb = Workbook()
    wb.remove(wb.active)
    sheet(wb, "BRD lines", [(h, w) for h, w, _ in COLUMNS], [[f(r) for _, _, f in COLUMNS] for r in rows])
    qs = sorted(questions.values(), key=lambda q: (not q.get("blocking"), q["id"]))
    sheet(
        wb,
        "Open questions",
        [("ID", 14), ("Question", 80), ("Who answers", 16), ("Blocking", 9), ("Raised by rows", 40),
         ("Default the build follows", 80), ("Answer", 40)],
        [[q["id"], q["question"], q.get("who", ""), "Yes" if q.get("blocking") else "No", ", ".join(q["rows"]),
          q.get("default", ""), ""] for q in qs],
    )
    sheet(
        wb,
        "Conflicts",
        [("ID", 10), ("Scope line", 50), ("Conflict and which source wins for the build", 90)],
        [[r["id"], r["scope_line"], r["conflicts"]] for r in rows if r.get("conflicts")],
    )
    wb.save(path)


def write_markdown(rows, path):
    """Write the line table as markdown, one section per step."""
    out = ["# BRD lines (generated from docs/brd/rows; do not edit by hand)", ""]
    for step in [1, 2, 3, 4, 5, 6, 0]:
        part = [r for r in rows if r["step"] == step]
        out += [f"## {'Proposal terms' if step == 0 else 'Step ' + str(step) + ': ' + part[0]['step_name']}", ""]
        for r in part:
            out.append(f"### {r['id']} | {r['scope_column']} | {r['kind']} | in build: {r['in_build']} {r.get('priority', '')}")
            out.append(f"> {r['scope_line']}" + (f" [{r['field_note']}]" if r.get("field_note") else ""))
            out.append("")
            for title, key, fmt in [
                ("Requirement", "requirement", None),
                ("Business rules", "business_rules", lambda x: f"{x['rule']} ({x['source']})"),
                ("Exceptions", "exceptions", lambda x: f"{x['case']} - {x['handling']}"),
                ("Acceptance criteria", "acceptance_criteria", None),
                ("Exclusions", "exclusions", None),
                ("Assumptions", "assumptions", None),
                ("Open questions", "open_questions", lambda x: f"{x['id']}: {x['question']}"),
                ("Conflicts", "conflicts", None),
            ]:
                value = r.get(key)
                if not value:
                    continue
                if isinstance(value, str):
                    out.append(f"- **{title}:** {value}")
                else:
                    out.append(f"- **{title}:**")
                    out += [f"  - {fmt(v) if fmt else v}" for v in value]
            out.append("")
    path.write_text("\n".join(out), encoding="utf-8")


STEPS = [1, 2, 3, 4, 5, 6, 0]


def step_label(step: int) -> str:
    """Short column label for a step (0 is the proposal)."""
    return "Proposal" if step == 0 else f"Step {step}"


def summary_block(rows, questions) -> list[str]:
    """Counts of rows by kind and step, build flags, criteria, questions and conflicts."""
    kinds = [k for k in ["Objective", "Manual step replaced", "Document", "Field", "Requirement", "Exclusion", "Assumption", "Project term"]
             if any(r["kind"] == k for r in rows)]
    out = ["Rows by kind and step:", "",
           "| Kind | " + " | ".join(step_label(s) for s in STEPS) + " | Total |",
           "|---|" + "---:|" * (len(STEPS) + 1)]
    for kind in kinds + ["Total"]:
        counts = [sum(1 for r in rows if r["step"] == s and kind in (r["kind"], "Total")) for s in STEPS]
        out.append(f"| {kind} | " + " | ".join(str(c) for c in counts) + f" | {sum(counts)} |")
    flags = {f: sum(r["in_build"] == f for r in rows) for f in ["Yes", "No", "Not a build item"]}
    blocking = sum(bool(q.get("blocking")) for q in questions.values())
    out += ["",
            f"- Rows: {len(rows)}. In the build: {flags['Yes']}. Not in the build: {flags['No']}. Not a build item: {flags['Not a build item']}.",
            f"- Acceptance criteria: {sum(len(r.get('acceptance_criteria') or []) for r in rows)}, on the {flags['Yes']} rows in the build.",
            f"- Open questions: {len(questions)}, of which {blocking} are blocking and {len(questions) - blocking} are not."
            " Each has a default the build follows (section 8).",
            f"- Rows with a conflict between sources: {sum(bool(r.get('conflicts')) for r in rows)} (section 9)."]
    return out


def questions_block(questions, order) -> list[str]:
    """Pointer to OPEN_QUESTIONS.md, then each blocking question with its default in one sentence."""
    blocking = [entry for entry in order if questions.get(entry[0], {}).get("blocking")]
    out = [f"There are {len(questions)} open questions, {len(blocking)} of them blocking. The build does not wait for"
           " answers: for each question it follows the safest default that fits the 9 June scope and decisions D12 to D22."
           " Emami can change any default later. All questions, defaults and the rows they touch are in"
           " [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).", "", "Blocking questions and the default the build follows:"]
    heading = None
    for qid, section, short in blocking:
        if section != heading:
            heading = section
            out += ["", f"**{section}**", ""]
        out.append(f"- **{qid}.** {short} Default: {first_sentence(questions[qid]['default'])}")
    return out


def conflict_parts(row, questions) -> tuple[str, str]:
    """Split a row's conflict text into the conflict and which source wins, adding the default of any question it names."""
    sentences = re.split(r"(?<=\.)\s+(?=[A-Z])", row["conflicts"].strip())
    wins = [s for s in sentences if WINS.search(s)]
    conflict = [s for s in sentences if s not in wins and not s.startswith("Raised as")]
    named = list(dict.fromkeys(QID.findall(row["conflicts"])))
    if not named and not wins:
        named = [q["id"] for q in row.get("open_questions", [])]
    for qid in named:
        if qid in questions:
            wins.append(f"Default for {qid}: {first_sentence(questions[qid]['default'])}")
    return " ".join(conflict), " ".join(wins)


def conflicts_block(rows, questions) -> list[str]:
    """One table row per BRD row with a conflict."""
    out = ["| Row | Conflict | Which source wins for the build |", "|---|---|---|"]
    for r in rows:
        if r.get("conflicts"):
            conflict, wins = conflict_parts(r, questions)
            out.append(f"| {r['id']} | {cell(conflict)} | {cell(wins)} |")
    return out


def write_brd_sections(blocks: dict[str, list[str]], path) -> list[str]:
    """Replace each marker (or the block between its START and END markers) in BRD.md with the generated text."""
    text = path.read_text(encoding="utf-8")
    missing = []
    for name, lines in blocks.items():
        block = f"<!-- {name}:START (generated by build_brd.py; do not edit by hand) -->\n" + "\n".join(lines) + f"\n<!-- {name}:END -->"
        pattern = re.compile(rf"<!-- {name}:START.*?<!-- {name}:END -->|<!-- {name} -->", re.S)
        if not pattern.search(text):
            missing.append(f"BRD.md has no {name} marker")
            continue
        text = pattern.sub(lambda _: block, text, count=1)
    path.write_text(text, encoding="utf-8")
    return missing


def main():
    """Load, check, report and write."""
    rows = load_rows()
    bad = {r["id"]: p for r in rows if (p := problems_of(r))}
    questions = questions_of(rows)
    order, file_problems = read_open_questions(questions)
    write_workbook(rows, questions, HERE / "BRD.xlsx")
    write_markdown(rows, HERE / "BRD_LINES.md")
    file_problems += write_brd_sections(
        {"SUMMARY": summary_block(rows, questions), "QUESTIONS": questions_block(questions, order),
         "CONFLICTS": conflicts_block(rows, questions)},
        HERE / "BRD.md",
    )
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print(f"rows {len(rows)} | in build {sum(r['in_build'] == 'Yes' for r in rows)} | kinds {kinds}")
    print(f"open questions {len(questions)} | blocking {sum(bool(q.get('blocking')) for q in questions.values())}")
    print(f"criteria {sum(len(r.get('acceptance_criteria') or []) for r in rows)} | conflicts {sum(bool(r.get('conflicts')) for r in rows)}")
    print(f"open questions file and BRD.md problems: {len(file_problems)}")
    for p in file_problems:
        print(" ", p)
    print(f"rows with problems: {len(bad)}")
    for rid, p in bad.items():
        print(" ", rid, p)
    return 1 if bad or file_problems else 0


if __name__ == "__main__":
    sys.exit(main())
