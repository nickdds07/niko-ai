# NIKO | Windows voice assistant

NIKO turns spoken or typed requests into local conversations, reminders and Windows actions. A Python service keeps schedules running when the C# desktop window closes. Speech recognition, voice synthesis and chat can all run on the computer.

[**Watch the 99-second demo**](docs/media/NIKO-1.1.1.mp4)  /  [Architecture](docs/ARCHITECTURE.md)  /  [Development history](docs/HISTORY.md)  /  [Setup](docs/SETUP.md)

[![NIKO 1.1.1 demo cover. Select to open the MP4.](docs/media/cover-1.1.1.png)](docs/media/NIKO-1.1.1.mp4)

In the demo, NIKO reads live CPU usage, explains a processor using a kitchen analogy, finds a NASA headline and identifies the source on follow-up. The recording uses synthetic voice commands and real responses. Processing waits are shortened. [View the seven original response times](docs/session-1.1.1.json).

## What's new in 1.1.1

The globe now shows a [workout reminder](docs/media/workout-1.1.1.png) counting down. Start a [shorter timer](docs/media/timer-1.1.1.png) and it takes priority. Both stay in the schedule. The countdown updates once a second and returns after reopening the app.

The spoken CPU reading covers the whole computer. The [performance panel](docs/media/performance-1.1.1.png) tracks NIKO's Python service and time to first audio. [See the benchmark methodology](docs/PERFORMANCE.md).

## One request, two turns

> **User**  Remind me to work out.
>
> **NIKO**  When should I remind you?
>
> **User**  In thirty minutes.

NIKO holds the unfinished request for one turn. Once it has a valid time, it writes the reminder to SQLite. If the user switches topics, the pending request expires. [See the scheduled reminder](docs/media/schedule-1.1.1.png) or follow the implementation in [conversation.py](conversation.py) and [schedule_local.py](schedule_local.py).

## Architecture

![NIKO architecture showing foreground and background input, local routing, storage, speech and optional online services](docs/architecture.svg)

| Capability | Implementation |
| --- | --- |
| Desktop and tray | C# WinForms, WebView2, Python and Windows notification APIs |
| Speech and captions | Whisper, Kokoro ONNX, Web Audio and Canvas |
| Conversation | Qwen3 1.7B through Ollama, bounded history and explicit saved memories |
| Tasks | SQLite scheduling, recurring alarms and a fixed set of Windows actions |
| Current information | Dated news feeds, weather lookups and source links |

Background voice is opt-in. While enabled, it processes microphone audio locally to recognize the wake phrase. Desktop commands can run immediately. News, weather and web searches send queries to external providers. [Read the data flow and limitations](docs/ARCHITECTURE.md).

## Run the checks

Use Windows x64 and Python 3.12. These checks use temporary databases, simulated audio and mocked services. Model files are unnecessary.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For a working voice assistant, follow the [runtime setup](docs/SETUP.md). For the native window and installer, see the [Windows build notes](windows/README.md). This source snapshot excludes the installer, private data and model weights.

## Project background

Built as an AI-assisted portfolio project. The author defined the use cases, tested voice behavior and directed the interaction design. OpenAI Codex assisted with implementation, debugging, packaging and test automation. The [development history](docs/HISTORY.md) traces the project through version 1.1.1.

The application was tested on one Windows PC. The Windows workflow is included for repeatable source checks. A clean-machine installer test and code signing remain open work.
