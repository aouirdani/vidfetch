---
{
  "title": "MP4 vs WebM: which video format should you choose?",
  "description": "Compare MP4 and WebM containers, playback compatibility and file size, with practical advice for keeping or sharing your own videos.",
  "category": "Video formats",
  "created": "2026-10-12",
  "updated": "2026-12-14",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "h264-h265-av1",
    "video-format-smartphone",
    "bitrate-vs-resolution"
  ],
  "sources": [
    {
      "title": "MDN media container guide",
      "url": "https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Containers"
    },
    {
      "title": "WebM Project format overview",
      "url": "https://www.webmproject.org/about/"
    },
    {
      "title": "Tears of Steel",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "CC BY 3.0",
      "url": "https://creativecommons.org/licenses/by/3.0/"
    },
    {
      "title": "Xiph copy of Tears of Steel",
      "url": "https://media.xiph.org/mango/tears_of_steel_1080p.webm"
    },
    {
      "title": "ffprobe",
      "url": "https://ffmpeg.org/ffprobe.html"
    },
    {
      "title": "measurement notes",
      "url": "https://github.com/aouirdani/vidfetch/blob/c091e47ca8b07127f79c0ce30201789c707bc40c/docs/seo/drafts/adsense-lot-3b/README.md"
    },
    {
      "title": "Android media formats",
      "url": "https://developer.android.com/media/platform/supported-formats"
    }
  ],
  "seoTitle": "MP4 vs WebM: choosing a video format",
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-14",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/same-frame-two-containers.webp",
      "alt": "Identical decoded crops of frame 96 from a VP9 WebM and a stream copy of the same VP9 in MP4",
      "width": 536,
      "height": 210
    }
  ]
}
---
When you need a single share copy for a phone or an unknown editing app, start with **MP4 containing H.264 video and AAC audio**, and [test it where it will be used](/blog/video-format-smartphone). Keep a working WebM if your destination accepts its streams. In our controlled comparison, moving the same VP9/Opus packets from WebM into MP4 changed the file size by only 4,436 bytes and left the decoded video frame identical.

## Inspect the container and the streams separately

