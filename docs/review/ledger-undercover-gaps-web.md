# Ledger: UnderCover front end and end-to-end tests (final build `origin/week3day5-end`)

Reviewer slice: the files `ledger-undercover-product.md` left unopened in `dashboard/` and
`e2e/`, plus `playwright.config.ts`, `eslint.config.js`, `tsconfig.json` and the
`package.json` scripts, re-read in full because the e2e wiring depends on them. Read with
`git archive origin/week3day5-end dashboard e2e ... | tar -x` into
`scratchpad/uc-web/`. Nothing was checked out, edited or run in the course repo. No
`community_contributions` folders fall in this slice.

Compared against Jana's `web/`. Read in full: `src/lib/api.ts`, `src/lib/copy.ts`,
`src/app/store.ts`, `src/App.tsx`, `src/main.tsx`, `src/ui/Loading.tsx`,
`features/me/Me.tsx`, `features/vocab/Flashcards.tsx`, `features/episode/Episode.tsx`,
`features/episode/checked.ts`, `features/exam/shared.tsx`, `package.json`,
`tsconfig.json` and `vite.config.js`. Read in part: `src/lib/types.ts` (lines 1-120), plus a
grep over every `.tsx` for `catch`, `aria-`, `role=` and `Loading`. Also read: Jana
`docs/BRAND.md`, `docs/CODE_STANDARDS.md` (Invariants),
`.claude/rules/frontend.md`, the root `package.json`, `lefthook.yml`, `conftest.py`,
`agent/stub.py`, `backend/agent_service.py` lines 40-130, `agent/models.py`
`load_dotenv`/`client_for`/`configured_remotes`, and the route list of `backend/web.py`.

## 1. Coverage

| | count | which |
|---|---|---|
| Files in slice | **128** | dashboard 104 (47 components, 10 pages, 14 test files at `src/` root plus `api.test.ts`, `auth.test.ts`, `format.test.ts`, `useLoad.test.tsx`, 7 test helpers, 20 app modules, `styles.css`, `index.html`, `vite.config.ts`, `public/favicon.svg`), e2e 20, root 4 (`playwright.config.ts`, `eslint.config.js`, `tsconfig.json`, `package.json`) |
| Read in full | **127** | Every file except `styles.css`. `favicon.svg` is 235 bytes of SVG text and was read. |
| Skimmed | **1** | `dashboard/src/styles.css` (2,374 lines). I read lines 1-120 (tokens, `light-dark()`, `:focus-visible`), 960-1000 (buttons and `aria-disabled`), 1295-1320 (dialog, `forced-colors`), 1615-1635 (`.visually-hidden`) and 2335-2374 (narrow layout, `prefers-reduced-motion`), and grepped for `focus-visible`, `reduced-motion`, `forced-colors`, `overflow-wrap`, `@media` and `data-theme`. The rest is component layout and adds no architectural lesson. |
| Skipped | **0** | The slice holds no binaries and no lockfiles. The root `package-lock.json` is outside it. |
| Overlap with the earlier ledger | 4 | `package.json`, `playwright.config.ts`, `eslint.config.js` and `e2e/stand_in.ts` were already read there. I re-read them because the e2e answer depends on them. The earlier ledger read 40 lines of `connection.ts` and 50 of `useLoad.ts`. Both are now read in full. |

## 2. Per-file table

Verdicts: ADOPT / ADAPT / HAVE / REJECT / INFO. Every file was opened unless marked otherwise.

### Root config

| path | what it teaches (one line) | verdict | why, for Jana |
|---|---|---|---|
| package.json | `check` = `concurrently -g "npm:check:*"` and then `npm run e2e`. `check:ts` = prettier --check, eslint, tsc, vitest with coverage. `prepare` installs lefthook and Chromium. `engines` pins Node with `.ts` type stripping. `typescript` is pinned **exactly** at 6.0.3 | ADAPT | Jana's `check:web` is `tsc && vite build`. Add `check:lint` (prettier + eslint), `check:unit` (vitest) and `e2e`, in that order. Jana is on `typescript ^7.0.2`. Check that typescript-eslint's type-aware rules run on TS 7 before copying (see learning 4). |
| playwright.config.ts | One `workers: 1` run with its own ports and its own SQLite file (`UNDERCOVER_DB: "e2e/undercover.db"`). A `webServer` array starts the seeded backend, four Node stand-ins and Vite. The env blanks every live setting (`DATABASE_URL: ""`, `MODEL_NAME: ""`, `*_RUNTIME: ""`, fake keys). A setup project signs in once and stores `storageState` | ADOPT (shape) | The template for Jana's e2e. Drop the sign-in project and the auth, agent, Copilot and judge stand-ins. Keep one model stand-in. Details in section 3, learning 1. |
| eslint.config.js | `js.recommended` + `tseslint.strictTypeChecked` + `stylisticTypeChecked` + `sonarjs.recommended`. `reportUnusedDisableDirectives: "error"`. complexity 15, max-depth 4, max-lines 500, max-lines-per-function 200, max-params 5. react-hooks, jsx-a11y and react-refresh on `dashboard/src`. vitest rules on tests, playwright rules on `e2e`, prettier last | ADOPT | Jana has no linter. Copy it nearly as is, with paths changed to `web/src` (learning 4 lists what it will flag in Jana today). |
| tsconfig.json | One strict root tsconfig covering `dashboard`, `e2e` and `playwright.config.ts`, with `types: ["node","vite/client"]` | ADAPT | Jana `web/tsconfig.json` is stricter (`noUncheckedIndexedAccess`, `noImplicitOverride`). Keep Jana's and add a root or `e2e/tsconfig.json` so the e2e files are type-checked too. |

### e2e/ (all 20 read)

