---
name: joplin-notes
description: Search and read local Joplin notes and notebooks. Create or update them on request using the Web Clipper API by default. Automatic SQLite fallback is read-only.
---

# Joplin Notes

## Core Rules

Use `scripts/joplin_notes.py` for deterministic access. Prefer the Joplin Web Clipper API on `127.0.0.1` because it respects Joplin's normal data model and avoids direct database edits.

Default to read-only operations. Write only when the user explicitly asks to create, update, append, or otherwise modify a note.

Never expose the Joplin API token in final answers, logs, generated files, or note content. Accept a token only from the current user message, `--token`, `JOPLIN_TOKEN`, `JOPLIN_API_TOKEN`, or the local Joplin profile `settings.json`.

When adding mathematical formulas to Joplin notes, use dollar-delimited math syntax. Use inline formulas as `$...$` and display formulas as `$$...$$`; do not use `\(...\)` or `\[...\]` unless the user explicitly asks for that style.

Prefer exact title matching for writes. If a title query matches zero or multiple notes or notebooks, stop and ask the user to disambiguate.

## Choosing the backend

- In `auto` mode only notebook listing, recent notes, search and exact-title reads can fall back to SQLite. Creates, updates and appends use the Web Clipper API. If a write fails, report the failure. After a timeout, check the target before retrying to avoid duplicate content.
- For a specific profile, pass `--profile <directory>`. The script uses its `settings.json` token and its `database.sqlite` for fallback reads. Global tokens are ignored and an explicit token must match the profile.
- A request to edit a note authorizes an API edit. Only use direct database writes when the user explicitly requests them. Explain that these bypass Joplin's normal sync handling. Check the intended profile and existing database path, then verify the target note ID and title with a read against that same database. Only `append-title` and `update-title` support direct writes. Both require `--backend sqlite --db <path>`. If supplied, `--profile` must match that database. Keep the same backend and database for verification.
- For a read against a particular database, use `--db <path>`. Even in `auto` this pins a supported read to SQLite. Combining `--db` with `--backend api` is an error.

## Common commands

Use the project's Python interpreter (Anaconda `codex` on this Windows setup). In these examples `CODEX_PYTHON` points to that interpreter, `$skillRoot` is this skill's directory, and `$draft` is a local Markdown file.

```powershell
$joplin = Join-Path $skillRoot 'scripts/joplin_notes.py'
& $env:CODEX_PYTHON -B -X utf8 $joplin list-notebooks
& $env:CODEX_PYTHON -B -X utf8 $joplin search --query "keyword" --limit 20
& $env:CODEX_PYTHON -B -X utf8 $joplin recent --limit 20
& $env:CODEX_PYTHON -B -X utf8 $joplin read-title --title "Exact note title"
& $env:CODEX_PYTHON -B -X utf8 $joplin --backend sqlite search --query "keyword"
```

For an authorized write, choose the matching operation.

```powershell
& $env:CODEX_PYTHON -B -X utf8 $joplin create-notebook --parent "Daily Life" --title "Travel"
& $env:CODEX_PYTHON -B -X utf8 $joplin create-note --notebook "ReadingList" --title "New note title" --body-file $draft
& $env:CODEX_PYTHON -B -X utf8 $joplin append-title --title "Exact note title" --body-file $draft
& $env:CODEX_PYTHON -B -X utf8 $joplin update-title --title "Exact note title" --body-file $draft
```

The script uses `JOPLIN_PORT` if set, otherwise it probes local ports 41184 through 41194. The default profile on Windows is `~/.config/joplin-desktop`.

## Workflow

1. For discovery, run `list-notebooks`, `recent`, or `search`.
2. For reading, use `read-title` only when the title is exact; otherwise search first and let the user choose among plausible matches.
3. For adding content from another Codex thread, convert the content to clean Markdown in a workspace file, then use `create-note` or `append-title`.
4. For an update, locate the existing note and revise the relevant section or append as requested. Preserve unrelated content. Avoid duplicate entries. Create a separate note only when requested.
5. After writing, verify on the same backend and profile with `read-title --metadata-only`, `read-id --metadata-only` (API only), or `search`, then report the note title and action performed.
6. Keep user-facing summaries concise, and do not paste large private note bodies unless the user asks.

## API Notes

The script uses the local Joplin Web Clipper endpoints:

- `GET /ping`
- `GET /folders`
- `GET /notes`
- `GET /search?query=...&type=note`
- `GET /notes/:id`
- `POST /notes`
- `PUT /notes/:id`

SQLite fallback reads:

- `folders`: notebooks. Use `id`, `title`, `parent_id`, `deleted_time`.
- `notes`: notes. Use `id`, `parent_id`, `title`, `body`, `updated_time`, `user_updated_time`, `deleted_time`, `is_conflict`.

Use `deleted_time = 0` for normal visible notebooks and notes.
