# KimVoice P11–P12 audit · 26 December 2026

Scope covers the Studio, local services, evaluation pipeline and public API, starting at cf2b0cd. Evidence comes from code review, automated tests, isolated browser sessions and short CPU runs. This review does not certify the service for public network exposure.

## Findings and evidence

| Area | Result |
|---|---|
| A01 Architecture | Moved speech segmentation into a shared module for v1 and benchmarks. The application composes recognizer, quality, synthesis and speaker adapters. Model caches still have process scope. |
| A02 Privacy and inputs | Removed raw exception traces from job logs and limited job error details to backend ValueError messages. Tested a private model exception. Reviewed loopback, bearer authentication, upload limits, generated IDs and YouTube ID parsing. Staged file and common credential pattern scans found no private media, weights or matching keys. Keep Studio on loopback. |
| A03 Memory | Release and shutdown clear ONNX and phoneme caches. In an isolated load probe RSS went from 288 to 662 to 603 MiB. All four session cache entries cleared and sampled weak references expired. Runtime memory stayed above startup. Long-session growth remains unmeasured. |
| A04 Persistence | Read-only SQLite integrity check returned ok. All six cached clips existed. All 71 top-level WAV files had an ID in a document or clip record. This check does not establish whether each file is still needed. No cleanup ran. |
| A05 Audio | Two existing Indonesian question recordings were evaluated in Chrome. Both yielded zero WER and CER. OmniVoice and VoxCPM2 respectively had 150 and 110 ms trailing silence, with 2 and 7 suspect markers. Markers require listening. The restoration test checks frame count and preserves the source. |
| A06 Metrics | Unified tokens used by retry flags and accuracy. Covered split rupiah amounts, dr. versus Dr., invalid dates and mismatched speech. Rejected identical reference and candidate IDs to avoid self-scoring. Separate uploads of identical content remain possible. DNSMOS estimates were 3.049 and 3.345 on the two samples. No human MOS or phoneme ground truth was collected. |
| A07 Queue | Tests cover serialized work, cancellation after the final tick, interruption, recovery, release and open event streams at shutdown. Cancellation remains cooperative during inference. |
| A08 Dependencies | See the dependency notes below. All seven evaluation files matched the pinned SHA-256 manifest. Review individual model licenses in [P11](P11.md) and [P12](P12.md) before distribution. |
| A09 UI | Chrome checked speaker labels, translation, eight exports, original TXT, reload, comparison, chat and a simulated microphone. At 390 px the two tested views stayed within viewport width. Physical microphone and full accessibility testing remain open. |
| A10 Maintenance | Removed two unused imports. Ruff F/E9, TypeScript unused checks and git diff checks passed. |
| A11 Contracts | Export links pin the viewed transcript revision. Stale exports return 409 and clients omitting the revision retain the latest-version behavior. Local v1 and bridge tests ran. A live KimvidGen service was unavailable. |
| A12 Reproducibility | Staged snapshot, isolated Python 3.12 environment, pinned OmniVoice, pip check, npm ci, 15 frontend tests and production build passed. Backend ran 105 tests with 104 passing and one opt-in test skipped. The 14 evaluation tests passed separately in the small CI environment. The isolated environment omitted llama-cpp-python. Browser tests used the existing local installation and models. |
| A13 Publication | Linked the audit and setup guides from both READMEs. The repository excludes local fixtures, personal recordings, databases and model caches. Remote CI status requires a separate check. |
| A14 ThinkPad P50 | Intel i7-6820HQ, 4 CPU threads. With torch 2.11.0+cpu the opt-in adapter training, render/export flow and text tests passed in 42.74 s with peak RSS 5,178,624 KiB. Earlier single-sentence cold runs measured 15.21 s to first audio for OmniVoice and 19.99 s for VoxCPM2, RTF 11.185 and 16.028. These are sentence timings on one prompt. |

## Dependency follow-up

The frontend npm audit reported zero findings. The Python lock now pairs torch and torchaudio 2.11.0+cpu with setuptools 81.0.0. The tested torch package requires setuptools below 82. Installing setuptools 84.1.0 alongside it failed pip check. A matching torchaudio 2.13 CPU wheel was unavailable from the tested index. The active installation was left unchanged.

The advisory scan used public release numbers for CPU wheels because pip-audit skipped the local version suffix. It returned five records across four unique identifiers, including one duplicate. Keep these open until compatible fixes are available and retested.

| Package | Local scan result and boundary |
|---|---|
| torch | PYSEC-2025-194 remains flagged for torch.jit.script. The Studio accepts media and text. No user script compilation path was identified. Keep checkpoints trusted and retest the audio adapters before upgrading the pair. |
| setuptools | PYSEC-2026-3447 and GHSA-xmj3-9gf7-h52w concern packaging and Windows installation. Keep builds isolated and avoid untrusted source packages. |
| Pillow | CVE-2026-137940 concerns ImageMath. No direct use was found in the backend. The scanner listed no fixed version. |

This scan covers the base and transcript lockfiles. It excludes system tools, separately installed optional vendor code and the Git-sourced OmniVoice package. The review did not include a four-hour endurance run, a fresh external YouTube download or a full listening panel.

## Repeat the checks

Follow [installation](INSTALL.md) and run from the repository root. Use a separate data directory. The optional real test needs local model weights and a locally authorized recording of “Selamat pagi, ini tes suara.” at tests/fixtures/tes-omnivoice-laki.wav.

```bash
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -v
bash build.sh
frontend/node_modules/.bin/tsc -p frontend --noEmit --noUnusedLocals --noUnusedParameters
npm --prefix frontend audit
KV_REAL=1 OMP_NUM_THREADS=4 .venv/bin/python -m unittest tests.test_engine tests.test_flow -v
```
