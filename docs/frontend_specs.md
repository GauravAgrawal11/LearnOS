<USER_REQUEST>
# LearnOS — Feature Addendum + Frontend Prompt (single-user)

Companion to `LearnOS_Antigravity_Prompt.md`. Paste order:
1. Run backend Modules 1–6 from the main prompt first (or build against mocks, see F0).
2. Paste **PART A** (backend addendum) after the backend modules it extends.
3. Paste **PART B** (frontend) and run **F0 to F10 one at a time**. The frontend is the main focus of this file.

All Master Context rules from the main prompt still apply: single user, no login, localhost only, no fake data, real errors, deletion must be complete.

Reference: ideas below were inspired by the open-source project NotebookLLM-minus (MIT license, README reviewed). Reimplement the ideas in LearnOS's own stack; if you copy any code, keep the MIT notice and attribution.

---

# PART A — Backend addendum (features LearnOS was missing)

Add these as small, tested changes. Each must respect dedup and complete deletion.

**A1. More source types.** Add `.txt`, `.md`, `.csv`, `.xlsx` uploads and *public* Google Sheet links (fetched as CSV through the SSRF-safe fetcher). Spreadsheets are chunked **one chunk per row**, each value labelled with its column (`name: Ada`); long rows repeat their short identifying cells on continuation chunks. Handle delimiters (`,` `;` tab `|`), BOMs, blank/duplicate headers, hidden XLSX sheets (skip). Citation location = `Sheet · row N`, numbered as in Excel (header is row 1).

**A2. Chunk hygiene.** Merge chunks shorter than `MIN_CHUNK_CHARS` into a neighbour on the same page (never drop). Strip NUL bytes. Normalize Unicode (NFKC, strip bidi controls) so presentation-form text still matches typed queries. Fail loudly if the embedding count or vector width does not match the configured model.

**A3. Precise PDF citations.** Store word bounding boxes per page during extraction. Add `GET /projects/{id}/resources/{rid}/chunks/{n}/locate` returning page + boxes for the cited passage, with an `approximate: true` flag when offsets had to be scaled (e.g. text was repaired). The reader highlights these boxes.

**A4. Streaming protocol.** Chat streams NDJSON events: `meta {grounded, citations[]}` first (so sources can paint before the first token) → `thinking {text}` (reasoning models; shown, never stored) → `delta {text}` → `done {message_id}` or `error {code, message}`. Client abort stops generation server-side and **the partial answer is kept** and marked `interrupted`.

**A5. Persistent memory.** `/memory <fact>` stores a durable user fact (extracted by a background job); relevant facts are folded into every later answer. Endpoints: list, search (`GET /memory?q=` for the composer preview), edit, delete. "Delete everything" removes memory too.

**A6. Per-project settings and model choice.** Per project: chat model, embedding model, temperature, max output tokens, chunk size, overlap, highlight color. `GET /models` discovers what is actually installed or configured (Ollama `/api/tags` + capability check; hosted providers listed from config; never hardcode names), grouped by provider and parameter size, with capability flags (chat / embedding / vision / reasoning). Changing the **embedding model re-embeds that project's stored chunks** (vector width is fixed per index) as a visible job; changing chunk size/overlap re-chunks. Both require a confirmation payload listing what will happen.

**A7. Studio artifacts.** Mind map, flashcards, quiz generated as background jobs from the project's own chunks (use short per-chunk summaries generated at ingest to keep prompts small). Output is schema-validated (Pydantic JSON schema, one repair retry). **Every node, card and question stores the chunk it came from.** The job exposes progress and, on failure, the real reason. Endpoints: `POST /projects/{id}/studio/{kind}` (returns `202`, or the id of the run already in flight), `GET` latest, edit/delete items, regenerate. Placeholder kinds (audio overview, slides, report, infographic, data table) are returned by the API as `planned` so the UI can show disabled tiles honestly.

**A8. Answer actions.** Endpoints to save an assistant message as a new `text` source (goes through normal ingestion and dedup) and to export a message as Markdown.

**A9. Honest ingestion progress.** One progress object per resource that stays continuous across hand-offs (fetch → parse → chunk → embed → ready), expressed as real counts (`batches_done / batches_total`), never an unbounded counter. Add a `DEAD` job status for work abandoned because its worker vanished, and a maintenance sweep that marks it.

**A10. Real health probe.** `GET /health/deep` actually calls the database, the embedding model and the vector store, and reports each separately. Cheap `GET /health` stays for liveness.