| path | what it teaches | verdict | why, for Jana |
|---|---|---|---|
| e2e/servers.ts | Every test port and the test key are written once. Ports differ from `npm run dev` so tests never touch the dev servers | ADOPT | `e2e/servers.ts`: `BACKEND = 127.0.0.1:8421` and `MODEL_STAND_IN = 127.0.0.1:8423`, never 8420 or Ollama's 11434. |
| e2e/stand_in.ts | `reply(response, status, body, headers)`, the one JSON answer every stand-in shares | ADOPT | Copy verbatim. |
| e2e/paths.ts | Backend paths shared by tests and stand-ins | ADOPT (idea) | One `e2e/paths.ts` if a stand-in ever needs to call Jana back. |
| e2e/handlers.ts | Test users, test password and storage paths. `signedInAs` gets a bearer token through the auth stand-in | REJECT | Jana has one learner and no sign-in (brief non-goal). |
| e2e/sign_in.setup.ts | A setup project signs in through the real page once per user and saves `storageState`, so every spec starts signed in | REJECT (now) / INFO | No auth in Jana. The *pattern* (a setup project that brings the app to a known state once) could seed "day 1 finished" for specs that need it. |
| e2e/auth_stand_in.ts | A fake Supabase Auth: it makes an ES256 key pair at start, serves JWKS, signs JWTs, handles refresh tokens and CORS for one origin | REJECT | No auth. Instructive as "stand in for a third party at its HTTP contract, not with a mock". |
| e2e/judge_stand_in.ts | A fake judge endpoint giving the same grade and cost to every request | INFO / ADAPT (Stage 6) | When Jana has an LLM judge, its e2e uses a fixed-answer stand-in in the same way. |
| e2e/agent_stand_in.ts | A fake agent app. It accepts the payloads the backend sends, records them at `GET /api/started`, and `POST /api/stop` cleans up through the backend's own API | ADAPT | Jana's version is `e2e/model_stand_in.ts`: an OpenAI-compatible `/v1/chat/completions` that answers from a script, records every prompt at `GET /calls`, and resets at `POST /reset`. |
| e2e/copilot_stand_in.ts | A fake Copilot that plays scripted multi-step turns *through the real backend*, with the user's token and a 250 ms pause per step so the UI's working states are visible | ADAPT (one idea) | A delay knob on the model stand-in (`?delay=4000`) lets a spec assert that the episode shows "Thinking…" and keeps the learner's line on screen during an 4 s+ wait. That is Jana's latency-as-pedagogy rule as a test. |
| e2e/api.ts | One helper per backend operation the tests drive (`startClaim`, `decide`, `payClaim`, ...). `nextStarted` uses `expect.poll` until the stand-in has seen one more payload. It imports types from `dashboard/src/api` so tests and app share types | ADOPT | `e2e/api.ts` for Jana: `story`, `say`, `grade`, `stats` and `grammarNext` through the `request` fixture, typed with `web/src/lib/types.ts`. |
| e2e/starts.spec.ts | Clicking Start sends exactly one payload, as the stand-in records it. The button stays focusable (`aria-disabled="false"`). A second click is refused with a `role=alert` reason, and no second payload is sent | ADAPT | Jana: one tap of "Say it" sends exactly one `/api/story/say`. A double tap while busy sends nothing more. |
| e2e/pages.spec.ts | The queue lists every seeded row. A row opens its detail. Sign-out runs in its own browser context so the other specs stay signed in | ADAPT | Jana: the journey lists the seeded days, and a day opens its activity rack. Use its own context for anything that mutates shared state. |
| e2e/configuration.spec.ts | Nav link sets `aria-current="page"`. A version page shows its instructions. An old URL redirects | INFO | Jana has no URL routes (zustand `route`). See section 5. |
| e2e/settings.spec.ts | The confirm dialog lists the change. Escape cancels it. Saving persists across `page.reload()`. Appearance persists in localStorage and `toHaveCSS` checks the colour. A read-only user is told why | ADAPT | "Persists across reload" is the e2e shape of event sourcing: grade a card, reload, and the due count is lower. |
| e2e/send_back.spec.ts | A full human-in-the-loop round trip: the test plays the agent through the API, the page updates **without reload**, and the stand-in records the resume | INFO | Jana has no human-in-the-loop. |
| e2e/run.spec.ts | A dispatch panel followed live as the test records steps. Rows are asserted with `toHaveText([regex,...])`. Failing twice leaves the claim for a handler, and "Context used" lists the lookups | ADAPT (assertion style) | Ordered `toHaveText([...])` on transcript entries fits Jana's "German stays on screen": after three exchanges, all six lines are still there in order. |
| e2e/agent.spec.ts | Every step kind renders. Provenance is shown ("owned by ..., reviewed ..."). The backend refuses an over-limit payment (`askToPay` gives 403) *and* the UI shows the sign-off. A user without the right sees no button and a reason | ADOPT (two-sided check) | Assert server-side refusal through `request` **and** browser behaviour in the same spec. For Jana's invariant 5: the browser's JSON never holds `answer`, and `POST` of a wrong answer is graded wrong on the server. |
| e2e/scoreboard.spec.ts | An evaluation is played out through the API, and the scoreboard row is checked to the exact formatted number (`80%`, `$620.00`, `1.76`). Each row links to its claim copy | ADAPT (Stage 7) | If Jana ever shows eval results in the web app, test the exact numbers the same way. For now `evals/report.py` is the surface. |
| e2e/improvement.spec.ts | Approve and reject flows reach the agent. A user without the right sees no buttons | REJECT | The self-improver is not in Jana's stages. |
| e2e/copilot.spec.ts | Layout asserted with `boundingBox()` (sidebar beside main at 1280px and over it at 800px). Escape returns focus to the opener. A confirmation survives `page.reload()`. Cancel leaves state unchanged | ADAPT | `boundingBox` checks fit Jana's "German is the layout constraint": at 375×812, the card holding `Krankenversicherungskarte` is no wider than the viewport. Escape-returns-focus fits the WordCard. |

### dashboard/ infrastructure (all read)