The container organizes tracks, timestamps and other information such as where the player can seek. A codec controls how a track was encoded. In a WebM recording, you may find VP8 or VP9 video and Opus audio. An MP4 often contains H.264 and AAC, but it can carry other combinations. A receiving app can accept the container and reject one track, causing a silent preview or a video that fails to open. [MDN media container guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Containers) · [WebM Project format overview](https://www.webmproject.org/about/)

If you only need a different wrapper and the destination accepts the existing streams in that wrapper, you can remux. Remuxing copies the encoded packets into a new container. If the destination cannot decode VP9 or Opus, remuxing will carry that incompatibility into the new file. Transcoding decodes and re-encodes at least one track, which can resolve a codec mismatch and can change the quality, size and timing. Test the actual file instead of judging by its name.

## Same video and audio, two wrappers

We made one 1280 × 534 VP9/Opus WebM from an eight-second *Tears of Steel* excerpt. FFmpeg copied those streams into MP4 with stream copy and fast-start metadata. ffprobe reported the same sequence of 192 video packet hashes and 401 audio packet hashes for both wrappers. The slight timing difference in the table comes from the durations reported for the containers. The byte counts are from the files on disk.

| File | Video and audio | Size (kB) | Duration (s) | Mean file kb/s |
| --- | --- | ---: | ---: | ---: |
| WebM source | VP9 + Opus | 1118.1 | 8.007 | 1117.1 |
| MP4 stream copy | VP9 + Opus | 1122.5 | 8.000 | 1122.5 |
| MP4 separate encode | H.264 + AAC | 1144.0 | 8.000 | 1144.0 |

![Identical decoded crops of frame 96 from a VP9 WebM and a stream copy of the same VP9 in MP4](/guides/lab/same-frame-two-containers.webp)

Frame 96 decoded with FFmpeg and cropped to the same pixel coordinates from the VP9/Opus WebM and the VP9/Opus MP4. The two crop images matched byte for byte before the labels were added. Still from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation. Crops taken from a cut and re-encoded excerpt. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The 4,436-byte difference was about 0.4% of the WebM file for this clip and these muxer settings. The separate H.264/AAC encode is shown as a common delivery combination. It came from the same scene, but changed both encoders and cannot be used to calculate the overhead of MP4. For a meaningful compression comparison, keep the same framing and duration and compare outputs at a defined quality requirement. [H.264, H.265 and AV1](/blog/h264-h265-av1)

## What Trim Video does to the two formats

In [Trim Video](/trim-video) in Google Chrome 158.0.8127.108 on macOS, we selected 1.1–5.1 seconds of the H.264/AAC MP4 and the VP9/Opus WebM. We tested **Copy near keyframes** and **Precise re-encoding** at the 720p cap. Both source clips were 1280 × 534, so that cap preserved the frame size.

| Source | Mode | Download | Size (kB) | Duration (s) | Mean file kb/s |
| --- | --- | --- | ---: | ---: | ---: |
| H.264/AAC MP4 | Copy near keyframes | H.264/AAC MP4 | 756.6 | 4.108 | 1473.2 |
| H.264/AAC MP4 | Precise re-encoding | H.264/AAC MP4 | 889.6 | 4.031 | 1765.6 |
| VP9/Opus WebM | Copy near keyframes | VP9/Opus WebM | 708.2 | 5.125 | 1105.4 |
| VP9/Opus WebM | Precise re-encoding | H.264/AAC MP4 | 881.1 | 4.031 | 1748.8 |

The copy runs kept sequences of the original encoded packets. Their lengths differed because the encodes have different keyframe and packet layouts. The precise runs encoded both sources as H.264/AAC MP4 in this Chrome configuration. The tool prefers MP4 when the AVC encoder and, for video with sound, the AAC encoder are available. When those are unavailable it can use WebM with VP8 and, when needed and supported, Opus. A different browser can therefore produce a different delivery format from the same button.

**Method.** The source is 01:24–01:32 of the [Xiph copy of Tears of Steel](https://media.xiph.org/mango/tears_of_steel_1080p.webm). We prepared one H.264/AAC working excerpt, scaled to 1280 × 534 for both input encodes, then used a [nominal 1,000 kb/s video](/blog/bitrate-vs-resolution) and 128 kb/s audio target. The WebM-to-MP4 comparison was a separate packet copy from the resulting WebM. Sizes are decimal kB. Mean file kb/s comes from bytes × 8 ÷ [ffprobe](https://ffmpeg.org/ffprobe.html) duration ÷ 1,000. The [measurement notes](https://github.com/aouirdani/vidfetch/blob/c091e47ca8b07127f79c0ce30201789c707bc40c/docs/seo/drafts/adsense-lot-3b/README.md) include all settings and packet checks.

## Test where the file will actually be used

**iPhone.** Save the original and the delivery copy separately. Play the delivery copy in Files, seek around the selection boundaries and confirm you can hear speech. If the destination is Photos or a specific editor, import it there as well. If the app rejects a VP9/Opus file in either wrapper, test the H.264/AAC MP4 export in the same app.

**Android.** Open the result in Downloads, then share it to the intended player or editor. Check seek and audio at the point where you made the cut. Hardware and apps can differ, so use the compatibility tables to narrow the investigation and the actual device to confirm it. [Android media formats](https://developer.android.com/media/platform/supported-formats)

## Common questions

### Is WebM smaller by definition?

The encoder, bitrate, dimensions and duration account for most of the size. Container overhead can differ, as the stream-copy example shows. Compare the saved bytes for your own delivery.

### Will changing the filename to .mp4 make WebM open?

No. It changes the label without changing the container or codecs. Use remuxing if the destination accepts the streams and transcoding if it does not.

### Why does Copy near keyframes make a longer file?

The decoder needs an independently decodable starting point. Copying can include video before the selected start and adjust at packet boundaries. Choose Precise re-encoding when the exact cut matters, then check the first and last frame.

### Why is the picture visible but silent?

Look at the audio track separately. An app can decode the video codec without supporting the audio codec in that wrapper. [MP3 and M4A audio choices](/blog/mp3-vs-m4a)
