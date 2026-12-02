"""
Structural preservation metrics for ArabicLaTeXTrans outputs.

Reads output folders that were already translated and compiled, and calculates:
  1. CSR                  = papers with a non-empty ar_<id>.pdf / all papers * 100
  2. Average Log Errors   = log lines containing "Error"   / successful papers
  3. Average Log Warnings = log lines containing "Warning" / successful papers

Counting rule (same as the original exp_fc_score.py):
  case-sensitive; if "Error" in line -> error, elif "Warning" in line -> warning

Which log is used:
  build_lualatex if it has a log (LuaLaTeX is the last compile attempt),
  otherwise build_xelatex.

Missing logs: a successful paper with no log is noted and left out of the
two averages (not counted as zero).
"""

import os

from openpyxl import Workbook

# ---------------------------------------------------------------------------
# Settings: change these two paths if needed
# ---------------------------------------------------------------------------
ROOT = "evaluation/data/12_Papers"                          # folder with the ar_* folders
OUTPUT = "evaluation/data/structural_metrics_12papers.xlsx"  # Excel file to write

# Where to look for the compile log, in this order.
# build_lualatex first: LuaLaTeX is the last compile attempt (it only runs
# after XeLaTeX fails), so if it has a log, that log is used.
BUILD_FOLDERS = ["build_lualatex", "build_xelatex"]


# ---------------------------------------------------------------------------
# Step 1: find the files for one paper
# ---------------------------------------------------------------------------
def find_pdf(paper_folder, paper_id):
    """Return True if the final Arabic PDF ar_<paper_id>.pdf exists and is not empty."""
    pdf_path = os.path.join(paper_folder, f"ar_{paper_id}.pdf")
    return os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 0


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
# Step 2: count errors and warnings in one log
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
# Step 3: evaluate all papers and calculate the metrics
# ---------------------------------------------------------------------------
def evaluate(root):
    """Return one result dict per ar_* folder in root."""
    results = []
    for folder in sorted(os.listdir(root)):
        paper_folder = os.path.join(root, folder)
        if not (folder.startswith("ar_") and os.path.isdir(paper_folder)):
            continue

        paper_id = folder[3:]                       # 'ar_2106.08364' -> '2106.08364'
        log_path = find_log(paper_folder, paper_id)
        note = "" if log_path else "No log found"

        result = {
            "paper_id": paper_id,
            "has_pdf": find_pdf(paper_folder, paper_id),
            "errors": None,                         # stays None if there is no log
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


def summarize(results):
    """Return the summary numbers. Averages use successful papers that have a log."""
    successful = [r for r in results if r["has_pdf"]]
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


# ---------------------------------------------------------------------------
# Step 4: save the results to Excel
# ---------------------------------------------------------------------------
def save_excel(results, summary, out_path):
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

    # Sheet 2: Per-paper results
    sheet = wb.create_sheet("Per-paper results")
    sheet.append(["Paper ID", "Final Arabic PDF", "Errors", "Warnings", "Log path", "Note"])
    for r in results:
        sheet.append([r["paper_id"], "Yes" if r["has_pdf"] else "No",
                      r["errors"], r["warnings"], r["log_path"], r["note"]])

    # Sheet 3: every counted line
    sheet = wb.create_sheet("Messages")
    sheet.append(["Paper ID", "Final Arabic PDF", "Type", "Log line", "Message"])
    for r in results:
        for msg_type, line_no, text in r["messages"]:
            sheet.append([r["paper_id"], "Yes" if r["has_pdf"] else "No",
                          msg_type, line_no, text])

    wb.save(out_path)


# ---------------------------------------------------------------------------
# Main: run all steps and print the results
# ---------------------------------------------------------------------------
results = evaluate(ROOT)
'''
for r in results:
    print(r["paper_id"], "PDF" if r["has_pdf"] else "NO PDF",
          "errors:", r["errors"], "warnings:", r["warnings"], r["note"])
'''


summary = summarize(results)
print()
print(f"Papers evaluated     : {summary['papers']}")
print(f"Papers with PDF      : {summary['successful']}")
print(f"CSR                  : {summary['csr']:.1f}%")
print(f"Average Log Errors   : {summary['avg_errors']:.2f}")
print(f"Average Log Warnings : {summary['avg_warnings']:.2f}")

save_excel(results, summary, OUTPUT)
print(f"Excel saved to       : {OUTPUT}")