| path | what it teaches | verdict | why, for Jana |
|---|---|---|---|
| dashboard/index.html | `lang="en"`, Google Fonts preconnect | INFO | Jana's `index.html` should keep `lang="en"` for the chrome and mark German material with `lang="de"` so screen readers switch voice. A cheap a11y gain. |
| dashboard/vite.config.ts | Proxy target from env (`UNDERCOVER_API`). `envDir` reads `.env` only in dev and prod modes, so checks never read it. Vitest is configured in the same file (jsdom, setupFiles, `coverage.thresholds.statements: 80`, `exclude: main.tsx`) | ADOPT | Jana `vite.config.js` hard-codes the proxy to 8420. Make it `process.env.JANA_API ?? ...`. Add the `test` block. Excluding `.env` from test modes matches AGENTS "never read .env". |
| dashboard/public/favicon.svg | SVG favicon | INFO | |
| dashboard/src/main.tsx | Applies the theme before first render. Throws if `#root` is missing. StrictMode + BrowserRouter | INFO | Jana's `main.tsx` also has an error boundary that prints the **stack trace** to the learner. Replace it with a calm `copy.status.failed` and a reload button, and log the stack. |
| dashboard/src/vite-env.d.ts | Types `import.meta.env` keys | INFO | Jana has no `VITE_` vars. |
| dashboard/src/App.tsx | Routes in one place. Signed-in routes are wrapped in `RequireHandler` and `PageFrame`. The 404 route says what to do | INFO | Jana routes through zustand. See section 5 on URL routes. |
| dashboard/src/paths.ts | Every route pattern once, with `generatePath` builders | INFO | Only if Jana adopts URL routes. |
| dashboard/src/connection.ts | **The one place that sends a request.** It adds auth and, on `!ok`, parses `detail` into an `ApiError(status, sentence)` | HAVE / ADAPT | Jana `web/src/lib/api.ts` `get`/`post` are the one place. But Jana's `ApiError` holds the raw body text, which no component ever shows. Parse FastAPI's `detail` the way `refusals.ts` does. |
| dashboard/src/refusals.ts | `reasonFor(detail)`: a string detail as is, a 422 list as `field: msg; ...`, anything else `"The request failed"` | ADOPT | Goes into Jana `web/src/lib/api.ts`, with the fallback string in `copy.status.failed`. |
| dashboard/src/api.ts | **Hand-written** types and one function per backend operation, named after its `operation_id`. Every path parameter goes through `encodeURIComponent`. Constants like `NOTE_LENGTH` mirror backend limits | HAVE | Jana `lib/api.ts` + `lib/types.ts` are the same (hand-written, one function per endpoint). UnderCover does **not** generate types from OpenAPI either: no `openapi-typescript`, and no test compares `api.ts` with `/openapi.json` (git grep). Jana's routes return `dict[str, Any]`, so its OpenAPI has no response schemas to generate from (see learning 10). |
| dashboard/src/auth.ts | The one module that talks to Supabase. It turns `invalid_credentials` into a plain sentence and renews a token within 20 minutes of expiry | REJECT | No auth. |
| dashboard/src/handler.ts | `HandlerContext`, `useHandler` throws outside the guard, `useSignedIn` | REJECT | No users. |
| dashboard/src/useLoad.ts | **Server-state hook.** It loads once, or polls `refreshMs` after each answer (never in parallel, never stacked), while `keepAsking(data)` says so. It stops on 404, keeps the last data on a transient error, keys the answer to the `load` identity so a new page never shows the last page's data, offers `reload()`, and `show(data)` displays a write's response at once and then re-reads | ADAPT | Jana fetches in ad-hoc `useEffect`s, with some `live` flags and some none (`App.tsx` day/codex effects have no cancellation, so a slow `day(2)` answer can overwrite `day(3)`). A ~60-line `web/src/lib/useLoad.ts` without polling fixes the race and gives every surface the same data/error/reload shape. |
| dashboard/src/useAction.ts | **Write hook.** One request at a time (`if (sending) return false`). It keeps the refusal's message and returns whether the action was done | ADOPT | `web/src/lib/useAction.ts`. Use it for `grade`, `speak`, `grammarAnswer` and `schreibenGrade`. Jana's `Flashcards.grade` does `api.grade(...).catch(() => {})`, which **silently drops an FSRS grade**. That loses spacing data, and the "due" number then lies. |
| dashboard/src/format.ts | Every number, date and label format in one module: `Intl` formatters, UTC dates "without shifting the day", 4-decimal model cost, `duration` | ADAPT | Jana formats inline (`toLocaleString()`, `Math.ceil(.../864e5)` in `Me.tsx`). A `web/src/lib/format.ts` (days-to-exam, stability days, percent) would be testable. Note the exam-date maths in `Me.tsx` uses local time against a `T09:00:00` string. |
| dashboard/src/measures.ts | The scoreboard's measures as a table of `{label, show}` | INFO | Eval UI. Not a learner surface. |
| dashboard/src/settingsFields.ts | Each setting as data (group, unit, limits, get/set). `valuesOf` leaves untouched fields **exactly** as stored, and `changesBetween` lists diffs for confirmation | INFO / ADAPT (idea) | "Saving never changes what the user didn't touch" is a good rule if Jana adds settings (exam date, daily minutes). |
| dashboard/src/sources.ts | `Source {file, system, owner, reviewed}`, provenance as a type | ADAPT | Jana's `Provenance` type is the same idea for German. If `context/grammar_rules.toml` gains `source`/`reviewed` (earlier ledger), the UI type should carry it. |
| dashboard/src/theme.ts | Light, dark or system, stored in localStorage and applied before first render | REJECT | Jana's brand is dark-ground only (BRAND.md). |
| dashboard/src/conversation.ts | Types for a turn with steps (cards), pause, confirmation and statuses. `stillWorking` drives polling | INFO | Jana's tutor is one call per turn. |
| dashboard/src/copilot.ts | All the sidebar's strings as constants. localStorage keyed per user. `outcomeOf(turn)` says "paid" **only** when the sign-off tool card is `done`, never from the model's words, and says "Not known" when it may have paid | ADOPT (principle) | Jana: "Correct", the stability days and the forecast show only from server results (`GrammarResult.correct`, `grade` response), never from model text. Jana mostly does this already. Make it a test (learning 7). |
| dashboard/src/styles.css (skimmed) | Tokens with `light-dark()`, a global `:focus-visible` outline, `[aria-disabled=true]` styled as disabled, `.visually-hidden`, `forced-colors` and `prefers-reduced-motion` blocks, `overflow-wrap: anywhere` on long text | HAVE / ADAPT | Jana has tokens, `:focus-visible` and two reduced-motion blocks. Missing: `.visually-hidden`, a `forced-colors` block, and `overflow-wrap` on German material (with `hyphens: auto` plus `lang="de"`, which hyphenates `Krankenversicherungskarte` rather than overflowing). |

### dashboard/src/components/ (all 47 read)

