---
name: qa-prod-samples
description: >-
  Reviews the production QA samples that Prod Helper picks at random in Slack
  #qa-notifications: downloads each sample's JSON and PDF, compares them with
  qa_sample.py and gives a verdict per sample. Use when a QA pastes one or more
  "has been randomly picked for QA" messages, or asks to review today's prod
  samples.
metadata:
  author: "Permisso QA"
  version: "0.1.2"
  status: "draft"
  last_updated: "2026-12-15"
---

# qa-prod-samples

Prod Helper picks real production extractions for QA. The tool compares each JSON with its PDF; the QA decides. Every
sample ends with one verdict: ✅ OK, ⚪ not fully verifiable, or 🎫 needs a ticket. These are **production documents
with personal and financial data**: nothing leaves the machine, and nothing stays on it after the review.

## Inputs

One or more Prod Helper messages, pasted as text. Only the header line (`<MODEL> has been randomly picked for QA`)
is needed to start; the tool reads the rest. Do not ask for anything else, do not stop on a missing line, and do not
validate the message yourself: the dry run (step 3) is the check.

| Line | Needed? | When it is missing |
|---|---|---|
| `<MODEL> has been randomly picked for QA` | Yes | Not a Prod Helper message, or it was cut: ask for it again |
| `BotsId: <uuid>` | No, but expected | Use the model and file ids to refer to the sample |
| `SessionId: <uuid>` | **No** | Normal: `DocsAI` messages never have one. Go on; write `-` in a ticket |
| `File #n: <uuid> (<mime>)` | No | Normal for some models (e.g. `BDE_CIRBE`): the sample ends ⚪, nothing to download |

No messages at all: ask for them. Never read Slack yourself to find them.

Run everything from the root of this repository (`json_pdf_compare_tool`), branch `main`, with its
`venv/bin/python` (setup: README, section «Production QA samples»). The tool reads `QA_SAMPLE_BUCKET` and
`QA_SAMPLE_GCP_PROJECT` from the environment: prefix every `qa_sample.py` command with `set -a && . ./.env && set +a &&` (the
environment does not carry over between shell commands). No `.env`: ask the QA to
copy `.env.example` and fill it in; never write real values into a tracked file or into the chat.

## Steps

1. **Drop what is already reviewed.** A `BotsId` reviewed earlier in this session, or listed by the QA as done, is
   skipped; say which ones. Done when the list holds only new samples.
2. **Save the messages** to a temporary file outside the repository (for example `$TMPDIR/qa_prod_msgs.txt`). In the
   repository root: `git checkout main && git pull --ff-only` (a dirty tree: stay, say so).
3. **Dry run** `venv/bin/python qa_sample.py --dry-run --file <msgs>`: it must list one sample per message, with its
   PDF and JSON file ids. Fewer samples than messages: a message was cut when pasted; ask for it again.
4. **Run** `venv/bin/python qa_sample.py --file <msgs>`. It checks the gcloud session first. On `No active gcloud
   account`, `gcloud session expired` or a download that fails with an auth error, stop and ask the QA to run
   `gcloud auth login`, then run again. Done when `reports/qa_samples/audit_report_*.md` is written.
5. **Read the report.** Per sample the tool gives ✅ OK, 🟡 NEEDS REVIEW, ❌ ISSUES FOUND or ⚪ NOT COMPARED. A ✅ OK
   sample needs no more work. For each 🟡/❌ field, open the kept PDF in `data/qa_samples/` and check the value by
   hand. Drop the known false positives below before calling anything a bug.
6. **Give the verdict**, one line per sample: model, short `BotsId`, verdict, and one reason. For 🎫, add what a
   ticket needs: field, JSON value vs PDF value (masked, see Rules), casilla or section, and the `SessionId` (or `BotsId` if there is none). Draft the
   ticket only if the QA asks.
7. **Clean up**, always, also when the review stops halfway:
   `venv/bin/python qa_sample.py --clean --clean-reports`, then delete the temporary messages file. Done when
   `data/qa_samples/` and `reports/qa_samples/` hold no sample files or reports.

## Verdicts

| Verdict | When |
|---|---|
| ✅ OK | Every compared field matches, or every flag is a known false positive |
| ⚪ Not fully verifiable | JSON-only sample (no PDF), or values the PDF does not show; say what could not be checked |
| 🎫 Needs ticket | A value the PDF contradicts, a field missing from the JSON that the PDF has, or personal data that should not be there |

XML files are ignored by the tool on purpose: never a reason for ⚪.

## Known false positives

| Flag | Why it is fine |
|---|---|
| Code vs descriptive text (model 100, vida laboral: `PRACTICAS_FORMATIVAS_REMUNERADAS` vs «Prácticas formativas remun.») | Same value, the JSON carries the code |
| Spouse `titulares[1]` in an individual return, not in the PDF | Known open item (GDPR, below), not a new bug |
| Blank amount in the PDF, `0` in the JSON (model 303) | The PDF leaves zero casillas blank |
| DNI with or without a leading zero | Same document number |
| `ingresosNetosEstimadosAnuales` in bases de cotización | Derived by us, never printed in the PDF |
| AEAT_100 JSON wrapped in `rawModel{type,data}` | Expected when model 100 is requested together with other models |
| Typo in a JSON key | Many exist in the code; only flag one that breaks something |

## Rules

- **Never post, react or DM in Slack**, and never run `--from-slack --slack-apply`. The QA adds the ✅ in
  #qa-notifications.
- Read-only on production: the tool only lists and copies from the bucket; never write, move or delete there.
- No personal data in the chat beyond what a ticket needs: mask names, DNIs and IBANs (`X1234***`), give amounts only
  for the field in question.
- GDPR watch: spouse personal or income data in an individual return is a known open item. Mention it once per
  review when it shows up; it is not a new ticket each time.
- Do not commit or push anything as part of a review; leave that to the QA.

## Common mistakes

| Mistake | Fix |
|---|---|
| Reviewing a `BotsId` twice | Step 1 first |
| Asking for the `SessionId` (or any other line) before running | Only the header line is needed; run the dry run and go on |
| Retrying downloads with an expired gcloud session | Ask for `gcloud auth login`, then rerun |
| Calling a 🟡 field a bug without opening the PDF | Check every flagged field by hand |
| Ticket for a known false positive | Check the table above first |
| Reports or samples left on disk | Step 7, always |
| Passing the messages file as a positional argument (`qa_sample.py msgs.txt`) | The CLI has no positional argument: always `--file <msgs>` (or `--text`, or stdin) |
| Every file «not found in bucket» while `gcloud storage ls gs://<bucket>/<file-id>*` finds it | Check `QA_SAMPLE_BUCKET` in `.env`; the tool adds a missing `gs://` itself since 0.1.1, so update the repo |
