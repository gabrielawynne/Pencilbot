# discordbot: System Design

How the bot is put together, what was chosen, why, and what I'd change next.

## The problem

A Discord server wants a few always-on helpers: react to media, log what happens, keep a food channel on topic, crown a weekly "best post," post a daily forecast, and give mods some tools. All of it has to run in **one process** that stays connected to Discord around the clock, and features need to be addable without touching the others.

## Architecture

```
                 Discord Gateway (WebSocket, push events)
                                │
                     ┌──────────▼──────────┐
                     │ main.py: Bot        │   discord.py commands.Bot, prefix "!"
                     │  setup_hook()       │── loads every cog ──┐
                     │  bot.config (dict)  │                     │
                     └──────────┬──────────┘                     │
        ┌───────────────┬───────┴──────┬──────────────┬──────────▼─────┐
   cogs/reactions   cogs/logging   cogs/food_review  cogs/weekly   cogs/weather …
   (on_message)     (on_member_*,  (on_message →     (commands +   (tasks.loop
                     on_voice_*,    OpenAI)           history scan) 24h)
                     on_message_*)
        └───────────────┴──────┬───────┴──────────────┴────────────────┘
                     ┌─────────▼─────────┐        ┌──────────────────────┐
                     │ config.json       │        │ scheduler.py         │
                     │ (all settings +   │◄───────│ weekly_scheduler()   │
                     │  runtime state)   │        │ asyncio background   │
                     └───────────────────┘        │ task                 │
                                                  └──────────────────────┘
```

Everything runs on **one asyncio event loop**: Discord events, commands, the weekly scheduler and the weather loop all take turns on a single thread.

## Decisions

### 1. discord.py with cogs

**Cogs** are discord.py's plugin unit: a class that groups related commands and event listeners. Each lives in `cogs/<name>.py` with an `async def setup(bot)` entry point, and `main.py` loads them in `setup_hook`.

**Why:** each feature is isolated in one file. Adding weather meant adding `cogs/weather.py` and one `load_extension` line. Nothing else changed. Cogs can also be reloaded at runtime.

**Alternative:** one big `main.py` with every handler. Simpler at 100 lines, but painful at 1,300 lines across 10 features.

### 2. Prefix commands (`!command`)

The bot uses classic `!` prefix commands, which need the privileged **Message Content intent** (`intents.message_content = True`).

**Why:** quick to write, easy to type, and the bot already needs message content anyway, because the food channel and the reactions read messages.

**Tried and reverted:** `/warn` was briefly a slash command (commit `8eff34d`), then moved back to `!warn` (`e8988dd`). Slash commands need registration and syncing with Discord, which is overhead for a single-user command.

**Tradeoff:** slash commands give autocomplete, typed arguments, and per-command permissions in Discord's UI. Prefix commands are invisible until you know them, hence the custom `!help`.

### 3. One JSON file for config and state

`config.py` keeps a `DEFAULT_CONFIG` dict. `load_config()` reads `config.json` and merges it over the defaults, so **every key always exists** even after new features add new keys. Saving writes the whole dict back.

**Why:** zero setup, with no database server or schema. It's human-readable, so you can fix a channel ID by hand. It's fine for one server and small data.

**What lives there:** channel IDs, schedule settings, log colors, and *runtime state* (OpenAI token usage counters).

**Separate file:** warnings go in `warnings.json` (git-ignored), because they're per-member moderation records, not settings.

### 4. Background scheduling with plain asyncio

`scheduler.py` runs a forever-loop as an `asyncio.create_task`:
1. Read config. If the weekly post isn't fully configured, check again in 60 seconds.
2. Compute the next target day and time and `await asyncio.sleep(seconds_until_then)`.
3. Post, by invoking the `weeklytest` command with a 7-day window.

The weather cog uses discord.py's `tasks.loop(hours=24)` helper for the same job.

