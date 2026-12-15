"""Run the JSON/PDF audit on production samples announced in Slack #qa-notifications.

Flow:
  1. Parse one or more "Prod Helper" messages (pasted text, a file, or stdin).
  2. Download each referenced file from GCS (read-only: `gcloud storage ls/cp`)
     into a git-ignored folder under ./data/qa_samples/.
  3. Compare each JSON against its PDF with the existing audit engine.
  4. Write a Markdown report under ./reports/qa_samples/.
  5. Keep the files of samples with discrepancies/unverifiable fields for manual
     review; delete the rest. --keep-files keeps all, --delete-files deletes all.
     `--clean` removes every downloaded sample when you are done reviewing;
     `--clean-reports` removes the generated audit reports (optionally only
     those older than `--older-than DAYS`).

Data handling: these are PRODUCTION documents with personal/financial data.
This script never writes to the bucket and never sends files anywhere; both the
download folder and the reports folder are git-ignored. Reports contain field
values, so treat them as sensitive too.

Usage:
  python qa_sample.py --file message.txt
  pbpaste | python qa_sample.py
  python qa_sample.py --dry-run --file message.txt     # parse only, no download
  python qa_sample.py --local-dir ./some/folder ...    # use already-downloaded files
  python qa_sample.py --from-slack --slack-channel C0XXXX          # read Slack, dry run
  python qa_sample.py --from-slack --slack-channel C0XXXX --slack-apply  # react ✅ + DM
  python qa_sample.py --clean --clean-reports           # delete samples and reports
  python qa_sample.py --clean-reports --older-than 30   # delete reports older than 30 days
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from auditor_comparison import compare_json_with_pdf
from auditor_pairing import _json_value_lines
from auditor_pdf import extract_pdf_text
from auditor_reporting import generate_markdown_report
from profiles import detect_profile
import qa_slack

# Bucket and GCP project come from the environment so internal names stay out of the repo.
DEFAULT_BUCKET = os.environ.get("QA_SAMPLE_BUCKET")
DEFAULT_PROJECT = os.environ.get("QA_SAMPLE_GCP_PROJECT")
ROOT = Path(__file__).resolve().parent
DOWNLOAD_ROOT = ROOT / "data" / "qa_samples"
REPORTS_ROOT = ROOT / "reports" / "qa_samples"

UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
HEADER_RE = re.compile(r"([A-Za-z0-9_]+)\s+has been randomly picked for QA")
BOTS_RE = re.compile(rf"BotsId\s*:?\s*({UUID})")
SESSION_RE = re.compile(rf"SessionId\s*:?\s*({UUID})")
FILE_RE = re.compile(rf"File\s*#\s*(\d+)\s*:?\s*({UUID})\s*\(?\s*([a-z]+/[\w.+-]+)")
EXT_BY_MIME = {"application/pdf": ".pdf", "application/json": ".json"}  # XML and other types are ignored on purpose


@dataclass
class SampleFile:
    index: int
    file_id: str
    mime: str
    local_path: Path = None
    error: str = None


@dataclass
class Sample:
    doc_type: str
    bots_id: str = None
    session_id: str = None
    files: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    results: list = field(default_factory=list)
    slack_ts: str = None


def parse_messages(text):
    """Split pasted Slack text into samples, one per 'has been randomly picked' header."""
    headers = list(HEADER_RE.finditer(text))
    samples = []
    for i, header in enumerate(headers):
        block = text[header.start(): headers[i + 1].start() if i + 1 < len(headers) else len(text)]
        sample = Sample(doc_type=header.group(1))
        if m := BOTS_RE.search(block):
            sample.bots_id = m.group(1)
        if m := SESSION_RE.search(block):
            sample.session_id = m.group(1)
        sample.files = [SampleFile(int(n), fid.lower(), mime.lower()) for n, fid, mime in FILE_RE.findall(block)]
        samples.append(sample)
    return samples


def _gcloud(args):
    return subprocess.run(["gcloud", *args], capture_output=True, text=True)


def check_gcloud_auth():
    res = _gcloud(["auth", "list", "--filter=status:ACTIVE", "--format=value(account)"])
    if res.returncode != 0 or not res.stdout.strip():
        sys.exit("❌ No active gcloud account. Run `gcloud auth login` and try again.")
    # The account can be active but its session expired (reauthentication is
    # required periodically); catch that before downloading anything.
    token = _gcloud(["auth", "print-access-token"])
    if token.returncode != 0:
        sys.exit("❌ gcloud session expired. Run `gcloud auth login` and try again.")


def local_name(sample, position, sample_file):
    """Readable filename shared by a PDF/JSON pair, e.g. 03_AEAT_100_RENTA_9a463cec.pdf.

    If a sample has more than one file of the same type, the file number is
    appended (…_f1.pdf, …_f2.pdf). The original file ID is kept in the report.
    """
    ref = (sample.session_id or sample.bots_id or sample_file.file_id)[:8]
    base = f"{position:02d}_{sample.doc_type}_{ref}"
    same_type = [f for f in sample.files if f.mime == sample_file.mime]
    if len(same_type) > 1:
        base += f"_f{sample_file.index}"
    return base + EXT_BY_MIME.get(sample_file.mime, "")


def normalize_bucket(bucket):
    """Return the bucket as a gs:// URL. Without the scheme gcloud treats it as a local path and finds nothing."""
    if not bucket:
        return bucket
    bucket = bucket.strip().rstrip("/")
    return bucket if bucket.startswith("gs://") else f"gs://{bucket}"


