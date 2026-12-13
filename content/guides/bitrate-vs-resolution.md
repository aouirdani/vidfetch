---
{
  "title": "Bitrate vs resolution: what controls video quality and size?",
  "description": "Understand how pixels, data rate, duration and codecs work together, with a simple size calculation and examples for choosing a video.",
  "category": "Video quality",
  "created": "2026-10-12",
  "updated": "2026-12-14",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "720p-1080p-4k",
    "reduce-video-size",
    "mp3-vs-m4a"
  ],
  "sources": [
    {
      "title": "Big Buck Bunny credits",
      "url": "https://bbb3d.renderfarming.net/download.html"
    },
    {
      "title": "CC BY 3.0",
      "url": "https://creativecommons.org/licenses/by/3.0/"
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
      "title": "Tears of Steel, © 2012 Blender Foundation",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "Android media formats",
      "url": "https://developer.android.com/media/platform/supported-formats"
    }
  ],
  "seoTitle": "Bitrate vs resolution: video quality and size",
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-14",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/bitrate-resolution.webp",
      "alt": "Bunny’s eye and cheek in a 720p Light export enlarged to the same display grid as the 1080p Strong export",
      "width": 736,
      "height": 292
    }
  ]
}
---
If you are trying to meet a file-size limit, start with the video's duration and average bitrate. If small text or fine detail matters, keep enough pixels to make it legible and adjust the bitrate after checking a short export. Our 1080p Strong export of an eight-second animation was smaller than its 720p Light export, even though it contained more pixels per frame.

## Start with the limit you are trying to meet

A resolution such as 1920 × 1080 counts the pixels in each frame. A bitrate counts the data encoded per second. A file's total bitrate includes the video, audio and a small amount of overhead for things such as timing and indexing. Video tools often display the video target alone. If a target is marked 1,000 kb/s, the finished file can exceed that rate once audio is added, and the video encoder itself can land above or below the target.

At a fixed duration, file size is proportional to the measured average total bitrate. Changing resolution can make the picture easier to compress at that rate, or let you reduce the rate without ruining the intended viewing experience. The setting does not by itself specify how many bytes the encoder will use. A 1080p clip with a static background can fit the same budget as a lower-resolution clip with rapid movement, although the two clips will spend their data differently.

## What eight exports actually weighed

We used [Compress Video](/compress-video) with Strong (500 kb/s video target) and Light (2,000 kb/s video target), each at the 720p and 1080p height caps. Google Chrome 158.0.8127.108 on macOS supported AVC and AAC encoding. It produced H.264/AAC MP4 for all eight runs. We kept each eight-second working copy intact and used the tool's normal 128 kb/s AAC audio target. A cap limits height while preserving the original proportions. The 1080p cap therefore left the 1920 × 800 source at 1920 × 800.

| Source | Cap and preset | Actual output | File size (MB) | Total kb/s |
| --- | --- | --- | ---: | ---: |
| Big Buck Bunny | 720p Strong | 1280 × 720 | 0.667 | 665 |
| Big Buck Bunny | 720p Light | 1280 × 720 | 2.198 | 2192 |
| Big Buck Bunny | 1080p Strong | 1920 × 1080 | 0.787 | 785 |
| Big Buck Bunny | 1080p Light | 1920 × 1080 | 2.225 | 2219 |
| Tears of Steel | 720p Strong | 1728 × 720 | 0.529 | 528 |
| Tears of Steel | 720p Light | 1728 × 720 | 1.714 | 1709 |
| Tears of Steel | 1080p Strong | 1920 × 800 | 0.548 | 546 |
| Tears of Steel | 1080p Light | 1920 × 800 | 1.715 | 1711 |

![Bunny’s eye and cheek in a 720p Light export enlarged to the same display grid as the 1080p Strong export](/guides/lab/bitrate-resolution.webp)

Frame 12 at 0.40 seconds into the excerpt. The 720p Light frame is scaled to 1920 × 1080 with bicubic filtering before both frames are cropped to the same display rectangle. Look at the eyelid and the fur above the cheek. The comparison shows these two encodes at one display zoom. Still from [Big Buck Bunny](https://bbb3d.renderfarming.net/download.html), © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen. Crops from re-encoded copies. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

At 720p, moving Bunny from Light to Strong brought the output from 2.198 MB to 0.667 MB. Keeping Light and moving from the 1080p to the 720p cap saved only about 0.027 MB in the same scene. On the *Tears of Steel* clip, the two Light results were within 1.9 kB of each other. These are measurements of two scenes under specific settings. Use them to decide what to test, especially when a frame contains fast motion, noise or tiny text.

**Method.** The excerpts are 01:56–02:04 from the 4K 30 fps *Big Buck Bunny* Sunflower release and 01:24–01:32 from the Xiph copy of *Tears of Steel*. We cut and transcoded H.264/AAC working copies once, then used identical inputs for every preset. File size is decimal MB. Total kb/s is saved bytes × 8 ÷ [ffprobe](https://ffmpeg.org/ffprobe.html) duration in seconds ÷ 1,000. The source clips and their modifications are listed in the [measurement notes](https://github.com/aouirdani/vidfetch/blob/c091e47ca8b07127f79c0ce30201789c707bc40c/docs/seo/drafts/adsense-lot-3b/README.md). [Big Buck Bunny credits](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel, © 2012 Blender Foundation](https://mango.blender.org/about/) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Work backwards from a real upload budget

For a 60-second clip and a limit of 12 MB, the ceiling is 1,600 kb/s total. Reserve 10% for variation and container overhead, leaving about 1,440 kb/s total. With [128 kb/s audio](/blog/mp3-vs-m4a), that gives about 1,312 kb/s for video. This calculation is a starting point for selecting a preset. After export, trust the actual byte count and leave room for any size increase caused by the receiving app. If an app states its limit in MiB, use 1,048,576 bytes per MiB when you calculate.

Start with a scene that is hard to encode. For a sports clip, use a pan with grass or a crowd. For a screen recording, use the smallest text someone needs to read and a moment with scrolling. Test two presets at the same cap, then change the cap if the size or legibility still misses your goal. Use the same player and zoom for both copies. Keep the original in case someone needs a larger or clearer delivery file. [How to reduce video size](/blog/reduce-video-size)

## Check the copy on the recipient’s phone

**iPhone.** Save the output in Files and check its size there. Open it at normal viewing size, then pause where a label or face matters. Inspect how the picture holds up during motion and seek near the end. If your recipient needs Photos, import this same copy into Photos and repeat the check. A successful preview in a browser does not guarantee that the sharing app accepts that file.

**Android.** Open the saved file from Downloads, then open it in the gallery or messaging app that will receive it. Compare the same segment at the same zoom and make sure speech and background sound play. If the messaging service shrinks the uploaded copy, check that delivered file before using it as a reference. Android’s codec and container tables give a starting point for compatibility. [Android media formats](https://developer.android.com/media/platform/supported-formats)

## Common questions

### Is higher bitrate always visible?

At some point more data can produce very little visible improvement for a particular clip and display. Start with the lower setting that passes your viewing test, and raise it for the scenes where you can name a defect.

### Why did a smaller export look worse around moving edges?

A lower target gives the encoder less data during complicated motion. Compare the same frames, then try a less aggressive preset or fewer pixels at the same size budget.

### Can a 720p copy be better for archiving than the original?

Keep the original to preserve the detail available at capture. Make a separate 720p delivery copy and mark its intended use. [Understanding 720p, 1080p and 4K](/blog/720p-1080p-4k)
