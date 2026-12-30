# Motion Studio

Open **Menu → Motion Studio** or append `#motion` to the Studio URL. Use a secure browser context such as localhost with H.264 WebCodecs encoding. Run `bash build.sh` after updating the checkout.

1. For a mastered soundtrack, click **Motion Studio →** beside the master player in Jingle Studio or Vocal Editor. You can also select the finished master in Motion Studio. Mix Assist A opens the submitted mix and B opens the suggested master. The video uses the selected WAV at its exported level, independent of the comparison player's loudness matching. Check the job ID and preset before exporting. The master title seeds the editable brand. Paste your script for mastered audio because a mix can combine several sources.

   For an original take, select a finished ACE track to use its best take, or follow **Motion Studio** beside an individual take in Jingle Studio. The job supplies the original brand, lyrics and tempo when present. You can also open a browser-decodable mono or stereo file (0.5–60 seconds, up to 32 MiB). Local imports stay in the browser.
2. Choose Ad, Motion comic, Lyrics or Explainer. Set the brand and accent. The mendoan mascot animates to the beat. Disable it for an audio visualization or upload a PNG, JPEG or WebP graphic to replace it (5 MiB, 16 megapixels maximum).
3. Review the estimated storyboard. **Paste lyrics** replaces all scenes with one cue per nonempty line, merging overflow on short tracks. With no script the editor repeats the brand. Click a numbered block to seek, edit text and start seconds, or rebuild timing from the beat. The first cue starts at zero. Subtitle burns the current cue into the video.
4. Choose portrait (1080×1920), square (1080×1080) or landscape (1920×1080). Export, then click **Download MP4**. Keep the tab open. Editing, changing sources or leaving the studio discards the current download. Drafts are in memory only.

## Implementation and limits

React drives one Canvas 2D renderer for preview and export. The audio clock drives preview. Export advances at 30 frames per second. Mediabunny muxes H.264 and AAC locally. If native AAC encoding is unavailable, a lazily loaded WebAssembly FFmpeg AAC encoder from @mediabunny/aac-encoder handles audio. See the installed package README and licenses/ffmpeg for build and license details.

The storyboard uses 10 ms RMS changes on the first channel, autocorrelation with a tempo prior when available, and line lengths. Text timing is approximate. It does not perform speech recognition, word alignment or semantic image generation. Keep copy short. Review captions against the actual vocals, especially for skipped lyrics. The built-in character is specific to the mendoan campaign.

Run `cd frontend && npm test && npm run build`. To verify the media path, import a short stereo recording, edit the second cue, cancel an export, then export each aspect ratio. Check duration, dimensions and streams with ffprobe and decode the entire file with FFmpeg.
