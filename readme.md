# JSON-PDF Compare Tool

An automated auditing tool to ingest, validate, and compare different administration document pairs (PDF vs. JSON) for fiscal compliance.

---

## 📋 Features

* **Model-Aware Detection:** Recognizes document families by their PDF/JSON content and loads the matching profile for model-specific verification rules. This avoids brittle filename assumptions and makes the tool flexible across different public administration document models.
* **Smart Verification:** Checks JSON key-value pairs against PDF text content, supporting European numeric formats (`1.166,34`), standard floats (`1.166.34`), and ISO dates (`YYYY-MM-DD` to `DD/MM/YYYY`). Matching is case-insensitive and tolerant of line wraps/whitespace differences between the PDF and JSON, and a word-order-independent fallback catches fields a PDF splits differently than the JSON (e.g. a full name stored as one JSON field but printed as separate "Cognome" / "Nome" lines).
* **Three-Tier Audit Outcome:** Each JSON field is reported as a **Match** (confidently verified), a **Discrepancy** (no trace of the value found anywhere in the PDF — the strongest signal of a real data problem), or **Unverifiable** (a weak/coincidental textual trace was found, but not enough to confirm — worth a quick manual look rather than treating it as pass or fail).
* **Profile Architecture:** The comparison engine is generic, while document-specific rules live in profile classes under the `profiles/` package. New document families can be added without reworking the core matching logic.
* **Markdown Audit Reports:** Automatically generates detailed execution reports with executive summaries and field-level match/unverifiable/discrepancy breakdowns.
* **Desktop App:** A `customtkinter` GUI (`auditor_gui.py`) drives the same audit engine — pick a folder, click *Run Audit*, and view results.

---

## ⚙️ Prerequisites

* **Python:** `3.9` or higher

---

## 🚀 Installation & Setup

1. **Clone the repository:**
````Bash
git clone [https://github.com/octavirodriguez/json_pdf_compare_tool.git](https://github.com/octavirodriguez/json_pdf_compare_tool.git)
cd json_pdf_compare_tool
````
2. **Create and activate a Virtual Environment:**
````Bash
python3 -m venv venv
source venv/bin/activate
````
3. **Install the project and development dependencies:**
````Bash
python -m pip install -e ".[dev]"
````

---

## 🖥️ Desktop App
<div align="center">
<img src="img/gui.png" height="480" />
</div>

🍏 Mac Users: If the application crashes on launch or shows an error, it is due to macOS Gatekeeper. Please follow the quick steps in our [macOS Troubleshooting Guide](docs/run-on-macos.md) to trust the app locally

Prefer a GUI over the command line? Run:
````Bash
python auditor_gui.py
````
Pick a data folder, click **Run Audit**, then use **Open Report** or **Reveal
Reports Folder** to see the results. It uses the exact same audit engine as
the CLI (`auditor.py`) — nothing about the matching or report logic differs.

You can also drop PDF and JSON files directly onto the app window. Dropped
files are staged temporarily, normalized into a pair, audited immediately, and
left in their original location unchanged. Drop one pair at a time when the
filenames are unrelated.

---

## 💻 CLI Usage

1. Place your PDF and JSON file pairs into the `./data` folder (subdirectories are supported). The tool expects each pair to belong to a recognized document model. When needed, it uses the model profile to interpret the document structure and validate the matching fields.

   > ⚠️ `./data` is git-ignored on purpose, since these are typically real fiscal/personal documents. Never remove `data/` from `.gitignore` or force-add files from it.

   Filenames may differ: the auditor first pairs files by their normalized base
   name, then uses document profiles and verified field matches to pair
   otherwise unrelated PDF and JSON names. Ambiguous or unsupported candidates
   are left unpaired rather than guessed.

2. Run the audit script:
   ````Bash
   python auditor.py
   ````
   
   Optional: You can also specify a custom input directory:
   python auditor.py ./path/to/custom_folder

3. View the generated Markdown report inside the `./reports` directory (`audit_report_YYYYMMDD_HHMMSS.md`). Each document is scored ✅ OK (all fields matched), 🟡 NEEDS REVIEW (no discrepancies, but some fields were unverifiable), or ❌ ISSUES FOUND (at least one discrepancy).

## 🧪 Production QA samples (`qa_sample.py`)

Prod Helper posts random production extractions to Slack `#qa-notifications` («`<MODEL>` has been randomly picked for
QA»). `qa_sample.py` downloads each sample's PDF and JSON from GCS, runs the same audit and writes a report under
`reports/qa_samples/`. The QA then checks the flagged fields against the PDF by hand.

> ⚠️ **These are production documents with personal and financial data.** Downloads (`data/qa_samples/`) and reports
> (`reports/qa_samples/`) are git-ignored and must never be shared, uploaded or pasted anywhere. Clean up after every
> review (step 5). The script only reads from the bucket; it never writes there.

### One-time setup

1. Install the project in a virtual environment (see *Installation & Setup*).
2. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) and sign in with your company account:
   ````bash
   gcloud auth login
   ````
   The session expires often. When the script says `gcloud session expired`, run `gcloud auth login` again.
3. Ask for **read access** (Storage Object Viewer) to the samples bucket for your own account. Access is per person;
   never share credentials or tokens.
4. Create your local settings and fill in the bucket and project (ask the QA lead for the values):
   ````bash
   cp .env.example .env
   ````
   `.env` is git-ignored. Never commit real values. Write the bucket as `gs://<bucket-name>` (the script adds a missing
   `gs://` itself).

