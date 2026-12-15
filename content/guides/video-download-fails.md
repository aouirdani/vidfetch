---
{
  "title": "Why video downloads fail: a practical checklist",
  "description": "Distinguish a restricted source, a busy service, an expired download link and a broken connection, then retry without bypassing platform protections.",
  "category": "Troubleshooting",
  "created": "2026-10-12",
  "updated": "2026-12-15",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "video-to-audio",
    "video-format-smartphone",
    "backup-your-videos"
  ],
  "sources": [
    {
      "title": "Chrome download help",
      "url": "https://support.google.com/chrome/answer/95759?hl=en"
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
      "title": "ffprobe documentation",
      "url": "https://ffmpeg.org/ffprobe.html"
    }
  ],
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-15",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/incomplete-download.webp",
      "alt": "A measured timeline showing that the truncated clip stopped near 2.92 seconds while both files reported eight seconds",
      "width": 756,
      "height": 248
    }
  ]
}
---
Identify where the failure occurs: before formats appear, after you choose a format, or after a file is already saved. A public post can still restrict downloads, and a file that opens can still be incomplete. The last successful step tells you whether to check the original link, the current transfer, or the file on your device.

## Before formats appear, check the original post

Open the TikTok link normally in a new tab. If it lands on a profile or an image-only post instead of the video you meant, copy the link again from the video’s share menu. If the post is private, requires access you do not have, or the creator restricts downloads, check with the creator. Public visibility and permission to save or reuse the media are separate questions. Check the creator's download setting and any restrictions shown on the post. [Why a TikTok post may not be downloadable](/blog/why-cant-i-save-tiktok)

On VidFetch, a message that TikTok restricts access to the post means the server cannot fetch that specific post. A working TikTok preview on your own device does not change what the server is allowed to access. If a normal, permitted public link returns a temporary limit or an analysis timeout, give it time before retrying once. A different authorised public video can help distinguish a problem with one post from a wider issue. Do not retry repeatedly or try to work around a source restriction or the verification step.

## After formats appear, check where the transfer stopped

The list describes the formats the source offered at analysis time. A choice can become unavailable between analysis and preparation. If the site says that the selected format or transfer is no longer available, re-open the post and fetch the choices again. Start a fresh download using the normal controls. If the page says you have hit a quota or all slots are busy, wait for the service to accept another request instead of issuing several requests at the same time.

VidFetch opens a separate tab for the transfer in its default download mode and starts the download from the current tab in direct mode. If you saw nothing after clicking, look in your browser’s downloads and check whether it reports a blocked window or an interrupted item. Use the existing page to make one deliberate retry if the first transfer ended. Leave browser verification and other site protections in place. If the browser downloaded a file, move on to checking that file before repeating the entire request. [Chrome download help](https://support.google.com/chrome/answer/95759?hl=en)

## A file that opens may still be incomplete

We took an eight-second H.264/AAC MP4 of *Tears of Steel* and made a disposable version containing the first 40% of its bytes. The fast-start MP4 metadata survived at the start. In Google Chrome 158.0.8127.108 on macOS, the local preview reported an eight-second duration for both files, and both began presenting frames. Playback of the incomplete copy ended with the last observed frame at 2.92 seconds. FFmpeg also stopped with a decode error. For the complete copy, Chrome reached the final half-second and FFmpeg decoded the full file.

| Local test file | Size (kB) | Duration shown in Chrome | Last frame observed in preview check | Full decode |
| --- | ---: | ---: | ---: | --- |
| Complete MP4 | 1144.0 | 8.00 s | At least 7.50 s | Passed |
| First 40% of the MP4 | 457.6 | 8.00 s | 2.92 s | Failed |
| Empty file named .mp4 | 0.0 | No preview | None | Rejected before conversion |

![A measured timeline showing that the truncated clip stopped near 2.92 seconds while both files reported eight seconds](/guides/lab/incomplete-download.webp)

The preview test deliberately stops after the complete file reaches the final half-second. Its label describes that test threshold. The incomplete copy ended earlier even though its header reported the full duration. Frame from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation, cut and re-encoded for this test. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

**Method.** We prepared the 01:24–01:32 excerpt of the [Xiph copy of Tears of Steel](https://media.xiph.org/mango/tears_of_steel_1080p.webm) as a 1280 × 534 MP4. The shortened and zero-byte files were generated in the lab. Chrome opened them through the [local compression tool](/compress-video) and the video element recorded presented frame timestamps. We checked decoding with FFmpeg after saving the files. This is a controlled local example of file damage. It does not measure TikTok outages or change the site's normal verification. [ffprobe documentation](https://ffmpeg.org/ffprobe.html) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Pin down the problem on iPhone or Android

**iPhone.** Look for the item in the browser’s downloads and then in Files. Check that it has a plausible size and play near the end, with sound on. If Files can open it but Photos or another app refuses it, verify the video and audio codecs. Test a known H.264/AAC MP4 copy in the same destination. If the download never appears or Files reports a zero-byte item, a [format conversion](/blog/video-to-audio) cannot supply the missing data.

**Android.** In your browser’s Downloads list, look for a completed item and open the same path from Files. A chat preview can be a separate, smaller rendition. Compare the size and test the original in your normal player, then check it in the app where you intend to use it. If the whole file plays in one app and fails in another, focus on the destination’s format support. [Video formats for phones](/blog/video-format-smartphone)

## Common questions

### Why can I watch the post in TikTok but VidFetch shows a restriction?

The app can have a different session and permissions from the public download service. Respect the restriction and use content you can obtain through authorised means.

### Can I recover the missing end by changing the file format?

Re-encoding processes the data the file still contains. If you need the full clip, find a complete permitted copy or restore one from your own backup. [How to test a video restore](/blog/backup-your-videos)

### What should I include when reporting a failure?

Include the app and device, the stage where it stopped and the exact message. If the saved file exists, note the size and whether it plays near the end. Keep verification data, credentials and private download links out of the report.
