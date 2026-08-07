# Changelog

All notable changes to the AI Discord RPG Companion are documented here.

Versions 1–6 are reconstructed from archived private and public snapshots. Release dates are omitted because the early archives did not contain reliable version timestamps. Version 7 is the final anonymized portfolio release based on the completed private V7 codebase.

The format is inspired by [Keep a Changelog](https://keepachangelog.com/), while version numbers reflect project milestones rather than strict semantic versioning.

## Evolution at a Glance

| Version | Architecture | Slash Commands | Approx. Python LOC* | Primary Milestone |
|---|---:|---:|---:|---|
| v1 | 1 file | 6 | 536 | Initial LLM character-bot prototype |
| v2 | 2 files | 15 | 1,409 | Stateful games, economy, and SQLite persistence |
| v3 | 6 modules | 15 | 1,649 | Modular refactor and stat-based combat |
| v4 | 6 modules | 18 | 1,988 | Party-game expansion and gameplay iteration |
| v5 | 6 modules | 18 | 2,195 | Short-term memory, multilingual normalization, and prompt routing |
| v6 | 6 modules + repository docs | 18 | 2,164 | First sanitized public portfolio edition |
| v7 | 10 modules + repository docs | 22 | 5,362 | Completed RPG systems and final anonymized portfolio release |

\*Approximate line counts include comments and prompt definitions.

---

## v7 — Final Portfolio Release

### Added

- Added a persistent player profile with an optional preferred name and one-line trait for `/talk` personalization.
- Added the estate system with house upgrades, furniture ownership, displayed/stored furniture, estate naming, visit narration, and non-LLM visit events.
- Added persistent title ownership, active-title selection, and a hidden manager-only title.
- Added armor, accessories, equipment loadouts, learned magic, HP/MP combat, physical and magical attacks, and combat consumables.
- Added grocery gifts, character gift scenes, and special return gifts unavailable from regular shops.
- Added separate market views for weapons, armor, magic scrolls, accessories, groceries, titles, furniture, and house upgrades.
- Added `combat.py`, `estate.py`, `market.py`, and `social.py` as focused modules.
- Added `.env.example`, `.gitignore`, an English recruiter-facing `README.md`, and this updated changelog for the final release.

### Changed

- Used the private V7 source as the sole implementation base; no feature-level redesign or architecture rewrite was performed.
- Replaced code-level private-user identifiers with the reusable `BOT_MANAGER_USER_ID` and `is_bot_manager()` mechanism.
- Preserved all manager-versus-regular-player differences, including forms of address, narrative branches, restricted content, titles, hidden items, and relationship context.
- Added configurable `CHARACTER_NAME` and `COMBAT_NAME` public pseudonyms while preserving the original-character prompts, worldbuilding, and Chinese product experience.
- Converted developer-facing comments and docstrings to concise English while retaining Chinese user-facing text, prompts, catalog content, aliases, and narration rules.
- Kept combat, betting, inventory, payout, and state transitions authoritative in Python; the LLM remains responsible for narration only.
- Made the OpenAI-compatible endpoint, model, timezone, database path, currency label, starting balance, and economy switch configurable through environment variables.
- Reduced ready-event logging to a guild count rather than printing guild names and IDs.
- Updated console logging so complete model replies and reasoning content are not printed.

### Compatibility

- Retained Traditional and Simplified Chinese aliases and normalization mappings.
- Retained legacy hidden character-name aliases for backward-compatible Easter-egg input.
- Kept the existing SQLite schema design and used only additive initialization/migration behavior.
- Kept the existing numerical balance, game rules, combat formulas, item effects, and payout multipliers.

### Fixed

- Corrected a character-prompt sentence that accidentally described a male knight as the family's “second daughter.”
- Allowed an empty `BOT_MANAGER_USER_ID` placeholder without emitting a numeric-ID warning.
- Prevented full LLM response and reasoning content from being written to runtime logs.

### Security and Privacy

- Confirmed that the release contains no Discord token, LLM API key, real Discord user ID, private guild ID, `.env`, SQLite database, chat transcript, or friend-group player record.
- Added ignore rules for secrets, databases, Python caches, virtual environments, IDE metadata, and operating-system files.
- Replaced private identity bindings with environment-based configuration while preserving role-based behavior.

### Validation

- Passed Python syntax compilation for all ten source modules.
- Passed internal module-name and import-symbol checks.
- Passed SQLite initialization and starter-player smoke checks.
- Live Discord interaction and external LLM requests were not executed in the artifact environment.

---

## v6 — First Public Portfolio Edition

### Added

- Added the first English repository documentation, `.env.example`, `.gitignore`, and public setup instructions.
- Added configurable public sample character names, rival names, currency labels, timezone, database path, and featured-user behavior.
- Added a provider-neutral OpenAI-compatible configuration layer.

### Changed

- Replaced private identifiers and user details with generic sample content in the first public branch.
- Renamed private-domain identifiers to reusable role and character concepts.
- Removed console logging of complete model responses.
- Preserved deterministic Python game resolution and multilingual input normalization.

### Security and Privacy

- Removed credentials, real IDs, local databases, and conversation logs from the repository.
- Added public-repository ignore rules for local configuration and generated state.

---

## v5 — Contextual Memory, Localization, and Specialized AI Routing

### Added

- Added a six-message `/talk` memory buffer, representing approximately three user–bot exchanges.
- Isolated chat history by guild, channel/thread, and user.
- Added safe handling for new users and empty conversation histories.
- Added per-message trimming before history is inserted into model context.
- Extended the LLM wrapper with optional feature-specific context and system prompts.
- Added dedicated narrator prompts for character-versus-rival duels and player-versus-character sparring.
- Added optional special-user sparring context that changed narration without changing HP, probability, or winners.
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

- Split the project into six focused modules for Discord routing, LLM integration, configuration, persistence, games, and prompts.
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
- Added utility and conversation commands for random rolls, deterministic daily luck, option selection, meal choice, and character dialogue.
- Integrated an OpenAI-compatible LLM client.
- Moved synchronous model calls off the Discord event loop using `asyncio.to_thread`.
- Added `.env`-based token, model, and optional user-role configuration.
- Added user-ID-based response differentiation.
- Added response trimming, blank-response fallbacks, and API error handling.
- Added a setting-aware character prompt with tone and world constraints.
