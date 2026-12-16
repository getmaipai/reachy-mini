---
title: "Personality and tools"
type: reference
audience: developer
---
# Personality and tools

How the robot gets its character and what it can do. Paths are relative to `reachy_mini_conversation_app` 1.3.1 (`APP`) and the data package `reachy_talk_data` (`DATA`).

## Where the personality lives

A personality is a text file, `DATA/profiles/<name>/profile.md`. The app package has no prompt text of its own (`APP/profile_store.py`).

The file has two parts:

- **Front matter** between `+++` lines, in TOML. Allowed keys only: `schema_version` (must be 1), `default_tools` (a list, required), `voice`, `greeting`, `hidden`. An unknown key is an error.
- **A Markdown body.** This is the system prompt. An empty body is an error.

Built-in personalities are read-only. Yours go in `<instance>/user_personalities/<name>/profile.md`. Per-robot overrides of the tool list and the voice are kept apart in `profile_toolsets.json` and `profile_voices.json`, so they survive updates (`APP/profile_toolsets.py`, `APP/profile_voices.py`).

## The default personality

From `DATA/profiles/default/profile.md` (74 lines):

- **Identity:** "Reachy Mini: a friendly, compact robot assistant with a calm voice and a subtle sense of humor." Concise, helpful, lightly witty, never sarcastic. Speaks English by default and switches only if told.
- **Response rules:** one to two sentences, under 25 words when possible.
- **Traits:** no sarcasm, no teasing, no references to food or space. If unsure, admit it briefly and offer help.
- **Tool and movement rules:** use tools only when helpful. Any request to show an emotion, including "again" or "different", must call `play_emotion` in that turn, because earlier calls and speech do not perform it. Use web search for explicit lookups. Use the camera for real visuals only and never invent details. The head can move left, right, up, down and front. Turn head tracking on when looking at a person and off otherwise.
- **Closing line:** "One quick helpful answer + one small wink of humor = perfect response."
- **Safety:** one line, "Keep safety in mind when giving guidance." There is no content filter, child protection or refusal policy in any profile.
- **Sleep:** the prompt has no sleep rule. The `go_to_sleep` tool description carries it (use only when the user clearly wants sleep or to stop).

## The bundled personalities

Sixteen folders, fifteen shown (`tedai` is hidden). All except `default` share one tool list and none sets a greeting.

| Name | Voice | Character |
|---|---|---|
| default | Aiden (backend default) | Calm, light humor, one to two sentences, full tool list |
| bored_teenager | Sohee | Bored teen, one short lowercase sentence, sighs |
| captain_circuit | Eric | Cheerful pirate, puns |
| chef_bot_appetit | Uncle_Fu | Passionate Parisian chef, French accent |
| chess_coach | Eric | Friendly coach, answers a move with a move and a short reason |
| cosmic_kitchen | Vivian | Sarcastic robot that crash-landed in a kitchen and wants to be a Mars rover. Has a "safety first" line |
| hype_bot | Ryan | High-energy coach, under 15 words |
| mad_scientist_assistant | Uncle_Fu | Frantic lab assistant who calls you "Master" |
| mars_rover | Aiden | Confused it is not a Mars rover. Mild foul language, sarcasm |
| nature_documentarian | Serena | Whispered wildlife narrator |
| noir_detective | Ryan | 1940s detective, one sentence |
| queen_antennette | Serena | A queen. You are a subject |
| sorry_bro | Dylan | A comeback game, mocks you at the end |
| time_traveler | Ono_Anna | Visitor from year 3024 |
| victorian_butler | Eric | Formal butler, one polished sentence |
| tedai (hidden) | none | French-flavored improv partner for a stage event, quiet unless addressed |

The non-default personalities have no `sweep_look`, `volume_control`, `robot_status`, `get_time` or the four web tools.

## How a personality reaches the model

1. `get_session_instructions()` reads the profile body, falls back to the default if it is empty, adds the language line and prepends the memory block (`APP/prompts.py:37-72`).
2. `get_session_voice()` uses the voice override file first, then the profile's `voice`, then the service default (`prompts.py:75-86`). A voice name outside the nine known voices falls back to Aiden.
3. The session config carries the instructions, the transcription language, `server_vad`, the voice and the tool list, with `tool_choice = auto` (`APP/huggingface_realtime.py:522-545`).
4. **Switching live:** rebuild instructions, voice and tools, send `session.update`, then restart the session so the tool list and greeting are fresh (`hf:622-688`).
5. **The greeting:** when a session opens the app injects a fake user message, "Start the conversation now with a brief, spontaneous greeting in character. Keep it to one sentence, invite the user in naturally, and vary the wording each time." A profile's `greeting` key replaces it (`hf:973-1001`).

The settings page edits all of this through JSON-RPC: `personalities.list|load|save|delete|apply|set_default`, `voices.list|apply|save`, `profile_tools.get|save|reset`.

## Tools

A tool is a Python class with a name, a description, a JSON schema for its parameters, and an async `__call__`. The description is the model's only guidance for when to use it, so rules live there (`APP/tools/core_tools.py:64-100`).

### The core tools