| path | what it teaches | verdict | why, for Jana |
|---|---|---|---|
| StateMessage.tsx | One component for loading (`role=status`), empty (with what to do next), 404 (`notFound` text), 4xx refusal (`role=alert`, no retry offered) and 5xx (`role=alert` + "Reload the page to try again.") | ADOPT | Replaces Jana's `ui/Loading.tsx` `Loading`/`Failed`. Today Jana shows `<Loading />` **forever** when a load fails: `useTeil` `.catch(() => {})`, `App.tsx` `setJourney(null)` on error, and `Me.tsx`. |
| FormError.tsx | Error beside the control that caused it, `role=alert` | ADOPT | Episode composer, grammar answer box, Schreiben submit. |
| ActionForm.tsx | A form for one action. The button uses `aria-disabled` (not `disabled`) so a keyboard user can retry after a refusal, and the error shows beneath | ADOPT | Jana's buttons use `disabled`, which drops focus. That matters for the keyboard-driven flashcard and episode flows. |
| ReasonForm.tsx | `label` + `textarea` + hint tied with `aria-describedby`. Nothing is sent until text is written. The text is owned by the caller so it outlasts the form | ADAPT | Schreiben and Sprechen inputs: keep the learner's text in a parent so a failed grade never loses it. |
| ConfirmDialog.tsx | Native `<dialog>` with `showModal()`, `aria-labelledby`, Escape mapped to `onCancel` | ADAPT | For "Start timed checkpoint" (irreversible timer) and nothing else. Jana should not confirm routine actions. |
| MessageBox.tsx | Enter sends, Shift+Enter adds a line, `isComposing` is respected. **A refused message stays in the box**, and focus returns to the box once it can take input, unless the user went elsewhere | ADOPT | Jana `Episode.send()` calls `setDraft("")` **before** `api.speak`. On failure the learner's typed German is gone, which breaks "no lost work". Clear only on success. Also add `!e.nativeEvent.isComposing` to the Enter handler (IME and dead-key input; low risk for German, but free). |
| PageFrame.tsx | Header, `main` and the sidebar landmark | INFO | Jana `Shell.tsx` has `nav aria-label="Main"`. Check it has a `main` landmark. |
| PageHeader.tsx | Title, an optional lead line, a status chip and the main action, as one shape | INFO | |
| Header.tsx | `nav aria-label="Main"`. The queue link is `aria-current="page"` on child pages too. A `role=group aria-label="Signed in"` region | HAVE (nav) | Jana's dock should set `aria-current` on the active item. |
| AccountMenu.tsx | A disclosure menu that closes on outside pointerdown, Escape (returning focus to the button) and focus leaving | ADAPT | Jana `WordCard` should close on Escape and return focus to the tapped word. |
| SignOutButton.tsx | Sign out of this browser only | REJECT | No auth. |
| RequireHandler.tsx | Route guard: undefined renders nothing, a visitor is redirected with `state.from`, an error offers sign-out | REJECT | No auth. |
| NotAllowed.tsx | Puts *why you can't*, with the limit and the person named, in place of a hidden button | ADAPT (copy rule) | Jana: a locked day or Grammar point says what unlocks it (`copy.journey.lockedHint`, `copy.grammar.needsFirst`). Already HAVE. Keep it the rule. |
| Brand.tsx, ClaimLink.tsx, ModelName.tsx, VersionLink.tsx, LineCounts.tsx, Approval.tsx, AgentsChoice.tsx | Tiny single-purpose presentational components | INFO | One shape per concept. Jana `GermanText`/`WordCard` play this role. |
| Chips.tsx | One chip per status type, with label maps from `format.ts` and a CSS class per value | INFO | Jana's gender colours are reserved. Do not reuse that palette for status chips. |
| ContextUsed.tsx | Groups every lookup by the file it came from, de-duplicated, plus a "Found nothing" group | ADAPT (Q5) | The UI form of retrieval debugging. If Jana adds retrieval (Phase 2-4), a dev view per correction listing which rules or chunks were used and which found nothing. |
| StepList.tsx | The agent trace, oldest first, so new steps append and nothing moves. Each step kind has an icon and a label. Long results are folded in `<details>` | ADAPT | Jana's transcript already appends. "Nothing moves as it grows" is the same rule as "German stays on screen". |
| StepCard.tsx | Tool card: working with elapsed seconds, done with time, refused or failed. A disclosure shows asked and came-back JSON, pretty-printed | INFO / ADAPT (Q7) | Elapsed seconds on a working step is honest latency. If Jana's reply takes over 2 s, show elapsed time rather than a bare spinner. |
| DecisionDetails.tsx | Full record: decision, calculation table (`caption`, `tfoot` `th scope=row`), section, reason, who/when, manual version | INFO | Good table semantics. |
| DecisionPanel.tsx | Plain-language status sentence per state ("Back in the queue after a failed attempt.") | ADAPT (copy) | Jana states should each have one sentence in `copy.ts` that says what happens next. |
| SendBackForm.tsx, SignOffForm.tsx | Human-in-the-loop forms using `aria-expanded` + `aria-controls` | INFO | |
| SentBackDecisions.tsx | Audit trail of what a human overrode | INFO | Jana has `/api/override` (learner overrides a grade). Showing overrides in "Me" would be honest progress. Low priority. |
| PolicyPanels.tsx | Each panel loads its own data with its own `useLoad` and its own StateMessage, so one failure doesn't blank the page | ADOPT | Jana's `Me.tsx` blocks on `stats` and ignores `health` failure. Give each panel its own load state. |
| DispatchPanel.tsx | Panel with its own polling, action form, empty, stopped and finished states, and a summary list | INFO | |
| DiffView.tsx | Diff with `<ins>`/`<del>` and signs, not colour alone | ADAPT | Jana's correction display ("You typed" vs "Corrected") should mark changes with `<ins>`/`<del>` so they aren't conveyed by colour only. |
| Markdown.tsx | react-markdown + GFM. Claim IDs are linked by an mdast transform. Own paths stay in the app and other links open with `rel=noreferrer` | REJECT (for German) | Never render model markdown as learner material. Jana shows only validated German as plain text. |
| ProposalPanel.tsx | Approve opens a confirm dialog and Reject asks for a reason. Both are bound to the proposal id shown, so a review never lands on another proposal, and `key={proposal_id}` resets state | ADOPT (principle) | Bind every answer to the id shown: a grade goes to `card.item_id` and an answer to `exercise_id`. Jana does this. Add `key={id}` resets on exercise components so state never carries over. |
| RoundPanel.tsx, RoundProgress.tsx, Rounds.tsx, Recipes.tsx, VersionChanges.tsx, HeldOutAccuracy.tsx, Judging.tsx | Improver UI. `RoundProgress` is an `ol` with `aria-current="step"` | REJECT (feature) / INFO (`aria-current=step`) | Not in Jana's stages. `aria-current=step` fits the episode's turn progress bar. |
| VersionChart.tsx | Hand-drawn SVG chart (no library) with `role=img` and a **generated `aria-label` sentence** listing every point. The axis starts one step below the lowest value so close scores separate | ADOPT | For Jana's "still holding on exam day" forecast or a stability chart in `Me`, no chart library is needed, and the sentence is the accessible version. |
| Copilot.tsx | Sidebar. Polls the conversation only while a turn works (`stillWorking`). **One visually-hidden `role=status` announces the latest turn's state once**, not every card. `useEffectEvent` for the Escape handler. Open/closed state per user in localStorage. Focus moves to the sidebar or tab on toggle | ADOPT (a11y pattern) | Jana's episode: one hidden status line ("Thinking…", "Their reply is ready") instead of `aria-live` on the transcript. |
| CopilotTurn.tsx | Message, cards before and after a pause, confirmation, answer with small print (model calls, cost, seconds), failed or stopped lines | INFO | |
| CopilotConversations.tsx, CopilotGreeting.tsx | History list. Greeting by first name with suggested questions | REJECT | Agent-as-operator chat is not Jana's tutor. A greeting with suggestions is decoration by intent's test. |
| ConfirmationCard.tsx | The card is built **from the app's records** (claim, customer, amount, reason) and shows the outcome as `role=status` | ADOPT (principle) | Same as learning 7. |

### dashboard/src/pages/ (all 10 read)

