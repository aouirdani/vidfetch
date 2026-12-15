---
{
  "title": "How to back up your own videos and verify the copies",
  "description": "Keep original recordings, organize independent copies and test restoration so a backup means more than a folder you have never checked.",
  "category": "Personal archives",
  "created": "2026-10-12",
  "updated": "2026-12-15",
  "published": "2026-10-29",
  "status": "published",
  "related": [
    "mp4-vs-webm",
    "reduce-video-size",
    "video-to-audio"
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
      "title": "Tears of Steel, © 2012 Blender Foundation",
      "url": "https://mango.blender.org/about/"
    },
    {
      "title": "Microsoft Get-FileHash documentation",
      "url": "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash"
    },
    {
      "title": "Apple transfer instructions",
      "url": "https://support.apple.com/en-us/120267"
    }
  ],
  "seoTitle": "Back up your videos and verify the copies",
  "reviewedBy": "Aymane Ouirdani",
  "reviewedAt": "2026-12-15",
  "author": "Aymane Ouirdani",
  "images": [
    {
      "src": "/guides/lab/archive-vs-share.webp",
      "alt": "Paired crops from the Big Buck Bunny working master and its smaller 720p delivery copy",
      "width": 708,
      "height": 264
    }
  ]
}
---
Keep the best version you have as the master, then make smaller copies for sharing. A backup should let you restore the master after something happens to your phone or computer. Test that restore on one clip before you clear space or replace anything.

## Decide what belongs in the archive

For a clip you filmed, the file from the camera or phone is usually the best master. A version already sent through a messaging app may have been resized or recompressed. If the only version you have is a download you had permission to save, keep the delivered file as your archival copy. A second conversion cannot recover detail that was lost before that copy reached you. Keep a note of where it came from and any credits or permissions you need later.

Use separate folders for masters and working copies. For example, save the original in `2026-12-14-studio/masters` and an export in `2026-12-14-studio/exports`. Give the export a useful name such as `interview-720p-share.mp4`. Keep the audio recording, subtitle file or written credits next to the master if you need them to use the footage later. The version you send to someone can be replaced when their requirements change. The master is the file you want your backup to recover.

## A restore and a share copy from the same clips

We copied two licensed clips to a backup location, then restored them as separate files. We compared SHA-256 digests of the complete files. In Google Chrome 158.0.8127.108 on macOS, we also made 720p-capped Balanced share copies with [Compress Video](/compress-video). Both browser exports were H.264/AAC MP4. File sizes are decimal MB and the mean rates include audio and container data.

| Working master | File checked | Actual frame | Size (MB) | Total kb/s | SHA-256 vs. master |
| --- | --- | --- | ---: | ---: | --- |
| Big Buck Bunny | Master and restored copy | 3840 × 2160 | 22.855 | 22855 | Same |
| Big Buck Bunny | Balanced share copy | 1280 × 720 | 1.178 | 1175 | Different |
| Tears of Steel | Master and restored copy | 1920 × 800 | 7.621 | 7621 | Same |
| Tears of Steel | Balanced share copy | 1728 × 720 | 0.922 | 920 | Different |

![Paired crops from the Big Buck Bunny working master and its smaller 720p delivery copy](/guides/lab/archive-vs-share.webp)

The same Bunny frame from the verified master and the browser export. The smaller copy is scaled to the master’s display grid before both are cropped to the same region. Still from [Big Buck Bunny](https://bbb3d.renderfarming.net/download.html), © 2008 Blender Foundation, 4K Sunflower edition © 2013 Janus B. Kristensen. Crops from prepared and re-encoded copies. [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

The 720p Bunny file used about 5% of the space occupied by its working master. That makes it practical to send, especially when mobile data or an upload limit matters. The hash comparison answers a different question. Matching digests for master, backup and restore show that the recovered file kept the same bytes. Even if a share copy looks fine at a normal phone zoom, its differing digest confirms that it is a separate rendition. [How to reduce video size](/blog/reduce-video-size)

**Method.** The working masters are 01:56–02:04 from the 4K Sunflower release of *Big Buck Bunny* and 01:24–01:32 from the Xiph copy of *Tears of Steel*, already cut to H.264/AAC for the experiment. We copied and restored both without conversion, calculated SHA-256 for each complete file and decoded the browser outputs with FFmpeg. We calculated the average rate as bytes × 8 ÷ [ffprobe](https://ffmpeg.org/ffprobe.html) duration ÷ 1,000. The recovery test used separate files on the same Mac. It checks copy integrity and does not model a drive failure. [Big Buck Bunny credits](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel, © 2012 Blender Foundation](https://mango.blender.org/about/) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## Test a real recovery before deleting a device copy

1. Copy the master to a backup location that remains available if your everyday device fails. An external drive disconnected after copying and a separate versioned backup are examples of independent locations.
2. Restore one file into a fresh folder. Check that you can sign in or unlock storage using what you will actually have in a recovery. Check audio, duration and a frame near the end.
3. Compare a SHA-256 digest calculated for the master before backup with the digest of the restored file. Keep the digest list beside the archive and keep a copy of that list with your backup notes.
4. Save the original on the device until the restore has passed. Repeat the test after moving to a new phone, drive or backup service.

On macOS, run `shasum -a 256 "original.mp4" "restored.mp4"`. Compare the first field on the two lines. On Windows, run `Get-FileHash -Algorithm SHA256 "original.mp4", "restored.mp4"` in PowerShell and compare the Hash values. The names can differ. The digest is based on the file contents. A mismatch after an intended exact copy is a reason to check which file was selected and copy again from the known original. [Microsoft Get-FileHash documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash)

## Check a phone restore

**iPhone.** Transfer a short original to a Mac or PC and confirm whether your export or transfer settings [preserve its format](/blog/mp4-vs-webm) before documenting a checksum. For photos and videos in iCloud Photos, confirm you have a full-resolution copy available to export when you restore. Open the recovered file in Files and, if that is how you plan to use it, import it into Photos. Check the end and listen for audio. [Apple transfer instructions](https://support.apple.com/en-us/120267)

**Android.** Locate the camera or Downloads file before copying. Check the name and size in Files or your device’s file manager. Restore to a new folder, open it in your gallery or editor and seek near the end. A thumbnail may appear even for an incomplete copy. For a transfer to a computer, compare checksums there after copying the original and the restored file.

## Common questions

### Are two folders on one phone enough?

They help avoid opening the wrong copy, but both disappear if that phone is lost or its storage fails. Keep a copy that can be recovered independently.

### Does a matching hash guarantee a playable video?

It guarantees that you recovered the same bytes for this comparison. An incomplete source will still match a perfect copy of itself. Play the master and the restored file through the part you need.

### Which copy should I delete when I need space?

Start with recreatable exports after checking that you can restore their masters. Keep a copy of any export that is itself a deliverable you cannot recreate.