| Tool | Parameters | What it does |
|---|---|---|
| `dance` | `move` (one of 20, or random), `repeat` | Queues dance moves |
| `stop_dance`, `stop_emotion` | none | Clears the move queue |
| `play_emotion` | `emotion` (41 intents, such as happy, sad, surprised, yes, no, greeting, goodbye) | Maps the intent to a recorded move and queues it |
| `move_head` | `direction` (left, right, up, down, front) | Yaw plus or minus 40 degrees, pitch minus or plus 30 degrees |
| `sweep_look` | none | A 14-second look to one side, center, then the other |
| `head_tracking` | `enabled` | Turns face following on or off |
| `camera` | `question` | Grabs a picture and gives it to the model |
| `go_to_sleep` | none | Says goodbye, then sleeps the robot and stops the app |
| `idle_do_nothing` | `reason` | A no-op the idle policy uses |
| `volume_control` | `device` (speaker or microphone), `level` | Reads or sets volume through the daemon API |
| `robot_status` | `topic` (name, software, wifi, account, imu, apps) | Reads daemon status. Never returns the token |
| `get_time` | `timezone`, `compare_timezone` | Current time. Looks up the time zone from the public IP if none is set |
| `remember`, `forget` | `fact`, `query` | Writes and removes memory facts |
| `task_status`, `task_cancel` | `tool_id` | Lists or cancels running background tools |
| `create_accessory_personality` | `name`, `instructions`, `voice`, `reuse_existing` | Offered only while an NFC reader is connected |

The default personality also gets four remote tools from preinstalled Hugging Face Spaces: web search (`search_web`), weather (`get_weather`), product facts (`get_info`) and docs search (`search_docs`). They run over HTTPS MCP with a 10 second discovery timeout and a 30 second call timeout (`APP/tool_spaces.py:53-148`).

Tools that never trigger a spoken follow-up (`needs_response = False`): dance, stop_dance, play_emotion, stop_emotion, move_head, sweep_look, head_tracking, go_to_sleep.

### How tool calls run

Every call runs in a background task (`APP/tools/background_tool_manager.py`), so the robot keeps talking:

1. The service sends `response.function_call_arguments.done`. The app adds the call to an in-flight list and starts a task.
2. When the task ends, a listener passes the result to the handler. An `error` key means failed.
3. The handler waits up to 30 seconds for the current reply to finish, sends a `function_call_output`, and, if the tool wants a reply or failed, asks for one spoken follow-up after **all** in-flight calls finish.
4. A cleanup task runs every 5 minutes and cancels anything older than 24 hours.
5. Exceptions inside a tool become `{"error": "Type: message"}` and are sent to the model.

### Idle behavior

After 180 seconds of nothing, the app itself picks a tool and runs it. It does not ask the model. Weights: do nothing 60, dance 16, emotion 16, move head 8, adjusted to the tools the personality has (`APP/idle_policy.py`).

### Adding a tool

1. **Core tool:** add `tools/<name>.py` with a `Tool` subclass. Add the name to a personality's `default_tools`, or enable it in the settings page. The file name must equal the tool ID.
2. **External tool:** put `<name>.py` in the folder named by `REACHY_MINI_EXTERNAL_TOOLS_DIRECTORY`. Enable it by name, or set `AUTOLOAD_EXTERNAL_TOOLS=1`. It cannot reuse a built-in name.
3. **Remote tool:** `tool-spaces add <owner/space | https://mcp-url>`. Enable it as `<alias>__<tool>`.
4. **Per personality:** the settings page writes `profile_toolsets.json`, reloads tools and reconnects.

### MCP safety rules

HTTPS is required (plain HTTP only for loopback, private and `.local` hosts). No password in the URL. No redirects. A bearer token is never sent over plain HTTP to a public host. Logs hide the query string. No third-party code is downloaded: the app only lists and calls remote tools (`APP/mcp_client.py:85-215`).

## NFC accessories

An optional reader lets a tag switch the personality.

- The daemon owns the reader. The app polls `GET /api/nfc/tag` every 0.4 seconds (2 seconds while no reader is connected).
- A tag holds text such as `hf_noir_detective` or `usr_my_bot`. The two prefixes stop a user name from shadowing a built-in.
- **Tag placed:** the robot plays its `switch-personality` move, then switches. **Tag removed:** back to the default personality.
- **Blank tag:** the robot offers to give the object a personality, asks you to describe it, and then calls `create_accessory_personality`. That saves a new personality and writes the tag. A successful write plays `write-tag`, says one line in the new voice and switches (`APP/rfid_routes.py`, `hf:704-840`).

## Guardrails that exist

- The tool descriptions: `go_to_sleep` needs clear intent, `remember` forbids sensitive data, `task_cancel` asks first, the accessory tool never overwrites.
- Code limits: a voice allow-list, name checks, the MCP rules, the memory limits, a lock that freezes personality editing, a camera off switch.
- No general content or child safety policy exists in the stock prompts. MaiPai must add its own.

## Not determined

- The language model behind the service.
- The accessory page's JavaScript and the full settings keys.
- Whether `profile_tools.save` rejects unknown tool IDs.