**A11. Language readiness.** Store a language per project. Prompts resolve by language and raise if a prompt for that language is missing (never silently answer in the wrong language). Ship English first; keep Hindi and an RTL language (e.g. Arabic) as drop-in additions.

**Do NOT copy:** RabbitMQ, Flower, Prometheus and Grafana stacks, or Celery. They are not needed for one user on one laptop. A simple `/metrics` endpoint is optional.

---

# PART B — FRONTEND (main focus)

## B.0 Frontend master context (paste first)

You are building the **LearnOS frontend**: a calm, fast, keyboard-friendly study workspace for one person. The frontend is the product; treat it with the same rigor as the backend.

### Stack
Next.js (App Router) + TypeScript (strict) · Tailwind CSS · shadcn/ui (Radix) · Lucide icons · TanStack Query (server state) · Zustand (small UI state: panel sizes, theme, selected sources) · `react-resizable-panels` · `pdfjs-dist` (via `react-pdf` or direct) · YouTube IFrame Player API · `react-markdown` + `remark-gfm` + KaTeX (math) with a streaming-safe renderer · `@xyflow/react` + `d3-hierarchy` for the mind map · `next-intl` (i18n) · `react-hook-form` + `zod` · Vitest + Testing Library · Playwright · `axe-core` · MSW for API mocks.

### Principles
1. **Evidence first.** Citations are the signature feature. Clicking one must feel instant and exact.
2. **Real state only.** Real stages, real counts, real errors. No fake percentages, no spinners without a stated reason, never show "Ready" before the backend says so.
3. **Every screen has four states:** loading (skeleton shaped like the content), empty (says what to do next), error (says what failed and how to fix it, no apology), and populated.
4. **Destructive actions state their consequences** with counts and need a typed confirmation for projects.
5. **Keyboard and screen-reader complete.** Visible focus, logical tab order, ARIA live regions for streaming and progress, `prefers-reduced-motion` respected.
6. **Layout uses logical CSS properties** (`ms-`, `ps-`, `start`, `end`) so right-to-left languages work later without a rewrite.
7. **Copy writing:** sentence case, active voice, name things by what the user understands ("Add source", not "Create asset"). A button keeps the same verb through the whole flow ("Delete project" → toast "Project deleted").
8. Accessible contrast (WCAG AA), minimum 44 px touch targets on mobile.

### Design plan (follow, do not substitute defaults)
Subject: a personal reading-and-revision desk for a student working through lectures, papers and notes. The memorable element is the **citation-to-source highlight**: clicking a citation opens the source and sweeps a highlighter-pen mark over the exact passage, once. Everything else stays quiet and disciplined.

- **Color (light):** Ink `#1B2430` text · Paper `#F6F7F5` background · Panel `#FFFFFF` · Rule `#D9DEE3` borders · Lagoon `#1F6F78` primary accent · Signal `#B3261E` errors.
- **Color (dark):** Night `#12171D` background · Panel `#1A212A` · Text `#E6EAEE` · Rule `#2B343F` · Lagoon lightened to keep AA contrast.
- **Highlighter set (per-project color, used for citation marks and the project dot):** `#FFE066`, `#A8E6CF`, `#FFB3C1`, `#A5D8FF`, `#D0BFFF`.
- **Type:** UI in a humanist sans (e.g. *Instrument Sans* or *Public Sans*); reading surfaces (transcript, source text, article view, notes) in *Source Serif 4* with slightly looser line height; numerals tabular for timestamps and scores; Devanagari fallback (*Noto Sans/Serif Devanagari*) so Hindi renders cleanly. Line length under 80 characters in reading panes.
- **Shape:** vary radius by role (controls 6 px, panels 12 px, dividers and the reader square). Do not wrap everything in identical rounded cards; use dividers, lists and whitespace for structure. No gradients as decoration, no glow, no glass.
- **Motion:** only motion that answers an action (panel open, citation highlight sweep, item delete). One orchestrated moment: the highlight sweep. No scroll-triggered fade-ins, no hover animation on every card.
- **Avoid:** ALL-CAPS eyebrow labels above headings, middle-dot-joined meta strings, "→" appended to buttons, numbered markers unless the content is a real sequence, one-word-accent headlines.

