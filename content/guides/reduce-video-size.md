---
{
  "title": "How to reduce video size without unnecessary quality loss",
  "description": "Make smaller copies of your own videos by choosing sensible resolution, bitrate and encoder settings, then checking the result before replacing anything.",
  "category": "Video quality",
  "created": "2026-10-12",
  "updated": "2026-12-14",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "bitrate-vs-resolution",
    "720p-1080p-4k",
    "backup-your-videos"
  ],
  "sources": [
    {
      "title": "Tears of Steel, © Blender Foundation",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "CC BY 3.0",
      "url": "https://creativecommons.org/licenses/by/3.0/"
    },
    {
      "title": "Big Buck Bunny, © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen",
      "url": "https://bbb3d.renderfarming.net/download.html"
    },
    {
      "title": "Xiph source file",
      "url": "https://media.xiph.org/mango/tears_of_steel_1080p.webm"
    },
    {
      "title": "Apple Photos metadata guide",
      "url": "https://support.apple.com/guide/iphone/see-photo-and-video-information-iph0edb9c18f/ios"
    },
    {
      "title": "Google Photos backup details",
      "url": "https://support.google.com/photos/answer/6220791?co=GENIE.Platform%3DAndroid"
    }
  ],
  "seoTitle": "Reduce video size without needless quality loss",
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-14",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/compression-light-strong.webp",
      "alt": "Original-pixel crops of the same cables and metal framework using Light and Strong compression",
      "width": 580,
      "height": 242
    }
  ]
}
---
To make a video smaller, remove any footage the recipient can do without, then encode what remains at a bitrate that fits the limit. Try a short export in [Compress Video](/compress-video) and check the saved file's size and playback before sharing it. Preserve the source file so you can change the settings without repeatedly compressing the same copy.

## Work backwards from the limit

Start with the exact limit shown by the receiving app. **MB** means 1,000,000 bytes in the calculations below. If a tool shows **MiB**, 1 MiB is 1,048,576 bytes. The arithmetic helps you choose a preset before waiting on a large export.

For a 90-second clip and an 8 MB limit, `8,000,000 × 8 ÷ 90` gives about **711 kb/s** for everything in the file. If you budget roughly 128 kb/s for audio, you have around 583 kb/s to share between video and container overhead. VidFetch's Strong preset requests a video bitrate of 500 kb/s. That makes Strong a sensible first trial. The actual encoder can miss its target, so compare the saved byte count with the limit and leave some margin. A delivery service may reserve additional space for the message itself.

If the useful part is much shorter, trim first. Reducing the same 90 seconds to 45 seconds roughly doubles the bitrate the 8 MB budget can afford. Ask for the minimum useful length before changing compression. A whole minute of blurry slides may be less useful than a clear 20-second demonstration.

## Measured file sizes from local exports

We used [Compress Video](/compress-video) with a 720p height cap. For comparison, each input row is the eight-second file we opened in the tool. Use the rows as measured examples of how a preset can behave. Expect different numbers for different motion, browser encoders and clip lengths.

| Clip | 720p cap preset or input | Actual frame | MB | Total kb/s |
| --- | --- | ---: | ---: | ---: |
| Big Buck Bunny | Input excerpt | 3840 × 2160 | 22.855 | 22855 |
| Big Buck Bunny | Light | 1280 × 720 | 2.198 | 2192 |
| Big Buck Bunny | Balanced | 1280 × 720 | 1.178 | 1175 |
| Big Buck Bunny | Strong | 1280 × 720 | 0.667 | 665 |
| Tears of Steel | Input excerpt | 1920 × 800 | 7.621 | 7621 |
| Tears of Steel | Light | 1728 × 720 | 1.714 | 1709 |
| Tears of Steel | Balanced | 1728 × 720 | 0.922 | 920 |
| Tears of Steel | Strong | 1728 × 720 | 0.529 | 528 |

All six compression outputs were H.264/AAC MP4s in Google Chrome 158.0.8127.108 on macOS.

On the Linux test browser without AAC encoding, clips with audio switched to WebM (VP8/Opus), which iPhone Photos does not play.

![Original-pixel crops of the same cables and metal framework using Light and Strong compression](/guides/lab/compression-light-strong.webp)

Same frame at 4.00 seconds into the excerpt. The 100% crops use the same coordinates in both 1728 × 720 exports. Look at the thin cables and edges on the framework. Still from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation. Crops taken from re-encoded copies. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

