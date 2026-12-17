# AI Agents Maintenance Guide

This file has two parts:

1. **General working preferences** — reusable across the maintainer's other projects.
2. **Current project-specific notes** — only for this Sedona Discord bot.

---

# 1. General working preferences

These are the maintainer's general preferences and can be copied to other projects.

## Commits, pushes, and merge requests

We increasingly rely on AI agents to deliver work as merge requests, so agents are allowed — and expected — to commit, push, and open PRs/MRs.

- **Commit your work.** When changes are complete (or the user asks), commit to the current working branch with a clear, conventional message that summarizes the change and references related issues/PRs (e.g. `Add middle forgiveness question (issue #2)`).
- **Push only to the branch you are already working on.** Never push to `master`/`main` or other protected branches, and do not create new unrelated branches.
- **Open a pull/merge request** from the working branch into the default branch. Include a short description: a summary of the change, what validation you ran, and any caveats (e.g. files that could not be pushed due to token/permission limits).
- Treat any commits the user has already made as the source of truth; rebase or avoid overwriting them rather than clobbering their work.
- Do not force-push to shared branches unless explicitly asked.
- Keep changes focused: avoid bundling unrelated work into one commit/PR unless the user asks.

## Git workflow

- Check `git status` before editing.
- If the user asks to pull, fetch/pull latest first.
- If local agent changes exist, stash them before pulling/resetting so the maintainer's work is not overwritten.
- After changes, show `git diff --stat` and summarize changed files.
- Commit, push to the working branch, and open a PR/MR (see "Commits, pushes, and merge requests" above).

## Change style

- Keep changes **small, practical, and easy to review**.
- Prefer the smallest patch that fixes the problem.
- Do not over-engineer.
- Avoid adding new dependencies, services, databases, or architectural complexity unless explicitly requested.
- Preserve recent human-made changes unless the human asks to revert them.

## Documentation and instruction files

- **Do not append every prompt to `HUMAN_INSTRUCTIONS.md` anymore.** It became too large.
- Keep durable preferences in `AGENTS.md` instead.
- Update `README.md` when runtime behaviour, setup, commands, environment variables, logging, permissions, or troubleshooting steps change.

## Docker and Makefile preferences

- Prefer project Makefile commands when available, such as:

```bash
make build
make up
make down
make logs
make test
```

- Avoid raw Docker commands if the project provides Makefile wrappers.
- **No Docker named volumes** unless the human explicitly asks for them.
- The maintainer does not want project-specific entries appearing in:

```bash
docker volume ls
```

- Prefer repo-local bind-mounted folders for simple persistence when needed.

## Logging preferences

- Logging should be quiet by default.
- Use `WARNING` as the default normal-use log level.
- Use `INFO` temporarily for debugging.
- Avoid stack traces for expected fallback paths.
- Keep enough logs to diagnose failures, but avoid noisy logs during normal operation.

## Validation

- Validate with the project's preferred test command when possible.
- If full tests cannot run in the environment, run the smallest useful validation, such as syntax checks.
- Clearly say what validation was run and what could not be run.

---

# 2. Current project-specific notes

This section applies only to this `surrender-bot` repository.

## Project summary

This is a Discord bot using Python and `discord.py`. It provides `/sedona` and `/forgive` slash commands that guide a user through repeating question flows with buttons, plus `/remindme` to set `/sedona` + `/forgive` practice goals and send DM reminders with progress.

## Current bot behaviour

The bot currently uses the `/sedona` and `/forgive` slash commands.

### `/sedona`

It asks exactly these questions:

1. `Can I surrender this to God?`
   - Yes
   - No
2. `Do I want to surrender this to God?`
   - Yes
   - No
3. `When?`
   - Now
   - Later

### `/forgive`

It asks exactly these questions:

1. `In the name of Jesus Christ, can I forgive this?`
   - Yes
   - No
2. `In the name of Jesus Christ, do I want to forgive this?`
   - Yes
   - No
3. `When?`
   - Now
   - Later

### Flow requirements

- After the last question, loop back to question 1 endlessly.
- Do **not** send a final message, affirmation, prayer, or summary.
- Cleanup bot messages instead of leaving final text behind.
- Only the user who started a session may press its buttons.
- When the same user starts a new `/sedona` or `/forgive`, delete that user's previous active bot message if possible (cleanup state is shared between the two commands).
- Bot messages self-destruct after the configured inactivity delay.
- Keep minimal cleanup state so restart cleanup can work where Discord permissions allow it.
- Use shared code between `/sedona` and `/forgive` to avoid duplication (`bot/session.py`, `bot/views.py`).

## Runtime state

- Cleanup state lives at `sessions/sedona_state.json` on the host.
- Inside the container, this is `/app/sessions/sedona_state.json`.
- The file stores only small metadata:
  - user id
  - channel id
  - message id
  - updated timestamp
- Keep the state file capped around 100 KB.
- Practice reminder state lives at `sessions/reminders_state.json` (user ids, timestamps, goal settings only; no message content), capped around 100 KB.
- `sessions/` is gitignored.
- If permissions break, advise:

```bash
sudo chown -R $(id -u):$(id -g) sessions
```

## Discord permissions expectations

For reliable cleanup, especially after restart, the bot should have these permissions in the relevant channel/category:

- View Channel
- Send Messages
- Use Application Commands
- Read Message History

If Discord returns `403 Missing Access`, code can log/fallback where possible, but restart cleanup by `channel_id/message_id` may not be possible without channel access.

## Project logging

Normal use should be quiet:

```env
LOG_LEVEL=WARNING
DISCORD_LOG_LEVEL=WARNING
```

Use this while debugging cleanup/timer behaviour:

```env
LOG_LEVEL=INFO
DISCORD_LOG_LEVEL=WARNING
```

## Tech stack

- Python 3.12+
- discord.py 2.x
- Docker + Docker Compose
- pytest + pytest-asyncio
- No database

## Project workflow for agents

1. Check `git status` and recent commits.
2. If the user asks to pull, fetch/pull latest first. Stash local agent work if needed.
3. Inspect the current files before editing.
4. Make the smallest possible change.
5. Validate with Docker/Makefile where available:

```bash
make test
```

If Docker is unavailable in the environment, at minimum run syntax checks when possible:

```bash
python -m py_compile bot/bot.py bot/session.py bot/views.py bot/surrender.py bot/forgive.py
```

6. Show `git diff --stat` and summarize changed files.
7. Commit, push to the working branch, and open a pull request (or when the user asks).

## Project commands

```bash
make build
make up
make down
make logs
make test
```

## Important project files

- `AGENTS.md`: durable AI-agent guidance and human preferences.
- `README.md`: user-facing setup, runtime, logging, permissions, and troubleshooting docs.
- `bot/`: bot source code.
  - `bot/bot.py`: Discord client, slash commands, flow orchestration.
  - `bot/session.py`: shared session state and message cleanup.
  - `bot/views.py`: shared Discord UI views.
  - `bot/surrender.py`: `/sedona` question definitions.
  - `bot/forgive.py`: `/forgive` question definitions.
- `tests/`: pytest tests.
- `sessions/`: local runtime cleanup state, gitignored.
- `.env.example`: sample environment variables.

Last updated: 2026-07-16 (agents may now commit, push, and open merge requests)
