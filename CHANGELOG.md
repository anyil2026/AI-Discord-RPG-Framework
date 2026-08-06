# Changelog

All notable changes to the AI Discord RPG Companion are documented here.

Versions 1–5 were reconstructed from archived private source snapshots. Release dates are omitted because the archives did not contain reliable version timestamps. Version 6 is the first sanitized portfolio release and the recommended starting point for Git-based development.

The format is inspired by [Keep a Changelog](https://keepachangelog.com/), while version numbers reflect the project's actual milestones rather than strict semantic versioning.

## Evolution at a Glance

| Version | Architecture | Slash Commands | Approx. Python LOC* | Primary Milestone |
|---|---:|---:|---:|---|
| v1 | 1 file | 6 | 536 | Initial LLM character-bot prototype |
| v2 | 2 files | 15 | 1,409 | Stateful games, economy, and SQLite persistence |
| v3 | 6 modules | 15 | 1,649 | Modular refactor and stat-based combat |
| v4 | 6 modules | 18 | 1,988 | Party-game expansion and gameplay iteration |
| v5 | 6 modules | 18 | 2,195 | Short-term memory, multilingual normalization, and prompt routing |
| v6 | 6 modules + repository docs | 18 | 2,164 | Sanitized public portfolio edition |

\*Approximate line counts include comments and prompt definitions.

---

## v6 — Public Portfolio Edition

### Added

- Added a complete English `README.md` with architecture, setup, command catalog, configuration, privacy notes, design decisions, and future roadmap.
- Added `.env.example`, `.gitignore`, and `requirements.txt` for safe public setup.
- Added configurable public sample character names, rival names, currency labels, timezone, database path, and featured-user behavior.
- Added generic English weapon names while retaining Simplified and Traditional Chinese input aliases as a localization example.
- Added a provider-neutral OpenAI-compatible configuration layer through `LLM_API_KEY`, `LLM_MODEL`, and `LLM_BASE_URL`.

### Changed

- Replaced private character names, relationships, worldbuilding, signature items, and personal user details with generic sample content.
- Renamed private-domain identifiers to reusable concepts such as `CHARACTER_NAME`, `RIVAL_NAME`, and `FEATURED_USER_ID`.
- Converted command descriptions, user-facing game text, comments, docstrings, and sample prompts to English.
- Replaced the private daily-luck command name with `/luck` for public readability.
- Reframed featured-user behavior as optional role-based personalization without health, romance, or personal-profile assumptions.
- Generalized the AI wrapper from a provider-specific helper to `call_llm()` while preserving asynchronous OpenAI-compatible chat completions.
- Removed console logging of complete model responses; the public version logs only finish reasons and errors.
- Changed canonical inventory storage to English weapon names while preserving multilingual input normalization.

### Security and Privacy

- Confirmed that no API key, Discord token, real Discord ID, private database, or private conversation log is included.
- Added ignore rules for `.env`, SQLite files, caches, virtual environments, IDE settings, and operating-system metadata.
- Removed private prompts and personal narrative assumptions from battle narration.

### Validation

- Passed Python syntax compilation for all six source modules.
- Full runtime integration was not executed in the artifact environment because `discord.py` was not installed there; install `requirements.txt` before local execution.

---

## v5 — Contextual Memory, Localization, and Specialized AI Routing

### Added

- Added a six-message `/talk` memory buffer, representing approximately three user–bot exchanges.
- Isolated chat history by guild, channel/thread, and user.
- Added safe handling for new users and empty conversation histories.
- Added per-message trimming before history is inserted into model context.
- Extended the LLM wrapper with optional `extra_context` and `system_prompt` parameters.
- Added dedicated narrator prompts for character-versus-rival duels and player-versus-character sparring.
- Added optional featured-user sparring context that changed narration without changing HP, probability, or winners.
- Added Simplified and Traditional Chinese weapon aliases normalized to one database representation.

### Changed

- Routed battle narration through shorter feature-specific prompts rather than the full conversational prompt.
- Kept all game outcomes deterministic in Python while restricting the LLM to narration.
- Strengthened conversation-history instructions so old context could not override current identity or user input.
- Improved prompt guidance for boundaries, refusal behavior, tone control, and non-repetitive forms of address.
- Normalized weapon names consistently across purchases, ownership checks, grants, and `/spar` validation.

### Known Limitation

- Short-term conversation memory is stored in process memory and is cleared whenever the bot restarts.

---

## v4 — Party Games and Gameplay UX Expansion

### Added

- Added `/dicebet` with big, small, odd, and even predictions.
- Added `/highlow` with button interactions, streak tracking, progressive multipliers, tie handling, and cash-out.
- Added `/fatecup` with rewards, penalties, neutral outcomes, rerolls, and nested dice outcomes.
- Added a four-times-wager reward when a blackjack player stands on exactly 21.

### Changed

- Increased the exact duel-score payout to twenty times the wager.
- Hid internal character attack and dodge values from player-facing displays.
- Prevented battle narration from revealing probabilities or formulas.
- Simplified shop output to show player-relevant weapon characteristics.
- Revised fixed game messages and command descriptions for a stronger character presence.

---

## v3 — Modular Refactor and Stat-Based Combat

### Added

- Split the project into six focused modules:
  - `main.py` for Discord events and slash commands.
  - `ai.py` for LLM integration and identity context.
  - `config.py` for environment variables, limits, and game constants.
  - `economy.py` for SQLite wallets, inventories, purchases, and permissions.
  - `games.py` for interactive views and stateful game logic.
  - `prompts.py` for character and food prompt content.
- Added configurable wager limits.
- Added weapon-specific attack and opponent-dodge profiles.
- Added a hidden role-gated signature weapon.
- Added an identity-note toggle so third-person narration could avoid conversational identity instructions.

### Changed

- Refactored economy operations into reusable access-control, shop, inventory, and wager functions.
- Expanded the weapon catalog with distinct prices, descriptions, and combat profiles.
- Added immediate interaction acknowledgement during API latency.
- Retained recent duel and spar logs while collapsing older rounds.
- Enforced third-person duel narration and second-person player spar narration.
- Kept hit, dodge, HP, and winner calculations in Python.

---

## v2 — Games, Economy, and Persistent Player Progress

### Added

- Added SQLite persistence for wallets and weapon inventories.
- Added configurable starting currency and an economy enable/disable flag.
- Added automatic player initialization with a starting balance and default weapon.
- Added `/wallet`, `/shop`, and `/buy`.
- Added interactive rock-paper-scissors, blackjack, craps, duel betting, exact-score betting, and player sparring.
- Added per-user Discord view checks so another user could not control an active game.
- Added persistent balance deductions, payouts, purchase validation, and inventory checks.
- Added LLM-generated duel and spar narration after Python resolved each outcome.
- Moved reusable prompt content into a separate module.

### Changed

- Expanded the bot from six slash commands to fifteen.
- Evolved the project from a stateless conversational utility into a multi-user game bot with persistent progression.
- Introduced HP, multi-round state, surrender, history, and button-driven interaction flows.

---

## v1 — Initial Conversational Prototype

### Added

- Created the initial single-file Discord bot using `discord.py` application commands.
- Added global slash-command synchronization.
- Added six utility and conversation commands for random rolls, deterministic daily luck, option selection, meal choice, and character dialogue.
- Integrated an OpenAI-compatible LLM client.
- Moved synchronous model calls off the Discord event loop using `asyncio.to_thread`.
- Added `.env`-based token, model, and optional user-role configuration.
- Added user-ID-based response differentiation.
- Added response trimming, blank-response fallbacks, and API error handling.
- Added a setting-aware character prompt with tone and world constraints.

---

## Post-v6 Development Workflow

Starting with v6, use Git rather than copied source snapshots:

1. Make one focused change at a time.
2. Test locally.
3. Commit with a descriptive message, for example:
   - `feat: add anonymous command analytics`
   - `fix: prevent duplicate high-low resolution`
   - `refactor: move talk memory behind a storage interface`
4. Push commits to GitHub.
5. Tag stable milestones such as `v6.0.0`.
6. Add future work under an `[Unreleased]` section before publishing a release.
