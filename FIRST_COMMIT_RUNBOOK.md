# LinkTrace — first commit & submission runbook (entrant steps)

Prepared 2026-12-01. Everything below the "Your 15 minutes" heading is the only
part that needs the entrant. Code, tests, screenshots, clean-install
verification and the Devpost draft are done.

**Deadline:** Sat 2026-12-12 10:00 CST (Dec 11 18:00 PST). **Freeze:** repo
final by 2026-12-12 07:00 CST. **Submission-ready target:** 2026-12-05.
Lesson from Google BuildHybridAI: do not stack first commit + video on the
last night. Do step 1–3 this week; record the video by Dec 5.

## Already verified (2026-12-01, clean environment)

- Fresh copy (no `.venv`, no caches) + fresh venv: `pip install -r
  requirements.txt` succeeds, including FastAPI/Uvicorn (the Nov 28 gap is
  closed).
- README quick start run verbatim: seed, `graph inspect`, `compare`,
  15/15 tests pass.
- Web UI from the clean install serves on 127.0.0.1:8765; the three
  submission screenshots re-captured from it are byte-identical to
  `docs/screenshots/` (md5 match), so the packaged screenshots match the
  current build.
- `./scripts/pre-commit --worktree` credential scan: clean.
- First commit would add exactly 61 files (source, tests, seed data,
  packaged Relate store with its `.cypherlite.lock` markers, screenshots,
  docs, and this runbook). `.venv`, job SQLite files and worker markers are git-ignored.
- Re-verified 2026-12-02: `python -m unittest discover -s tests -q` →
  15/15 OK; `./scripts/pre-commit --worktree` credential scan clean;
  file count re-counted at 61 (the Dec 1 note said 60, before this
  runbook was added). Official rules re-checked 2026-12-02 at
  relate.devpost.com/rules: deadline Fri 2026-12-11 18:00 PST
  (= Sat 2026-12-12 10:00 CST), topic `relate` required,
  `relate-neo4j-hackathon` recommended; no rule change since Nov 27.
- Still unverified, needs your key: the live keyed flow
  (`gpt-5.4-mini-2026-03-17` via `LINKTRACE_LLM_API_KEY`).

## Your 15 minutes — repository (do this week)

1. Create a **public** GitHub repository under your own account, e.g.
   `linktrace`. Do not initialise it with a README/license (this repo already
   has both).
2. In this directory, set your Git identity to your GitHub identity (the
   first commit must be the entrant's, dated in the contest period):

   ```bash
   git config user.name "<your GitHub name>"
   git config user.email "<your GitHub email>"
   git add -A
   ./scripts/pre-commit --staged
   git commit -m "LinkTrace: filing-backed company research on Relate"
   git remote add origin https://github.com/<you>/linktrace.git
   git push -u origin main
   ```

3. On GitHub, add the topic **`relate`** to the repository (About → Topics).
   The rules require the topic through the winner announcement. Also add
   the recommended topic **`relate-neo4j-hackathon`** (optional, helps
   discovery; verified in the official rules 2026-12-02).
4. Sanity-check the public repo in a browser: README renders, `LICENSE`
   (Apache-2.0) shows, `data/relate-store/` is present, no `.env` file.

## Your 10 minutes — live keyed run (before recording)

```bash
export PATH="$HOME/.local/bin:$PATH"
source .venv/bin/activate
export PYTHONPATH="$PWD/src"
read -rs -p 'OpenAI key: ' LINKTRACE_LLM_API_KEY; printf '\n'; export LINKTRACE_LLM_API_KEY
python -m linktrace ask 'Compare Home Depot and Lowe’s on revenue and operating cash flow, FY2023 vs FY2025. Explain the difference using official filings.'
python -m linktrace serve
```

Pass criteria: the CLI returns a reviewed conclusion (not "needs a key"),
and the web UI at http://127.0.0.1:8765 shows the conclusion with citations
after **Run research**. Report the result back to Muse; if it fails, the
error text is enough to start a fix round. Never paste the key into chat.

## Your ~20 minutes — video (by Dec 5)

Follow `docs/VIDEO_SCRIPT.md` (1:55). A silent rehearsal recording of the
exact click path and timings is at
`~/workspace/hackathons/_shared/neo4j-linktrace-rehearsal.webm` — watch it
once, then record your own take with the keyed flow and narration. Keep the
key-entry shell out of frame. Upload public (YouTube unlisted/public or any
login-free link) and keep the URL for Devpost.

## Devpost submission (before Dec 12 07:00 CST freeze)

Copy title, short description, "What it does", "What connects to what" and
the AI/tools disclosure from `SUBMISSION_DRAFT.md`. Attach the three
screenshots from `docs/screenshots/`, the video URL and the GitHub URL.
Tick the remaining checklist items in `SUBMISSION_DRAFT.md` as you go.
