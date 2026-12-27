# Lingo Tutor

Free, runs on your own PC.

## Setup

1. Install Ollama: https://ollama.com/download (Windows installer).
2. Download a model (your RTX 3060 + 32 GB RAM handles a 7-8B model well). In PowerShell:

   ```powershell
   ollama pull qwen2.5:7b
   ```

   (Good alternatives: `llama3.1:8b`, `gemma2:9b`. Smaller/faster: `llama3.2:3b`)
3. Start the app with `start.bat` (or the autostart task below) and open http://localhost:8090. The app talks to Ollama
   through its own server, which needs no special setting. If a web page ever needs to call Ollama directly, allow
   only that page's origins, never `"*"`. Run once in PowerShell, then fully quit and restart Ollama (tray icon â†’ Quit):

   ```powershell
   setx OLLAMA_ORIGINS "http://localhost:8090,http://127.0.0.1:8090,https://<your-pc>.<your-tailnet>.ts.net:10000"
   ```

   (drop the last entry if you do not use Tailscale). `autostart.ps1` sets this list itself, working out the Tailscale
   name at run time. Opening `index.html` straight from the disk (a `file://` page, whose origin is `"null"`) is no longer
   allowed; add `"null"` to the list if you really want that.
4. Open the app, go to **Settings**, pick **Local model (Ollama)**, set your language, **Save**.

Nothing leaves your computer and there is no cost.

## Local voice (optional, already set up on this PC)

Whisper (listening) and Piper (speaking) run from `voice-venv`, which `start.bat` uses automatically.
To rebuild it (use your own Python 3 install; on Windows `py -m venv voice-venv` also works):

```powershell
python -m venv voice-venv
voice-venv\Scripts\python.exe -m pip install -r requirements-voice.txt
```

- Piper voices go in the `voices` folder (`.onnx` + `.onnx.json`), e.g. `de_DE-thorsten-high`, `pt_PT-tugao-medium`.
  Download more from https://huggingface.co/rhasspy/piper-voices (the filename starts with the language code,
  e.g. `fr_FR-...`, `es_ES-...`, `it_IT-...`).
- Whisper downloads itself on first use (about 1.6 GB).
- **Settings > Voice** switches back to the browser's built-in voice.
- **Settings > Voice speed** (slider, 0.6Ã— to 1.2Ã—, default 0.85Ã—) sets how fast every speaker button and tutor reply is spoken, for both voices. It is saved per person. The ðŸ¢ slow replays stay about 1.5Ã— slower than whatever you choose.

## Starts by itself, and the status dots

Run once (PowerShell, in this folder) so Ollama and the server start hidden whenever you log in to Windows, and so a watchdog checks every 5 minutes and restarts the server if it has stopped (a blank white page usually means it is down):

```powershell
powershell -ExecutionPolicy Bypass -File install-autostart.ps1
```

Undo with `-Remove`. Start them right now with:

```powershell
Start-ScheduledTask "Lingo Tutor"
```

The three dots at the top show whether the PC server, Ollama (AI) and local voice are reachable; a bar
explains what to do when one is down. Tap a dot to see all three messages.

## People and languages

- **Who's learning:** each person has their own chats, cards, progress and settings, saved on the PC in `data.json`.
  A device remembers who it is; tap the name at the top right to switch. No passwords, so this is not private.
- **Languages:** German and PortuguÃªs (PT) are always at the top; **+** adds another. Each language keeps its own
  chat, cards, mistakes, study plan and streak.