### Layout concept
```
┌──┬────────────────────────────────────────────────────────────────────┐
│Nav│ Project: Machine Learning                          [model ▾] [⋯]   │
│  ├──────────────┬──────────────────────────────┬──────────────────────┤
│▣ │ SOURCES      │ CHAT                         │ STUDIO / READER      │
│  │ [+ Add]      │ chat tabs · history ▾        │ Mind map  Cards  Quiz│
│⌂ │ ☑ lecture.. │                              │ ─ or, after a click ─│
│  │ ☑ paper.pdf │ answer with [▶ 12:34] [p.18] │ Reader: PDF page /   │
│⚙ │ ☐ sheet.csv │                              │ video + transcript   │
│  │ stage list   │ ┌──────────────────────────┐ │ with the passage     │
│  │              │ │ Ask…  [Sources▾] [/memory]│ │ highlighted          │
│  │              │ └──────────────────────────┘ │                      │
└──┴──────────────┴──────────────────────────────┴──────────────────────┘
```
Three resizable, collapsible panels (sizes and collapse state remembered). The right panel shows Studio by default and switches to the Reader when a citation or source is opened, with a back control. Narrow nav rail on the far left holds Home, Search, Settings. **Mobile:** nav becomes a bottom bar; Sources, Chat and Studio/Reader become three tabs; the Reader opens as a full-height bottom sheet.

### Data and API contract (frontend side)
- Generate TypeScript types from the backend's OpenAPI schema; never hand-write API types twice.
- All server calls go through one typed client with consistent error handling (`{code, message, details}`), request ids, and abort support.
- **Chat streaming:** `fetch` + `ReadableStream`, parse NDJSON events `meta | thinking | delta | done | error`. Use `AbortController` for **Stop**; the interrupted partial reply stays visible and is labelled.
- Progress: poll `GET /resources/{id}` (or SSE if the backend provides it) every 1–2 s while any resource is not terminal; stop polling when all are terminal; back off on errors.
- Query keys are namespaced by project id; deleting a project removes its cache entries.

---

## F0 — Mock-first setup and design system

- Scaffold routes: `/` (home), `/projects/[id]` (workspace), `/projects/[id]/chats/[chatId]`, `/search`, `/settings`.
- Set up MSW handlers that mimic every endpoint and the NDJSON stream (including slow ingestion stages, failures, duplicates, `DEAD` jobs, empty retrieval), so the whole UI can be built and tested before the backend exists. A `NEXT_PUBLIC_USE_MOCKS` flag switches between mocks and the real API.
- Implement the design tokens above as CSS variables + Tailwind theme; light/dark/system theme with no flash on load.
- Build the primitives you will reuse: `StatusChip`, `StageList`, `CitationChip`, `EmptyState`, `ErrorState`, `ConfirmDialog` (with typed-confirmation variant), `Toast`, `Skeleton`, `ResizablePanels` wrapper with persistence, `CommandPalette` (Ctrl/Cmd+K: jump to project, chat, source; run actions).
- Storybook or an internal `/dev/components` page showing every primitive in every state, light and dark.

Acceptance: components render in all four states; axe reports no violations; theme persists; panel sizes persist across reload.

## F1 — Home (project shelf)

- Projects shown as a **shelf**: default list view with grid toggle (remembered). Each row: project color dot, name, resource count, last activity, "N due for revision" if any, storage size.
- Search, sort (recent / name / size), "New project" dialog (name, description, highlight color, language).
- Strip at the top: "Continue where you left off" (last open project and chat) and "Due today" revision count linking to revision.
- Empty state invites creating the first project; error state shows the real failure and a retry.
- Rename inline; delete uses the project delete dialog from F9.

## F2 — Workspace shell

- The three-panel layout above with persisted sizes, collapse-to-rail, drag handles that are keyboard operable.
- Project header: name (inline rename), model chip (opens model picker, F8), overflow menu (project settings, export, delete).
- Left nav rail and **chat history** access (see F4). Breadcrumbs on mobile.
- Global search page and command palette query projects, chat titles, notes and resource names.

## F3 — Sources panel (add, track, manage)

- **Add source dialog** with tabs: *Link* (YouTube, web page, PDF URL, public Google Sheet — detect type and show a recognized-type chip before submitting), *Upload* (drag and drop; PDF, txt, md, csv, xlsx, lecture video; client-side type and size validation with clear messages), *Paste text*.
- Each source is a row with: type icon, editable title, checkbox (**scope for chat**: checked sources are the ones the next answer may use), live **stage list** (URL validated → metadata → transcript/text → chunked → embedded → ready), per-layer status chips (e.g. "Transcript ready · Visual analysis in progress"), real failure reason with a **Retry** action, and a "also used in N other projects" badge that makes shared storage visible.
- Duplicate in the same project: show the friendly message and scroll to the existing row; do not create a second row.
- If a YouTube video has no captions: show the "needs media" state with an **Upload the video or audio** action (local transcription).
- Row menu: rename, open in reader, regenerate summary, delete (dialog states chunk count and whether the shared content will be removed or kept because other projects use it).
- Select all / none; selection persisted per chat.

