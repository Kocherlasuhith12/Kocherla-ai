# Voice-command routing: heldout-rules+llm-gemma3-4b (2026-12-20)

Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these
numbers are an upper bound until commands from real users are added.

- Commands: **39/45** routed to the right action and arguments
- Conversation wrongly turned into an action: **2/5**
- Routed by: {'rules': 40, 'llm': 6, 'none': 4}
- LLM router calls: 7, median 8.36 s, max 16.696 s

| Group | Correct |
|---|---|
| conversation | 3/5 |
| en/script | 12/15 |
| hi/mixed | 1/1 |
| hi/roman | 4/4 |
| hi/script | 8/8 |
| te/mixed | 1/1 |
| te/roman | 5/6 |
| te/script | 8/10 |

## Errors

| Text | Expected | Got | Router |
|---|---|---|---|
| can you play some old hindi songs | {"tool": "media_play", "args": {"query": "old hindi"}} | tool:media_play{'query': 'old hindi songs'} | llm |
| make it quieter | {"tool": "volume_change", "args": {"delta": -10}} | none | none |
| find lo-fi beats on youtube | {"tool": "youtube_open", "args": {"query": "lo-fi beats"}} | tool:youtube_open{'query': 'fi beats'} | rules |
| పాటను ఆపు | {"tool": "media_control", "args": {"action": "pause"}} | tool:media_control{'action': 'stop'} | rules |
| తర్వాత పాట పెట్టు | {"tool": "media_control", "args": {"action": "next"}} | tool:media_play{'query': 'తర్వాత', 'shuffle': False} | rules |
| edaina song pettu | {"tool": "media_play", "args": {"query": ""}} | tool:media_play{'query': 'edaina', 'shuffle': False} | rules |
| my friend told me to open a bakery | null | tool:open_app{'app': 'chrome'} | llm |
| which is better, spotify or youtube music? | null | tool:youtube_open{'query': 'spotify vs youtube music'} | llm |
