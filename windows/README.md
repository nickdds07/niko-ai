# Building a Windows bundle

Use an x64 Windows development machine with the .NET Framework C# compiler and WebView2 Runtime. The build script uses NuGet to fetch the WebView2 1.0.2903.40 SDK. The release tested on the author's PC used Python 3.12, a private speech dependency folder and CPU Ollama binaries.

1. Use a clean, full Python 3.12 x64 installation with the standard Windows DLLs. Exit any active virtual environment. Check that python.exe on PATH points to that base interpreter.
2. From the repository root run `python -m pip install --target .voice-tools -r requirements.txt`. Create engine/speech-libs for additional runtime dependencies. Prepare the model files described in [Setup](../docs/SETUP.md). The ONNX build tool is optional if you already have timed.onnx.
3. Stage ollama.exe under engine/Ollama/ and its CPU libraries under engine/Ollama/lib/ollama/. Copy the Qwen3 1.7B and Qwen3-VL 2B Instruct manifests and all referenced blobs under engine/models/ using Ollama's original folder structure. Do not commit these files.
4. Use a clean checkout without an existing release directory. In PowerShell run `.\windows\build.ps1`. The script compiles NIKO.exe, builds a ZIP and embeds the ZIP's SHA-256 in the installer. Keep the ZIP next to NIKO-Setup-2.0.exe under release/2.0.0/. The repository version of Setup targets the current user's local Programs folder.
5. With port 11468 free, run `.\release\2.0.0\NIKO\runtime\python.exe -E -s -B windows\check_bundle.py`. It synthesizes and transcribes a phrase, then starts a temporary Ollama instance with the bundled model and shuts it down after the test.

The package is unsigned. Review third-party model and runtime licenses before distributing binaries. The test workflow only exercises the lightweight regression suite. Packaging requires separate local assets.
