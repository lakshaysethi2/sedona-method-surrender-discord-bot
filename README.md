# Sedona Method Surrender to God Helper Bot

A simple, compassionate Discord bot that helps users walk through the powerful "Surrender to God" process using the Sedona Method.

## The 3 Questions

The bot guides you through **exactly** these three questions:

1. **Can I surrender it to God?**  
   - Yes  
   - No

2. **Do I want to surrender it to God?**  
   - Yes  
   - No

3. **When?**  
   - Now  
   - Later  
   - Oh God please help

## Features

- Beautiful interactive buttons for each step
- Personalized responses based on your answers
- Optional topic support (`/surrender my anxiety`)
- Compassionate, faith-based encouragement
- Private sessions (ephemeral-friendly)
- Fully open source

## Tech

- Python + discord.py
- Fully containerized with Docker + Docker Compose
- 100% Test-Driven Development (TDD)
- Pure unit tests

## Setup (Docker only)

1. **Clone the repo**
   ```bash
   git clone https://github.com/yourusername/sedona-surrender-bot.git
   cd sedona-surrender-bot
   ```

2. **Add your Discord bot token**
   ```bash
   cp .env.example .env
   # Edit .env and add your DISCORD_TOKEN
   ```

3. **Run the bot**
   ```bash
   docker compose up --build
   ```

4. **Invite the bot**  
   Use the link printed in the logs when the bot starts.

## Usage

In any Discord server where the bot is present:

```
/surrender
/surrender my worry about the future
```

The bot will walk you through the process using buttons.

## Development (TDD)

All development uses Docker:

```bash
# Run tests
docker compose run --rm bot pytest -v

# Or run a one-off test command
docker compose run --rm bot python -m pytest tests/ -v
```

### Running tests locally (optional, for AI agents)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

## Project Structure

```
.
├── bot/
│   ├── __init__.py
│   ├── bot.py           # Discord client + slash command + View
│   ├── main.py          # Entry point
│   └── surrender.py     # Pure logic + final message generator
├── tests/
│   ├── __init__.py
│   ├── test_bot.py
│   └── test_surrender.py
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── AGENTS.md
├── HUMAN_INSTRUCTIONS.md
├── README.md
└── LICENSE
```

## Environment Variables

See `.env.example`.

## License

MIT

---

Made with love and surrender. 🙏