| path | what it teaches | verdict | why, for Jana |
|---|---|---|---|
| SignInPage.tsx | `ActionForm` with `autoComplete` attrs and a redirect back to `from` | REJECT | No auth. |
| QueuePage.tsx | Tiles as `role=group aria-label="Waiting: 1"` so counts are read with their label. Table plus polling | ADAPT | Jana's `Me` stat boxes should be groups with a label like "Due right now: 12". |
| ClaimPage.tsx | Two columns that only grow at the end ("neither moves anything as the page refreshes"). Separate loads for the claim and its steps | INFO | Same principle as Jana's transcript. |
| ScoreboardPage.tsx, EvaluationPage.tsx | Eval UI: measures table, each scored item links to its full trace page | ADAPT (Stage 7, Q4) | Jana's eval report (`evals/report.py`) should link each miss to its full record (prompt hash, output, which check failed). In Markdown, not the web app. |
| ImprovementPage.tsx | A refusal is kept on screen until the thing it refers to changes (`stillAbout`) | INFO | |
| RecipePage.tsx, VersionPage.tsx, ConfigurationPage.tsx | Versioned instructions with a diff to the previous version, the model and effort shown per version, and held-out scores per version | ADAPT (Phase 1 check) | The argument against a topbar model toggle: model plus instructions are a version with scores. Jana: show the instruction hash and model with each eval baseline. |
| SettingsPage.tsx | **"Loaded once, so a refresh never overwrites what a handler is typing."** A save confirms by listing each change. A read-only view says why. A models-allowed table with prices | ADOPT (rule) / ADAPT (models table) | The no-overwrite rule applies to any Jana form backed by polled data. A models-allowed table with prices fits Stage 7's local-vs-API report. |

### dashboard/src tests and helpers (all read)

