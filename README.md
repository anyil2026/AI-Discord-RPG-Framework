# AI Discord RPG Companion

A modular Discord bot that combines deterministic mini-games, persistent player progression, and LLM-generated character dialogue and battle narration.

This repository is a **public portfolio edition** of a privately used character bot. Personal character lore, private user details, real Discord IDs, API credentials, and local player data have been removed. The public version uses configurable sample characters and an English interface while preserving the underlying architecture and game systems.

## Highlights

- **18 slash commands** covering utilities, conversation, economy, casino-style games, and turn-based combat
- **Persistent SQLite state** for wallets and weapon inventories
- **Interactive Discord views** with buttons, per-user session ownership, and multi-round state
- **OpenAI-compatible LLM integration** with asynchronous API calls
- **Prompt routing** that separates conversational behavior from third-person battle narration
- **Deterministic game logic**: Python controls probability, HP, wagers, and payouts; the LLM only narrates resolved outcomes
- **Short-term conversation memory** isolated by guild, channel/thread, and user
- **Role-based personalization** through an optional featured-user ID
- **Multilingual input normalization** for English, Simplified Chinese, and Traditional Chinese weapon names
- **Environment-based configuration** with no secrets stored in source code

## Architecture

```mermaid
flowchart LR
    A[Discord slash command or button] --> B[main.py]
    B --> C[games.py]
    B --> D[economy.py]
    B --> E[ai.py]
    C --> D
    C --> E
    D --> F[(SQLite)]
    E --> G[OpenAI-compatible LLM API]
    H[config.py] --> B
    H --> C
    H --> D
    I[prompts.py] --> E
```

The project intentionally keeps **game resolution** and **language generation** separate. A blackjack result, combat hit, HP change, or payout is calculated in Python before any narration request is sent to the model. This prevents the LLM from changing game state or inventing a different winner.

## Project Structure

```text
.
├── main.py          # Discord client, slash commands, and short-term talk memory
├── games.py         # Interactive views, game state, combat, and narration routing
├── economy.py       # SQLite wallets, inventory, purchases, and permissions
├── ai.py            # OpenAI-compatible API wrapper and identity context
├── config.py        # Environment variables, game constants, and weapon catalog
├── prompts.py       # Public sample character prompt and food options
├── .env.example     # Safe configuration template
├── .gitignore       # Excludes secrets, databases, caches, and local environments
├── requirements.txt
├── CHANGELOG.md
└── README.md
```

## Commands

| Category | Commands |
|---|---|
| Utilities | `/r`, `/roll`, `/luck`, `/choose` |
| Conversation | `/talk`, `/eat` |
| Economy | `/wallet`, `/shop`, `/buy` |
| Games | `/rps`, `/blackjack`, `/craps`, `/dicebet`, `/highlow`, `/fatecup` |
| Combat and betting | `/spar`, `/duelwinner`, `/duelscore` |

### Selected Game Behavior

- **Blackjack:** interactive hit/stand flow; standing on exactly 21 pays four times the wager.
- **Craps:** simplified opening-roll and point rules.
- **High-Low:** progressive streak multipliers, ties that preserve the session, and voluntary cash-out.
- **Sparring:** weapon-dependent attack profiles, five HP per participant, surrender handling, and LLM narration after Python resolves each round.
- **Five-match duel:** users can bet on either the overall winner or the exact final score.

## Setup

### 1. Create a Discord application

Create a bot through the Discord Developer Portal, invite it to a test server with the required application-command permissions, and copy the bot token.

### 2. Clone and install

```bash
git clone <your-repository-url>
cd <repository-directory>
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example file:

```bash
cp .env.example .env
```

Then add local credentials to `.env`:

```env
DISCORD_TOKEN=your_discord_bot_token
LLM_API_KEY=your_api_key
LLM_MODEL=deepseek-chat
LLM_BASE_URL=https://api.deepseek.com
```

`.env` is excluded by `.gitignore` and should never be committed.

### 4. Run locally

```bash
python main.py
```

The bot can continue to run from a local computer after the repository is published. GitHub stores and displays the code; it does not host the running Discord process unless a separate deployment service is configured.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DISCORD_TOKEN` | none | Discord bot credential |
| `LLM_API_KEY` | none | API credential for an OpenAI-compatible provider |
| `LLM_MODEL` | `deepseek-chat` | Chat-completions model name |
| `LLM_BASE_URL` | `https://api.deepseek.com` | Provider endpoint |
| `BOT_TIMEZONE` | `America/Chicago` | Date boundary for the daily-luck command |
| `FEATURED_USER_ID` | `0` | Optional role-based personalization; `0` disables it |
| `BOT_DB_PATH` | `discord_rpg_bot.db` | Local SQLite file |
| `STARTING_COINS` | `100` | Initial wallet balance |
| `ENABLE_ECONOMY` | `1` | Enable or disable wallet and inventory checks |
| `CHARACTER_NAME` | `Aldric` | Public sample companion name |
| `RIVAL_NAME` | `Seren` | Public sample rival name |
| `CURRENCY_NAME` | `coins` | Display name for virtual currency |

## Privacy and Public-Repository Safety

The repository is designed so the following remain local:

- Discord tokens and LLM API keys
- Real user IDs
- SQLite player data
- Private character prompts or personal worldbuilding
- Private conversation logs

The public AI wrapper logs only the API finish reason and errors; it does **not** print full user messages or model replies to the console.

## Design Decisions

### Why use an LLM only for narration?

Random outcomes and state transitions are easier to test and trust when they remain deterministic Python logic. The LLM receives a resolved summary and turns it into characterful prose, but it cannot award currency, change HP, or select the winner.

### Why keep conversation memory in RAM?

The six-message buffer provides lightweight continuity without creating a permanent conversation database. It is isolated per user and channel/thread and is cleared when the process restarts. A future version could move this behind a storage interface for optional persistence.

### Why include a featured-user role?

It demonstrates identity-aware product behavior and permission checks without requiring a full account system. The public version stores no personal profile; it only compares the current Discord ID with an optional environment variable.

## Development History

The project began as a single-file conversational prototype and evolved through five private milestones before this sanitized portfolio release:

```text
v1  Conversational prototype and API integration
v2  SQLite economy, interactive games, and persistent inventory
v3  Six-module refactor and weapon-based combat
v4  Party-game expansion and payout balancing
v5  Short-term memory, multilingual normalization, and prompt routing
v6  Public portfolio edition, de-identification, English interface, and generic configuration
```

See [`CHANGELOG.md`](CHANGELOG.md) for the reconstructed pre-Git history and the v6 public-release changes. Future development should be recorded through focused commits, tags, and GitHub releases.

## Possible Next Steps

- Anonymous command-usage analytics and latency measurements
- Automated tests for probability, payout, and inventory edge cases
- Persistent or Redis-backed conversation memory
- Containerized deployment
- Localization files instead of hard-coded interface strings
- Configurable game catalogs and pluggable character profiles

## License

No open-source license has been selected for this portfolio edition. Add a license before inviting reuse or external contributions.