def download(sample_file, bucket, project, dest_dir, filename=None):
    """Find the single object whose name starts with the file ID and copy it locally (read-only)."""
    ls = _gcloud(["storage", "ls", f"{bucket}/{sample_file.file_id}*", f"--project={project}"])
    objects = [line.strip() for line in ls.stdout.splitlines() if line.strip() and not line.endswith("/")]
    if ls.returncode != 0 or not objects:
        sample_file.error = f"not found in bucket ({ls.stderr.strip().splitlines()[-1] if ls.stderr.strip() else 'no objects'})"
        return
    if len(objects) > 1:
        sample_file.error = f"{len(objects)} objects share this prefix; skipped to avoid guessing"
        return
    target = dest_dir / (filename or f"{sample_file.file_id}{EXT_BY_MIME.get(sample_file.mime, '')}")
    cp = _gcloud(["storage", "cp", objects[0], str(target), f"--project={project}", "--no-user-output-enabled"])
    if cp.returncode != 0 or not target.exists():
        sample_file.error = f"download failed: {cp.stderr.strip()[-200:]}"
        return
    sample_file.local_path = target


def find_local(sample_file, local_dir):
    matches = sorted(local_dir.rglob(f"{sample_file.file_id}*"))
    if not matches:
        sample_file.error = f"not found in {local_dir}"
    else:
        sample_file.local_path = matches[0]


def audit_sample(sample):
    """Compare every JSON with the PDF that matches it best (one PDF + one JSON is the usual case)."""
    pdfs = [f for f in sample.files if f.local_path and f.mime == "application/pdf"]
    jsons = [f for f in sample.files if f.local_path and f.mime == "application/json"]
    others = [f for f in sample.files if f.mime not in ("application/pdf", "application/json")]
    for f in others:
        f.error = "ignored (only PDF/JSON are compared)"
    if not sample.files:
        sample.notes.append("Message lists no files: nothing to compare automatically.")
        return
    if not pdfs or not jsons:
        sample.notes.append("Missing a PDF or a JSON after download: no pair to compare.")
        return

    pdf_texts = {f.file_id: extract_pdf_text(f.local_path) for f in pdfs}
    for jf in jsons:
        source = jf.local_path.read_text(encoding="utf-8")
        try:
            json_data = json.loads(source)
        except json.JSONDecodeError as e:
            sample.notes.append(f"File #{jf.index} is not valid JSON: {e}")
            continue
        if "\n" not in source.strip():
            source = json.dumps(json_data, indent=4, ensure_ascii=False)

        best = None
        for pf in pdfs:
            text = pdf_texts[pf.file_id]
            profile = detect_profile(text, json_data) if text is not None else None
            layout = extract_pdf_text(pf.local_path, "layout") if profile and profile.name == "agenzia_entrate_modello_730" else None
            m, mm, u = compare_json_with_pdf(json_data, text or "", profile=profile, pdf_layout_text=layout)
            if best is None or len(m) > len(best[2]):
                best = (pf, profile, m, mm, u, text is None)
        pf, profile, m, mm, u, read_error = best
        sample.results.append({
            "name": f"{sample.doc_type} / {jf.file_id}",
            "profile": profile.name if profile else None,
            "pdf_read_error": read_error,
            "matches": m,
            "mismatches": mm,
            "unverifiable": u,
            "json_source": jf.local_path.name,
            "json_value_lines": _json_value_lines(source),
        })
        if profile is None:
            sample.notes.append(
                f"No document profile recognised this pair; generic matching was used, so expect more noise."
            )


