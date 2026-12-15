# Changelog · qa-prod-samples

## 0.1.2 · 2026-12-15

Inputs: only the header line is required. `SessionId` is optional (`DocsAI` messages never have one), messages without
files are valid (⚪). Agents must not stop to ask for missing lines; the dry run is the check.

## 0.1.1 · 2026-12-15

`qa_sample.py` adds a missing `gs://` to `QA_SAMPLE_BUCKET` (without it every file came back «not found in bucket").
`.env.example` holds placeholders only. Common mistakes: the CLI takes `--file`, not a positional file.

## 0.1.0 · 2026-12-15

First version, from the production sample reviews run with `qa_sample.py` in December 2026: dedupe by `BotsId`, dry
run, gcloud re-login, manual check of flagged fields against the PDF, verdict per sample (✅ / ⚪ / 🎫), known false
positives, and mandatory cleanup of samples and reports. Lives in the tool's repository so the whole QA team gets it with the tool;
`.env` holds the bucket and project.
