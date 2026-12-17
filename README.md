# Sedona Method Surrender to God Helper Bot

A simple Discord bot that guides users through a short, repeating "Surrender to God" flow inspired by the Sedona Method.

## What the bot does

- Provides `/sedona` and `/forgive` slash commands.
- Provides `/remindme` to set a practice goal (default 200 `/sedona` + `/forgive` in the last 12 hours) and get DM reminders with progress.
- Shows one interactive Discord message with buttons.
- Walks the user through the questions for the chosen flow.
- Loops back to question 1 after the last question, so the user can keep going.
- Self-destructs the bot message after a short period of inactivity.
- Deletes a user's previous active bot message when that same user starts a new `/sedona` or `/forgive` (cleanup is shared between the two commands).
- Keeps a tiny cleanup state file so old messages can still be cleaned up after a bot restart.

## The questions

The bot currently asks:

1. **Can I surrender this to God?**
   - Yes
   - No

2. **Do I want to surrender this to God?**
   - Yes
   - No

3. **When?**
   - Now
   - Later

After question 3, the flow returns to question 1.

## The forgiveness questions

The `/forgive` command asks:

1. **In the name of Jesus Christ, can I forgive this?**
   - Yes
   - No

2. **In the name of Jesus Christ, do I want to forgive this?**
   - Yes
   - No

3. **When?**
   - Now
   - Later

After question 3, the flow returns to question 1.

## Discord permissions

For best reliability, give the bot these permissions in the channel/category where `/sedona` is used:

- View Channel
- Send Messages
- Use Application Commands
- Read Message History

If the bot does not have normal channel access, Discord may still allow slash-command interaction messages, but restart cleanup by `channel_id/message_id` can fail with `403 Missing Access`.

## Setup

### 1. Clone the repo

```bash
git clone https://gitlab.com/lakshaynz/surrender-bot.git
cd surrender-bot
```

### 2. Create `.env`

```bash
cp .env.example .env
```

Edit `.env` and set:

```env
DISCORD_TOKEN=your_discord_bot_token_here
```

Optional logging settings:

```env
LOG_LEVEL=WARNING
DISCORD_LOG_LEVEL=WARNING
```

Useful values:

- `DEBUG` — very noisy, use only when debugging.
- `INFO` — operational logs such as timers and cleanup attempts.
- `WARNING` — quieter default, warnings/errors only.
- `ERROR` — errors only.

## Running

Use the Makefile helpers:

```bash
make build
make up
make logs
```

Stop the bot:

```bash
make down
```

Run tests:

```bash
make test
```

The Makefile creates and checks the local `sessions/` directory before running Docker.

## Runtime state and cleanup

The bot stores a small JSON cleanup state file at:

```text
sessions/sedona_state.json
```

Inside the container this is:

```text
/app/sessions/sedona_state.json
```

This file tracks only minimal cleanup metadata:

- user id
- channel id
- message id
- updated timestamp

The state file is capped at 100 KB. It is not a database and does not store conversations.

Practice reminders use `sessions/reminders_state.json`, storing only user ids, practice timestamps, and goal settings (no message content), also capped at 100 KB.

The `sessions/` folder is gitignored.

If you get a permission error for `sessions/`, run:

```bash
sudo chown -R $(id -u):$(id -g) sessions
```

Then restart:

```bash
make down
make up
```

## Docker notes

This project intentionally does **not** use Docker named volumes. You should not need to see a Sedona-specific volume in:

```bash
docker volume ls
```

The repo itself is bind-mounted into the container:

```yaml
./:/app
```

The bot is run as your host UID/GID through Docker Compose so it can write to `./sessions` without root-owned files.

## Usage

In Discord:

```text
/sedona
/sedona topic: anxiety about tomorrow
/forgive
/forgive topic: anger about the meeting
/remindme set
/remindme set goal:50 hours:6 every_minutes:30
/remindme status
/remindme stop
```

`/remindme set` defaults to 200 `/sedona` + `/forgive` in the last 12 hours, with a DM reminder every 60 minutes. `/remindme status` shows progress and `/remindme stop` removes the goal and reminder.

The bot posts the form and the user clicks buttons to continue. After inactivity, the message self-destructs.

Starting a new `/forgive` will clean up a previous `/sedona` message for the same user, and vice versa.

## Development

Primary commands:

```bash
make build
make up
make down
make logs
make test
```

Manual Docker equivalents, if needed:

```bash
docker compose build
docker compose up -d
docker compose logs -f
docker compose down -t1
docker compose run --rm bot pytest -v
```

## Project structure

```text
.
├── bot/
│   ├── __init__.py
│   ├── bot.py           # Discord client, slash commands, flow orchestration
│   ├── main.py          # Entry point
│   ├── session.py       # Shared session state and message cleanup
│   ├── surrender.py     # /sedona question definitions and pure helpers
│   ├── forgive.py       # /forgive question definitions and pure helpers
│   ├── reminders.py     # /remindme goals, timestamps, and DM reminders
│   └── views.py         # Shared Discord UI views
├── tests/
├── sessions/            # Local runtime cleanup state, gitignored
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── .env.example
├── requirements.txt
├── README.md
└── LICENSE
```

## License

MIT
