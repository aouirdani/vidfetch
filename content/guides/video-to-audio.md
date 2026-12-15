---
{
  "title": "How to convert a video into an audio file",
  "description": "Extract an existing soundtrack or make an MP3 copy of a video you are allowed to use, while preserving the original and checking audio quality.",
  "category": "Audio conversion",
  "created": "2026-10-12",
  "updated": "2026-12-15",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "mp3-vs-m4a",
    "backup-your-videos",
    "video-download-fails"
  ],
  "sources": [
    {
      "title": "Tears of Steel",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "CC BY 3.0",
      "url": "https://creativecommons.org/licenses/by/3.0/"
    },
    {
      "title": "Xiph source",
      "url": "https://media.xiph.org/mango/tears_of_steel_1080p.webm"
    },
    {
      "title": "ffprobe documentation",
      "url": "https://ffmpeg.org/ffprobe.html"
    }
  ],
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-15",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/precise-trim-start.webp",
      "alt": "Stereo waveforms from 0.60 to 1.60 seconds around the 1.10-second cut, with sound present at the start of the saved trim",
      "width": 1170,
      "height": 645
    }
  ]
}
---
If you want only one passage from a video you already have, trim a copy to the relevant range first, then extract its audio. Choose **Precise re-encoding** for a time-sensitive cut and listen to both ends of the result. For a full track that is already AAC, **M4A · AAC** can preserve the eligible audio packets, while MP3 is an option when the destination specifically asks for that format.

## Mark what the listener needs to hear

Open the video in a player and note the first word, musical cue or other sound that belongs in the excerpt. Leave a small margin around it. A useful four-second clip can feel abruptly clipped if you start exactly on a consonant or end before a note finishes. Record your cut times before converting so you can adjust the same original without chaining several lossy exports.

Use [Trim Video](/trim-video) to make a short working video copy when the whole source is longer than you need. **Copy near keyframes** is useful when you want to avoid re-encoding and the cut can move. It works on packets, so the first playable frame and the end may differ from your selection. With **Precise re-encoding**, the tool makes a new video and audio representation to track the selected time span more closely. That can change the encoded streams. The [local audio extraction tool](/video-to-mp3) uses the file you select, so load the trimmed file for a partial extract. Load the original if you need its entire eligible audio track.

## What was saved from a four-second selection

We used the 01:24–01:32 excerpt of *Tears of Steel*. In Google Chrome 158.0.8127.108 on macOS, we selected 1.1–5.1 seconds in both trim modes and extracted MP3 at the 192 kb/s setting from the full clip and each trim. We also ran **M4A · AAC** on the precise trim. Chrome’s normal local tools produced the files below. FFmpeg decoded every saved output completely.

| File supplied to the audio tool | Video duration (s) | Audio mode | Saved audio duration (s) | Size (kB) | Mean file kb/s |
| --- | ---: | --- | ---: | ---: | ---: |
| Full eight-second MP4 | 8.000 | MP3 192 | 8.041 | 193.2 | 192.2 |
| Precise trim | 4.031 | MP3 192 | 4.057 | 97.5 | 192.3 |
| Copy near keyframes | 4.108 | MP3 192 | 4.033 | 97.0 | 192.3 |
| Precise trim | 4.031 | M4A, AAC copy | 4.031 | 63.3 | 125.6 |

![Stereo waveforms from 0.60 to 1.60 seconds around the 1.10-second cut, with sound present at the start of the saved trim](/guides/lab/precise-trim-start.webp)

The plot zooms in from 0.60 to 1.60 s on the source timeline. The lower trace places time zero of the saved precise trim at the requested 1.10 s cut. The saved audio has signal in its first millisecond. Listen to the result to decide whether it contains the passage you want. Audio from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation, cut and re-encoded for the test. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The precise and keyframe versions have similar file sizes here because both contain about four seconds of audio at the same MP3 setting. Equal sizes would not prove they start on the same syllable. Their video and audio durations differ slightly because audio frames and video frames have different timing and the muxer sets track boundaries. The safest check is to listen to the opening, ending and one point in the middle, especially if you need the excerpt for a clip synced to picture.

**Method.** We used the [Xiph source](https://media.xiph.org/mango/tears_of_steel_1080p.webm) and prepared the H.264/AAC MP4 once before the browser runs. Size is decimal kB and the measured file rate is bytes × 8 ÷ duration ÷ 1,000. For M4A, the hashes of all 190 output AAC packets match the corresponding packets in the precise trim. One earlier AAC packet entirely before time zero was omitted. The timing metadata can change while the copied packets stay the same. A separate local test file with no audio stream produced the tool’s no-audio message. [ffprobe documentation](https://ffmpeg.org/ffprobe.html) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Choose what to keep and what to share

When the source audio is already AAC and you need it in a compatible app, first check whether an AAC copy meets the requirement. If you have already made a precise video trim, this copies from that working trim. It does not recover the audio prior to that trim’s re-encode. If you want an editing master for long-term use, keep the best original available with its picture and other tracks. [Back up your videos](/blog/backup-your-videos)

If the recipient requests MP3, select a bitrate based on the content and file budget and make one delivery copy from the best working file. In this example the 192 kb/s full clip was nearly twice the size of the 192 kb/s precise extract, because it ran nearly twice as long. For a hard size limit, trim the words or silence you do not need before dropping the bitrate. [MP3 compared with M4A](/blog/mp3-vs-m4a)

## Listen to the exported file where it will be used

**iPhone.** Open the saved audio file from Files. Listen to the first and last second with headphones or through the app in which you will actually edit or send it. Confirm the extension and the displayed duration. When syncing it to a video, import the file alongside the picture and check that a distinctive beat or word still lands where you expect.

**Android.** Open the result from Downloads and seek close to the end. If your editor has a timeline, inspect where the first word starts and whether the file has an unexpected gap. Test it in the target chat or player too. If [the source itself has no sound track](/blog/video-download-fails), the local tool cannot invent one. Inspect the video on a device that can play its audio codec or return to the original recording.

## Common questions

### Why is the extracted MP3 a little longer than the cut?

The reported file length can include padding and container or encoder timing. A small difference does not by itself mean more speech was added.

### Can a copied M4A make audio sound clearer?

It preserves eligible AAC packets from the source you selected. It cannot change the recording, remove noise or restore details lost in earlier encoding.

### Should I trim the keyframe copy again if it includes the wrong words?

Go back to the original and make one precise trim with a short margin. Listen to that output before making the audio delivery file.
