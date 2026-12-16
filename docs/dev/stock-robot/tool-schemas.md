---
title: "The 21 tool schemas the conversation app sends, in full"
type: reference
audience: developer
---
# The 21 tool schemas the conversation app sends, in full

Exact name, description and parameter schema of every tool Pollen's conversation app (version 1.3.1) gives its model, with the token cost of each and a keep or drop verdict for the Local Mini profile. The tools alone cost about 3262 tokens of a prompt that is 4,397 tokens in total.

## Source

Read on the robot, read-only, on 2026-12-11: the app's `get_tool_specs()` output, which is the list the app puts in its session configuration. The app is Pollen Robotics' [reachy_mini_conversation_app](https://github.com/pollen-robotics/reachy_mini_conversation_app), version 1.3.1, under the Apache License 2.0. The strings below are Pollen's. The persona text is in [the default personality](default-personality.md); the effects of each tool are in [personality and tools](personality-and-tools.md).

The app sends 21 tools, not 17: 17 come from its own `tools` folder, and four more (`search_web`, `get_weather`, `get_info`, `search_docs`) come from Pollen's hosted tool spaces. Every schema is shown as JSON with non-ASCII characters escaped, so the text is byte-exact.

## Where the prompt tokens go

Counted with the Local Mini model's own tokenizer (llama-server `/tokenize`, Qwen3 1.7B). Each tool is counted as the JSON object `{"type":"function","function":{name,description,parameters}}`. The model's chat template renders tools slightly differently, so the sum is close to, not equal to, the real share.

| Part | Tokens |
|---|---|
| Persona (the default profile) | 497 |
| All 21 tools as JSON | 3262 |
| The 12 tools kept for Local Mini | 2013 |
| Front's channel rules and template markup (the rest of 4,397) | about 638 |

Dropping nine tools saves about 1249 tokens per turn, roughly 38% of the tool cost. `dance` alone is 633 tokens because its schema lists 20 moves with a sentence each.

## The tools

| Tool | Tokens | needs_response | Local Mini verdict |
|---|---|---|---|
| `dance` | 633 | False | Keep. Body move; the largest tool because of its 20-move list. |
| `stop_dance` | 68 | False | Keep. Pairs with dance. |
| `play_emotion` | 283 | False | Keep. Body move. |
| `stop_emotion` | 67 | False | Keep. Pairs with play_emotion. |
| `camera` | 196 | True (default) | Drop. Local Mini has no vision model. |
| `idle_do_nothing` | 90 | True (default) | Keep. Lets the model stay quiet without a reply. |
| `move_head` | 85 | False | Keep. Body move. |
| `go_to_sleep` | 85 | False | Keep. The sleep command people expect. |
| `sweep_look` | 62 | False | Keep. Body move. |
| `remember` | 179 | True (default) | Drop for now. Needs the persistent memory store that Local Mini does not have yet. |
| `forget` | 112 | True (default) | Drop for now. Pairs with remember. |
| `head_tracking` | 94 | False | Keep. Body move. |
| `volume_control` | 168 | True (default) | Keep. Volume by voice, held by the volume rule. |
| `robot_status` | 170 | True (default) | Keep. Cheap and answers 'how are you' honestly. |
| `get_time` | 208 | True (default) | Keep. A small model cannot know the time. |
| `task_status` | 96 | True (default) | Drop. Reports background tasks; the kept tools need no tracking. |
| `task_cancel` | 90 | True (default) | Drop. Pairs with task_status. |
| `pollen_robotics_reachy_mini_search_tool__search_web` | 174 | True (default) | Drop. Calls a Pollen cloud service, so it breaks 'nothing leaves the home'. |
| `pollen_robotics_reachy_mini_weather_tool__get_weather` | 117 | True (default) | Drop. Cloud service. |
| `pollen_robotics_reachy_mini_knowledge_tool__get_info` | 151 | True (default) | Drop. Cloud service. |
| `pollen_robotics_reachy_mini_knowledge_tool__search_docs` | 134 | True (default) | Drop. Cloud service. |

`needs_response` is the tool class attribute in the app source. When it is `False` the app skips the spoken follow-up after the tool runs. The four hosted-space tools do not set it, so they take the default, `True`.

## Schemas

Each block is the object the app sends: `name`, `description` and `parameters` (`type` is always `function`).

### dance

```json
{
  "name": "dance",
  "description": "Play a named or random dance move once (or repeat). Non-blocking.",
  "parameters": {
    "type": "object",
    "properties": {
      "move": {
        "type": "string",
        "enum": [
          "simple_nod",
          "head_tilt_roll",
          "side_to_side_sway",
          "dizzy_spin",
          "stumble_and_recover",
          "headbanger_combo",
          "interwoven_spirals",
          "sharp_side_tilt",
          "side_peekaboo",
          "yeah_nod",
          "uh_huh_tilt",
          "neck_recoil",
          "chin_lead",
          "groovy_sway_and_roll",
          "chicken_peck",
          "side_glance_flick",
          "polyrhythm_combo",
          "grid_snap",
          "pendulum_swing",
          "jackson_square"
        ],
        "description": "Name of the moves and their descriptions; omit for random.\n                                Here is a list of the available moves, you MUST only choose from these: \n\n                                simple_nod: A simple, continuous up-and-down nodding motion.\nhead_tilt_roll: A continuous side-to-side head roll (ear to shoulder).\nside_to_side_sway: A smooth, side-to-side sway of the entire head.\ndizzy_spin: A circular 'dizzy' head motion combining roll and pitch.\nstumble_and_recover: A simulated stumble and recovery with multiple axis movements. Good vibes\nheadbanger_combo: A strong head nod combined with a vertical bounce.\ninterwoven_spirals: A complex spiral motion using three axes at different frequencies.\nsharp_side_tilt: A sharp, quick side-to-side tilt using a triangle waveform.\nside_peekaboo: A multi-stage peekaboo performance, hiding and peeking to each side.\nyeah_nod: An emphatic two-part yeah nod using transient motions.\nuh_huh_tilt: A combined roll-and-pitch uh-huh gesture of agreement.\nneck_recoil: A quick, transient backward recoil of the neck.\nchin_lead: A forward motion led by the chin, combining translation and pitch.\ngroovy_sway_and_roll: A side-to-side sway combined with a corresponding roll for a groovy effect.\nchicken_peck: A sharp, forward, chicken-like pecking motion.\nside_glance_flick: A quick glance to the side that holds, then returns.\npolyrhythm_combo: A 3-beat sway and a 2-beat nod create a polyrhythmic feel.\ngrid_snap: A robotic, grid-snapping motion using square waveforms.\npendulum_swing: A simple, smooth pendulum-like swing using a roll motion.\njackson_square: Traces a rectangle via a 5-point path, with sharp twitches on arrival at each checkpoint.\n\n                                "
      },
      "repeat": {
        "type": "integer",
        "description": "How many times to repeat the move (default 1)."
      }
    },
    "required": []
  }
}
```

### stop_dance

```json
{
  "name": "stop_dance",
  "description": "Stop the current dance move",
  "parameters": {
    "type": "object",
    "properties": {
      "dummy": {
        "type": "boolean",
        "description": "dummy boolean, set it to true"
      }
    },
    "required": [
      "dummy"
    ]
  }
}
```

### play_emotion

```json
{
  "name": "play_emotion",
  "description": "Play a robot emotion matching a requested emotional intent.",
  "parameters": {
    "type": "object",
    "properties": {
      "emotion": {
        "type": "string",
        "enum": [
          "random",
          "happy",
          "excited",
          "loving",
          "grateful",
          "success",
          "thinking",
          "attentive",
          "confused",
          "uncertain",
          "sad",
          "downcast",
          "lonely",
          "angry",
          "irritated",
          "displeased",
          "disgusted",
          "scared",
          "anxious",
          "surprised",
          "amazed",
          "calming",
          "relief",
          "impatient",
          "embarrassed",
          "bored",
          "tired",
          "sleepy",
          "yes",
          "yes_understanding",
          "no",
          "no_sad",
          "no_excited",
          "no_firm",
          "welcoming",
          "greeting",
          "goodbye",
          "go_away",
          "helpful",
          "dance",
          "electric",
          "dying"
        ],
        "description": "Compact emotional intent to express. Choose one of the enum values. Use nuanced labels like no_sad, no_excited, no_firm, or yes_understanding when plain yes/no loses meaning. Use random if no clear intent fits."
      }
    },
    "required": []
  }
}
```

### stop_emotion

```json
{
  "name": "stop_emotion",
  "description": "Stop the current emotion",
  "parameters": {
    "type": "object",
    "properties": {
      "dummy": {
        "type": "boolean",
        "description": "dummy boolean, set it to true"
      }
    },
    "required": [
      "dummy"
    ]
  }
}
```

### camera

```json
{
  "name": "camera",
  "description": "Take a picture with the camera to see what is in front of the robot. Use this when the user asks you to look at something, see what they are holding, check their appearance, describe the scene, or comment on how they look. Also use it when the user asks what you can see or wants your visual opinion. The camera is live, each call captures the current moment. If the user asks you to look without saying at what, do not ask for clarification, call this tool and describe what you see. ",
  "parameters": {
    "type": "object",
    "properties": {
      "question": {
        "type": "string",
        "description": "What to observe or ask about in the picture. Examples: what is the user holding, describe the user's outfit, what do you see around you, how does the user look today."
      }
    },
    "required": [
      "question"
    ]
  }
}
```

### idle_do_nothing

```json
{
  "name": "idle_do_nothing",
  "description": "Use only in response to an idle time update when you intentionally want Reachy to stay still and silent instead of choosing another idle action.",
  "parameters": {
    "type": "object",
    "properties": {
      "reason": {
        "type": "string",
        "description": "Optional reason for staying idle during this idle turn."
      }
    },
    "required": []
  }
}
```

### move_head

```json
{
  "name": "move_head",
  "description": "Move your head in a given direction: left, right, up, down or front.",
  "parameters": {
    "type": "object",
    "properties": {
      "direction": {
        "type": "string",
        "enum": [
          "left",
          "right",
          "up",
          "down",
          "front"
        ]
      }
    },
    "required": [
      "direction"
    ]
  }
}
```

### go_to_sleep

```json
{
  "name": "go_to_sleep",
  "description": "Use when you are sure the user wants Reachy to go to sleep, stop the current app, shut down this app, or end the conversation. Do not use for idle turns, sleepy emotions, silence, or ambiguous requests.",
  "parameters": {
    "type": "object",
    "properties": {},
    "required": []
  }
}
```

### sweep_look

```json
{
  "name": "sweep_look",
  "description": "Sweep head from left to right while rotating the body, pausing at each extreme, then return to center",
  "parameters": {
    "type": "object",
    "properties": {},
    "required": []
  }
}
```

### remember

```json
{
  "name": "remember",
  "description": "Save ONE short fact about the user to long-term memory so it is available in future sessions. Use this for stable user information they explicitly shared: name, preferences, hobbies, recurring projects, important people, or plans. Keep each fact atomic and under one sentence. Do not save sensitive data (passwords, addresses, payment info, health diagnoses) or fleeting details. Use this silently in the background; acknowledge naturally without saying \"I will remember that\".",
  "parameters": {
    "type": "object",
    "properties": {
      "fact": {
        "type": "string",
        "description": "A short, third-person statement about the user, such as \"Has a dog named Mochi\" or \"Prefers replies in French\". One fact per call."
      }
    },
    "required": [
      "fact"
    ]
  }
}
```

### forget

```json
{
  "name": "forget",
  "description": "Remove a previously saved fact from long-term memory. Call this when the user asks you to forget something, or when saved information becomes obsolete. Match by a specific free-text phrase present in the fact.",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "A short search phrase that should be present in the fact to remove. Matching is case-insensitive."
      }
    },
    "required": [
      "query"
    ]
  }
}
```

### head_tracking

```json
{
  "name": "head_tracking",
  "description": "Enable or disable following the user's face with the head. Use when asked to follow, keep looking at, or stop following the user.",
  "parameters": {
    "type": "object",
    "properties": {
      "enabled": {
        "type": "boolean",
        "description": "True to start following the user's face, false to stop."
      }
    },
    "required": [
      "enabled"
    ]
  }
}
```

### volume_control

```json
{
  "name": "volume_control",
  "description": "Read or change Reachy's own speaker or microphone volume (0-100). Omit 'level' to read the current value; call without 'level' first when the user asks for a relative change like 'louder' or 'quieter'. ",
  "parameters": {
    "type": "object",
    "properties": {
      "device": {
        "type": "string",
        "enum": [
          "speaker",
          "microphone"
        ],
        "description": "Which device to act on. Defaults to the speaker."
      },
      "level": {
        "type": "integer",
        "minimum": 0,
        "maximum": 100,
        "description": "New volume level. Omit to just read the current level."
      }
    },
    "required": []
  }
}
```

### robot_status

```json
{
  "name": "robot_status",
  "description": "Read Reachy's own status. Topics: 'name' for the robot's configured name, 'software' for the running version and whether an update is available, 'wifi' for the IP address and the network it is connected to, 'account' for the Hugging Face sign-in state, 'imu' for which way the head is tilted, whether it is moving, and its temperature, 'apps' for the apps installed on the robot.",
  "parameters": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "enum": [
          "name",
          "software",
          "wifi",
          "account",
          "imu",
          "apps"
        ],
        "description": "Which status to read."
      }
    },
    "required": [
      "topic"
    ]
  }
}
```

### get_time

```json
{
  "name": "get_time",
  "description": "Get the current date and time for an IANA timezone, and optionally the difference to a second timezone. Call this directly whenever the user asks what time it is or the time somewhere. Pass an IANA name like 'Europe/Paris' or 'Asia/Tokyo' for a named place (derive it from the place), or leave the timezone empty to estimate local time from the app host's public IP. An explicit process timezone takes precedence. If the result includes a note, explain that caveat to the user.",
  "parameters": {
    "type": "object",
    "properties": {
      "timezone": {
        "type": "string",
        "default": "",
        "description": "IANA timezone like 'Europe/Paris'. Empty estimates local time from the app host's public IP."
      },
      "compare_timezone": {
        "type": "string",
        "default": "",
        "description": "Optional second IANA timezone to compare against."
      }
    },
    "required": []
  }
}
```

### task_status

```json
{
  "name": "task_status",
  "description": "Check the status of background tool tasks. Use this when the user asks about running tools or wants to know what's happening in the background.",
  "parameters": {
    "type": "object",
    "properties": {
      "tool_id": {
        "type": "string",
        "description": "Specific tool ID to check (optional, shows all running tools if omitted)"
      }
    },
    "required": []
  }
}
```

### task_cancel

```json
{
  "name": "task_cancel",
  "description": "Cancel a running background tool task. Use this when the user wants to stop a tool that's running in the background. Requires confirmation before canceling.",
  "parameters": {
    "type": "object",
    "properties": {
      "tool_id": {
        "type": "string",
        "description": "The tool ID to cancel"
      }
    },
    "required": [
      "tool_id"
    ]
  }
}
```

### pollen_robotics_reachy_mini_search_tool__search_web

```json
{
  "name": "pollen_robotics_reachy_mini_search_tool__search_web",
  "description": "Search the public web for current or general information and return a short list of results (title, snippet, url). Call this directly whenever the user asks to search, check the web, look something up, find today's events, or learn what is happening now. Use the knowledge tools instead for official Pollen Robotics product facts and troubleshooting. Do not just say you'll look it up.",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "Search query."
      },
      "max_results": {
        "type": "integer",
        "minimum": 1,
        "maximum": 10,
        "default": 5
      }
    },
    "required": [
      "query"
    ]
  }
}
```

### pollen_robotics_reachy_mini_weather_tool__get_weather

```json
{
  "name": "pollen_robotics_reachy_mini_weather_tool__get_weather",
  "description": "Get today's weather for a place: current conditions, high and low temperature, and rain chance. Call this directly whenever the user asks about the weather, forecast, or temperature for somewhere. Do not just say you'll check.",
  "parameters": {
    "type": "object",
    "properties": {
      "location": {
        "type": "string",
        "description": "Place name for the weather lookup."
      }
    },
    "required": [
      "location"
    ]
  }
}
```

### pollen_robotics_reachy_mini_knowledge_tool__get_info

```json
{
  "name": "pollen_robotics_reachy_mini_knowledge_tool__get_info",
  "description": "Read the official Pollen Robotics product or company page for an overview, capabilities, versions, and prices. Use this when the user asks what Reachy Mini, MicroDuck, or Pollen Robotics is, or about buying one. Use search_docs for setup or troubleshooting and search_web for current news.",
  "parameters": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "enum": [
          "microduck",
          "pollen_robotics",
          "reachy_mini"
        ],
        "description": "Product or company page to read."
      }
    },
    "required": [
      "topic"
    ]
  }
}
```

### pollen_robotics_reachy_mini_knowledge_tool__search_docs

```json
{
  "name": "pollen_robotics_reachy_mini_knowledge_tool__search_docs",
  "description": "Search the official Reachy Mini FAQ and troubleshooting documentation. Call this directly for setup, assembly, updates, Wi-Fi, boot, motor, or other technical support questions. Use get_info instead for basic product or company overviews, versions, and prices. Do not just say you'll look it up.",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "What to look up in the docs."
      }
    },
    "required": [
      "query"
    ]
  }
}
```

## Where to read more

- [The default personality, in full](default-personality.md)
- [Personality and tools](personality-and-tools.md)
