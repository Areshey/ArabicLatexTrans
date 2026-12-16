"""
Automated batch translation of scientific papers using ArabicLatexTrans.

- Reads arXiv paper IDs from an Excel workbook.
- Executes translation and compilation through the existing CLI.
- Records execution results and durations in an Excel manifest.
- Supports resuming a batch by skipping previously recorded papers.
- Applies a configurable per-paper timeout (Windows process-tree termination).

Input requirements:
- One Excel sheet per research domain.
- First row contains headers.
- Second column contains arXiv IDs, preferably stored as text.

Run from the repository root:
    python evaluation/scripts/run_batch_ar.py

For a new experiment, use clean source and output directories
and remove the previous run manifest.
"""

import os
import subprocess
import time
from openpyxl import load_workbook, Workbook

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
PAPER_LIST = "evaluation/data/100paper.xlsx"
SOURCE_DIR = "evaluation/data/100_papers/source"
OUTPUT_DIR = "evaluation/data/100_papers/outputs"
MANIFEST = "evaluation/data/100_papers/run_manifest.xlsx"

TIMEOUT_SECONDS = 1800  # Maximum execution time per paper (30 minutes)


# ---------------------------------------------------------------------------
# Step 1: Load the paper list
# ---------------------------------------------------------------------------
def load_papers(excel_path):
    """Read paper IDs and domains from the Excel workbook."""
    papers = []
    wb = load_workbook(excel_path, read_only=True, data_only=True)

    for sheet in wb.worksheets:
        for row in sheet.iter_rows(min_row=2, values_only=True):
            if row[1] is not None:
                papers.append({
                    "domain": sheet.title,
                    "paper_id": str(row[1]).strip()
                })

    wb.close()
    return papers

# ---------------------------------------------------------------------------
# Step 2: Load previous execution records
# ---------------------------------------------------------------------------
def load_manifest():
    """Load previously recorded attempts, or return an empty list for a new run."""
    results = []

    if not os.path.isfile(MANIFEST):
        return results

    wb = load_workbook(MANIFEST, read_only=True, data_only=True)
    sheet = wb.active

    for row in sheet.iter_rows(min_row=2, values_only=True):
        if row[1] is not None:
            results.append({
                "domain": row[0],
                "paper_id": str(row[1]),
                "return_code": row[2],
                "duration_seconds": row[3],
                "error": row[4] or ""
            })

    wb.close()
    return results

# ---------------------------------------------------------------------------
# Step 3: Execute the batch
# ---------------------------------------------------------------------------
def run_papers(papers):
    """Run unrecorded papers sequentially and save each execution result."""
    os.makedirs(SOURCE_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    results = load_manifest()
    # Skip all recorded attempts, including failures and timeouts.
    processed_ids = {r["paper_id"] for r in results}

    print(f"\nPreviously processed papers: {len(processed_ids)}")

    for i, paper in enumerate(papers, start=1):
        paper_id = paper["paper_id"]

        if paper_id in processed_ids:
            print(f"[{i}/{len(papers)}] Skipping {paper_id} - already processed")
            continue

        print(f"\n[{i}/{len(papers)}] Processing {paper_id}")

        command = [
            "latextrans",
            "--arxiv", paper_id,
            "--output", OUTPUT_DIR,
            "--source", SOURCE_DIR
        ]

        start_time = time.time()
        error = ""

        try:
            process = subprocess.Popen(command)
            return_code = process.wait(timeout=TIMEOUT_SECONDS)

        except subprocess.TimeoutExpired:
            kill_result = subprocess.run([
                "taskkill", "/PID", str(process.pid), "/T", "/F"
            ], check=False)

            return_code = None
            error = f"Execution timed out after {TIMEOUT_SECONDS} seconds"

            if process.poll() is None:
                process.kill()

            process.wait()

            if kill_result.returncode != 0:
                error += f"; taskkill exit code: {kill_result.returncode}"

            print(error)

        except OSError as e:
            return_code = None
            error = str(e)
            print(f"Execution failed: {error}")

        duration = time.time() - start_time

        results.append({
            "domain": paper["domain"],
            "paper_id": paper_id,
            "return_code": return_code,
            "duration_seconds": round(duration, 2),
            "error": error
        })

        print(f"Return code: {return_code}")
        print(f"Duration: {duration:.2f} seconds")

        # Preserve progress after each paper.
        save_manifest(results)

    return results

# ---------------------------------------------------------------------------
# Step 4: Save execution records
# ---------------------------------------------------------------------------
def save_manifest(results):
    """Write all accumulated execution records to the Excel manifest."""
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Run Results"

    sheet.append([
        "Domain",
        "Paper ID",
        "Return Code",
        "Duration (seconds)",
        "Execution Error"
    ])

    for result in results:
        sheet.append([
            result["domain"],
            result["paper_id"],
            result["return_code"],
            result["duration_seconds"],
            result["error"]
        ])

    wb.save(MANIFEST)
    print(f"\nRun manifest saved to: {MANIFEST}")

# ---------------------------------------------------------------------------
# Main: Load, check, and execute the paper list
# ---------------------------------------------------------------------------
papers = load_papers(PAPER_LIST)

print(f"Total papers: {len(papers)}\n")

for i, paper in enumerate(papers, start=1):
    print(f"[{i}/{len(papers)}] {paper['domain']} - {paper['paper_id']}")

# Check for duplicate IDs
paper_ids = [paper["paper_id"] for paper in papers]

if len(paper_ids) != len(set(paper_ids)):
    raise ValueError("Duplicate paper IDs found in the Excel file.")

print("\nPaper list loaded successfully.")

# Run all evaluation papers
run_papers(papers)
# Run CS papers (1–50)
# run_papers(papers[:50])
# Run Physics and Maths papers (51–100)
# run_papers(papers[50:])