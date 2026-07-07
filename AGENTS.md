# AI Agents Maintenance Guide

This project is maintained by AI agents. Follow these instructions carefully to keep the codebase consistent, clean, and in line with requirements.

## Core Principles
- Always review `HUMAN_INSTRUCTIONS.md` before making any changes. Append *every* new human instruction verbatim to it.
- Use Test-Driven Development (TDD): Write tests **first**, then implement code to pass them. Never write implementation without failing tests.
- Keep it **simple**. Prefer minimal dependencies. No unnecessary complexity.
- Use Docker + Docker Compose exclusively for running, testing, building. Never assume local Python install outside container.
- Make **good commits**: Descriptive, atomic, conventional commit style (e.g., `feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- All changes must be done inside the Docker environment when testing/running.
- Preserve exactly what the human wrote in HUMAN_INSTRUCTIONS.md.
- Open-source ready: Good README, clear structure, LICENSE (MIT).
- The bot helps users through the Sedona Method adapted "Surrender to God" process using exactly the 3 specified questions.

## Required Project Files
- `HUMAN_INSTRUCTIONS.md`: Append verbatim every human message/prompt.
- `AGENTS.md`: This file. Keep up-to-date.
- `README.md`: Full instructions.
- `.gitignore`, `.dockerignore`
- `Dockerfile`, `docker-compose.yml`
- `.env.example`
- Source code in `/app` (inside container) under `bot/`
- Tests: `tests/` directory. Use pytest.
- Always run tests via Docker Compose.

## Workflow for Changes (TDD + AI Agents)
1. Read `HUMAN_INSTRUCTIONS.md` (append any new instructions).
2. Identify feature or change.
3. **Write failing tests first** (TDD).
4. Run tests in Docker (expect fail).
5. Implement minimal code to pass tests.
6. Run tests again → pass.
7. Update docs / README if needed.
8. Commit with good message.
9. Add any new human instructions to HUMAN_INSTRUCTIONS.md immediately.
10. Use `docker compose` for everything: `docker compose up`, `docker compose run --rm bot pytest`, etc.

## Bot Functionality (Core)
The bot asks **exactly** these 3 questions with options:
1. Can I surrender it to God? 
   - Yes
   - No
2. Do I want to surrender it to God?
   - Yes
   - No
3. When?
   - Now
   - Later
   - Oh God please help

Flow:
- Triggered by `/surrender [optional: topic]`
- Guide user step-by-step using Discord Buttons.
- Provide helpful, compassionate, encouraging responses based on answers.
- Simple session state handling per interaction.
- End with affirmation / prayer / release encouragement.
- Keep no long-term persistence (in-memory for simplicity).

## Tech Stack (Simple)
- Python 3.12+
- discord.py (2.x)
- pytest + pytest-asyncio for tests
- No database (keep simple)
- Docker + Compose

## Running / Development
- `docker compose up --build`
- `docker compose run --rm bot pytest -v`
- To add .env: User adds DISCORD_TOKEN etc.
- For testing inside container: `docker compose run --rm bot pytest`

## Commit Guidelines
- Use: feat, fix, test, docs, chore, refactor
- Example: `feat(bot): implement surrender question 1 flow`
- Always run full test suite before commit.
- Commit small and often.

## Important
- If human gives new instructions, immediately append EXACT original text to HUMAN_INSTRUCTIONS.md.
- This file (AGENTS.md) may be updated by AI but should stay aligned.
- Do not over-engineer. Simplicity first.
- Project complete: 24 tests passing, full bot implemented with TDD.

Last updated: 2026-07-08