- **Portuguese is always European (Portugal).** The tutor's instructions say so (tu or the polite form, "estou a falar",
  autocarro, comboio, casa de banho, pequeno-almoÃ§o ...), and if a Brazilian form still slips into a tutor message
  (estou falando, Ã´nibus, trem, banheiro, cafÃ© da manhÃ£, vocÃª, and a few more), a small orange "PT-PT: ..." note under
  that message gives the Portugal form. A wrong form that the tutor is naming on purpose ("not Ã´nibus") is ignored.
  The same check runs on your own chat messages and typed card answers (Cards, Listen, Today's new words): you get the
  orange note and a "pt-br form" mistake is logged, so it shows up in "What I keep getting wrong" and the tutor's weak spots.
  The list is `BR_WORDS` / `BR_GERUND` in `index.html` if you want to add words. Browser voice also uses pt-PT now.
- **Listen cards:** about one review in four of a vocabulary card (once it is past its first review) is a Listen card: it
  plays the word or phrase with the local voice at normal speed, the replay button plays it slowly, and you type what
  you hear. Capitals and punctuation are forgiven. If only an accent, umlaut or ÃŸ is off (schon for schÃ¶n) the answer
  still counts, with a yellow "Almost: watch the accent" note, the characters underlined, and an "accent or umlaut"
  mistake logged. **Settings > "Strict accents"** (off by default) makes that count as wrong instead. Same for the grammar drills.
  Pronunciation ("say") and "fix the sentence" cards never turn into Listen cards.
- **Word bank:** tap any word in a tutor message to see its meaning, hear it, mark it New / Learning / Known, or make it a flashcard. Words you are learning are underlined in tutor messages (Settings > "Words in tutor messages" turns that off). Meanings come from the Beginner Path lists and your cards first; otherwise the local model gives a one-time guess, labelled "AI guess", which you can overwrite. A word that is a flashcard takes its status from the card (box 2 or higher = known) unless you set it yourself; a review hands it back to the card. Progress > Word bank lists every word with a filter. Each person and language has its own bank (saved as `words` in `data.json`). Words are matched as written: *mÃ¶chte* and *mÃ¶chten* are separate entries.
- **Your words in conversations:** the tutor is told which words you are *learning* (status Learning in the word bank, plus words you looked up in the last 14 days and did not mark either way, whether in a story or in chat; words you marked Known or New are left out. Order: recently tapped, then missed cards, then the other learning words) and works two or three of them into conversation, role-play, quiz and teach-back messages, and into Today's role-play. A small "ðŸ” Your learning words: ..." note under a tutor message shows which ones it used. In Beginner Path role-plays the vocabulary rule also allows the words you are learning (up to 6 are offered) and words you know (up to 20 are offered), so "Beyond this unit's words and your word bank" no longer flags them. Exams and interviews get no extra words. When the tutor's "+ word" chips give a meaning, tapping that word later uses it instead of a model lookup.
- **Stories** (tab): one short story told sentence by sentence in German and PortuguÃªs (PT), 15 chapters about Mia, Lena and Tom (`stories-data.js`, written by hand; no model wrote or translated it). Chapters 1 to 3 use the greetings, food and directions words, then family, days and time, shopping, getting around, home and health follow the Beginner Path units, and the last one brings them together. Every word in them has a hand-written meaning, and the Portuguese passes the app's PT-PT check. Read it in the language you are learning, tap any word for its meaning (the story's own glossary, so no model guess) and add it to the word bank, ðŸ”Š hears a sentence, ðŸŒ shows the English and the other language (all sentences at once with the buttons on top). **âœ“ I finished this chapter** counts as a practice day for that person and language, so it feeds the streak, and lists the words you tapped but did not mark, with one button to mark them all Learning.
- **My texts** (bottom of the Stories tab): paste an article or any text, or give a link (**Fetch text**), and the AI translates it into your language (German or European Portuguese, with the Portugal-only rule in the prompt), optionally simplified for a beginner; or choose "already in my language" to use it as it is. It is cut into sentences (up to 60 per text, 20 texts kept per person and language, saved as `articles` in the profile) and read like a story: tap a word for its meaning, level and status, 🔊 plays a sentence, 🌐 shows the original, words you are learning are underlined. **✓ I finished this text** counts as a practice day. The translation is done by the local model (or Claude, if you chose that in Settings), so it can contain mistakes: it is labelled as such. Portuguese sentences get the orange PT-PT note if a Brazilian word slipped through; *estou falando* is fixed to *estou a falar* automatically. Fetching a link is done by `server.py` on the PC (`POST /fetch`): only http(s) links to public addresses are allowed (this PC, your home network and Tailscale addresses are refused, also after redirects), pages are limited to 2 MB and 15 seconds, and nothing about you is sent to the site. The text itself goes only to the AI you picked in Settings.
- **Social apps in my target language** (Settings): buttons that open the language page of X, Facebook, Instagram, Reddit, LinkedIn and Google / YouTube in a new tab, with a note on which language to pick (Português (Portugal) for Portuguese). The app cannot change another app's settings itself, so you do the last click there; to go back, open the same page and choose English. Some links may ask you to log in, and a site can move its page (Instagram's is only account settings).
- **Ollama starts when you open the app:** the page checks the server every few seconds; if Ollama does not answer, `server.py` starts it (hidden), or restarts it if it has been unresponsive for 30 seconds (a stuck process). At most once a minute, local Ollama on Windows only. The first reply after that is slow while the model loads (about 90 seconds for the 14B model).
- **Bottom navigation** (like Duolingo): Chat, Learn, Progress and Settings sit in a bar at the bottom of the screen. Learn opens a small list with Cards, Pronounce and Stories; a red dot on Learn means cards are due. Tap elsewhere or press Esc to close the list. The top bar is compact: title, status dots (colour only; tap one for details) and your name on the first line, then the language buttons, Today and + on one line that scrolls sideways if it runs out of room.
- **Base forms in the word bank:** every form of a word is filed under one entry: the infinitive for a verb, the singular with its article for a noun (*kommt*, *komme*, *kommen* all count for *kommen*; *Schwestern* for *die Schwester*). The base form comes from the story glossary first, then the Beginner Path lists, then the base form the word lookup returned. Words are only grouped when one of those says so, never because they look alike (*lern* and *lernen* stay apart). Seeing any form in a story, article or tutor reply moves the entry up once a day, and the word panel lists the forms you have met. Older entries that are forms of one word are merged once, keeping the higher level and any status you set yourself (if you marked two forms differently, the more recent mark wins).
- **Check my learning words:** at the end of Today, and from a button in Progress > Word bank. It shows the English for up to 5 words you are learning (level 3 and 4 first, and words you have not met for a few days) and you type the word; the audio plays after you answer. A right answer moves the word up a level (at level 4 you can mark it Known), a wrong one never lowers it and offers to make a flashcard. Capitals and punctuation do not count, accents follow your accent setting, and a word is asked only once a day.
- **Special characters and typing:** for German and Portuguese a small row of buttons (it scrolls sideways) sits above the chat box, the card, Listen and word-check answers, the grammar drill blanks and the pronunciation box; a tap inserts at the cursor. The chat and pronunciation boxes turn spellcheck, autocorrect and autocapitalize off and tell the keyboard the target language.
- **Word levels** (LingQ style): besides New / Learning / Known, a word you are learning has four sub-levels: 1 Seen, 2 Familiar, 3 Recognised, 4 Almost known. Each time you meet a word you track (it is in your word bank, or it is a flashcard) in a new tutor reply, or when you finish a story chapter or a text, it moves up one level, at most once per word per day. A word that was only tapped (New, not marked) becomes Learning level 1 the first time. Level 4 is the top by reading alone: **Known** comes only from marking it yourself or from your flashcard results (box 2 or higher). A word you mark **Known** or **New** yourself is never moved by meeting it again; marking it **Learning** keeps it moving; reviewing its flashcard hands it back to the card. Words you have never tapped or saved are not tracked. The level shows in the word panel and as L1 to L4 in Progress > Word bank, and the underline gets lighter as the level rises.
- **Today** (the button at the top, next to the languages): about 10 minutes.
  1. up to 10 due cards, most overdue first;
  2. 5 new words from your current Beginner Path unit (see it, hear it, type it, then one quick check each);
  3. a 3-minute role-play built around those words (counts toward the unit's role-play messages);
  4. a summary.

  Finishing it counts as a practice day for that person and language, so it feeds the streak.
  "Skip this part" and "Quit Today" are always there; the Today button turns to âœ“ once you have finished one today.
  Progress is saved for each person and language (step, card queue, new words, time left in the role-play), so a reload or
  reopening the app the same day shows "Continue Today". It is cleared when you finish, quit, or at midnight.
- **Beginner Path** (Progress tab): 10 units each for German and European Portuguese, about 15 words/phrases per
  unit, added as cards, plus a role-play that sticks to the unit's words.
  The tutor is told to use only the unit's words, earlier units' words, small grammar words, numbers and names; if it must use one
  new word it puts the English in [brackets], once. A grey "Beyond this unit's words" note lists the words that slipped through,
  not counting names, numbers, look-alike words (Hotel, Restaurant, informaÃ§Ã£o ...) or words glossed in brackets (lists: `FREE` in `index.html`).

  Each unit also has a short grammar note (3-5 lines) and 5 fill-in-the-blank drills, written by hand in `path-data.js`
  (the `GRAMMAR` table at the bottom; no AI wrote them). The note opens before every role-play (and before Today's
  role-play); "ðŸ“– Grammar" on a unit opens it any time. German: sein/haben, articles, word order. Portuguese (Portugal):
  ser/estar, tu forms, o/a, estar a + infinitive. Drills ignore capitals and punctuation but not accents; your best
  score shows on the unit. They are practice only: they do not change whether a unit counts as complete.

## Optional: Claude Haiku for two jobs

Everything runs on the local model, except "Make my study plan" and "Find the root causes" (Progress tab):
if you paste an Anthropic API key in Settings, those two use Claude Haiku 5.5 (a fraction of a cent each).
The buttons show the estimated cost, and the status line shows the real tokens and cost after each call.
**Settings > "Study plan and root causes"** can switch this off. The key stays in this browser only, so a device
without the key uses the local model. If the Haiku call fails, the local model does it instead.

## How the tutor teaches (learning-science principles)

People remember what they **produce** (recall, explain, speak), not what they read. So:

- The tutor hints before it answers, keeps its turns short, and asks you to reuse corrected patterns later.
- Translations are hidden until you tap them (**Settings > Translations** to change).
- Flashcards make you type the answer (new words are recognised first, learned words are produced);
  pronunciation cards are spoken. Cards come back on a spaced schedule (1, 3, 7, 16, 35 days).
- Every mistake the tutor corrects is logged (tag + wrong/right). Recurring patterns, forgotten words, your
  goal, your study plan and your recent accuracy are given to the tutor each conversation, so it adapts.
- Chat modes (the menu above the chat): Interview me, Level check, Quiz my weak spots, Role-play (optional
  30 s timer), Teach it back. Progress tab: stats, goal, study plan, "Find the root causes", mistake cards.

Your profile lives in `data.json` next to the server (git-ignored). Export in Settings backs it up.

> A small local model can misjudge grammar or invent rules: for anything important, double-check.
