"""
Structural preservation metrics for ArabicLaTeXTrans outputs.

Evaluates papers listed in the predefined Excel dataset and calculates
overall and domain-level metrics:
  1. CSR                  = papers with a final ar_<id>.pdf / all papers * 100
  2. Average Log Errors   = log lines containing "Error"   / successful papers
  3. Average Log Warnings = log lines containing "Warning" / successful papers

Counting rule (same as the original exp_fc_score.py):
  case-sensitive; if "Error" in line -> error, elif "Warning" in line -> warning

Which log is used:
  build_lualatex if it has a log (LuaLaTeX is the last compile attempt),
  otherwise build_xelatex.

Missing logs: a successful paper with no log is noted and left out of the
two averages (not counted as zero).


Run from the repository root:
    python evaluation/scripts/exp_structural_metrics_ar.py
"""

import os
from openpyxl import Workbook, load_workbook

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
PAPER_LIST = "evaluation/data/100paper.xlsx"
ROOT = "evaluation/data/100_papers/outputs"  # Contains ar_* folders
OUTPUT = "evaluation/results/structural_metrics_100papers.xlsx"

# Where to look for the compile log, in this order.
# build_lualatex first: LuaLaTeX is the last compile attempt (it only runs
# after XeLaTeX fails), so if it has a log, that log is used.
BUILD_FOLDERS = ["build_lualatex", "build_xelatex"]


# ---------------------------------------------------------------------------
# Step 1: Load paper domains
# ---------------------------------------------------------------------------
def load_domains(excel_path):
    """Map each paper ID to its research domain using the Excel sheet names."""
    domains = {}
    wb = load_workbook(excel_path, read_only=True, data_only=True)

    for sheet in wb.worksheets:
        for row in sheet.iter_rows(min_row=2, values_only=True):
            if row[1] is not None:
                paper_id = str(row[1]).strip()
                domains[paper_id] = sheet.title

    wb.close()
    return domains


# ---------------------------------------------------------------------------
# Step 2: Locate the final PDF and compilation log
# ---------------------------------------------------------------------------
def find_pdf(paper_folder, paper_id):
    """Return True if the final Arabic PDF ar_<paper_id>.pdf exists."""
    pdf_path = os.path.join(paper_folder, f"ar_{paper_id}.pdf")
    return os.path.isfile(pdf_path)


def find_log(paper_folder, paper_id):
    """Return the log from build_lualatex, otherwise from build_xelatex, or None."""
    for build in BUILD_FOLDERS:
        build_path = os.path.join(paper_folder, paper_id, build)
        if os.path.isdir(build_path):
            for name in sorted(os.listdir(build_path)):
                if name.endswith(".log"):
                    return os.path.join(build_path, name)
    return None


# ---------------------------------------------------------------------------
# Step 3: Count log errors and warnings
# ---------------------------------------------------------------------------
def count_lines(log_path):
    """Return (errors, warnings, messages). messages = [(type, line_no, text)]."""
    errors, warnings, messages = 0, 0, []
    with open(log_path, encoding="utf-8", errors="ignore") as f:
        for line_no, line in enumerate(f, start=1):
            if "Error" in line:
                errors += 1
                messages.append(("Error", line_no, line.strip()))
            elif "Warning" in line:
                warnings += 1
                messages.append(("Warning", line_no, line.strip()))
    return errors, warnings, messages


# ---------------------------------------------------------------------------
# Step 4: Evaluate individual papers
# ---------------------------------------------------------------------------
def evaluate(root, domains):
    """Return one result dict per paper listed in the evaluation dataset."""
    results = []

    for paper_id, domain in sorted(domains.items()):
        paper_folder = os.path.join(root, f"ar_{paper_id}")
        log_path = find_log(paper_folder, paper_id)

        if not os.path.isdir(paper_folder):
            note = "No output folder found"
        elif not log_path:
            note = "No log found"
        else:
            note = ""

        result = {
            "paper_id": paper_id,
            "domain": domain,
            "has_pdf": find_pdf(paper_folder, paper_id),
            "errors": None,
            "warnings": None,
            "log_path": "",
            "note": note,
            "messages": [],
        }
        if log_path:
            result["errors"], result["warnings"], result["messages"] = count_lines(log_path)
            result["log_path"] = os.path.relpath(log_path, root)

        results.append(result)
    return results


