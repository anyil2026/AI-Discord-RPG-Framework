# AI Discord RPG Companion

A modular Discord character-companion bot that combines persistent RPG progression, interactive mini-games, deterministic combat, and LLM-generated in-character narration.

This repository is **an anonymized portfolio release derived from a privately deployed version used by a small friend group**. It preserves the original-character product design and Chinese-language experience while removing deployment secrets, real user identifiers, local player data, and private identity bindings. Public pseudonyms are configurable through environment variables.

> Runtime prompts and user-facing content are primarily written in Chinese because the bot was designed for Chinese-speaking users.

## Project Highlights

- **22 slash commands** spanning conversation, utilities, economy, shops, estate management, mini-games, betting, and combat
- **Persistent SQLite state** for wallets, inventories, equipment, learned magic, player profiles, titles, furniture, estates, and consumable items
- **Role-based personalization** through an optional bot-manager Discord user ID
- **Short-term `/talk` memory** isolated by guild, channel or thread, and user
- **Persistent player profiles** with an optional preferred name and one-line trait supplied to `/talk`
- **Interactive Discord views** with button-based state and per-user interaction ownership
- **HP/MP combat** with weapons, armor, accessories, physical attacks, learned magic, consumables, surrender, and narrated rounds
- **Deterministic game resolution** in Python; the LLM cannot choose winners, change HP, award items, or modify currency
- **Traditional and Simplified Chinese input aliases** normalized to canonical inventory and catalog names
- **Hidden Easter eggs and manager-only content** retained as role-based product behavior
- **OpenAI-compatible API integration** configured for DeepSeek by default

## Design Principle: Python Resolves, the LLM Narrates

The language model is deliberately kept outside authoritative game state.

```mermaid
flowchart LR
    A[Discord command or button] --> B[Python command/view logic]
    B --> C[Deterministic outcome and state transition]
    C --> D[(SQLite persistence)]
    C --> E[Resolved event summary]
    E --> F[LLM narration]
    F --> G[Discord response]
```

Combat hit checks, dodge checks, HP/MP changes, wagers, payouts, inventory changes, gifts, and final winners are resolved in Python first. The LLM receives the already-resolved event and turns it into character-consistent prose. This separation makes state transitions more predictable and prevents generated text from overruling game logic.

## Architecture

| Module | Responsibility |
|---|---|
| `main.py` | Discord client, slash commands, command routing, and the in-memory `/talk` buffer |
| `ai.py` | OpenAI-compatible API wrapper, response trimming, and bot-manager identity context |
| `config.py` | Environment variables, game catalogs, balance constants, aliases, and normalization helpers |
| `economy.py` | SQLite schema, wallets, inventories, equipment, shops, profiles, titles, estates, and permissions |
| `games.py` | Rock-paper-scissors, blackjack, craps, dice betting, high-low, Fate Cup, and knight-duel betting |
| `combat.py` | Player-versus-character HP/MP sparring, deterministic outcomes, items, and narration requests |
| `estate.py` | Estate interface, player-profile editing, title selection, furniture display, and visit events |
| `market.py` | Read-only market and shop views |
| `social.py` | Gift exchange, special return gifts, and gift-scene narration |
| `prompts.py` | Chinese character prompt, world rules, task constraints, and food pool |

## Command Overview

| Category | Commands |
|---|---|
| Utilities | `/r`, `/roll`, `/jrrp`, `/choose` |
| Conversation | `/talk`, `/eat` |
| Economy and inventory | `/wallet`, `/market`, `/buy`, `/equip` |
| Estate and social | `/estate`, `/furniture`, `/gift` |
| Mini-games | `/rps`, `/blackjack`, `/craps`, `/dicebet`, `/highlow`, `/fatecup` |
| Combat and betting | `/spar`, `/duelwinner`, `/duelscore` |

## Persistent State and Personalization

SQLite is initialized automatically on startup. The database stores game progression, not API credentials or conversation transcripts.

The bot-manager mechanism demonstrates role-based personalization without hard-coding a private identity. When `BOT_MANAGER_USER_ID` matches the current Discord user, the existing special relationship, forms of address, narrative branches, restricted titles, and hidden items remain available. Regular players receive a distinct but fully supported character relationship.

