# Banc de mesure des trois brouillons

Les brouillons anglais de ce dossier sont destinés à la relecture. Le catalogue public utilise les contenus de `content/guides/`. Les mesures ont été réalisées le 14 décembre 2026 avec Google Chrome 158.0.8127.108 sur macOS arm64, sur le build local VidFetch du commit `19ad9a3`. La sonde WebCodecs confirme les encodeurs AVC et AAC. Les conversions du lot n’ont émis que des requêtes GET sans corps sur l’origine locale.

## Sources et crédits

| Extrait | Source directe | Crédits |
| --- | --- | --- |
| Big Buck Bunny, 01:56–02:04, édition Sunflower 4K à 30 i/s | [MP4 d’origine](https://distribution.bbb3d.renderfarming.net/video/mp4/bbb_sunflower_2160p_30fps_normal.mp4) | Blender Foundation © 2008, édition 4K Janus B. Kristensen © 2013 |
| Tears of Steel, 01:24–01:32 | [WebM d’origine](https://media.xiph.org/mango/tears_of_steel_1080p.webm) | Blender Foundation © 2012 |

Les extraits ont été coupés et transcodés. Les visuels correspondent à des recadrages des sorties ou à une visualisation des tailles de fichiers mesurées à partir des pistes audio. [Big Buck Bunny Sunflower](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel](https://mango.blender.org/about/) · [Licence CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)

## Préparer les échantillons

Les fichiers `bunny.mp4` et `steel.mp4` sont les mêmes extraits de huit secondes que pour le [premier lot de trois guides](../adsense-lot-3/README.md#préparer-les-mêmes-fichiers). On conserve la piste stéréo choisie dans chaque source. Pour la comparaison des conteneurs, on prépare deux encodages de la même scène à 1280 × 534. On copie seulement les paquets du WebM dans le second MP4.

```bash
ffmpeg -v error -i "$work/steel.mp4" -t 8 -vf 'scale=1280:-2,setsar=1,format=yuv420p' \
  -c:v libvpx-vp9 -b:v 1000k -g 60 -threads 4 -row-mt 1 -deadline good -cpu-used 4 \
  -c:a libopus -b:a 128k "$work/steel-vp9.webm"

ffmpeg -v error -i "$work/steel-vp9.webm" -c copy -movflags +faststart "$work/steel-vp9.mp4"

ffmpeg -v error -i "$work/steel.mp4" -t 8 -vf 'scale=1280:-2,setsar=1,format=yuv420p' \
  -c:v libx264 -b:v 1000k -g 60 -keyint_min 60 -sc_threshold 0 -threads 4 \
  -c:a aac -b:a 128k -movflags +faststart "$work/steel-avc.mp4"
```

## Rejouer les conversions et vérifier les mesures

Avec Node 22 et les dépendances installées, démarrer un build local sur `127.0.0.1:46139` avec les commandes du premier lot. Depuis la racine du dépôt, garder `$work` comme chemin absolu du dossier d’échantillons.

```bash
lab=docs/seo/drafts/adsense-lot-3b
VIDFETCH_BENCH_WORK="$work" node "$lab/browser.mjs"
python3 "$lab/measure.py" "$work" --release 19ad9a366e7377b7d9df79cb3f3effd749c278b4 \
  --date 2026-12-14 --output "$lab/measurements.json"
VIDFETCH_BENCH_WORK="$work" node "$lab/figures.mjs"
```

Le navigateur a enregistré huit exports de compression, huit exports audio et quatre découpes. La demande négative de copie M4A à partir d’Opus a affiché le refus AAC prévu. FFmpeg a décodé intégralement les 20 fichiers obtenus. Les [relevés](measurements.json) conservent les tailles en octets, les durées, les débits moyens, les dimensions, les codecs et les SHA-256. Le débit total moyen en kb/s est égal aux octets × 8 ÷ les secondes ÷ 1 000. Le test compare la séquence de hachages des paquets AAC copiés, celle des deux flux VP9/Opus remuxés et les sous-séquences des découpes en mode copie.

Le visuel débit/résolution compare l’image 12 de Bunny dans une zone commune de 360 × 252 pixels. L’export 720p est mis à l’échelle avant recadrage avec un filtre bicubique. Le visuel des conteneurs recadre l’image 96 de *Tears of Steel* à la taille native. Le script compare les PNG décodés avant d’ajouter les étiquettes. Le graphique audio trace le poids des quatre fichiers issus de *Tears of Steel*. Il ne mesure pas leur qualité sonore. Les guides proposent des vérifications sur les appareils destinataires. Les résultats expérimentaux proviennent de Chrome sur macOS.

Les liens documentaires ont été ouverts et confirmés le 14 décembre 2026. Pour les deux fichiers vidéo directs, la requête HEAD a renvoyé HTTP 200 et le type vidéo attendu.