**Why sleep-until:** it costs nothing while waiting (sleeping coroutines don't use CPU) and needs no cron or external scheduler.

**Reusing a command as the job:** the scheduler calls the same code path as `!weeklytest`, so "test it manually" and "it runs on schedule" can never drift apart.

### 5. Weekly winner: scan history, count 👍

`weeklytest` walks the vote channel's history for the last N days. For each human post it takes the 👍 count **minus 1**, because the bot adds the first 👍 itself through the reactions cog. Ties go to the newer post. The winner is announced with a jump link, the caption, and re-uploaded attachments.

**Why compute on demand:** there's no vote tracking to keep in sync, and Discord already stores the reactions. The cost is one history scan per week, which is cheap.

### 6. OpenAI for the food channel (and cost tracking)

The food channel counts consecutive non-image messages. On the 4th, it sends the recent off-topic lines to `gpt-4o-mini` and posts a witty redirect. The model is used only on the streak, not on every message, so it's cheap.

- **Sync SDK in an async bot:** the OpenAI client is blocking, so the call is wrapped in `asyncio.to_thread`. Without that, the whole bot would freeze while waiting on the API. This is the single most important asyncio rule: never block the event loop.
- **Fallback:** if the API fails, a fixed message is sent instead.
- **Cost visibility:** every response's token usage is added to `config.json`, and `!cost` turns that into dollars using the model's per-million-token prices.
- **History:** meals used to get AI ratings. That was removed (`ae53027`) and only the on-topic nudging remains.

### 7. Logging via embeds and per-event colors

The logging cog listens for joins and leaves, voice moves, edits, deletes and role changes, and posts **embeds** to a log channel through `utils.send_log`. Colors are configurable per event (`!setlogcolor`), so you can scan the log channel by color.

**Raw events:** bulk deletes use `on_raw_bulk_message_delete`. The non-raw event only fires for messages still in the bot's cache, so the raw version catches everything.

### 8. Weather from Open-Meteo

The forecast comes from Open-Meteo: free, **no API key**, JSON over HTTP via `aiohttp` (async, so it doesn't block the event loop). One request per day.

### 9. Secrets in `.env`

`DISCORD_TOKEN` and `OPENAI_API_KEY` load from `.env` with `python-dotenv`. `.env` is git-ignored. Channel IDs in `config.json` aren't secrets, so that file is committed.

### 10. Restart in place

`!restart` calls `os.execv(sys.executable, …)`, which replaces the running process with a fresh copy of itself. It's a quick way to pick up code changes on a host without a process manager.

## What I'd change next

Real issues found while writing this. Each one is a good thing to learn from:

1. **Daylight saving bug.** `CENTRAL = timezone(timedelta(hours=-6))` is a *fixed* offset, but Central time is UTC-5 for half the year. From March to November, scheduled posts happen an hour off. **Fix:** `zoneinfo.ZoneInfo("America/Chicago")`, which knows the DST rules.
2. **Lost updates between two copies of config.** Most cogs change `bot.config` in memory and save it. The weekly commands instead `load_config()` a *fresh copy from disk*, change it, and save that. Whichever saves last wins, so for example a token-usage save can undo a `!weeklytime` change. **Fix:** one source of truth. Always use `bot.config` and `bot.save_config()`.
3. **Shallow default merge.** `DEFAULT_CONFIG.copy()` copies only the top level, so the nested `log_colors` dict is shared with the defaults. A new color key added to the defaults later won't be merged into an existing `log_colors`. **Fix:** `copy.deepcopy` and a recursive merge.
4. **Runtime state in a committed file.** Token counters live in `config.json`, so the file changes every time the bot talks to OpenAI, and git always shows it as modified. **Fix:** split it into `config.json` (committed settings) and `state.json` (git-ignored).
5. **A command that doesn't exist.** `!weeklysource` tells you to run `!votechannel add #channel`, but there's no such command, so vote and heart channels can only be set by editing `config.json`. **Fix:** add `!votechannel` / `!heartchannel` add/remove commands.
6. **Missing `requirements.txt`** (now added).

## Concepts to study

- **asyncio event loop:** cooperative multitasking, and why one blocking call freezes everything (`asyncio.to_thread`).
- **Discord Gateway and intents:** push-based events over a WebSocket, and why reading message content is privileged.
- **Plugin architecture:** cogs as a real-world example of loading modules by name.
- **Time zones vs UTC offsets:** the DST bug above.
- **Read-modify-write races:** the two-copies config problem is the same bug databases solve with transactions.
- **LLM cost control:** call the model on events, not on every message, and meter tokens.
