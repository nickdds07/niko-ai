# NIKO 2.0 | Windows voice assistant

I asked NIKO to help me study for 45 minutes. A workout reminder was due in 30. NIKO checked the schedule, made a 29-minute plan and verified the timer before telling me it was running.

[**Watch the 1:50 walkthrough**](docs/media/NIKO-2.0.mp4)  /  [Chapters](docs/WALKTHROUGH.md)  /  [Captions](docs/media/NIKO-2.0.srt)  /  [Architecture](docs/ARCHITECTURE.md)  /  [Measurements](docs/PERFORMANCE.md)  /  [Development journal](docs/HISTORY.md)

![NIKO displaying the schedule, focus timer and practice question from the recorded session](docs/media/live-plan.png)

The walkthrough covers eight tasks, from enabling voice activation to finding a saved conversation. Jump to **1:12** to see how NIKO plans around a workout reminder. Gold outlines highlight the controls. Labels distinguish scripted narration from recorded app replies. The video uses sample data, synthetic microphone input and typed requests, with processing waits shortened. [Original voice benchmark timings](docs/session-2.0.json) come from a separate microphone test.

## What I built

| Capability | Implementation |
| --- | --- |
| Voice and desktop | A C# WebView2 host, a Windows tray service and a Canvas globe with word-timed captions |
| Goal planning | [Python planner](agentic.py) for exam prep, performance diagnosis and dated news briefings |
| Local inference | Whisper for speech, Qwen3 through Ollama for text, Qwen3-VL for selected images and Kokoro for speech output |
| Reliable actions | [Single-use steps](routines.py), cancellation and a [SQLite scheduler](schedule_local.py) |
| Context | [Follow-ups](context_engine.py), [routine patterns](proactive.py) and optional [searchable transcripts](sessions.js) |

## Why the timer matters

The planner checks the next reminder and any active timer, then divides the available time between recall, practice and review. Before creating a timer it reads the schedule again. A newly conflicting reminder can stop that step. A replayed step cannot start another timer. [See the regression cases](tests/test_agentic.py).

The language model can draft a practice question. Python decides which operations are available and checks the results. Free-form answers can still be wrong. The app labels unverified answers and offers source links for supported web lookups.

## Run the tests

On Windows with 64-bit Python 3.12, run the following from a clean source checkout.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For a working voice assistant, follow the [runtime setup](docs/SETUP.md). For the native window and installer, see the [Windows build notes](windows/README.md). This source snapshot excludes the installer, private data and model weights.

## Project background

Nikos designed the workflows, tested the assistant and directed its interaction design. OpenAI Codex assisted with implementation, debugging, test automation and packaging. [The project history](docs/HISTORY.md) documents that process.

Testing covered one Windows PC. A separate clean-machine install and code signing remain open. This portfolio repository contains source and demo media. Private user data, model weights and the offline installer are excluded.