## F4 — Chat (history, composer, answers)

**History.** Multiple chats per project in a collapsible list and a tab strip: auto-titled, renamable, deletable, searchable, grouped by recency, with scope and model shown in a tooltip. New chat remembers the previous chat's scope.

**Composer.**
- Auto-growing textarea, Enter to send, Shift+Enter for newline, Esc to blur.
- **Mode selector:** *Sources only* (default) / *Sources + Web* / *Web only*. Show a visible note when a query will leave the machine; disabled with an explanation when web search is off or unreachable.
- **Scope chip** ("3 of 5 sources") opens a quick selector.
- **Model chip** for this chat.
- **Slash commands** with a menu: `/memory <fact>` shows a live preview of related stored facts (`GET /memory?q=`) and confirms what was saved.
- A **Stop** button replaces Send while generating.

**Messages.**
- Streaming markdown that does not flicker or re-parse the whole message per token; code blocks with copy; math with KaTeX; tables scroll horizontally.
- Collapsible **reasoning panel** ("Thinking") that streams reasoning when the model provides it; not stored; collapsed by default after completion.
- **Citation chips** inline and in a footer list: `p.18`, `▶ 12:34`, `Sheet1 · row 12`, and a globe chip for web results (opens in a new tab). Hover shows a preview snippet with the source title. Click opens the Reader (F6).
- "No evidence found in your sources" state, with actions: *Search the web*, *Rephrase*, *Add a source*.
- **Message actions:** copy, download as Markdown, **save to sources**, regenerate, edit-and-resend the last question.
- Interrupted answers are labelled and can be continued.
- Error states for model unreachable, model not installed (link to picker), timeout, and rate limit; each states the cause and the fix.
- Announce streaming completion through an ARIA live region (not every token).

## F5 — Reader (the signature interaction)

Opens in the right panel (bottom sheet on mobile). One component per source type, all sharing an outline/search/close header:

- **PDF:** virtualized pages with lazy rendering; jump to the cited page; draw the highlight boxes returned by the locate endpoint in the **project's highlighter color**, with the one-time marker-sweep animation (skipped under reduced motion); if `approximate: true`, show a small "approximate location" note; zoom, fit-width, text search, page thumbnails, outline/bookmarks.
- **YouTube:** embedded player that seeks to the cited second; **transcript pane** synced to playback with the cited segment highlighted; click any line to seek; copy timestamp link. For uploaded lecture videos, show extracted slide/visual evidence cards (frame thumbnail, OCR text, description) at their timestamps, with a status banner while the visual layer is still processing.
- **Spreadsheet:** table view scrolled to the cited row, row highlighted, column headers sticky, row numbering as in Excel.
- **Web article / text / markdown:** serif reading view with the cited passage highlighted and scrolled into view; link to the original URL.
- **Selection toolbar** on any selected text: *Explain*, *Summarize*, *Make flashcard*, *Quiz me*, *Add note* (note is stored with the source location).
- Keyboard: `]` / `[` move between citations in the current answer.

## F6 — Studio (mind map, flashcards, quiz)

- Right-panel tabs (or tiles on first visit) for **Mind map**, **Flashcards**, **Quiz**. Planned tiles (audio overview, slides, report, infographic, data table) appear disabled and labelled "Planned", never faked.
- Each generation shows **real progress and, on failure, the real reason** with a retry. Generation scope follows the selected sources. Regenerate keeps the previous set until the new one succeeds.
- **Mind map:** pan/zoom, expand/collapse branches, auto-layout, minimap, search, fit-to-screen; selecting a node opens a side card with its explanation and **Open source** (jumps to the Reader at the exact evidence). Users can edit labels, add/remove nodes and re-parent by drag; edits persist and are marked "edited". Export as PNG/Markdown outline. Keyboard navigable (arrow keys move between nodes) with an outline-list fallback for screen readers.
- **Flashcards:** deck view with progress, flip animation (reduced-motion safe), keyboard (Space flip, 1–4 grade, ←/→), shuffle, filter by source, "Open source" on every card, inline edit, delete, add custom card. Marks feed the revision schedule.
- **Quiz:** setup (source scope, number of questions, difficulty, types), one-question-at-a-time view with progress, immediate or end-of-quiz feedback (user choice), explanation plus **Open source** on each question, results screen with per-topic breakdown and "retry wrong answers". Invalid or bad questions can be flagged/deleted. Attempts are saved and listed.
- Scores are labelled as *estimates from your attempts*, never as measured knowledge.

