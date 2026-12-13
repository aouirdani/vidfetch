---
{
  "title": "MP3 or M4A: keep the original AAC or make a share copy",
  "description": "Compare measured MP3 and M4A downloads, learn what AAC copying preserves, and choose a file your recipient can play.",
  "category": "Audio formats",
  "author": "Aymane Ouirdani",
  "status": "draft",
  "published": null,
  "updated": "2026-12-14",
  "related": ["video-to-audio", "bitrate-vs-resolution", "mp4-vs-webm"]
}
---

If the source already contains AAC and your destination accepts it, VidFetch’s **M4A · AAC** option copies those encoded audio packets into a new file. That avoids another lossy encode. Choose MP3 if a player, editor or upload form specifically requires it, and check a representative part of the finished audio before sending it.

## Read the audio codec as well as the extension

MP3 is a codec and the usual extension for files containing that compressed stream. M4A is a common extension for audio in an MP4-family container. It can contain AAC or another supported audio codec, such as ALAC. In this tool, the M4A option specifically requires AAC in the selected video. If you have an M4A file from elsewhere, inspect the codec before assuming its size, quality or compatibility. [MDN audio codec guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Audio_codecs) · [MDN media container guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Containers)

An audio copy preserves the encoded content you already have. The file wrapper, timestamps and tags can still change. An MP3 conversion decodes the source audio then encodes a new stream. Every time you convert lossy audio into another lossy format, the new encoder can introduce additional artifacts. A higher MP3 setting can help preserve what is still in the source. It cannot restore information that a previous encoder removed.

## What the outputs actually weighed

We loaded two eight-second AAC stereo inputs into [Video to MP3](/video-to-mp3) in Google Chrome 158.0.8127.108 on macOS. We ran each MP3 bitrate and the M4A copy once on each file. All output files decoded from start to finish in FFmpeg. We then used [ffprobe packet data hashes](https://ffmpeg.org/ffprobe.html) to check the AAC copies. Both contained the same 376 encoded audio packets, in the same order, as their respective source video.

| Source | Output | Size (kB) | Duration (s) | Mean file kb/s |
| --- | --- | ---: | ---: | ---: |
| Big Buck Bunny | MP3 128 | 129.1 | 8.041 | 128.4 |
| Big Buck Bunny | MP3 192 | 193.4 | 8.041 | 192.4 |
| Big Buck Bunny | MP3 320 | 322.0 | 8.041 | 320.4 |
| Big Buck Bunny | M4A, AAC copy | 130.7 | 8.000 | 130.7 |
| Tears of Steel | MP3 128 | 128.8 | 8.041 | 128.2 |
| Tears of Steel | MP3 192 | 193.2 | 8.041 | 192.2 |
| Tears of Steel | MP3 320 | 321.8 | 8.041 | 320.2 |
| Tears of Steel | M4A, AAC copy | 132.6 | 8.000 | 132.5 |

![Measured Tears of Steel audio file sizes from 128.8 kB for MP3 128 to 321.8 kB for MP3 320, with AAC copy at 132.6 kB](figures/audio-file-sizes.webp)

Sizes of audio exports from one *Tears of Steel* excerpt. The chart measures storage, with no listening or quality score. Audio from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation. The excerpt was cut and either copied or re-encoded. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The 192 kb/s MP3 of *Tears of Steel* took about 193 kB, roughly 61 kB more than its AAC copy. The 128 kb/s MP3 took about 4 kB less than the AAC copy. Here the source AAC had already been encoded around 128 kb/s. This experiment measures the cost of copying or re-encoding these files. You would need a separate listening comparison to say which encoding settings preserve this scene's sound equally well.

**Method.** We cut 01:56–02:04 from *Big Buck Bunny* and 01:24–01:32 from *Tears of Steel*, using the same H.264/AAC working copies for every browser run. Sizes are decimal kB and the measured file rate is saved bytes × 8 ÷ reported duration ÷ 1,000. The small MP3 duration difference is the file duration reported by ffprobe. It does not imply the excerpt contains more programme audio. [Big Buck Bunny, © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel, © 2012 Blender Foundation](https://mango.blender.org/about/) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Choose the export for the next step

If you want a listening copy of an AAC source for an app that accepts it, start with M4A. It retains the source AAC packets without guessing a new bitrate. If the recipient requires MP3, begin with a byte budget and check details such as speech consonants, music transients or quiet background sounds. An audio file at 192 kb/s uses about 1.44 MB per minute before small overhead and duration differences. That is a useful estimate when an upload field gives you a limit. [How the average bitrate sets a file-size budget](/blog/bitrate-vs-resolution)

VidFetch’s M4A option does not convert an Opus track into AAC. We selected M4A on a VP9/Opus WebM in Chrome and the tool reported that AAC input was needed. Choose MP3 if the browser can decode the audio, or keep or edit the original in an application that accepts its codec. If you need a lossless editing master, keep the best source available. Converting a lossy input into a larger lossless file can make editing more convenient while leaving the source's earlier losses intact.

## Verify the saved file on iPhone and Android

**iPhone.** Open the result in Files and check the extension and size. Play the first sentence or musical phrase and seek near the end. If you need the file in an editor or chat app, open it in that app and check it again. A successful Files preview does not certify every destination's import rules.

**Android.** Open the file from Downloads in the intended player. Check duration, seek near the end and, for stereo material, listen to both channels with headphones. If the app rejects the M4A, inspect its codec on the original device and test an MP3 copy before converting more files. [Android media formats](https://developer.android.com/media/platform/supported-formats)

## Common questions

### Will a 320 kb/s MP3 restore an already compressed source?

No. It changes the rate of the new encode. Any detail removed before you received the source remains missing.

### Can I rename a file from M4A to MP3?

Renaming changes the label only. Use an actual MP3 export when an app requires MP3.

### Why are two 192 kb/s exports not exactly the same number of bytes?

Length, frame padding, headers and tags affect the count. Measure the saved file before sending it against a hard limit.

### Does a copied M4A keep the video?

It contains the copied AAC audio. Save the original video separately if you will need its picture or other tracks. [Extracting audio from a video](/blog/video-to-audio)