# ---------------------------------------------------------------------------
# Step 5: Calculate overall and domain-level metrics
# ---------------------------------------------------------------------------
def summarize(results):
    """Return the summary numbers. Averages use successful papers that have a log."""
    successful = [r for r in results if r["has_pdf"]]
    # Exclude successful papers without logs from the two log averages.
    counted = [r for r in successful if r["errors"] is not None]

    def average(key):
        return sum(r[key] for r in counted) / len(counted) if counted else 0

    return {
        "papers": len(results),
        "successful": len(successful),
        "csr": 100 * len(successful) / len(results) if results else 0,
        "avg_errors": average("errors"),
        "avg_warnings": average("warnings"),
    }

def summarize_by_domain(results):
    """Apply the same summary metrics separately to each research domain."""
    domain_summaries = {}

    for domain in ["CS", "Physics", "Maths"]:
        domain_results = [
            r for r in results if r["domain"] == domain
        ]

        domain_summaries[domain] = summarize(domain_results)

    return domain_summaries


# ---------------------------------------------------------------------------
# Step 6: Save results to Excel
# ---------------------------------------------------------------------------
def save_excel(results, summary, domain_summaries, out_path):
    """Export summary metrics, per-paper results, and counted log messages."""
    wb = Workbook()

    # Sheet 1: Summary
    sheet = wb.active
    sheet.title = "Summary"
    rows = [
        ["Metric", "Value"],
        ["Papers evaluated", summary["papers"]],
        ["Papers with final Arabic PDF", summary["successful"]],
        ["CSR (%)", round(summary["csr"], 1)],
        ["Average Log Errors", round(summary["avg_errors"], 2)],
        ["Average Log Warnings", round(summary["avg_warnings"], 2)],
    ]
    for row in rows:
        sheet.append(row)

    # Sheet 2: Summary by Domain
    sheet = wb.create_sheet("Summary by Domain")

    sheet.append(["Metric", "Overall", "CS", "Physics", "Maths"])

    metrics = [
        ("Papers evaluated", "papers"),
        ("Papers with final Arabic PDF", "successful"),
        ("CSR (%)", "csr"),
        ("Average Log Errors", "avg_errors"),
        ("Average Log Warnings", "avg_warnings")
    ]

    for label, key in metrics:
        sheet.append([
            label,
            round(summary[key], 2),
            round(domain_summaries["CS"][key], 2),
            round(domain_summaries["Physics"][key], 2),
            round(domain_summaries["Maths"][key], 2)
        ])

    # Sheet 3: Per-paper results
    sheet = wb.create_sheet("Per-paper results")
    sheet.append(["Domain", "Paper ID", "Final Arabic PDF", "Errors", "Warnings", "Log path", "Note"])
    for r in results:
        sheet.append([r["domain"], r["paper_id"], "Yes" if r["has_pdf"] else "No",
                      r["errors"], r["warnings"], r["log_path"], r["note"]])

    # Sheet 4: Messages
    sheet = wb.create_sheet("Messages")
    sheet.append(["Paper ID", "Final Arabic PDF", "Type", "Log line", "Message"])
    for r in results:
        for msg_type, line_no, text in r["messages"]:
            sheet.append([r["paper_id"], "Yes" if r["has_pdf"] else "No",
                          msg_type, line_no, text])

    wb.save(out_path)


# ---------------------------------------------------------------------------
# Main: Evaluate, summarize, and export results
# ---------------------------------------------------------------------------
domains = load_domains(PAPER_LIST)

results = evaluate(ROOT, domains)

summary = summarize(results)
domain_summaries = summarize_by_domain(results)

print("\nOverall Results")
print(f"Papers evaluated     : {summary['papers']}")
print(f"Papers with PDF      : {summary['successful']}")
print(f"CSR                  : {summary['csr']:.1f}%")
print(f"Average Log Errors   : {summary['avg_errors']:.2f}")
print(f"Average Log Warnings : {summary['avg_warnings']:.2f}")

for domain, s in domain_summaries.items():
    print(f"\n{domain} Results")
    print(f"Papers evaluated     : {s['papers']}")
    print(f"Papers with PDF      : {s['successful']}")
    print(f"CSR                  : {s['csr']:.1f}%")
    print(f"Average Log Errors   : {s['avg_errors']:.2f}")
    print(f"Average Log Warnings : {s['avg_warnings']:.2f}")

os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

save_excel(results, summary, domain_summaries, OUTPUT)

print(f"\nExcel saved to       : {OUTPUT}")