**What we did.** We cut the time ranges 01:56–02:04 of *Big Buck Bunny* and 01:24–01:32 of *Tears of Steel*, using the Blender Foundation films under CC BY 3.0. We normalized the excerpts to H.264/AAC MP4 with FFmpeg so each preset got the same file. The clips show two different kinds of motion and texture. The browser then ran the VidFetch compressor on each one at Light, Balanced and Strong, with video targets of 2,000, 1,000 and 500 kb/s. We saved each output and used ffprobe for the actual duration. The measured bitrate is total bytes × 8 ÷ seconds ÷ 1,000, so it includes audio and the container. [Big Buck Bunny, © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel, © Blender Foundation](https://mango.blender.org/about/) · [Xiph source file](https://media.xiph.org/mango/tears_of_steel_1080p.webm) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)

### Choose a cut mode

In [Trim Video](/trim-video), **Copy near keyframes** keeps the encoded packets and the original frame size when the tracks can be copied to the output container. Check the cut points and resulting duration. The tool can include extra frames around a keyframe boundary. Use **Precise re-encoding** for tighter cut points or when you want to fit within a lower height cap. The size comparison below also reflects different ranges, resolutions and encoding settings.

| Clip | Trim Video mode | Requested seconds | Actual frame | Output seconds | MB | Total kb/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Big Buck Bunny | Precise re-encoding | 0.0–3.2 | 1280 × 720 | 3.22 | 0.896 | 2226 |
| Big Buck Bunny | Copy near keyframes | 1.1–3.2 | 3840 × 2160 | 2.17 | 5.262 | 19427 |
| Tears of Steel | Precise re-encoding | 0.0–3.2 | 1728 × 720 | 3.22 | 0.730 | 1814 |
| Tears of Steel | Copy near keyframes | 1.1–3.2 | 1920 × 800 | 2.11 | 3.166 | 12015 |

In both **Copy near keyframes** tests, the saved video and audio packet payloads matched the source files byte for byte.

The source excerpt is a prepared test file, so a percentage saving against it describes that particular experiment. Compare the output rows at the same cap to decide which preset preserves what you need. Start with a few seconds that contain both motion and important detail before exporting a large original.

## Pick the next change based on what you can lose

**A tutorial with text.** Keep enough pixels for small labels. Try a cap of 1080p when the source has those dimensions, and check a paused frame at the recipient's normal viewing size. If the file is over the limit, look for a shorter cut or a more generous delivery method. An unreadable label can make the rest of the clip pointless.

**A quick phone preview.** Try 720p and Balanced on an eight- to ten-second excerpt. Open it at normal size and scrub to a moving part. If the preview is adequate and still too large, test Strong or a lower cap. View the lower-resolution copy at the same on-screen size as the earlier export.

**A spoken message where the picture adds little.** Ask whether audio would be enough. [Convert Video to MP3](/video-to-mp3) produces an audio file. That can help when the recipient needs the voice and has no use for the image. Keep the video for anyone who needs to see captions, demonstrations or reactions.

**A clip people will edit.** Keep the original and make a smaller preview as a separate file. Exporting from the preview again loses detail before the recipient makes their own edit. Add a useful suffix such as `-preview-720` and compare the file names before sending.

## Avoid four common mistakes

- **Picking a preset from the source size alone.** Work from duration and the destination's limit. An eight-second clip and a ten-minute clip have very different bitrate budgets at the same target size.
- **Using the estimate as the size at delivery.** Estimates help choose settings. Check the actual saved file, including its audio track, before sending it.
- **Shrinking resolution before checking the content.** Taking away extra seconds preserves every detail in the frames you keep. When you need the full duration, compare a smaller grid and a lower bitrate on the same demanding scene.
- **Repeatedly re-encoding the smallest copy.** Save a fresh export from the original whenever you change presets. Changing a filename extension also leaves the encoded bytes in place.

## Verify the copy on iPhone and Android

On **iPhone**, locate the exported copy in Files, confirm its size and play it through the part with the smallest text or fastest movement. Reopen it in Photos if Photos is part of the recipient's workflow. Swipe up in Photos for available metadata. Check the audio separately if speech matters, especially around a trim. [Apple Photos metadata guide](https://support.apple.com/guide/iphone/see-photo-and-video-information-iph0edb9c18f/ios)

On **Android**, use the saved file in Files or Downloads. Check Details and play it in the gallery or player the recipient uses. Compare the local and received copies if a messenger recompresses attachments. Google Photos can show the size and backup quality of its copy. Keep the local original for an exact comparison. [Google Photos backup details](https://support.google.com/photos/answer/6220791?co=GENIE.Platform%3DAndroid)

If the size difference is surprising, compare [the role of bitrate](/blog/bitrate-vs-resolution) and [what a resolution label tells you](/blog/720p-1080p-4k).

## Common questions

### Why did the smaller resolution barely reduce the size?

The preset can request the same number of bits per second at two frame sizes. The smaller frame gives the encoder more bits per pixel at that target. Ask for a lower bitrate, shorten the video or both to change the size budget.

### How small can I make a video while keeping it readable?

Try the strongest compression that still preserves the detail the recipient needs. The threshold is different for a static document and a fast-moving scene. Compare a short excerpt on the destination screen before committing.

### What if the file exceeds the upload limit by a few kilobytes?

Allow more margin than the exact difference. Trim a little more or choose a lower preset, then export again from the original and verify the saved bytes.

### Can I keep the same picture quality when I make the file smaller?

Use **Copy near keyframes** in Trim Video to shorten a compatible file while keeping the original encoded packets. Check the boundaries after saving. Compression re-encodes the picture, so use a short visual check when detail matters.