## F7 — Notes and highlights

- Notes panel/tab: create notes from the selection toolbar or manually; each note shows its source location chip that reopens the Reader at that spot. Markdown editing with preview, autosave with a visible "Saved" state, notes searchable globally.
- Highlights listing per source with color, jump-to, delete.
- Deleting a project deletes its notes (stated in the delete dialog).

## F8 — Models and settings

- **Model picker** (command-palette style): search, group by provider (local / hosted) and by size band, capability badges (chat, embedding, vision, reasoning), "installed / not installed / key missing" state with the exact fix (e.g. the command to pull a model), and a note when a model is too large for the configured `GPU_VRAM_GB`. Separate chat-model and embedding-model selection.
- **Embedding change warning:** dialog explaining that this project will be re-indexed, how many chunks, and that chat on it is limited until finished; progress is shown in the Sources panel.
- **Per-project settings:** temperature, max output tokens, chunk size, overlap (inputs with sensible bounds and descriptions; changing chunking warns it will reprocess), highlight color, language.
- **Global settings:** theme, interface language, web-search toggle and provider status, memory manager (list/edit/delete facts), default models, data location and storage usage.
- Settings forms validate with zod and show field-level errors.

## F9 — Deletion, storage and privacy UX

- **Delete source dialog:** shows chunk count; says whether shared content stays (still used by N projects) or will be removed.
- **Delete project dialog:** lists exactly what will be deleted (resources, chats, messages, notes, quizzes, flashcards, web search records, files and indexed passages no other project uses) with counts, requires typing the project name, then shows a deletion receipt toast (counts only).
- **Storage screen:** per-project and total disk/database usage, pending file deletions, "Run cleanup check" (dry-run of the orphan sweeper) showing findings, and "Delete everything" behind a typed confirmation.
- **Export/import:** export a project as a ZIP; import it back.

## F10 — Revision and progress

- **Revision page:** "Due today" queue built from quiz and flashcard history; one-at-a-time review with the same Open-source affordance; the schedule's rule is explained in one sentence.
- **Progress view:** per-topic accuracy from attempts, streak of study days, time since last review. Show attempt counts next to every score and a short note that small samples are unreliable. No gamified badges.
- Charts are accessible (text summary or table alternative).

## F11 — Quality gate (run before calling the frontend done)

- **Accessibility:** axe in CI on every route; keyboard-only run-through of add source → ask → open citation → generate quiz → delete project; screen-reader labels on all icon buttons; focus returns correctly after dialogs close.
- **Performance:** virtualize long lists (chat messages, transcript, sheets, PDF pages); code-split the PDF viewer, mind map and KaTeX; Lighthouse performance ≥ 90 on Home; no layout shift when streaming.
- **Tests:** unit tests for the NDJSON parser, citation label formatter, progress reducer and timestamp-link builder (`https://www.youtube.com/watch?v=<id>&t=<seconds>s` with a validated ID and integer seconds); component tests for StageList, CitationChip, delete dialogs, composer modes; Playwright flows: (1) create project → add link (mock) → watch stages → ask → click citation → highlight appears; (2) duplicate source message; (3) stop generation keeps partial answer; (4) failed ingestion shows reason and retry works; (5) delete project with typed confirmation; (6) mobile viewport flow.
- **Security:** render all model/web/source text as untrusted (sanitize markdown/HTML, no `dangerouslySetInnerHTML` without a sanitizer, `rel="noopener noreferrer"` on external links); no secrets in `NEXT_PUBLIC_*`; CSP header.
- **Docs:** `docs/frontend.md` describing structure, state ownership, the streaming protocol, how to run with mocks, and how to add a new source type viewer.

---

## Working rules for you (the coding agent)
- One module at a time; stop and report after each: files changed, how to run, how to test, known gaps.
- Do not invent endpoints: if the backend lacks something, add it to a `docs/api-gaps.md` list and use a mock.
- Ask before deviating from the design plan or stack above.
</USER_REQUEST>
<ADDITIONAL_METADATA>
The current local time is: 2026-10-26T20:37:25+05:30.

The user's current state is as follows:
Active Document: c:\Users\vs715\OneDrive\Desktop\LearnOS\backend\tests\test_resource_intake.py (LANGUAGE_PYTHON)
Cursor is on line: 1
Other open documents:
- c:\Users\vs715\OneDrive\Desktop\LearnOS\backend\tests\test_resource_intake.py (LANGUAGE_PYTHON)
</ADDITIONAL_METADATA>