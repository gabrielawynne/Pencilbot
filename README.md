<div align="center">

<img src="logo.svg" alt="Pencilbot logo" width="150">

# Pencilbot

**An always-on helper for one Discord server.**
Auto-reactions, server logs, a food-channel AI, weekly winners, and daily weather.

[**System design**](DESIGN.md) · [Features](#features) · [Commands](#commands) · [Setup](#setup)

</div>

## Features

- **Food Channel AI** — after 4 off-topic messages in the food channel, an AI posts a witty nudge back to food
- **Auto Reactions** — thumbs up/down added to media in vote channels; hearts added in heart channels
- **Server Logging** — logs member joins/leaves, voice activity, message edits/deletes, role changes, and reactions
- **Weekly Winner** — automatically finds and announces the most-liked post in a vote channel on a schedule
- **Daily Weather** — 6 am forecast (high, low, rain chance) for a configured city, via Open-Meteo
- **Moderation** — bulk delete messages by count or time window, `!warn` with a per-member warning record, `!warnings` to flip through them, and a `!warnboard` leaderboard

## Commands

### General
| Command | Description |
|---|---|
| `!ping` | Check if the bot is alive |
| `!pfp [user]` | Show yours or someone else's profile picture |
| `!smiley` | :) |
| `!version` | Show the bot version |
| `!weather` | Today's forecast for the configured city |
| `!help [section]` | Show all commands, or a specific category |

### Moderation
| Command | Description |
|---|---|
| `!mop <amount>` | Delete up to 100 messages in the current channel |
| `!mop recent [minutes]` | Delete messages from the last N minutes (default: 5) |
| `!warn @member <reason>` | Warn a member and record it (allowed users only) |
| `!warnings [@member]` | Flip through a member's warnings with buttons, newest first (defaults to you) |
| `!warnboard` | Top 10 most-warned members in the server (alias `!warnlb`) |

### Logging
| Command | Description |
|---|---|
| `!setlog <channel_id>` | Set the server event log channel |
| `!unsetlog` | Remove the server event log channel |
| `!setvclog <channel_id>` | Set the voice log channel |
| `!unsetvclog` | Remove the voice log channel |
| `!setlogcolor <event> <hex>` | Change the embed color for a log event |
| `!logcolors` | Show all current log event colors |

Log events: `member_join`, `member_leave`, `voice_join`, `voice_leave`, `voice_move`, `message_delete`, `message_edit`, `bulk_delete`, `role_add`, `role_remove`, `nickname_change`, `reaction_add`, `reaction_remove`

### Weekly Winner
| Command | Description |
|---|---|
| `!weeklysource #channel` | Set the vote channel to pull the winner from |
| `!weeklypost #channel` | Set the channel where the winner gets announced |
| `!weeklymsg <text>` | Set the announcement message (use `{winner}` for the mention) |
| `!weeklytime <day> <HH:MM>` | Schedule the weekly post (e.g. `friday 18:00`, Central time) |
| `!weeklytest [days]` | Manually trigger the weekly winner post |

### Admin
| Command | Description |
|---|---|
| `!setfoodchannel <channel_id>` | Set the food channel |
| `!setweatherchannel <channel_id>` | Set where the daily 6 am forecast is posted |
| `!setweathercity <city>` | Look up and save the forecast location |
| `!cost` | Show OpenAI API token usage and estimated cost |
| `!r` / `!restart` | Restart the bot |

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Create a `.env` file:
   ```
   DISCORD_TOKEN=your_token_here
   OPENAI_API_KEY=your_key_here
   ```

3. Run the bot:
   ```
   python main.py
   ```
