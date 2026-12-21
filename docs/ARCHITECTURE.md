# How NIKO handles a request

[Project overview](../README.md) / [History](HISTORY.md)

![NIKO architecture](architecture.svg)

## The v2 request path

```mermaid
flowchart TD
    UI[WebView2 window] -->|Text or local PCM| P[Python loopback service]
    Tray[Tray listener] --> P
    P --> V[Whisper and speech detector]
    V --> R[Request routing]
    P -->|Typed text| R
    R --> G[Goal planner]
    R --> C[Context and follow-ups]
    G -->|One-use steps| S[(SQLite schedule)]
    G --> H[System readings]
    C --> W[Dated public sources]
    R --> L[Local Ollama models]
    G --> A[Spoken result and plan]
    C --> A
    L --> A
    A --> K[Kokoro and timed captions]
    K --> UI
    UI -->|Opt-in only| T[(Local transcript history)]
```

The diagram above the flowchart shows the original host boundaries. The workflow adds a planner with three goal families. The foreground can fetch read-only results and prepare the next audio clip while speaking. It waits for the current narration before dispatching a timer. Stop cancels the remaining steps and leaves completed actions in place.

## Process boundaries

[The Windows host](../windows/Niko.cs) starts the local service, waits for readiness and navigates WebView2 to `http://127.0.0.1:8765/`. The same interface can run in a browser. A named mutex and event let another launch bring the existing desktop window forward. [The tray controller](../tray.py) runs in the service process, so closing the interface leaves timers active. Exit NIKO stops the assistant service. Ollama can continue as a separate process on port 11434.

## From microphone to reply

1. [orb.js](../orb.js) collects short audio frames through [an AudioWorklet](../mic-buffer.js). Foreground voice activity and silence thresholds delimit a turn. Text input bypasses transcription.
2. [niko.py](../niko.py) transcribes speech locally. A wake-only request must match the wake phrase before conversation begins. Speech detection during foreground playback allows an interruption after sustained speech.
3. The current request passes through clarification, scheduling, supported commands, weather, facts and search handling. General conversation falls through to Ollama. Model text is never submitted to the desktop command dispatcher.
4. Kokoro returns speech and word timings. The client reveals captions against the playback clock. The audio analyser changes the ring's brightness independently of word timing.

## Why a short-lived clarification matters

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Interface
    participant R as Request handler
    participant DB as SQLite
    U->>UI: Remind me to rehearse my demo
    UI->>R: Incomplete reminder
    R-->>UI: Ask for a time and retain pending item
    U->>UI: In thirty minutes
    UI->>R: Reply and pending item
    R->>DB: Store confirmed reminder
    R-->>UI: Confirm the due time
```

The interface clears the pending value before each request. Only a recognized time completes the operation. A fresh command can still run on its own merits. This prevents an unrelated answer from silently completing an old request.

## Microphone ownership

The optional [background listener](../background_voice.py) uses [Windows audio input](../windows_mic.py). Visible pages renew a six-second presence lease every two seconds. A hidden page releases its lease. The listener checks that the tray is active, the desktop is unlocked and no visible page holds a lease. A change in ownership invalidates the previous listening cycle.

Background input pauses during recognition and playback. Follow-up listening expires after 20 seconds. Background conversations have separate temporary history and cannot interrupt spoken playback. Wake detection can mishear nearby speech, including media. Disable background voice in the tray when appropriate.

## Data and operational limits

| Data | Location and lifetime |
| --- | --- |
| Conversation | Up to ten recent foreground exchanges, trimmed further for long prompts. Reload or end the conversation to clear it. |
| Transcript history | Off by default. The app profile holds up to 30 sessions with 40 completed turns each, including text derived from foreground voice input. Search and deletion run locally. Ending a conversation clears active context. Saved history requires a separate deletion. |
| Routine times | First successful start per routine each day for up to 28 days. Disable or clear in Personalization. |
| Images | Screen analysis uses a selected region or file. A separate web lookup sends search terms only. |
| Saved preferences | Browser or WebView2 local storage, scoped to the profile. Explicitly saved notes can be included in local model prompts. Avoid secrets. |
| Schedules | Local SQLite database. The scheduler requires an awake PC and a running service. Late desktop tasks are skipped after one minute. |
| Background setting | Local JSON file. Listening is off by default. |
| Search | Public queries go to external providers. Article dates indicate publication time, which can differ from event time. |

The HTTP service checks the expected host and POST origin. These checks do not authenticate other local programs. Keep the service on loopback. The [desktop handler](../desktop.py) recognizes a fixed set of commands. Supported commands act immediately, so use the assistant only on a trusted machine.