def status(sample):
    if not sample.results:
        return "⚪ NOT COMPARED"
    if any(r["mismatches"] for r in sample.results):
        return "❌ ISSUES FOUND"
    if any(r["unverifiable"] for r in sample.results):
        return "🟡 NEEDS REVIEW"
    return "✅ OK"


def write_report(samples):
    """Write the tool's standard audit_report_*.md, plus a short appendix with the Slack sample context."""
    REPORTS_ROOT.mkdir(parents=True, exist_ok=True)
    results = [r for s in samples for r in s.results]
    path = Path(generate_markdown_report(results, str(REPORTS_ROOT)))

    md = ["", "## 🧾 QA Sample Context (#qa-notifications)", ""]
    for s in samples:
        md.append(f"### `{s.doc_type}` — {status(s)}\n")
        md.append(f"- **BotsId:** `{s.bots_id or '-'}`")
        md.append(f"- **SessionId:** `{s.session_id or '-'}`")
        for f in s.files:
            state = f"⚠️ {f.error}" if f.error else "ok"
            local = f" → `{f.local_path.name}`" if f.local_path else ""
            md.append(f"- File #{f.index}: `{f.file_id}` ({f.mime}) — {state}{local}")
        for r in s.results:
            md.append(f"- Profile used for `{r['name']}`: {r['profile'] or 'none (generic matching)'}")
        for note in dict.fromkeys(s.notes):
            md.append(f"- ℹ️ {note}")
        md.append("")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(md))
    return path


REPORT_GLOB = "audit_report_*.md"


