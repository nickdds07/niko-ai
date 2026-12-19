# How long until NIKO speaks?

The [1.1.1 demo](media/NIKO-1.1.1.mp4) includes seven spoken replies. [Raw timings](session-1.1.1.json) range from 1.698 seconds for a clarification to 7.299 seconds for a generated analogy.

## Version 1.1 baseline

On one Windows PC, the median wait across five different requests was **4.00 seconds**. These single observations show where to investigate next. They cannot predict performance on other machines.

| Turn | Time to first audio |
| --- | ---: |
| Open Spotify | 1.778 s |
| Fetch NASA news | 9.522 s |
| Identify the source | 3.996 s |
| Ask for the missing reminder time | 2.030 s |
| Confirm the scheduled reminder | 6.648 s |

The [recorded session](session.json) used synthetic speech streamed through the browser microphone interface. Timing starts at the last detected speech frame and includes waiting for silence, recognition, routing, any lookup and speech preparation until playback starts. The [video](media/NIKO-1.1.mp4) shortens waits. The news turn took longest. Separate network and synthesis timings would help explain why.

![NIKO performance panel](media/performance-1.1.png)

## Component checks

- **Model**. Five warm, one-sentence Ollama requests averaged 722 ms. This excludes the voice pipeline. [Prompts and worker samples](service.json)
- **Voice**. Generating five fixed replies individually took 511 to 1,312 ms each. Looking up prepared audio took under 0.01 ms each. This moves work to startup and uses memory. New answers still need synthesis.
- **Resources**. Across 53 samples approximately 250 ms apart, the Python benchmark process averaged 15.43% of total CPU capacity and peaked at 330.8 MiB of working memory. The UI, separate Ollama process and speech recognition workload are excluded.
- **Recognition**. [Ten of twelve synthetic commands](recognition.json) matched after ignoring case, punctuation and spacing. The other two used digits in place of number words. Real speakers, accents and noisy rooms need separate testing.

## Version 1.1.1 regression checks

All 20 tests passed locally. Python statement coverage was 735 of 1,393 (52.8%). To repeat from the repository root after installing the test requirements, install coverage in the same environment and run the following.

```powershell
python -m coverage run --source=. --omit="tests/*,windows/*,prepare_timings.py,make_tray_icon.py,.venv/*" -m unittest discover -s tests
python -m coverage report
```

Coverage excludes the JavaScript interface and native C# launcher. The demo exercises a working system on one PC. Clean installation and physical microphone quality remain separate checks.
