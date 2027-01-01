# KimVoice Studio

**English** · [Bahasa Indonesia](README.id.md) · [Quick start](#quick-start) · [Text to speech](#text-to-speech-and-voice-cloning) · [Transcription](#transcribe-a-recording) · [Music](#make-a-jingle-with-ace-music) · [Songwriting and karaoke](#p18) · [Vocal Editor](#vocal-editor) · [API](#api-and-integrations)

KimVoice Studio is a local-first audio production app for Linux. **OmniVoice** turns scripts into speech and powers voice cloning and design. **Whisper** transcribes recordings. **ACE Music** generates songs, jingles and instrumental tracks.

The studio runs on your CPU. Open it in a browser and choose English or Indonesian. Install OmniVoice for narration, then add the optional engines you need. Once the models are on disk, you can work with local files offline.

![Voice studio with OmniVoice selected, a sample script and recent projects](docs/images/studio.png)

*The screenshots show the current interface with demo data. A new workspace starts empty.*

## Core features

| Task | Workflow |
| --- | --- |
| **Text to speech** | Use OmniVoice to assign voices to dialogue, adjust pauses, and compare takes. Export WAV, MP3 and SRT. |
| **Speech to text** | Transcribe audio or video with Whisper. Edit timed captions and export TXT, SRT or VTT. |
| **Voice cloning and design** | Create reusable profiles from authorized recordings or voice attributes. Train and compare experimental OmniVoice LoRA adapters. |
| **VoiceSwap** | Change a single speaker’s voice directly from audio or video. Follow the original pitch contour and optionally mix the background back in. |
| **[Jingle Studio](docs/P15.md)** | Create ACE Music tracks, arrange voice and music, then export a 15, 30 or 60 second stereo mix and stems. |
| **[Motion Studio](docs/motion-studio.md)** | Turn a jingle or local recording into a 2D ad, comic, lyric video or explainer. Edit scene timing and export MP4 locally. |
| **[Smart SFX](docs/P25.md)** | Install 320 optional CC0 effects, place them on storyboard cuts or a Jingle track, and control ducking. |
| **[Vocal Editor](docs/P19.md)** | Isolate vocals with Demucs, switch recorded voices with VoiceSwap, adjust notes with the optional Synkopa CLI and master with the original stereo backing. |
| **[ACE Music](docs/P16.md)** | Generate local ACE Flash jingles, songs and instrumentals, compare takes or try experimental singing voice conversion. |
| **[Legacy vocal takes](docs/P17.md)** | Control a solo melody with MIDI, tune vocals with WORLD, add harmony, redo one note and compare pitch and lyric checks. |
| **Dubbing** | Edit or translate captions yourself, then synthesize replacement speech at the saved cue times. |
| **Voice Inspector and Auto Repair** | Jump to suspected clicks, crackle, clipping or hiss. Repair selected clicks and crackle in a separate copy and compare the result with the original. |
| **Editing and mixing** | Trim clips, adjust gain and pauses, and layer background tracks. Reuse cached speech when only the mix changes. |

## AI engines and architecture

The React and TypeScript interface connects to a local FastAPI server. SQLite stores projects and job history. A shared queue runs CPU inference jobs one at a time, and audio files stay in the configured data directory.

Start with the [base installation](#quick-start). Run the setup scripts from the repository root, then restart the studio. Use the same `KIMVOICE_MODELS` directory for installation and startup.

| Engine | Purpose | Setup |
| --- | --- | --- |
| [OmniVoice](https://github.com/k2-fsa/OmniVoice) | Default speech synthesis, voice profiles and LoRA | Required at startup. Follow the quick start. |
| [Whisper large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | Transcription and speech checks | Included in the model download above |
| [ACE Music V1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash) | Jingles, songs and instrumentals | `bash setup-flash.sh` · [CPU setup](docs/P16.md) |
| [VoxCPM2](https://github.com/OpenBMB/VoxCPM) | Alternative CPU synthesis with [GGUF weights](https://huggingface.co/DennisHuang648/VoxCPM2-GGUF) | `bash setup-voxcpm2.sh` · requires curl, make and a C++ compiler |
| [OpenVoice V2](https://github.com/myshell-ai/OpenVoice) | VoiceSwap | `bash setup-voiceswap.sh` |
| [Hybrid Demucs](https://github.com/facebookresearch/demucs) | Vocal and background separation | `bash setup-isolation.sh` |
| Laras | Indonesian speech with the service’s default voice | Start a separate local Laras service and set `KIMVOICE_LARAS_URL` |

VoxCPM2 uses [llama.cpp-omni](https://github.com/tc-mb/llama.cpp-omni). Start with eight inference steps and short segments of up to 300 characters. CPU generation can take longer than the resulting audio.

## Text to speech and voice cloning

OmniVoice is the default model in **Voice editor**. For a quick preview, type a script on the home screen and choose **Generate speech**. Open the full editor to assign different speakers, adjust individual lines or add pauses.

### Generate a voice-over

1. Open **Voice editor** and enter a short script. Try `Hari ini kita belajar tentang arti kesabaran. Mengapa demikian?`
2. Choose **Split sentences** to control timing separately for each sentence. Start with the automatic voice or select a saved profile.
3. Preview a segment, adjust the pronunciation or pause, then choose **Generate all**. Open **Queue & history** to revisit the render and download the files.

For Indonesian narration, you can correct the spoken spelling of a word, including **e, é, è and ê**, while keeping the original spelling in subtitles.

For **multilingual narration**, choose OmniVoice and set the language of each segment to Indonesian, Arabic or English. [Pronunciation and audio cleanup](docs/P13.md).

### Build a reusable voice

- In **Voice library → Clone**, start with 3–10 seconds of clear speech from one speaker. Use your own voice or a recording you have permission to use.
- Use **Voice library → Design** to describe a voice with attributes. Save the result as a profile for future scripts.
- To adapt a voice with several recordings, test an experimental LoRA adapter and compare it with the original model before choosing a take.

For **long voice samples**, open **Voice library → Multi-reference** to review speaker groups and compare cloned voices. [Setup and limitations](docs/P14.md).

For **Indonesian voice evaluation**, run `bash setup-evaluation.sh` after running `bash setup-transcripts.sh`. Open **Menu → Voice evaluation** to compare up to eight recordings or local TTS runs against one script. Review word timing, WER, CER, estimated quality, speaker similarity and synthesis speed. In **Transcription**, use **Ask audio** or **Audio description** for local questions and answers. [Evaluation guide and limitations](docs/P12.md). [Audit results](docs/AUDIT-P12.md).

## Speech to text and audio analysis

### Transcribe a recording

For local word timing, mixed Indonesian, Arabic and English, or Quran recitation, run `.venv/bin/python setup-kajian.py` and open **Menu → Transcription**. See [Kajian Studio](docs/kajian.md) for setup and limits.

For **YouTube or long recordings**, open **Audio studio → YouTube & long audio**. Upload audio or video up to **1 GiB and 4 hours**, or paste a public YouTube speech video URL you have permission to download. YouTube requires `yt-dlp` and Node.js on your PATH. Choose a language and click **Transcribe**.

Whisper runs locally. Search the transcript, click a timestamp to listen, or export TXT, SRT, VTT and a timestamped summary. The summary selects up to seven passages from the transcript without an additional model. [Setup and limits in Indonesian](docs/P10.md).

For **local transcript analysis**, run `bash setup-transcripts.sh` once in the project directory and restart KimVoice. Open a transcript in **YouTube & long audio** to label speakers, edit text, browse chapters and highlights, translate between English and Indonesian, or draft summaries, articles, captions and voice-over scripts. Export PDF, DOCX, Markdown or JSON. Review AI drafts against the recording before publication. [Models and workflow in Indonesian](docs/P11.md).

For **short recordings with caption editing or dubbing**, follow these steps.

1. Open **Audio studio → Import audio or video**. The upload limit is **64 MiB and 10 minutes** per file. For video, KimVoice reads the first audio track.
2. Select **Transcribe**, choose Indonesian, English or automatic language detection, then click **Run · Transcribe**.
3. Choose **Use transcript**, review the text and timestamps, and click **Save captions**. Export plain text with TXT or timed subtitles with SRT or VTT.

## AI music and jingle production

![Jingle Studio with ACE Music controls, Indonesian lyrics and a five-second preview](docs/images/jingle.png)

### Make a jingle with ACE Music

ACE Music V1 Flash Q4 is the default generator for jingles, songs and instrumentals in **Jingle Studio**. Install it separately after the quick start. The CPU runtime requires Linux x86-64 with AVX2, BMI2, FMA and F16C. Allow about **4.9 GB** for the weights plus space for the runtime and audio.

Stop the studio, then run these commands from the repository root.

```bash
bash setup-flash.sh
bash start.sh
```

1. Open [Jingle Studio](http://127.0.0.1:7863/voice/#jingle) and choose **Ad jingle**, **Lyrics to song** or **Instrumental**.
2. For a first jingle, try Indonesian vocals, acoustic pop and 108 BPM. Enter `KimVoice, suaramu jadi istimewa` as the lyric and `KimVoice = Kim vois` under **Pronunciation**. **Check text** shows what the model will receive.
3. Choose **Try 5 sec** to audition the style. The preview is a separate generation. A longer take can have a different melody.
4. Set the timeline to 15, 30 or 60 seconds and choose **Generate music**. Compare up to three takes. The star reflects signal levels, silence and clipping. Listen for pronunciation and musical phrasing before choosing a take.
5. Add the take to the music track if it was not placed automatically. Layer narration on another track and choose **Export mix & stems**. Stems correspond to timeline tracks. A generated song arrives as one stereo file.

See the [ACE Music guide](docs/P16.md) for setup, model terms and experimental **Singing VoiceSwap**. For older MIDI and WORLD projects, expand **Legacy projects** below the timeline. [Legacy editor guide](docs/P17.md).

<a id="music-roadmap"></a>

<a id="p18"></a>

## Songwriting and karaoke

In **Jingle Studio → Songwriter**, preview a local English or Indonesian lyric template using a title and the timeline length. Replace the lyrics explicitly, edit the section labels and save up to 20 browser presets for genre, mood, tempo, singer and vocal direction. **Check text** shows the combined prompt. Estimated CPU time excludes queueing, cache hits and retries.

From a full 15, 30 or 60 second ACE take, choose **Master Warm · -16 LUFS** to export the stereo source independently. New jingles start with Warm at −16 LUFS. Saved mixes keep their settings. VoiceSwap and pitch editing are optional. Use **Export asset · gain only** for a comparison without adaptive processing.

Click **Motion Studio →** beside a master to use that WAV directly in a video. Mix Assist carries over your A or B selection. Add your script in Motion Studio. For automatic lyric import, open an original ACE take. Enable **Karaoke**, adjust line starts against the recording, delete unsung cues and download LRC or export MP4. Highlighting advances uniformly inside each line. The local Flash adapter currently has no audio continuation or masked regeneration controls. See [P18](docs/P18.md).

## Vocal Editor

Open **Menu → Vocal Editor** to work on a **0.5–60 second** clip. Each split, voice conversion and pitch render creates a new asset.

1. **Start with a song or a solo take.** Choose **Import song and isolate** for a mix, or **Import and analyze** for a dry vocal.
2. **Optionally change the voice.** Select an authorized recorded profile, run **VoiceSwap β** on the solo vocal and analyze the new take.
3. **Edit pitch.** Drag individual notes on the piano roll, try Auto-Tune or compare a second recording of the same melody with **Tune to Reference**. Render edits and listen to A/B.
4. **Create a master.** Include the stereo backing if you isolated the vocal here. Set vocal gain and target loudness, then export WAV, MP3, FLAC or a ZIP of stems. Reopen previous exports in **Master history**.

**[Vocal Enhance](docs/P21.md)** · Clean a solo take with optional local RNNoise, de-click, de-essing, breath reduction and presence EQ. Compare A/B and confirm the selected take in **Master source**. Install the neural model with `bash setup-enhance.sh`.

**[Phrase editing](docs/P20.md)** · Shift-click to select a range, transpose the phrase, loop A/B and undo a drag in one step. Save a draft in this browser to resume after reanalyzing the same take.

Pitch editing requires a separately installed Synkopa CLI. Set `KIMVOICE_SYNKOPA_CLI` to its absolute executable path before starting KimVoice. Demucs handles isolation and OpenVoice V2 handles conversion. Keep the original mix and first isolated vocal so the editor can reconstruct the backing. Listen for vocal bleed before publishing. [Setup, controls and limitations](docs/P19.md).

## Audio post-production

**[Mix Assist & adaptive mastering](docs/P23.md)** · Compare the original and suggested mixes at matched playback loudness. Choose Natural, Warm, Punchy or Commercial and optionally guide the tonal balance, dynamics and stereo width with a local reference. Check the measured lead level against the target before loading the suggestion.

**[Multitrack Mixer](docs/P22.md)** · In **Jingle Studio → Mixer ↓**, balance up to 12 tracks, watch preview peaks, adjust three EQ bands per track and draw volume automation. Export the mix and individual stems.

Use the waveform editor to trim a narration segment, change its level or adjust the pause that follows it. Save a new version to keep the previous render. For a complete spot, place narration and music on separate tracks in [Jingle Studio](docs/P15.md). Duck the music under speech and export the mix and stems.

### Compare voices and repair audio

- In **Audio studio → VoiceSwap**, select the target profile. Compare A and B at the same playback position. Keeping the original pitch can reduce similarity to a target with a different vocal range.
- In **Audio studio → Voice Inspector**, listen to flagged sections before choosing **Auto Repair**. Natural consonants can trigger the detector. Clipping and hiss are marked for manual review. The original file stays intact.

## Quick start

Check the [system requirements](#hardware-and-performance) before installing.

### 1. Install the application

```bash
git clone https://github.com/forteluxs/KimVoice.git
cd KimVoice
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock --extra-index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install --no-deps 'omnivoice @ git+https://github.com/k2-fsa/OmniVoice.git@e3c7218c3b4ed7271d712a47f88085bda802bada'
.venv/bin/python -m pip check
npm --prefix frontend ci --no-fund --no-audit
bash build.sh
```

### 2. Download the models

The server checks for OmniVoice at startup. Whisper enables transcription, automatic reference transcripts and speech recognition checks. Skip the Whisper download if you do not need those features.

```bash
export KIMVOICE_MODELS="$PWD/models"
HF_HOME="$KIMVOICE_MODELS" HF_HUB_CACHE="$KIMVOICE_MODELS/hub" .venv/bin/python - <<'PYTHON'
from huggingface_hub import snapshot_download
snapshot_download("k2-fsa/OmniVoice")
snapshot_download("openai/whisper-large-v3-turbo")
PYTHON
```

If you already have the models, set `KIMVOICE_MODELS` to the directory containing the Hugging Face `hub/` folder. Keep the cache layout, including `refs/main` and `snapshots/`.

### 3. Start the studio

```bash
bash start.sh
```

Open [KimVoice Studio](http://127.0.0.1:7863/voice/). Click **EN** in the navigation bar to switch from Indonesian to English. Check [server health](http://127.0.0.1:7863/health) if the page does not load.

To stop the server, press **Ctrl+C** once and let the current processing step finish. Run only one server per data directory.

## Hardware and performance

The tested setup uses **Linux x86-64**, **Python 3.12** with venv, **Node.js 22.12+** with npm, Git, FFmpeg and FFprobe. The default setup runs without a GPU. The local test machine has an Intel Core i7-6820HQ and 30 GiB of usable RAM. Minimum RAM requirements have yet to be measured. If pip builds PyWORLD from source, you will also need a C++ compiler and Python development headers.

Allow space for Python packages, model weights and generated media. The OmniVoice and Whisper caches on the test machine occupy about **4.7 GiB** combined. Initial setup requires internet access.

On the i7-6820HQ test machine, a five-second preview took **2 min 44 s** and a separate 15-second jingle took **7 min 31 s**. Both runs used the four-core setting without a cache hit. These are individual runs. Repeating a request with the same settings can reuse cached audio.

## API and integrations

The studio includes a [Python SDK](sdk/python), a [CLI](kimvoice) and an [MCP server](integrations/mcp_server.py). The REST API supports single and batch speech jobs, voice cloning and job management.

Create a key under **Developer → Keys & apps**. In Bash, enter the key at the hidden prompt and list the configured models.

```bash
read -rs -p 'KimVoice API key > ' KIMVOICE_API_KEY
echo
export KIMVOICE_API_KEY
./kimvoice models
./kimvoice voices
unset KIMVOICE_API_KEY
```

See the [local OpenAPI explorer](http://127.0.0.1:7863/docs) for request schemas. REST clients use the `/api/v1` prefix with bearer authentication. The studio’s internal routes use a separate interface.

## Configuration and privacy

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `KIMVOICE_PORT` | `7863` | Studio and API port |
| `KIMVOICE_DATA` | `storage` | Projects, SQLite database, media, voice prompts and adapters |
| `KIMVOICE_MODELS` | `models` | Model cache and optional weights |
| `KIMVOICE_LARAS_URL` | `http://127.0.0.1:8080` | Local Laras service. Set to an empty string to disable. |
| `KIMVIDGEN_URL` | `http://127.0.0.1:8765` | Optional KimvidGen integration. Set to an empty string to disable. |
| `OMP_NUM_THREADS`, `MKL_NUM_THREADS` | `4` | CPU thread settings |

Relative paths resolve from the repository root. Keep the server on loopback. Studio administration has no separate login, and API keys can access jobs across client applications. Only connect trusted local clients.

Save projects before switching browsers or ports. Drafts and presets live in browser storage. To back up your work, stop the server and copy the entire data directory. Keep recordings, credentials, model caches and backups out of Git.

## Development

Run the backend tests and build the frontend from the repository root.

```bash
.venv/bin/python -m unittest discover -v
bash build.sh
```

The standard test suite uses test doubles for model inference. The build runs frontend tests, TypeScript checks and the production bundle. See the [installation guide](docs/INSTALL.md) for optional model tests and their audio fixture.

## Documentation

### Music guides in English

- [Timeline, mixing and export](docs/P15.md)
- [ACE Music setup, generation and Singing VoiceSwap](docs/P16.md)
- [Legacy MIDI and vocal takes](docs/P17.md)

### Guides in Indonesian

- [Installation and verification](docs/INSTALL.md)
- [API, SDK, MCP and KimvidGen](docs/P3.md)
- [Narration and multitrack mixing](docs/P4-P5.md)
- [Transcription, captions and dubbing](docs/P6.md)
- [Dialogue and quality checks](docs/P7.md)
- [VoiceSwap](docs/P8.md)
- [VoxCPM2, Voice Inspector and Auto Repair](docs/P9.md)

## Credits and licensing

KimVoice uses the projects listed above, along with [FFmpeg](https://ffmpeg.org/) and [Praat via Parselmouth](https://github.com/YannickJadoul/Parselmouth). Each dependency and model has its own license and usage terms. This repository currently has no project-level license file.
