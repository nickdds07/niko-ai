# Running NIKO from source

[Overview](../README.md) / [Windows bundle](../windows/README.md)

## Choose a starting point

- **Review the project** with the [v2 demo](media/NIKO-2.0.mp4). No installation is required.
- **Run the regression suite** with the commands in the [README](../README.md). These tests do not require a microphone, Ollama, model downloads or the desktop installer.
- **Run the assistant** on Windows x64 using the steps below. The source distribution does not include model weights.

## 1. Prepare Python

Use Python 3.12 x64 and a writable checkout. In PowerShell, from the repository root, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Prepare local inference

Install Ollama for Windows and start its local service. Run `ollama pull qwen3:1.7b` and, for screen analysis, `ollama pull qwen3-vl:2b-instruct`. Verify both names with `ollama list`. The API must be reachable on `127.0.0.1:11434`.

Supply compatible speech assets from sources you trust and are authorized to use. The paths below are relative to this checkout. They are ignored by Git.

```text
.voice-tools/
  config.json
  model.onnx
  voices.bin
  timed.onnx                 optional timing graph
engine/
  whisper-base.en/
    config.json
    model.bin
    tokenizer.json
    vocabulary.txt
```

Use a CTranslate2 export of Whisper base English for faster-whisper. For Kokoro, the ONNX graph needs `tokens`, `style` and `speed` inputs, 24 kHz output, a matching `vocab` in config.json and a NumPy voice archive containing `bm_george` and `bm_fable`. Different model exports can use incompatible interfaces.

For the original graph layout, install `onnx` in the virtual environment and run `prepare_timings.py` from the root. This exposes an existing duration tensor in a separate file. If the tensor is unavailable, omit timed.onnx to use approximate timing.

## 3. Start and verify

Exit any other running NIKO instance from its tray menu to free port 8765. Then run

```powershell
.\.venv\Scripts\python.exe -B launch.py
```

The development launcher opens the interface in your browser. The compiled desktop shell uses the same local service. To check scheduling without touching a real application, type "Remind me to review my notes", then "In ten minutes". Verify the entry in Schedule and cancel it.

If startup fails, inspect startup-errors.log locally. Exclude personal details before sharing an error report. The tray menu controls exit and background listening. Check [architecture and privacy](ARCHITECTURE.md) before enabling voice.

## Distribution

This is a source snapshot for portfolio review. The installer and third-party model files are excluded. No public redistribution license has been selected for the project. Third-party code and models remain subject to their respective terms.