| path | what it teaches | verdict | why, for Jana |
|---|---|---|---|
| setupTests.ts | Swaps `./auth` for `./fakeAuth` globally. Clears localStorage per test. Polyfills `showModal`/`close`/`scrollIntoView` for jsdom | ADOPT | `web/src/setupTests.ts`: polyfill `speechSynthesis` (Jana's `lib/speech.ts`) and `matchMedia`, and clear zustand state per test. |
| testing.tsx | **`stubApi(routes)`**: `fetch` stubbed by a `"METHOD /path" → JSON or Refusal(status, detail)` table, 404 for anything else. `sent(fetchMock, route)` lists request bodies. `renderAt(path)` renders the whole App. `wholeText` matches text split across elements. `panel(heading)` scopes to a region | ADOPT | The core of Jana's unit tests. `renderAt(route)` becomes `useApp.setState({route}); render(<App />)`. No MSW needed. |
| fakeAuth.ts | In-memory auth with `vi.fn` hooks | REJECT | No auth. |
| fixtures.ts, claimTesting.ts, copilotTesting.ts, improvementTesting.ts | Typed fixtures and `show...()` helpers per surface, in their own modules, never inside test files | ADOPT (structure) | `web/src/testing/story.ts`, `.../flashcards.ts` with typed `Story`, `Flashcard` and `GrammarTask` fixtures, including an unvalidated turn and a 25-letter German compound. |
| api.test.ts | The client reads JSON, raises the backend's reason, falls back on non-text detail and non-JSON 500, and sends the token | ADOPT | `web/src/lib/api.test.ts` for `reasonFor` and the error shapes. |
| auth.test.ts | `vi.hoisted` + `vi.mock` of supabase-js and `vi.unmock` of the global fake | INFO | Pattern for testing the one real module behind a global mock. |
| format.test.ts | Format functions incl. "dates without shifting the day" | ADOPT | Test Jana's days-to-exam maths. |
| useLoad.test.tsx | Fake timers prove no stacking when the backend is slower than the refresh, keep data on error, stop on 404, discard a stale answer after reload, stop on unmount, and start afresh for a new load | ADOPT | Same tests for Jana's `useLoad` (stale-answer and unmount cases are the race in `App.tsx`). |
| App.test.tsx | Queue counts by label. 500 shows `role=alert` + "Reload the page to try again." A 404 claim says so and **stops asking** (`sent(...).toHaveLength(1)` after 5 s). Unknown page | ADOPT | Jana: every surface's failed state, tested. |
| Pages.test.tsx | **Cross-page invariant tests**: `it.each(PAGES)` checks every page has an `h1` in `.page-header`, no "Loading..." remains, and every numeric column is right-aligned (computed from cell text). `it.each(EMPTY_STATES)` checks every empty state says what to do | ADOPT (strongest idea in the slice) | Jana `web/src/surfaces.test.tsx`: for every route, no `Loading…` remains after data. Every element showing a `StoryTurn` with `validated=false` carries `copy.provenance.unvalidated`. No German text node is inside an element with `text-overflow: ellipsis`. Every failed load shows `copy.status.failed` and a retry. BRAND.md's rules become checks. |
| ClaimWork.test.tsx | Every state sentence. The trace updates on the refresh tick (fake timers, then the route table is changed mid-test). Sign-off and refusal paths. Provenance text | ADAPT | Jana `Episode.test.tsx`: change the stub's `/api/story/reply` mid-test, assert the "Tap to hear their reply" gate, and assert an unchecked turn is labelled and `say()` is not called for it. |
| SendBack.test.tsx | Required textarea with `maxlength`. Submit is `aria-disabled` until written. Whitespace trimmed before sending (`sent(...)` equals `{note}` trimmed). Refusal shown | ADAPT | Jana's Schreiben submit: trim, send once, refusal shown, text kept. |
| DispatchPanel.test.tsx | `it.each([[409,..],[503,..]])` refusals shown, **then the button works again** (two sends recorded) | ADOPT | Jana: after a failed `speak`, "Say it" works again with the same draft. |
| Settings.test.tsx | Units tied with `aria-describedby`. Confirm lists changes. Cancel sends nothing. A 422 list becomes a sentence. Untouched values are never re-rounded | INFO | |
| SignIn.test.tsx | Redirect-back, refusal shown, button `aria-disabled` until filled, 403 offers sign-out | REJECT | No auth. |
| Header.test.tsx | Menu closes on Escape (focus back to avatar), outside pointerdown and blur to outside. Header shows while the user loads | ADAPT | WordCard Escape and focus return. |
| ConfirmDialog.test.tsx | `showModal` called. Escape fires `cancel`. Closed renders no dialog role | ADAPT | If Jana adds a confirm. |
| Configuration.test.tsx | Diff lines tested by tag (`DEL`/`INS`/`SPAN`), read-only means no textbox in `main` | ADAPT | Correction diff tags in Jana. |
| Scoreboard.test.tsx, Improvement.test.tsx | Eval and improver UI to the exact formatted value. `aria-label` of the SVG chart asserted as a sentence | INFO / ADAPT (chart a11y test) | |
| Copilot.test.tsx | Polls once a second only while working (fake timers count reads) and stops when collapsed. **"keeps a refused message in the box"**. "tells a screen reader where the latest turn stands, once" (exactly one `status`, no `aria-live` on the list). Escape collapses only in overlay | ADOPT (two tests) | Jana Episode: the refused draft is kept, and exactly one status region. |
| CopilotCards.test.tsx | A table of 12 turn shapes to outcomes: "paid" only from the tool card's `done`, "Not known" when it may have paid | ADOPT (style) | A table-driven test of every `StoryTurn` provenance × validated combination to label and spoken-or-not, run over `isUnchecked`. |

## 3. Top learnings (ranked by value to Jana)

1. **Playwright e2e on the real backend, with an HTTP stand-in for the model at its network contract.**
   UnderCover starts its own seeded backend on its own port and SQLite file. Every external service is a small Node server (`node e2e/x_stand_in.ts`, Node runs `.ts` directly) reached through the same env var the app uses in production. Every live setting is blanked in `webServer.env` so a developer's shell can't leak in, and specs assert both the page and what the stand-in received.
   From: `playwright.config.ts` (`webServer` array, `workers: 1`, env blanks), `e2e/servers.ts`, `e2e/stand_in.ts` (`reply`), `e2e/agent_stand_in.ts` (`/api/started`, `/api/stop`), `e2e/api.ts` (`nextStarted` with `expect.poll`), `e2e/agent.spec.ts` (server-side 403 asserted next to the UI).
   **What to copy into Jana, exactly:**
   - `playwright.config.ts` at the repo root: `testDir: "e2e"`, `outputDir: "e2e/test-results"`, `reporter: "list"`, `workers: 1`, `use.baseURL: "http://127.0.0.1:8421/app/"`, no projects (no sign-in).
   - `webServer[0]`: `uv run -m backend.seed_e2e && uv run uvicorn backend.web:app --port 8421`, `url: .../api/health`, env `JANA_DB: "e2e/jana.db"`, `JANA_CORPUS: "e2e/corpus"` (empty), `OLLAMA_URL: "http://127.0.0.1:8423"`, `DEEPSEEK_API_KEY: ""`, `OPENROUTER_API_KEY: ""`, `ANTHROPIC_API_KEY: ""`. The blanks hold: `agent/models.py:289` `load_dotenv` uses `os.environ.setdefault`, so `.env` cannot overwrite an empty value, and `configured_remotes()` treats `""` as unset. Jana's FastAPI serves the built app at `/app/`, so no Vite server is needed if `check:web` (which builds) runs first. That way e2e tests the bundle that ships.
   - `webServer[1]`: `node e2e/model_stand_in.ts`, `url: .../api/tags`. It answers `POST /v1/chat/completions` from a script queue (`POST /script` pushes replies, `POST /reset` clears), records each request body at `GET /calls`, returns `/api/tags` for `ollama_up()`, and takes an optional delay. Its replies are JSON matching Jana's task schemas, including one with an out-of-syllabus word so `lexicon.check` rejects it.
   - `backend/seed_e2e.py`: a fresh DB with a **hand-written** ~50-word lexicon (not the Wortliste, which must never be committed), day 1 of the story, and a few grammar points. `backend/tests/test_retention.py` `seeded()` and `test_invariants.py` `seed_items` show the shape.
   - `e2e/stand_in.ts` verbatim. `e2e/servers.ts` with the two ports. `e2e/api.ts` with helpers over `request`, typed from `web/src/lib/types.ts`.
   - Five specs: **episode** (type a line, the stand-in answers, the line appears, the reply is held behind "Tap to hear their reply", all lines are still on screen after three exchanges). **answers** (`page.on("response")` collects every JSON body through a grammar drill, a session question and a real dictation, and asserts none holds the answer before submission: invariant 5 in the browser). **unchecked** (a stand-in reply that fails `lexicon.check` is shown labelled `copy.provenance.unvalidated` and never spoken; stub `speechSynthesis.speak` via `page.addInitScript` and assert it was not called with that text: invariant 4 in the browser). **flashcards** (grade with keys 1-4, `page.reload()`, the due count is lower, so the event log persisted). **failure** (the stand-in returns 500: the failed message shows, the typed draft is still in the box, a retry sends once).
   - Scripts: `"e2e": "playwright test"`, appended to `npm run check` after `check:web`. `prepare` adds `playwright install chromium`. That is a download, so Mahi runs it.
   Serves invariants 4 and 5, "absence of friction", and Stage 8's regression gate. Cost: ~350 lines TS, a ~80-line seed script and a Chromium download. The e2e run adds perhaps 20-40 s (UnderCover gives no number).

2. **One vocabulary for server state: loading, empty, not found, refused, failed, retry.**
   `useLoad` (data, error, reload, show), `StateMessage` (role=status vs role=alert, a 4xx is not offered a retry, a 5xx says "Reload the page to try again."), `useAction` (one request at a time, keeps the reason), `FormError`, `reasonFor`.
   From: `dashboard/src/useLoad.ts`, `useAction.ts`, `refusals.ts`, `components/StateMessage.tsx`, `FormError.tsx`, `useLoad.test.tsx`, `App.test.tsx`.
   Jana today has 8 silent `.catch(() => {})` or `.catch(() => setX(null))` sites (`App.tsx` ×3, `Me.tsx` ×2, `Shell.tsx` ×2, `exam/shared.tsx` `useTeil`). Several leave `<Loading />` spinning forever on a failed load. `Flashcards.grade` swallows a failed `api.grade`, which **loses an FSRS review**. That weakens spacing and makes "due" dishonest. Goes to `web/src/lib/useLoad.ts`, `useAction.ts`, `ui/StateMessage.tsx`, with strings in `copy.status`. Serves spacing (no lost grades), honest progress and absence of friction. Cost: ~150 lines, small.

3. **Never lose the learner's work.**
   A refused message stays in the box (`MessageBox.send` clears only `if (sent)`, tested in `Copilot.test.tsx` "keeps a refused message in the box"). Settings load once so a refresh never overwrites typing (`SettingsPage`). Reason text is owned by the caller so it outlasts the form (`ReasonForm`).
   Jana `features/episode/Episode.tsx` `send()` runs `setDraft("")` before `await api.speak(...)`, so a failed call deletes the learner's typed German, which was the retrieval attempt itself. Fix: clear on success only, and add the test. Serves retrieval and desirable difficulty (the effort is not thrown away) and "no lost work". Cost: trivial.

4. **ESLint on the web app, with the course's config.**
   From: `eslint.config.js`, `package.json` `check:ts` (prettier --check, eslint, tsc, vitest --coverage).
   Copy into Jana: devDeps `eslint`, `@eslint/js`, `typescript-eslint`, `eslint-plugin-react-hooks`, `eslint-plugin-jsx-a11y-x` (or the original `eslint-plugin-jsx-a11y`), `eslint-plugin-react-refresh`, `eslint-plugin-sonarjs`, `eslint-config-prettier`, `globals`, `prettier`, and later `@vitest/eslint-plugin` and `eslint-plugin-playwright`. Copy the config with `dashboard/src` changed to `web/src`, keeping complexity 15, max-depth 4, max-lines 500, max-lines-per-function 200, max-params 5 (Jana CODE_STANDARDS rule 12 on the TS side) and `reportUnusedDisableDirectives: "error"`. Set `"@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }]`. UnderCover writes `String(n)` everywhere to satisfy the default, but Jana's `copy.ts` interpolates numbers in ~30 places and that is fine.
   What it will flag in Jana on day one:
   - `sonarjs/no-all-duplicated-branches` on `Episode.tsx` `failed ? copy.status.failed : pending ? copy.episode.hint : copy.episode.hint`.
   - jsx-a11y on `Flashcards.tsx`: a `div role="button" tabIndex={0}` that contains a `<button>` (nested interactive), and the "▶" speak button with no accessible name.
   - `no-static-element-interactions` / `click-events-have-key-events` on the composer `div onClick={e => e.stopPropagation()}`.
   - `react-refresh/only-export-components` on `exam/shared.tsx`, which exports components and `useTeil`/`bodyOf` together.
   **Check first (not verified):** Jana pins `typescript ^7.0.2`, while UnderCover pins `typescript` exactly at `6.0.3`. typescript-eslint's type-aware rules use the TypeScript JS API. If they do not run on TS 7, use a non-type-checked config or a TS 6 devDependency for linting only. Serves friction removal (catches bugs before the learner does) and Stage 8. Cost: one config, one reformat commit, perhaps a day of fixes.

5. **Unit tests for the UI: vitest + Testing Library + a route-table fetch stub, at 80%.**
   From: `dashboard/vite.config.ts` `test` block (`jsdom`, `setupFiles`, `coverage.thresholds.statements: 80`, `exclude: main.tsx`), `setupTests.ts`, `testing.tsx` (`stubApi`, `Refusal`, `sent`, `renderAt`, `wholeText`, `panel`), per-surface fixture modules.
   Queries go by role and accessible name (`getByRole("button", { name })`, `findByRole("alert")`), so every test is also an accessibility test.
   Jana: `web/src/testing.tsx` with `stubApi` and `renderAt(route)` setting `useApp`. Polyfill `speechSynthesis` and `matchMedia`. Exclude `features/episode/Stage3D.tsx`, `Episode3D.tsx`, `rig/**` and `stage/**` from coverage, or mock `@react-three/fiber`, because jsdom has no WebGL. Serves Stage 8. Cost: moderate (~1-2 days to reach 80%).

6. **Cross-surface invariant tests turn the brand rules into checks.**
   `Pages.test.tsx` runs `it.each(PAGES)` over every route: an `h1` exists, no "Loading..." remains, every numeric column is right-aligned (computed from cell text), and every empty state says what to do next.
   Jana `web/src/surfaces.test.tsx` over every route:
   - after data loads, no `Loading…` remains;
   - every `StoryTurn` with `validated: false` (not template) renders `copy.provenance.unvalidated`;
   - no German material sits in an element styled `text-overflow: ellipsis`;
   - every surface's failed load shows `copy.status.failed` with a retry.
   This is how CODE_STANDARDS rule 18 ("a test that holds an invariant over one that pins an output") applies on the web side. Serves "never show unvalidated German" and BRAND's "never truncate German". Cost: small once learning 5 exists.

7. **What the user acts on is shown from records, never from model text.**
   `ConfirmationCard` is filled from the app's records. `copilot.ts` `outcomeOf` says "Signed off and paid" only when the sign-off tool card is `done`, and "Not known" when it may have paid. `CopilotCards.test.tsx` tables 12 cases.
   Jana: "Correct", stability days, due counts and the exam-day forecast come only from `grader`/`fsrs` responses. Add a table-driven test over `isUnchecked` × provenance × validated, saying spoken or not and labelled or not. Serves honest progress and invariant 4. Cost: small.

8. **Accessibility patterns worth copying.**
   - `aria-disabled` instead of `disabled` so focus survives a refusal (`ActionForm`, `ReasonForm`, styled in CSS).
   - One visually-hidden `role=status` announcing progress once, with no `aria-live` on the growing list (`Copilot.tsx`, tested).
   - `role=alert` for errors beside their control.
   - A native `<dialog>` via `showModal()`.
   - Escape closes a disclosure and returns focus to its opener (`AccountMenu`, `Copilot`).
   - An SVG chart with `role=img` and a generated sentence as `aria-label` (`VersionChart.describe`).
   - Stat tiles as `role=group aria-label="Waiting: 1"`.
   - `forced-colors` and `prefers-reduced-motion` blocks.
   For Jana add `lang="de"` on German material so screen readers switch voice, and `hyphens: auto` for long compounds. Serves friction removal. Cost: small, done surface by surface.

9. **Polling that never stacks, and answers keyed to the request.**
   `useLoad` waits for each answer before scheduling the next, stops on 404, keeps data on a transient error, and drops an answer whose `load` is no longer current. `useLoad.test.tsx` proves each with fake timers.
   Jana has no polling need today, except perhaps a long bank-prefetch job. The keyed-answer part fixes a real race: `App.tsx`'s `day` effect has no cancellation, so a slow `api.day(2)` can land after `api.day(3)`. Cost: included in learning 2.

10. **Typed client: hand-written in both. Response models are the missing link.**
    UnderCover's `dashboard/src/api.ts` is hand-written, one function per operation named after its `operation_id`, with `encodeURIComponent` on every path segment. No type generation, and no test ties it to `/openapi.json` (git grep finds none). Jana is the same shape in `lib/api.ts` + `lib/types.ts`. But Jana's routes return `dict[str, Any]` (`backend/web.py`), so the OpenAPI document carries no response schemas, and `public(q)` strips `answer` by hand.
    Recommendation: add Pydantic response models to `backend/web.py`, starting with the question and drill routes. A model without an `answer` field makes invariant 5 a type, and the same models feed the Stage 4 MCP tool schemas. Only then consider `openapi-typescript` into `web/src/lib/api.generated.ts`, with a check that the file is current. Cost: moderate. It does not block e2e.

11. **The model is part of a versioned, evaluated configuration, shown with its price.**
    `ConfigurationPage`/`VersionPage`/`VersionChanges` show model + effort per version with a diff to the previous one. `SettingsPage` `ModelsAllowed` lists allowed models with prices from `data/models.json`. A model change reaches production only as an approved proposal that is then evaluated. The dashboard has no free model toggle.
    Jana: record model name + instruction hash with each eval baseline, and show the active model read-only in `Me` (Jana already shows health there). See the Phase 1 check below. Serves Stage 7. Cost: small.

12. **Trace and context-used views for error analysis.**
    Every scored eval item links to its full trace page (`EvaluationPage` → `ClaimPage` with `StepList` + `ContextUsed`). Lookups are grouped by source with a "Found nothing" group, which separates retrieval misses from generation misses.
    Jana: `evals/report.py` should link each miss to its full record (input, output, which check failed, instruction hash). If retrieval is ever added, log and show what each call was given. Serves Stage 1 and 6 error analysis. Cost: small.

## 4. Checks on `docs/PLAN_PRODUCTION_ARCHITECTURE.md`

The plan cites **no file in this slice** (no `dashboard/`, `e2e/`, `playwright.config.ts` or `eslint.config.js`; grep of the plan). So there are no CONFIRMED/WRONG verdicts on citations here. The slice argues on these plan items:

| Plan item | What this slice says |
|---|---|
| Phase 1: "React topbar ... switches modes in one click" (`Shell.tsx`, plan line 155) | **Against the one-click switch.** UnderCover's UI never lets a user change the model directly. The model and effort are fields of a versioned configuration (`VersionChanges`, `VersionPage`), changed only through a proposal, a diff, a human approval and then evaluation, with allowed models and prices listed read-only (`SettingsPage` `ModelsAllowed`). The plan's "provenance shown on every generated turn" agrees with Jana's existing `Provenance` badge and is right. |
| Phase 6: `X-API-Key` on protected routes for the web app | **Against, from the browser side.** The dashboard never holds a static key. `connection.ts` sends only the signed-in user's `Authorization: Bearer` token (`auth.ts` `accessToken`), and `api.test.ts` checks that no token is sent when signed out. The agent key lives only in the agent and in e2e helpers (`e2e/servers.ts` `AGENT_KEY_HEADERS`). This confirms the earlier ledger's caveat: a key in Jana's React bundle protects nothing. |
| Phase 6: "response streaming ready" | **Neutral.** The dashboard does not stream. It polls once a second while a turn works (`copilot.ts` `ASK_EVERY_MS`) and shows per-step cards with elapsed seconds. For Jana's single-call tutor reply, streaming is still the better fit for perceived latency. The slice only shows a workable alternative for multi-step work. |
| Phase 2-4: retrieval | `ContextUsed.tsx` is the UI that retrieval would need for debugging. Build it only if retrieval is built. |
| Phase 5: MCP | No bearing. |
| All phases: checks | The plan has no web-side test or lint step. If phases add UI (topbar badge, model mode), this slice says they should land with vitest + an e2e spec, which Jana does not yet have. |

## 5. Conflicts with Jana's recorded decisions or the brief's non-goals

- **Accounts, roles and sign-in** (`auth.ts`, `handler.ts`, `RequireHandler`, `SignInPage`, `NotAllowed`, `e2e/auth_stand_in.ts`, `sign_in.setup.ts`, the Dana/Marcus specs): the brief rules out multi-user. Skip all of it, which also makes Jana's e2e simpler than UnderCover's.
- **Rendering model Markdown** (`Markdown.tsx`): conflicts with "never show unvalidated German" unless the rendered text is validated. Jana should keep plain-text rendering of checked German.
- **Light and dark themes** (`theme.ts`, `light-dark()` tokens): Jana's BRAND.md is dark-ground only.
- **Chat greeting and suggested questions** (`CopilotGreeting`): decoration by intent's day-60 test, and "the app decides what to study".
- **Polling every 2 s everywhere** (`REFRESH_MS`): multi-user dashboards need it. One learner on one tab does not.
- **URL routing** (`react-router`, `paths.ts`): not a conflict, but a choice Jana has not recorded. Jana routes in zustand, so a browser reload drops the learner back to the journey. That is minor "confusing state" friction by intent. A hash route synced from `store.ts` would fix it and let e2e use `page.goto`. Worth a line in DECISIONS either way.
- **Copy rules:** UnderCover inlines most strings in components (shared ones as constants in `copilot.ts`/`format.ts`). Jana's single `copy.ts` is stronger and should stay. Copy UnderCover's *content* rules into BRAND.md "Words":
  - every empty state says what to do next ("No evaluations yet. Start one above ...");
  - every refusal names who can and why ("Only a handler who can ... Marcus Oyelaran can't.");
  - every error says what to do ("Reload the page to try again.").
  Jana's `copy.status.failed` ("That did not load.") gives no next step on its own.
- **TypeScript version:** UnderCover pins TS 6.0.3 exactly while Jana runs TS 7. This is not a decision conflict, but it is a tooling risk for typed ESLint (learning 4).

## 6. Engineering judgement

- **Q1 Model choice.** The UI treats the model as part of a versioned configuration: it is shown per version and per eval run, a change is a reviewed diff, and allowed models are listed with prices. All tests (vitest and e2e) run on fixed stand-ins, including a fixed judge answer, so UI tests never depend on a model. For Jana: no topbar toggle that bypasses the eval gate. Show the model with each baseline, and keep every UI and e2e test on the model stand-in.
- **Q2 RAG vs fine-tuning.** Nothing in this slice.
- **Q3 Long context vs RAG.** Only a hint: `VersionPage` tells the reader the instructions are "followed by the policy wording and the claims manual", so the long-context choice is visible in the UI. Nothing measured here.
- **Q4 Free-form testing.** The eval UI puts the code check ("Right/Miss", mistake cost) beside the judge's grade and its two yes/no checks (thresholded at 0.5 in `Judging.Check`). It links every scored item to its full trace for error analysis. There is no human-agreement view. For Jana: link each eval miss to its full record in `evals/report.py`, and keep the code check primary.
- **Q5 RAG debugging.** `ContextUsed.tsx` groups lookups by source and lists what "Found nothing", which separates a retrieval miss from a generation miss at a glance. The e2e checks it (`run.spec.ts`, `agent.spec.ts`). For Jana: if retrieval is added, build this view before retrieval metrics.
- **Q6 Skills vs sub-agents.** Nothing in this slice. The UI keeps the Copilot's conversation separate from the claim agent's trace.
- **Q7 Latency.** No streaming. Perceived latency is handled with per-step cards showing elapsed seconds, a working indicator only when no step is visibly working, one screen-reader status, `show(data)` rendering a write's response at once before re-reading, and polling that never stacks on a slow backend (`useLoad.test.tsx` "shows a slow answer, and asks again only once it has one"). For Jana: stream the tutor's single reply. Keep the speak/reply two-call split. Never clear the learner's line while waiting. Add a model stand-in delay to e2e so the waiting UI is tested.
- **Q8 Single vs multi-agent.** Nothing in this slice beyond the UI treating each agent's records separately.
- **Q9 Security.**
  - Least privilege is enforced on the server and asserted on both sides: `agent.spec.ts` checks the API refuses (403) *and* the UI hides the button and says why.
  - The browser holds only the user's own token, never the agent key.
  - Consequential outcomes are rendered from records, not model text (`outcomeOf`).
  - Model Markdown links are confined: the app's own paths stay in the SPA, and others open with `rel=noreferrer`.
  - e2e blanks every live credential.
  For Jana: an e2e spec that proves invariant 5 at the network layer (no `answer` in any browser-bound JSON before submission), and the env blanks above so e2e can never reach DeepSeek, OpenRouter or Anthropic.
