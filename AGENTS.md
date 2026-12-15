# AGENTS.md

Guide for coding agents (GitHub Copilot, Claude Code, Codex…) working in this repository. Humans: start with
[`readme.md`](readme.md).

## What this repository is

A Python tool that checks that the fields of an extracted JSON match the PDF they came from, and writes a Markdown
report. Two ways to run it:

- **Local audit** (`auditor.py`, `auditor_gui.py`): pairs JSON/PDF files in a folder and reports per document.
- **Production QA samples** (`qa_sample.py`): downloads the samples that Prod Helper picks in Slack
  `#qa-notifications` from GCS and audits them. This handles **production personal and financial data**: read
  [Production data rules](#production-data-rules) before touching it.

| Path | What it holds |
|---|---|
| `auditor_*.py` | Audit engine: PDF text, pairing, comparison, reporting |
| `profiles/` | One module per document model (`es_aeat_modelo_100.py`, `es_ss_bases_cotizacion.py`…), registered in `PROFILES` in `profiles/__init__.py` |
| `qa_sample.py`, `qa_slack.py` | Production QA sample flow and its (optional) Slack helpers |
| `.claude/skills/qa-prod-samples/` | The review procedure for production samples: **source of truth** for steps, verdicts and known false positives |
| `tests/` | pytest suite; test data is synthetic |
| `data/`, `reports/` | Local downloads and reports, git-ignored |

## Working on the code

- Use the project's virtualenv: `venv/bin/python`. Run the tests with `venv/bin/python -m pytest -q` before and after
  a change; keep them green.
- A new or changed document model goes in `profiles/` (one file per model, named `<country>_<issuer>_<model>.py`) and
  must be added to `PROFILES`. Only map values you have seen on a real PDF; leave the rest as unverifiable.
- Tests use synthetic UUIDs and values. Never copy a real file ID, name, DNI, IBAN or amount from a production sample
  into code, tests, fixtures, commits or PR text.
- Internal names (bucket, GCP project, Slack channel) come from the environment (`.env`, see `.env.example`). Never
  hard-code them.
- Do not commit or push unless the user asks.

## Production QA samples

Follow the skill [`.claude/skills/qa-prod-samples/SKILL.md`](.claude/skills/qa-prod-samples/SKILL.md) step by step.
Read it before any review: the verdicts and the known false positives live only there, so they are not repeated here.
What follows is the part agents most often get wrong.

### Commands

Run from the repository root. The environment does not carry over between shell commands, so load `.env` in the same
command as the script:

```bash
set -a && . ./.env && set +a && venv/bin/python qa_sample.py --dry-run --file "$TMPDIR/qa_prod_msgs.txt"
set -a && . ./.env && set +a && venv/bin/python qa_sample.py --file "$TMPDIR/qa_prod_msgs.txt"
venv/bin/python qa_sample.py --clean --clean-reports
```

- The messages go in with `--file <path>`, `--text "<message>"` or stdin. **There is no positional argument**:
  `qa_sample.py msgs.txt` fails with `unrecognized arguments`.
- Save the pasted messages **outside** the repository (`$TMPDIR/qa_prod_msgs.txt`), never in the repo root, and delete
  the file after cleanup.
- `--clean --clean-reports` does not need `.env`. Run it at the end of every review, also when the review stops
  halfway.
- Never use `--from-slack` or `--slack-apply`.

### Input: do not block on missing lines

Only the header line `<MODEL> has been randomly picked for QA` is required. Run the dry run and go on; never stop to
ask the user for a missing line:

- **`SessionId` is optional.** `DocsAI` messages never have one; the dry run then prints `session None`. That is fine.
- **`File #n` lines are optional.** Some models (e.g. `BDE_CIRBE`) list no files: the sample ends ⚪, it is not a
  parsing error.
- `BotsId` is expected but not needed to run.

Ask again only when the dry run lists fewer samples than messages pasted (a message was cut).

### Reading the output

The tool's status is not the final verdict; the QA's verdict (✅ OK / ⚪ not fully verifiable / 🎫 needs ticket, see the
skill) comes after checking flagged fields by hand.

| Tool status | Meaning | Files kept in `data/qa_samples/<run>/` |
|---|---|---|
| ✅ OK | Every compared field matched | No |
| 🟡 NEEDS REVIEW | No discrepancy, but some fields could not be verified in the PDF | Yes |
| ❌ ISSUES FOUND | At least one value differs from the PDF | Yes |
| ⚪ NOT COMPARED | No PDF+JSON pair (message without files, JSON only, download failed) | No |

XML files are ignored on purpose.

### Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `unrecognized arguments: <file>` | Missing `--file` |
| `No active gcloud account` / `gcloud session expired` / auth error on download | The QA must run `gcloud auth login`; do not retry before |
| `Set QA_SAMPLE_BUCKET … and QA_SAMPLE_GCP_PROJECT` | `.env` missing or not loaded in the same command; ask the QA to create it from `.env.example` |
| Every file `not found in bucket`, but `gcloud storage ls gs://<bucket>/<file-id>*` finds it | Bucket value without `gs://`: the script adds it itself; if the error persists, update to the latest `main` and check `QA_SAMPLE_BUCKET` |
| `N objects share this prefix; skipped` | Several objects start with that file ID; the tool will not guess. Tell the QA, do not pick one |
| Fewer samples in the dry run than messages pasted | A message was cut when pasted; ask for it again |

## Production data rules

These documents carry personal and financial data (GDPR). Without exception:

- Read-only on GCS: only `gcloud storage ls` and `cp` from the bucket, as the script does. Never write, move or delete
  there.
- Downloads and reports stay on this machine, in the git-ignored folders, and are deleted at the end of the review.
  Never upload, attach, paste or commit them. Reports contain field values by design; treat them as sensitive.
- In chat, only what a ticket needs: mask names, DNIs and IBANs (`X1234***`), give an amount only for the disputed
  field, and never print `.env`.
- Never read, post, react or DM in Slack. The QA adds the ✅ in `#qa-notifications` themselves.
