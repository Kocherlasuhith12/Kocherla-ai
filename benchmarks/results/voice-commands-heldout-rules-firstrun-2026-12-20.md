# Voice-command routing: heldout-rules (2026-12-20)

Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these
numbers are an upper bound until commands from real users are added.

- Commands: **36/45** routed to the right action and arguments
- Conversation wrongly turned into an action: **0/5**
- Routed by: {'rules': 40, 'llm': 0, 'none': 10}

| Group | Correct |
|---|---|
| conversation | 5/5 |
| en/script | 9/15 |
| hi/mixed | 1/1 |
| hi/roman | 4/4 |
| hi/script | 8/8 |
| te/mixed | 1/1 |
| te/roman | 5/6 |
| te/script | 8/10 |

## Errors

| Text | Expected | Got | Router |
|---|---|---|---|
| can you play some old hindi songs | {"tool": "media_play", "args": {"query": "old hindi"}} | none | none |
| I want to listen to music | {"tool": "media_play", "args": {"query": ""}} | none | none |
| hold the music | {"tool": "media_control", "args": {"action": "pause"}} | none | none |
| turn it up | {"tool": "volume_change", "args": {"delta": 10}} | none | none |
| make it quieter | {"tool": "volume_change", "args": {"delta": -10}} | none | none |
| find lo-fi beats on youtube | {"tool": "youtube_open", "args": {"query": "lo-fi beats"}} | tool:youtube_open{'query': 'fi beats'} | rules |
| పాటను ఆపు | {"tool": "media_control", "args": {"action": "pause"}} | tool:media_control{'action': 'stop'} | rules |
| తర్వాత పాట పెట్టు | {"tool": "media_control", "args": {"action": "next"}} | tool:media_play{'query': 'తర్వాత', 'shuffle': False} | rules |
| edaina song pettu | {"tool": "media_play", "args": {"query": ""}} | tool:media_play{'query': 'edaina', 'shuffle': False} | rules |
