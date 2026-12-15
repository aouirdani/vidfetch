---
{
  "title": "Choosing a video format for your smartphone",
  "description": "Pick a playable video for a phone by checking container, codecs, resolution and available storage instead of relying on a filename alone.",
  "category": "Playback",
  "created": "2026-10-12",
  "updated": "2026-12-15",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "mp4-vs-webm",
    "h264-h265-av1",
    "720p-1080p-4k"
  ],
  "sources": [
    {
      "title": "Apple HEVC compatibility",
      "url": "https://support.apple.com/en-us/116944"
    },
    {
      "title": "Android media formats",
      "url": "https://developer.android.com/media/platform/supported-formats"
    },
    {
      "title": "Tears of Steel",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "Big Buck Bunny",
      "url": "https://bbb3d.renderfarming.net/download.html"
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
    }
  ],
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-15",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/phone-landscape-portrait.webp",
      "alt": "Widescreen Tears of Steel and vertical Big Buck Bunny frames from two H.264/AAC MP4 exports",
      "width": 612,
      "height": 290
    }
  ]
}
---
If you are sending one video to an unknown phone or app, start with an MP4 carrying H.264 video and AAC audio. Keep the camera or download original separately. Before sending a batch, open one saved file in the exact app the recipient will use and check its picture, sound, orientation and ending.

## Decide which combination needs to work

A phone can play a video in a browser and still have trouble with that file in Photos, a gallery, an editor or a chat app. Different apps can choose different decoders or restrict which container and tracks they accept. The extension tells you how a file is packaged. A file named `.mp4` can contain H.264 or HEVC, for example. It can also contain a track the receiving app does not decode. Inspect both streams if a video is visible but silent. [Understanding MP4 and WebM](/blog/mp4-vs-webm)

Choose a share format based on where the video goes next. For editing, you may need the original resolution, high frame rate, HDR or additional audio tracks. For a chat preview, a shorter and smaller delivery copy is often sufficient. If the recipient already accepts your HEVC source or WebM, test that version before spending time and quality on an extra conversion. [Apple HEVC compatibility](https://support.apple.com/en-us/116944) · [Android media formats](https://developer.android.com/media/platform/supported-formats)

## Three imports and the files Chrome saved

We imported three prepared files into [Compress Video](/compress-video) with Google Chrome 158.0.8127.108 on macOS. We chose Balanced and the automatic size option, with the original proportions. Chrome reported HEVC decoding and AVC/AAC encoding support. The three browser exports were H.264/AAC MP4. Each passed a complete FFmpeg decode and played to within half a second of the reported end in Chrome’s local preview.

| Input tested | Input frame | Input size (MB) | Export frame | Export size (MB) | Export total kb/s |
| --- | --- | ---: | --- | ---: | ---: |
| HEVC/AAC MP4, Tears of Steel | 1280 × 534 | 1.275 | 1280 × 534 | 0.699 | 926 |
| VP9/Opus WebM, Tears of Steel | 1280 × 534 | 1.118 | 1280 × 534 | 0.932 | 929 |
| H.264/AAC MP4, Big Buck Bunny portrait | 720 × 1280 | 2.946 | 720 × 1280 | 1.200 | 1197 |

![Widescreen Tears of Steel and vertical Big Buck Bunny frames from two H.264/AAC MP4 exports](/guides/lab/phone-landscape-portrait.webp)

Both outputs are MP4 with H.264 video and AAC audio. The frames are shown with their original proportions. The vertical input was cropped during test preparation. The browser export kept that existing shape. Stills from [Tears of Steel](https://mango.blender.org/about/), © 2012 Blender Foundation, and [Big Buck Bunny](https://bbb3d.renderfarming.net/download.html), © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen. Cut and re-encoded for this test. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The HEVC output is smaller than the WebM output in the table partly because the HEVC sample is shorter. Compare rates as well as file sizes when durations differ. Both wide clips kept their 1280 × 534 shape. The vertical copy kept 720 × 1280, even though its height exceeds 1080, because the automatic mode checks both the short and long edges. A numeric height cap is a separate setting. Check the actual dimensions if the composition has to fit a particular window. [What 720p and 1080p describe](/blog/720p-1080p-4k)

**Method.** We cut from 01:24 onward in the [Xiph copy of Tears of Steel](https://media.xiph.org/mango/tears_of_steel_1080p.webm) and 01:56–02:04 in the 4K Sunflower edition of *Big Buck Bunny*. The HEVC sample contained six seconds of video with AAC; the WebM and portrait samples were eight seconds. Decimal MB and measured file bytes × 8 ÷ [ffprobe](https://ffmpeg.org/ffprobe.html) duration ÷ 1,000 give the sizes and rates. These are Chrome exports on a Mac. The phone steps below are checks to perform on your destination, since copying an H.264 file does not establish support in every app or on every device.

## Keep the orientation you actually need

When the original is vertical, open the exact file you are going to send and check that it stands upright with the phone rotation lock on. Some camera files keep their rotation in metadata. An app can interpret that differently, especially after import into an editor. If a clip needs cropping, use an editor that lets you see what is lost at each edge. Automatic size in the compression tool preserves proportions and constrains dimensions. It does not choose a different composition.

When an export changes the codec, inspect the parts that matter: fast motion, small captions, first and last frames, and quiet speech. Use a short representative clip to test whether a smaller delivery version is acceptable before trying the same settings on a long master. The target bitrate and available video encoder affect the result. If your browser cannot decode an input, try a compatible export from the original application on a copy. [H.264, H.265 and AV1](/blog/h264-h265-av1)

## Check the destination on iPhone and Android

**iPhone.** Save the file in Files, confirm its size and open it. Play near a scene change and near the end. Switch to Photos or your editing or messaging app if that is where the file will be used. Confirm that it shows up in the library, keeps the intended orientation and plays speech or music. A working Safari preview may be useful for diagnosing which app refuses the file.

**Android.** Open the saved file from Downloads, then share it to the destination app. Check the picture and sound there, including after scrolling to the last few seconds. If it works in a standalone player but that destination rejects it, try a short H.264/AAC copy at a smaller cap and check the destination’s size limit. Some services send a compressed version. Check the file the recipient gets if you need original detail.

## Common questions

### Does an MP4 guarantee that every phone will open it?

Check the codec and the destination. H.264/AAC in MP4 is a useful starting point, and frame size, profile, frame rate or file size can still matter. Test a short real example on the receiving device.

### Can I switch an HEVC file to H.264 by renaming it?

No. Use a conversion that encodes H.264 video and inspect the resulting stream. Keep your HEVC original if you may want its qualities later.

### Why does my browser show WebM after conversion?

VidFetch prefers MP4 when the necessary AVC and AAC encoders are available. With a video that contains audio, the WebM fallback needs VP8 and Opus support. The saved format is the one to test or share.