Player-managed profile data is intentionally narrow: a preferred display name and one short trait. That context is included only when generating `/talk` responses. The six-message conversation buffer remains in process memory and is cleared when the bot restarts.

## Chinese Language Support

The product interface, character dialogue, narration prompts, catalog names, and worldbuilding remain in Chinese. This is intentional product localization rather than unfinished documentation.

Traditional and Simplified Chinese aliases are normalized before inventory, shop, equipment, and command checks. Legacy character-name aliases are retained only as backward-compatible hidden-input mappings; public runtime names use `CHARACTER_NAME` and `COMBAT_NAME`.

## Tech Stack

- Python 3.10+
- `discord.py` application commands and UI views
- SQLite via the Python standard library
- `openai` Python client with an OpenAI-compatible endpoint
- `python-dotenv` for local environment configuration

## Local Setup

### 1. Create a Discord application

Create a bot in the Discord Developer Portal, invite it to a development server with application-command permissions, and copy its token.

### 2. Install the project

```bash
git clone <your-repository-url>
cd <repository-directory>
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Add local credentials and configuration to `.env`:

```env
DISCORD_TOKEN=
DEEPSEEK_API_KEY=
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_BASE_URL=https://api.deepseek.com

BOT_TIMEZONE=America/Chicago
BOT_MANAGER_USER_ID=
CHARACTER_NAME=Aldric
COMBAT_NAME=Seren
CURRENCY_NAME=銀幣

BOT_DB_PATH=discord_character_bot.db
STARTING_COINS=100
ENABLE_ECONOMY=1
```

`BOT_MANAGER_USER_ID` must be a numeric Discord user ID. Leave it empty to disable manager-only behavior. Choose stable character names before creating a long-lived production database because character-specific Easter-egg item names are stored in inventory records.

### 4. Run

```bash
python main.py
```

Global slash-command synchronization occurs during startup. GitHub hosts the source repository; a separate local machine or deployment service must run the Discord process.

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `DISCORD_TOKEN` | none | Discord bot credential |
| `DEEPSEEK_API_KEY` | none | API credential for the configured language-model provider |
| `DEEPSEEK_MODEL` | `deepseek-chat` | Chat-completions model name |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI-compatible API endpoint |
| `BOT_TIMEZONE` | `America/Chicago` | Date boundary for daily content |
| `BOT_MANAGER_USER_ID` | empty / disabled | Optional role-based manager personalization |
| `CHARACTER_NAME` | `Aldric` | Public companion pseudonym |
| `COMBAT_NAME` | `Seren` | Public sparring-partner pseudonym |
| `CURRENCY_NAME` | `銀幣` | User-facing currency label |
| `BOT_DB_PATH` | `discord_character_bot.db` | SQLite database path |
| `STARTING_COINS` | `100` | Initial wallet balance |
| `ENABLE_ECONOMY` | `1` | Enable or bypass economy ownership checks |

## Privacy and Public-Release Notes

The repository does not include:

- Discord bot tokens or LLM API keys
- Real Discord user IDs or guild IDs
- `.env` files
- SQLite player databases
- Chat transcripts or local runtime logs
- Friend-group player records or private nicknames

The API wrapper logs only completion status and exceptions, not complete user messages, model replies, or reasoning text. Runtime `/talk` messages are sent to the configured external LLM provider, so deployments should follow that provider's data-handling policy.

`.gitignore` excludes credentials, SQLite files, Python caches, virtual environments, IDE metadata, and operating-system files.

## Validation Performed for This Release

- Python syntax compilation across all source modules
- Internal import and symbol-resolution checks
- SQLite initialization and starter-player smoke checks
- Static scans for credentials, long numeric Discord IDs, database files, environment files, and conversation-log artifacts

Live Discord command synchronization, button interaction, and external LLM calls were **not** executed in the artifact environment.

## Development History

The project evolved from a single-file conversational prototype into a ten-module RPG companion application. See [`CHANGELOG.md`](CHANGELOG.md) for the reconstructed private milestones and the v7 portfolio-release changes.

## License

No open-source license has been selected for this portfolio release. Add a license before inviting reuse or external contributions.
