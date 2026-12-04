/**
 * Every interface string in the app, in English.
 *
 * The rule this file exists to enforce: **the chrome speaks the language the
 * learner already has; German appears only as material.** A beginner cannot
 * navigate an app labelled in the language they came here to learn, and the old
 * UI had it backwards — `Vokabeln`, `Fällig`, `Sagen`, `Die Geschichte` were all
 * navigation rather than content.
 *
 * Keeping the strings in one file makes that rule checkable by review instead of
 * by memory, and is where a second interface language would plug in later.
 *
 * The one deliberate exception is the four exam modules. Those German names are
 * printed on the actual Goethe certificate and on the paper the candidate will
 * sit, so recognising them is part of the syllabus. English leads, German
 * follows in parentheses — teaching, not decoration.
 *
 * Everywhere else, a German line and its English meaning stack: German first,
 * English underneath. The episode is how today's mission moves. The other
 * activities are how today's words get practiced.
 */

export const copy = {
  app: {
    name: "Jana",
    tagline: "India → Berlin",
  },

  nav: {
    journey: "Journey",
    codex: "Codex",
    exam: "Exam",
    me: "Me",
  },

  journey: {
    act: (n: number, name: string) => `Act ${roman(n)} · ${name}`,
    dayOf: (day: number, total: number) => `Day ${day} of ${total}`,
    wordsToGo: (n: number) => `${n.toLocaleString()} words to B1`,
    day: (n: number) => `Day ${n}`,
    checkpoint: "Checkpoint",
    locked: "Ahead",
    start: "Advance the mission",
    resume: "Continue the mission",
    replay: "Replay the mission",
    lockedHint: (n: number) => `Opens after day ${n - 1}`,
    mission: "Today's mission:",
    /** One line on the map: what a day is for. */
    lead: "Speak today's mission, then practice the words it taught.",
    checkpointHint: "Exam format, real timing",
    reviewStory: "Review the story",
  },

  activities: {
    now: "Now",
    fromDay: (n: number) => `Words from day ${n}`,
    realRecording: "Real recording",
    catchUp: "Catch up",
    minutes: (n: number) => `~${n} min`,
    turns: (n: number) => `${n} turns`,
    newWords: (n: number) => `${n} new word${n === 1 ? "" : "s"}`,
    due: (n: number) => `${n} due`,
    vocabulary: "Today's words",
    vocabularyBlurb: (n: number, who: string) =>
      `Practice the ${n} word${n === 1 ? "" : "s"} from the scene with ${who}, while the story is still fresh.`,
    dueToday: "Due today",
    dueBlurb: (n: number, risk: number) =>
      `Practice ${n} word${n === 1 ? "" : "s"} again. ${risk} of them you are about to forget.`,
    grammar: "Grammar",
    grammarBlurb: "Practice the rule that turned today's words into sentences.",
    goetheAudio: "Goethe audio",
    episode: "Today's mission",
    listening: "Listening",
    listeningBlurb: "Practice today's words by ear — exam pace, exam format.",
    reading: "Reading",
    readingBlurb: "Practice today's words in the shape Lesen will ask.",
    writing: "Writing",
    writingBlurb: "Practice today's words in writing. Coverage is marked above accuracy.",
    speaking: "Speaking",
    speakingBlurb: "Practice today's words out loud. The exam partner will not wait.",
    checkpoint: "Checkpoint",
    emptyLocked: "This day is still ahead.",
  },

  /** English leads; the certificate's own word follows. */
  modules: {
    reading: "Reading",
    listening: "Listening",
    writing: "Writing",
    speaking: "Speaking",
    readingDe: "Lesen",
    listeningDe: "Hören",
    writingDe: "Schreiben",
    speakingDe: "Sprechen",
    part: (n: number) => `Part ${n}`,
  },

  episode: {
    you: "You",
    sayIt: "Say it",
    placeholder: "Say something — English or German",
    hint: "Pick a line to use today's word, or type your own. English is translated; German is corrected.",
    choices: "Ways through the scene",
    targets: "Today's words",
    listening: "Listening…",
    thinking: "Thinking…",
    theirTurn: "Tap to hear their reply",
    transcript: "Transcript",
    transcriptEmpty: "Nothing said yet.",
    turnOf: (used: number, target: number) => `${used} / ${target} turns`,
    replay: "Replay line",
    voiceOn: "Voice on",
    voiceOff: "Voice off",
    corrected: "Corrected",
    youSaid: "You typed",
    speak: "Speak in German",
    episodeComplete: "Today's mission moved forward",
    sendFailed: "That did not send. Your line is still here.",
    continueToActivities: "Practice today's words",
  },

  codex: {
    title: "Codex",
    days: "Days",
    words: "Words",
    grammar: "Grammar",
    people: "People",
    places: "Places",
    byDay: "All 60 days",
    cast: "Cast",
    locations: "Locations",
    day: (n: number) => `Day ${n}`,
    daySpan: (from: number, to: number) => `Days ${from}–${to}`,
    unwrittenDay: "Still ahead",
    stableFor: (days: number) =>
      days >= 1 ? `Stable for ${Math.round(days)} days` : "Learning",
    neverSeen: "Not met yet",
    unwritten: "Nothing from the story is here yet.",
    buildHint: "uv run python -m backend.storyline build",
    new: "Just met",
    collected: (have: number, total: number) => `${have} of ${total} words met`,
    writtenOf: (have: number, total: number) => `${have} of ${total} written`,
    met: (have: number, total: number) => `${have} of ${total} met`,
    started: (have: number, total: number) => `${have} of ${total} started`,
    tapToHear: "Tap to hear",
    fromDay: (n: number) => `First met on day ${n}`,
    listedFor: (n: number) => `Listed on day ${n}`,
    search: "Find",
    searchHint: "Day, person, place, or word",
    noMatch: "Nothing matches.",
    showing: (n: number) => (n === 1 ? "1 day" : `${n} days`),
    pickDay: "Choose a day to read who is there.",
    ahead: "Still ahead on the journey. The episode opens on its day.",
    openDay: "Open this day",
    appearsOn: "Also on",
    wordsEmpty: "No words yet. They arrive with the episode.",
    grammarEmpty: "No grammar points yet.",
    noOneListed: "No one is listed.",
    noPlaceListed: "No place is listed.",
  },

  vocab: {
    flip: "Tap or press space",
    sayAloud: "Say it out loud first, then flip. Recall beats recognition.",
    inContext: "In context",
    again: "Again",
    hard: "Hard",
    good: "Good",
    easy: "Easy",
    againHint: "Blank",
    hardHint: "Struggled",
    goodHint: "Got it",
    easyHint: "Instant",
    nextReview: (date: string) => `Next review ${date}`,
    remaining: (i: number, n: number) => `${i} / ${n}`,
    whichArticle: "Which article?",
    articleWas: (g: string) => `It's ${g}`,
    gradeFailed: "That grade did not save. This card is still here.",
  },

  exam: {
    title: "Exam",
    modulesTitle: "Four modules",
    lead: "Each module is marked out of 100, and a module passes on its own.",
    checkpoint: "Checkpoint",
    check: "Check",
    correct: "Correct",
    wrong: "Not quite",
    expected: (s: string) => `Answer: ${s}`,
    continue: "Continue",
    nextPoint: "Next point",
    score: "Score",
    total: "Total",
    passMark: "60 to pass",
    timeLeft: (s: string) => `${s} left`,
    startTimed: "Start timed",
    submit: "Submit",
    instructions: "Instructions",
    matchOne: "One situation matches no advert — choose x.",
    playOnce: "Plays once",
    playTwice: "Plays twice",
    playsLeft: (n: number) => n === 1 ? "1 play left" : `${n} plays left`,
    wordTarget: (n: number) => `about ${n} words`,
    registerDu: "Informal — use du",
    registerSie: "Formal — use Sie",
    coverAll: "Cover every point. Coverage is marked above accuracy.",
  },

  grammar: {
    title: "Grammar",
    cloze: "Fill the gap",
    transform: "Rewrite",
    choose: "Choose",
    order: "Word order",
    needsFirst: (name: string) => `Needs ${name} first`,
    yourRewrite: "Your rewrite…",
    tapWords: "Tap the words below in order",
    rightAnswer: "Correct answer",
    inYourCourse: "In your course",
    stability: (d: number) => `Stability ${d} days`,
  },

  word: {
    meaning: "Meaning",
    close: "Close",
    noGloss: "No English gloss yet — learn it by its article.",
    plural: "Plural",
    partsOf: "Principal parts",
  },

  status: {
    due: (n: number) => `${n} due`,
    answered: (n: number) => `${n} answered`,
    daysToExam: (n: number) => `${n} days to B1`,
    local: "Gemma",
    remote: "DeepSeek",
    offline: "Offline",
    loading: "Loading…",
    generating: "Writing a new exercise…",
    failed: "That did not load.",
    retry: "Try again",
  },

  provenance: {
    validated: "Checked against the B1 word list",
    template: "Fixed example",
    corpus: "From a real recording",
    unvalidated: "Not yet checked",
  },

  me: {
    title: "Me",
    forecastNote: "Still holding can fall. It is a forecast for the exam date, not a score you keep.",
    dueNow: "Due right now",
    answered: "Answered",
    tracked: "Words with a memory",
    forecast: "Still holding on exam day",
    examDate: "Exam date",
    daysLeft: (n: number) => `${n} day${n === 1 ? "" : "s"} left`,
    models: "Models",
    local: "Gemma (this Mac)",
    remote: "DeepSeek",
    nothingDue: "Nothing is due. That is allowed.",
  },

  checkpoint: {
    title: "Checkpoint",
    blurb: "Exam format, real timing. Coverage is what is marked.",
    start: "Start checkpoint",
    reading: "Reading · Part 3",
    minutes: 12,
    timeUp: "Time is up — submit what you have.",
    yourScore: (got: number, total: number) => `${got} of ${total}`,
    back: "Back to the journey",
  },

  shell: {
    back: "Back",
    voice: "Voice",
  },
} as const;

const ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"] as const;

/** Acts are numbered in roman on screen; there are never more than ten. */
function roman(n: number): string {
  return ROMAN[n] ?? String(n);
}
