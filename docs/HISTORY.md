# Development history

[Overview](../README.md) / [Architecture](ARCHITECTURE.md)

The project journal records 35 milestones from December 16 through 18, 2026. This repository begins with the v1.0 source snapshot. The earlier work below is reconstructed from those entries. The numbers identify journal entries, not Git commits.

## December 16 | Interaction design

| Entries | What changed | Reason |
| --- | --- | --- |
| 01-03 | A speaking circle gained a pause-sensitive glow, a navy background and a male English voice. | The initial white backdrop and synthetic delivery distracted from speech. |
| 04-06 | A ripple experiment gave way to a subtle rotating highlight on the ring. | The quieter effect kept the idle appearance visible during replies. |
| 07-09 | Selected a local conversation model, connected Ollama and filtered emoji from spoken responses. | The assistant needed to answer locally and keep speech plain. |
| 10-12 | Push-to-talk evolved into continuous conversation and a wake phrase. | Starting a conversation should not require a click. |
| 13-14 | Separated ending a conversation from changing the preferred wake setting. | A shutdown command should end the current interaction consistently. |

## December 16-17 | Actions, facts and sources

| Entries | What changed | Reason |
| --- | --- | --- |
| 15-17 | Introduced desktop commands, checked volume changes and added Spotify controls. | A fixed command list let supported actions run immediately. |
| 18-20 | Restored local startup, adjusted voice pacing, improved access to actions and added sourced facts. | A wrong answer about Denver Broncos championships exposed the limits of a small local model. |
| 21-23 | Added web search, moved the wake hint below the conversation and enabled foreground interruption. | Users needed to ask current questions and interrupt a long answer. |
| 24-25 | Added weather clarification and tested phrasing variations around NASA news. | A city should be requested when missing. Similar questions should reach the same route. |
| 26-27 | Synchronized captions with speech and added fallback news feeds after NVIDIA lookup failures. | The complete answer appeared too early, and natural variations could bypass live search. |

## December 17-18 | State, scheduling and Windows integration

| Entries | Release | Engineering decision |
| --- | --- | --- |
| 28-29 | 0.8 | Kept recent conversation separate from user-selected [saved memories](media/memory.png). Preserved source context for follow-ups. |
| 30 | 0.9 | Moved timers, alarms, reminders and scheduled actions into a SQLite-backed worker. |
| 31 | 0.9.1 | Added [one-turn clarification](media/clarify.png), indirect phrasing and fast paths for short acknowledgements. |
| 32 | 0.9.2 | Introduced voice speed, tone, answer length and six glow palettes. |
| 33-34 | 0.9.3-0.9.4 | Added a Windows tray, sign-in startup and optional background listening with a foreground handoff. |
| 35 | 1.0 | Packaged the runtime and local models, built a C# WebView2 host and installer, and recorded the [demo](media/NIKO-demo.mp4). |

## What was measured

- In three warm local requests per version, the median chat response for the exact phrase "Thanks, Niko!" fell from 462 ms to 1 ms after routing that phrase locally. This excludes transcription, playback and model-generated responses.
- A six-word voice sample lasted 2.8, 2.2 and 1.95 seconds at the 80%, 100% and 120% settings. All six word offsets stayed within each audio clip.
- The packaged engine synthesized a phrase and transcribed it successfully. An isolated Ollama process loaded the packaged Qwen3 model. The native window exposed all nine expected controls through Windows UI Automation.

## Remaining work

Benchmark wake accuracy in noisy rooms and measure time to first audio across multiple computers. Validate a clean installation on another Windows PC before wider distribution.

## 36 to 38 | From source release to voice demo

36. Prepared a public source tree, architecture diagram and clean checkout tests. [Original typed demo](media/NIKO-demo.mp4)
37. Published the repository and verified Windows CI and video access.
38. Shipped the 1.1 interface, performance panel, cached confirmations and installer upgrade flow. Recorded a [voice session](media/NIKO-1.1.mp4) and documented [measurements](PERFORMANCE.md).

## 39 to 41 | A countdown inside the globe

39. Added a countdown for the next timer or reminder. Tested priority, cancellation and reload with an isolated schedule. The [new demo](media/NIKO-1.1.1.mp4) shows live CPU usage, a local AI explanation, an online lookup and a workout reminder.
40. Wrote a portfolio story about the original idea and lessons from testing conversational follow-ups.
41. Prepared the 1.1.1 public source and demo. The [1.1 benchmarks](PERFORMANCE.md) remain separate from the [seven turns in this recording](session-1.1.1.json).

## Versions 1.2 through 2.0

| Version | Development decision |
| --- | --- |
| 1.2 to 1.4 | Added local performance readings, editable routines and analysis of a user-selected screen region. |
| 1.5 | Homework uses the saved Study routine. A floating globe keeps the assistant accessible. |
| 1.6 | Added quiet alerts and tested multiple ways of requesting Study and Workout. The reminder briefing now reads each item in order. |
| 1.7 | Added local time-of-day patterns with a minimum of three distinct days and a per-routine reset. |
| 1.8 | A wrong quarterback answer led to separating the depth chart from the last game's starting lineup. Breathing triggered unwanted prompts, leading to a speech detector and adjustable sensitivity. |
| 1.9 | Introduced a planner that checks the schedule before committing a timer and resamples high resource usage. |
| 2.0 | Added opt-in searchable conversations, prepared speech during read-only checks and recorded the schedule conflict demo. |

The v2.0 portfolio snapshot was prepared on December 20, 2026. Private journal captures and installed schedules were kept outside this repository.