### Review samples

1. Paste the Prod Helper messages into a file **outside** the repository, e.g. `$TMPDIR/qa_prod_msgs.txt`. Pass it
   with `--file` (there is no positional argument), or pipe it: `pbpaste | venv/bin/python qa_sample.py`.
2. Check that every message was parsed (one sample per message, nothing downloaded):
   ````bash
   set -a && . ./.env && set +a && venv/bin/python qa_sample.py --dry-run --file "$TMPDIR/qa_prod_msgs.txt"
   ````
3. Run it:
   ````bash
   set -a && . ./.env && set +a && venv/bin/python qa_sample.py --file "$TMPDIR/qa_prod_msgs.txt"
   ````
4. Open the newest `reports/qa_samples/audit_report_*.md`. ✅ OK samples are done; for 🟡/❌ fields open the kept PDF in
   `data/qa_samples/` and check them by hand. XML files are ignored on purpose. Add the ✅ in Slack yourself.
5. Clean up, always:
   ````bash
   venv/bin/python qa_sample.py --clean --clean-reports
   rm "$TMPDIR/qa_prod_msgs.txt"
   ````

### With Claude Code

The repository ships the skill [`qa-prod-samples`](.claude/skills/qa-prod-samples/SKILL.md). Open Claude Code in the
repository root and paste the Prod Helper messages (or type `/qa-prod-samples`): it runs the steps above, applies the
known false positives, gives one verdict per sample (✅ / ⚪ / 🎫) and cleans up. It never posts in Slack.

Repository-specific agent conventions are documented in [`AGENTS.md`](AGENTS.md).

---

## 📥 Optional macOS Folder Action
<div align="center">
<img src="img/autom.png" width="320" />
</div>

When incoming PDF and JSON files are already paired in a single folder, place one pair at a time directly in your Desktop hot folder. The included `rename_json_to_pdf.py` script renames the JSON to the PDF's basename while preserving the `.json` extension:

```text
JSON-PDF Hot Folder/
├── official_document.pdf
└── export_abc.json
```

The pair is then moved automatically to this repository's `data/` folder:

```text
data/
├── official_document.pdf
└── official_document.json
```

The script changes the hot folder only when it contains exactly one PDF and one
JSON, then moves the renamed pair to `data/`. It never overwrites an existing
file. Process one pair at a time so unrelated files cannot be confused. To use
it as a macOS Folder Action,
create a Folder Action in Automator, add **Run Shell Script**, choose **Pass
input: as arguments**, and run:

```bash
/path/to/json_pdf_compare_tool/venv/bin/python3 \
   /path/to/json_pdf_compare_tool/rename_json_to_pdf.py "$@"
```

The folder action may run when either file arrives; it safely does nothing until
both files are present.

## 📁 Repository Structure
```text
json_pdf_compare_tool/
├── data/              # Input directory for PDF/JSON pairs (git-ignored — may hold real personal data)
├── reports/           # Generated Markdown audit reports (git-ignored)
├── venv/              # Python virtual environment (git-ignored)
├── tests/             # pytest unit tests, split by responsibility
├── auditor.py         # Public CLI/API facade for the audit engine
├── auditor_comparison.py # JSON/PDF comparison
├── auditor_pairing.py # File discovery, pairing, and audit orchestration
├── auditor_pdf.py     # PDF text extraction
├── auditor_reporting.py # Markdown report generation
├── auditor_text.py    # Text matching and normalization helpers
├── auditor_gui.py     # customtkinter desktop GUI, built on auditor.py
├── rename_json_to_pdf.py # Optional macOS Folder Action helper
├── qa_sample.py       # Production QA samples from Slack: download from GCS, audit, report
├── qa_slack.py        # Slack helpers for qa_sample.py (--from-slack)
├── .claude/skills/qa-prod-samples/ # Claude Code skill for the production sample review
├── .env.example       # Template for .env (bucket and project for qa_sample.py)
├── profiles/           # Model-specific audit rules
│   ├── base.py         # Profile interface
│   ├── es_aeat_modelo_100.py
│   ├── es_aeat_modelo_303.py
│   ├── es_aeat_modelo_390.py
│   ├── es_ss_bases_cotizacion.py
│   ├── es_ss_vida_laboral.py
│   ├── fr_urssaf_autoentrepreneur.py
│   ├── it_agenzia_entrate_certificazione_unica.py
│   ├── it_agenzia_entrate_ricevuta.py
│   ├── it_anpr_certificato.py
│   └── it_inps_estratto_conto.py
├── docs/               # Usage and maintainer documentation
│   ├── HOW_IT_WORKS.md
│   ├── buildApp.md
│   └── run-on-macos.md
├── img/                # README screenshots
│   ├── autom.png
│   └── gui.png
├── pyproject.toml     # Project metadata and dependencies
├── setup.py            # macOS app packaging configuration
├── readme.md          # Project documentation
├── LICENSE             # MIT license
└── .gitignore         # Git ignore rules
```
---

## 🔬 Running the Tests

```bash
pytest tests/
```

The suite covers matching logic, numeric/date/name variants, the three-tier classification, PDF read error handling, and file-pairing edge cases.

---

## 🤝 Contributing

Contributions are welcome! Please feel free to open an issue or submit a Pull Request.

---

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.