def clean_reports(reports_root=REPORTS_ROOT, older_than_days=None, now=None):
    """Delete generated audit reports directly under reports_root and return their paths.

    Only regular files named audit_report_*.md in that folder are touched: no
    subfolders, no symlinks, nothing outside it. With older_than_days, only
    reports whose modification time is older than that many days are deleted.
    """
    reports_root = Path(reports_root)
    if not reports_root.is_dir():
        return []
    cutoff = None
    if older_than_days is not None:
        cutoff = (time.time() if now is None else now) - older_than_days * 86400
    deleted = []
    for path in sorted(reports_root.glob(REPORT_GLOB)):
        if path.is_symlink() or not path.is_file():
            continue
        if cutoff is not None and path.stat().st_mtime >= cutoff:
            continue
        path.unlink()
        deleted.append(path)
    return deleted


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", type=Path, help="Text file with one or more pasted Slack messages (default: stdin)")
    ap.add_argument("--text", help="Message text passed inline")
    ap.add_argument("--bucket", default=DEFAULT_BUCKET)
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--local-dir", type=Path, help="Use files already on disk instead of downloading")
    ap.add_argument("--keep-files", action="store_true", help="Keep all downloaded files, even for OK samples")
    ap.add_argument("--delete-files", action="store_true", help="Delete all downloaded files, even for samples to review")
    ap.add_argument("--clean", action="store_true", help="Delete every previously downloaded sample in data/qa_samples and exit")
    ap.add_argument("--clean-reports", action="store_true", help="Delete the audit_report_*.md files in reports/qa_samples and exit (can be combined with --clean)")
    ap.add_argument("--older-than", type=float, metavar="DAYS", help="With --clean-reports: only delete reports older than DAYS days")
    ap.add_argument("--from-slack", action="store_true", help="Read Prod Helper messages from Slack instead of pasted text")
    ap.add_argument("--slack-channel", default=os.environ.get("QA_SAMPLE_SLACK_CHANNEL"), help="Channel ID of #qa-notifications (or env QA_SAMPLE_SLACK_CHANNEL)")
    ap.add_argument("--since-hours", type=float, default=24, help="With --from-slack: how far back to look (default 24)")
    ap.add_argument("--slack-apply", action="store_true", help="Actually add ✅ reactions and send the DM (default: dry run, prints only)")
    ap.add_argument("--dry-run", action="store_true", help="Only parse and print what would be downloaded")
    args = ap.parse_args()
    if args.older_than is not None and not args.clean_reports:
        ap.error("--older-than only works with --clean-reports")
    if args.older_than is not None and args.older_than < 0:
        ap.error("--older-than must be zero or positive")
    if args.clean or args.clean_reports:
        if args.clean:
            if DOWNLOAD_ROOT.exists():
                shutil.rmtree(DOWNLOAD_ROOT)
            print(f"🧹 Deleted {DOWNLOAD_ROOT}")
        if args.clean_reports:
            deleted = clean_reports(REPORTS_ROOT, args.older_than)
            for path in deleted:
                print(f"🧹 Deleted {path}")
            print(f"🧹 {len(deleted)} report(s) deleted from {REPORTS_ROOT}")
        return

    slack = None
    if args.from_slack:
        if not args.slack_channel:
            sys.exit("❌ --slack-channel (or QA_SAMPLE_SLACK_CHANNEL) is required with --from-slack.")
        slack = qa_slack.Slack(qa_slack.load_token(), apply=args.slack_apply)
        samples = []
        for message in slack.qa_messages(args.slack_channel, args.since_hours):
            if qa_slack.already_ok(message):
                continue
            parsed = parse_messages(qa_slack.message_text(message))
            if parsed:
                parsed[0].slack_ts = message["ts"]
                samples.append(parsed[0])
        if not samples:
            print(f"Nothing to review: no unreviewed QA messages in the last {args.since_hours:g} h.")
            return
    else:
        text = args.text or (args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read())
        samples = parse_messages(text)
        if not samples:
            sys.exit("❌ No 'has been randomly picked for QA' message found in the input.")

    for s in samples:
        print(f"• {s.doc_type} | session {s.session_id} | {len(s.files)} file(s)")
        for f in s.files:
            print(f"    #{f.index} {f.file_id} {f.mime}")
    if args.dry_run:
        return

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = DOWNLOAD_ROOT / run_id
    if not args.local_dir:
        if not (args.bucket and args.project):
            sys.exit("❌ Set QA_SAMPLE_BUCKET (gs://...) and QA_SAMPLE_GCP_PROJECT, or pass --bucket/--project.")
        args.bucket = normalize_bucket(args.bucket)
        check_gcloud_auth()
        dest.mkdir(parents=True, exist_ok=True)

    try:
        for position, s in enumerate(samples, 1):
            for f in s.files:
                if f.mime not in EXT_BY_MIME:
                    continue
                if args.local_dir:
                    find_local(f, args.local_dir)
                else:
                    download(f, args.bucket, args.project, dest, local_name(s, position, f))
            audit_sample(s)
        report = write_report(samples)
    finally:
        if dest.exists():
            for s in samples:
                keep = args.keep_files or (not args.delete_files and status(s) in ("❌ ISSUES FOUND", "🟡 NEEDS REVIEW"))
                for f in s.files:
                    if f.local_path and f.local_path.parent == dest and not keep:
                        f.local_path.unlink(missing_ok=True)
            kept = sorted(dest.iterdir())
            if kept:
                print(f"⚠️ Kept {len(kept)} file(s) for manual review in {dest}")
                print("   When done: python qa_sample.py --clean")
            else:
                dest.rmdir()
                print("🧹 No files kept (nothing to review).")

    print("\n" + "\n".join(f"{status(s):<16} {s.doc_type} ({s.session_id})" for s in samples))
    print(f"\n📁 Report: {report}")
    if slack:
        notify_slack(slack, args.slack_channel, samples, report)


def notify_slack(slack, channel, samples, report):
    """React ✅ on fully OK samples and DM a summary. Never includes field values (personal data)."""
    print("\n💬 Slack:")
    lines = [f"*QA samples — {datetime.now():%Y-%m-%d %H:%M}*"]
    for s in samples:
        if status(s) == "✅ OK":
            slack.add_ok_reaction(channel, s.slack_ts)
        counts = ""
        if s.results:
            counts = " · " + ", ".join([
                f"✅ {sum(len(r['matches']) for r in s.results)}",
                f"🟡 {sum(len(r['unverifiable']) for r in s.results)}",
                f"❌ {sum(len(r['mismatches']) for r in s.results)}",
            ])
        link = slack.permalink(channel, s.slack_ts)
        suffix = " (✅ reaction added)" if status(s) == "✅ OK" else " → to review"
        lines.append(f"• {status(s)} <{link}|{s.doc_type}>{counts}{suffix}")
    lines.append(f"Local report: `{report.name}`")
    slack.dm(slack.own_user_id(), "\n".join(lines))


if __name__ == "__main__":
    main()
