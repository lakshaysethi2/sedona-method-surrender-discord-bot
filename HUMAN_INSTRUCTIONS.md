# Human Instructions / Requirements

This file is a concise, structured summary of the human maintainer's requirements for this repository.

It intentionally replaces the older verbose prompt log. Durable agent workflow preferences should live in `AGENTS.md`.

Last updated: 2026-07-12

---

## 1. Project purpose

- Build and maintain an open-source Discord bot called **Sedona Method Surrender to God Helper Bot**.
- The bot helps users walk through a simple Surrender to God process inspired by the Sedona Method.
- Keep the project simple, maintainable, and friendly for AI-agent assistance.

---

## 2. Core bot flow

- Use the slash command:

```text
/sedona
```

- Optional topic input is allowed.
- The bot asks exactly these questions:

1. **Can I surrender this to God?**
   - Yes
   - No

2. **Do I want to surrender this to God?**
   - Yes
   - No

3. **When?**
   - Now
   - Later

- After question 3, the flow loops back to question 1.
- The loop should be endless until the message is deleted/self-destructs.
- Do not show step numbers unless specifically requested.

---

## 3. Message behaviour

- Use Discord buttons for answers.
- Only the user who started a session should be able to interact with that session.
- Do **not** send a final message, prayer, summary, affirmation, or completion text.
- Cleanup/delete bot messages instead of leaving extra messages behind.
- When a user starts a new `/sedona`, that user's previous active Sedona bot message should be deleted when possible.
- Bot messages should self-destruct after the configured inactivity delay.
- During testing, a short delay such as 15 seconds is acceptable.

---

## 4. Cleanup and persistence

- Self-destructs should be reliable and not flaky.
- Keep minimal cleanup state so the bot can attempt to delete old messages after restart.
- State should track only required metadata such as:
  - user id
  - channel id
  - message id
  - timestamp / updated metadata
- State file size should stay capped around 100 KB.
- Do not add a database.
- Use a local ignored state file/folder, currently:

```text
sessions/sedona_state.json
```

- `sessions/` should remain gitignored.

---

## 5. Docker and runtime preferences

- Use Docker and Docker Compose.
- Prefer Makefile commands:

```bash
make up
make down
make logs
make build
make test
```

- The maintainer prefers Docker commands to go through the Makefile when available.
- Do **not** use Docker named volumes for this project unless explicitly requested.
- The maintainer does not want project-specific volumes showing in:

```bash
docker volume ls
```

- Use repo-local bind-mounted files/folders for simple persistence.
- Avoid root-owned local state files where possible.

---

## 6. Logging requirements

- Logging should be quiet by default.
- Normal default:

```env
LOG_LEVEL=WARNING
DISCORD_LOG_LEVEL=WARNING
```

- Use `LOG_LEVEL=INFO` only when debugging cleanup/timer issues.
- Avoid noisy operational logs during normal use.
- Avoid stack traces for expected fallback paths.
- Keep enough warning/error logs to diagnose real failures.

---

## 7. Discord permissions and known limitation

For reliable cleanup, especially after restart, the bot should have channel/category permissions:

- View Channel
- Send Messages
- Use Application Commands
- Read Message History

If Discord returns `403 Missing Access`, the bot may still work through slash-command interaction responses, but restart cleanup by stored `channel_id/message_id` may not be possible without channel access.

---

## 8. Development requirements

- Keep changes small and easy to review.
- Avoid unnecessary dependencies or architecture changes.
- Use tests where practical.
- Use TDD where practical, but do not block urgent small fixes when logs clearly identify the problem.
- Update README when setup, runtime behaviour, permissions, logging, or cleanup state changes.
- Keep README accurate.

---

## 9. Agent workflow requirements

- The human maintainer makes commits.
- AI agents should not commit unless explicitly asked.
- If the maintainer says they made a commit, treat the latest commits as good/current work.
- When asked, pull latest before editing.
- If local agent changes exist before pulling, stash them rather than overwriting them.
- Stop appending every prompt verbatim to this file; keep it structured and concise.
- Put durable AI-agent behaviour and maintainer preferences in `AGENTS.md`.

---

## 10. Historical issues addressed

The project has previously needed fixes for:

- Slash command not responding.
- Discord `CommandSignatureMismatch`.
- Last-question button interaction failure.
- Removing final message output.
- Flaky self-destruct cleanup.
- Old messages not deleting when the same user starts a new `/sedona`.
- Cleanup state permission issues in Docker.
- Avoiding Docker named volumes.
- Excessive logs during normal use.
- README and agent guidance becoming outdated.
