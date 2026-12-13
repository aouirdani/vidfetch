# Relecture des trois guides VidFetch

Les brouillons anglais sont dans ce dossier. Le catalogue du site lit les guides publiés dans `content/guides/`. Les trois guides existants y restent disponibles avec `legacyPublished`. La première relecture est destinée à Claude, puis Aymane Ouirdani valide le contenu et renseigne les champs de relecture au moment de la publication.

## Sources et échantillons

| Extrait | Source directe | Période | Attribution |
|---|---|---|---|
| Big Buck Bunny, édition Sunflower 4K 2D 30 i/s | [MP4 d’origine](https://distribution.bbb3d.renderfarming.net/video/mp4/bbb_sunflower_2160p_30fps_normal.mp4) | 01:56–02:04 | Blender Foundation © 2008 et Janus B. Kristensen © 2013 pour l’édition 4K |
| Tears of Steel, copie Xiph | [WebM d’origine](https://media.xiph.org/mango/tears_of_steel_1080p.webm) | 01:24–01:32 | Blender Foundation © 2012 |

Les deux œuvres sont sous [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Les mesures portent sur des extraits coupés et transcodés pour le test. La documentation des ayants droit détaille les crédits et les conditions. [Big Buck Bunny Sunflower](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel](https://mango.blender.org/about/)

## Préparer les mêmes fichiers

Les deux commandes prennent la durée indiquée et sélectionnent la piste audio utilisée lors du test. Elles écrivent dans un répertoire de travail séparé.

```bash
work=$(mktemp -d)
prepare_clip() {
  ffmpeg -hide_banner -loglevel error -nostdin -rw_timeout 10000000 \
    -ss "$2" -i "$3" -t 8 -map 0:v:0 -map "$4" -vf format=yuv420p \
    -c:v libx264 -preset fast -crf 15 -threads 4 -c:a aac -ac 2 -ar 48000 \
    -b:a 128k -movflags +faststart "$work/$1.mp4"
}
prepare_clip bunny 116 'https://distribution.bbb3d.renderfarming.net/video/mp4/bbb_sunflower_2160p_30fps_normal.mp4' 0:a:1
prepare_clip steel 84 'https://media.xiph.org/mango/tears_of_steel_1080p.webm' 0:a:0
```

La comparaison des encodeurs utilise un intermédiaire FFV1, de même largeur et de même durée entre codecs pour une scène. Les trois encodeurs ciblent 1 500 kb/s, avec un GOP nominal de 120 images. Le résultat AV1 d’un nouveau passage peut varier légèrement.

```bash
for id in bunny steel; do
  ffmpeg -v error -i "$work/$id.mp4" -t 6 -vf scale=1280:-2,setsar=1,format=yuv420p \
    -an -c:v ffv1 -threads 4 "$work/$id-reference.mkv"
  ffmpeg -v error -i "$work/$id-reference.mkv" -c:v libx264 -preset medium -threads 4 \
    -b:v 1500k -g 120 -an -movflags +faststart "$work/$id-h264.mp4"
  ffmpeg -v error -i "$work/$id-reference.mkv" -c:v libx265 -preset medium -x265-params log-level=error:pools=4 \
    -tag:v hvc1 -b:v 1500k -g 120 -an -movflags +faststart "$work/$id-hevc.mp4"
  ffmpeg -v error -i "$work/$id-reference.mkv" -c:v libsvtav1 -preset 8 -svtav1-params lp=4 \
    -b:v 1500k -g 120 -an -movflags +faststart "$work/$id-av1.mp4"
  for codec in h264 hevc av1; do
    ffmpeg -nostdin -hide_banner -i "$work/$id-$codec.mp4" -i "$work/$id-reference.mkv" \
      -lavfi '[0:v]settb=AVTB,setpts=PTS-STARTPTS[a];[1:v]settb=AVTB,setpts=PTS-STARTPTS[b];[a][b]ssim=shortest=1' \
      -f null -
  done
done
```

## Rejouer les exports VidFetch

Le 13 décembre 2026, Playwright 1.64 a lancé le canal Google Chrome 158.0.8127.108 sous macOS. WebCodecs signalait les encodeurs AVC et AAC et un décodeur HEVC. Le script [browser.mjs](browser.mjs) ouvre les interfaces locales de compression et de découpage du build VidFetch `1882473`, puis enregistre les fichiers téléchargés. Le navigateur a uniquement envoyé des requêtes GET sans corps à l’origine locale.

Depuis la racine du dépôt, avec Node 22, les dépendances installées et Google Chrome disponible, démarrer le site de test dans un premier terminal.

```bash
VIDFETCH_TARGET=ovh NEXT_PUBLIC_SITE_URL=https://vidfetch.app NEXT_TELEMETRY_DISABLED=1 npm run build
VIDFETCH_TARGET=ovh NEXT_TELEMETRY_DISABLED=1 npm run start -- --hostname 127.0.0.1 --port 46139
```

Revenir dans le terminal qui a préparé les échantillons, où `$work` désigne leur répertoire, puis lancer les essais depuis la racine du dépôt.

```bash
VIDFETCH_BENCH_WORK="$work" node docs/seo/drafts/adsense-lot-3/browser.mjs
```

[Les relevés](measurements.json) conservent les tailles en octets, les durées, les codecs, les dimensions et les SHA-256. Les mesures de sortie s’obtiennent en examinant les fichiers réellement enregistrés avec `ffprobe -v error -show_format -show_streams -of json`. Le débit total moyen en kb/s est égal à huit fois la taille en octets divisée par la durée en secondes et par 1 000.

FFmpeg a décodé intégralement les 18 fichiers exportés par VidFetch, dont les deux conversions d’un fichier H.265. Pour les deux essais **Copy near keyframes**, `ffprobe -show_packets -show_data_hash SHA256` a confirmé que les paquets vidéo et audio de sortie correspondent à une séquence de paquets du fichier d’entrée. Les sections iPhone et Android proposent une procédure de vérification sur le téléphone du destinataire.

## Reproduire les visuels

Les coordonnées de chaque recadrage sont dans `measurements.json`, dans l’ordre `x, y, largeur, hauteur`. Il faut décoder l’image à son index vidéo, recadrer chaque export et placer les recadrages côte à côte à leur taille native. Les indices commencent à zéro. La figure des résolutions montre la même zone à 720p et 1080p, avec un recadrage de 240 × 168 pixels et un de 360 × 252 pixels. La composition conserve chaque pixel des images recadrées. Les légendes créditent les extraits et indiquent les modifications.

Les liens documentaires ont été ouverts le 13 décembre 2026. Le guide Apple sur les métadonnées s’affiche dans la langue locale après redirection. Les liens directs vers les fichiers sources répondent en HTTP 200 avec les types vidéo attendus.
