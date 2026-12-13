# Banc de mesure des quatre derniers brouillons

Les brouillons anglais de ce dossier sont destinés à la relecture. Le 14 décembre 2026, Playwright a lancé Google Chrome 158.0.8127.108 sous macOS arm64 pour tester le build local VidFetch du commit `07aaa1d`. WebCodecs a signalé un décodeur HEVC et les encodeurs AVC et AAC. Les conversions et les essais de prévisualisation n’ont émis que des requêtes GET sans corps sur l’origine locale.

## Sources et échantillons

| Extrait | Source directe | Crédits |
| --- | --- | --- |
| Big Buck Bunny, 01:56–02:04, édition Sunflower 4K à 30 i/s | [MP4 d’origine](https://distribution.bbb3d.renderfarming.net/video/mp4/bbb_sunflower_2160p_30fps_normal.mp4) | Blender Foundation © 2008, édition 4K Janus B. Kristensen © 2013 |
| Tears of Steel, à partir de 01:24, six ou huit secondes selon l’essai | [WebM d’origine](https://media.xiph.org/mango/tears_of_steel_1080p.webm) | Blender Foundation © 2012 |

Le travail porte sur des extraits coupés, recadrés ou transcodés. Les visuels associent des recadrages des sorties ou des observations de lecture et les tracés de forme d’onde des fichiers enregistrés. [Big Buck Bunny Sunflower](https://bbb3d.renderfarming.net/download.html) · [Tears of Steel](https://mango.blender.org/about/) · [Licence CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)

## Préparer les fichiers

Utiliser les fichiers `bunny.mp4` et `steel.mp4` issus de la préparation du [premier lot de trois guides](../adsense-lot-3/README.md), puis `steel-avc.mp4` et `steel-vp9.webm` préparés pour le [deuxième lot de trois guides](../adsense-lot-3b/README.md). Le fichier vidéo HEVC seul, nommé `steel-hevc.mp4`, provient de la comparaison des encodeurs du premier lot.

```bash
ffmpeg -v error -i "$work/steel-hevc.mp4" -i "$work/steel.mp4" -t 6 \
  -map 0:v:0 -map 1:a:0 -c copy -tag:v hvc1 -movflags +faststart "$work/steel-hevc-aac.mp4"

ffmpeg -v error -i "$work/bunny.mp4" \
  -vf 'crop=1216:2160,scale=720:1280,setsar=1,format=yuv420p' \
  -threads 4 -c:v libx264 -preset fast -crf 18 -g 60 -c:a copy -movflags +faststart "$work/bunny-portrait.mp4"

ffmpeg -v error -i "$work/steel-avc.mp4" -map 0:v:0 \
  -c:v copy -movflags +faststart "$work/steel-silent.mp4"

python3 - "$work" <<'PY'
from pathlib import Path
import sys

folder = Path(sys.argv[1])
complete = (folder / 'steel-avc.mp4').read_bytes()
(folder / 'steel-incomplete.mp4').write_bytes(complete[:len(complete) * 2 // 5])
(folder / 'empty.mp4').write_bytes(b'')
PY
```

Le fichier incomplet est une copie de laboratoire contenant les premiers 40 % des octets de l’extrait complet, en conservant l’en-tête du MP4. Le fichier vide et le MP4 sans piste audio servent de témoins négatifs. Aucun trajet réseau public, accès à un post TikTok ou contrôle Turnstile n’entre dans cette mesure.

## Rejouer les mesures

Avec Node 22 et les dépendances installées, compiler et démarrer un build local sur `127.0.0.1:46139` avec les commandes du premier lot. Depuis la racine du dépôt, garder `$work` comme chemin absolu du dossier d’échantillons.

```bash
lab=docs/seo/drafts/adsense-lot-3c
VIDFETCH_BENCH_WORK="$work" node "$lab/browser.mjs"
python3 "$lab/measure.py" "$work" --release 07aaa1d17bed636b2d43ec3b8b578cffc1e85743 \
  --date 2026-12-14 --output "$lab/measurements.json"
VIDFETCH_BENCH_WORK="$work" node "$lab/figures.mjs"
```

Le navigateur a enregistré onze fichiers. FFmpeg a vérifié le décodage complet de chacun. Pour la prévisualisation, Chrome relève les images présentées à une vitesse de lecture de 2×, avec un budget de huit secondes. Pour un fichier complet, le relevé s’arrête à la première image de la dernière demi-seconde. Pour le fichier tronqué, la dernière image présentée se situe à 2,92 s malgré une durée de 8 s annoncée dans l’en-tête. Le calcul du débit moyen en kb/s est égal aux octets × 8 ÷ la durée en secondes ÷ 1 000.

Les restaurations du lot sont des copies exactes sur le même Mac. Le contrôle compare les SHA-256 du fichier de travail, de la copie et de sa restauration, puis celui de l’export de partage. Lors de l’extraction AAC, la séquence des 190 paquets de sortie correspond à celle des 190 derniers paquets du MP4 issu de la coupe précise. Le premier paquet du MP4 précède entièrement le temps zéro. Il est omis lors de la copie M4A. Les [relevés détaillés](measurements.json) conservent les tailles, durées, codecs, SHA-256 et résultats.

Les visuels utilisent l’image 42 de Bunny sur une grille d’affichage de 1920 × 1080 pour la comparaison archive/partage, l’image 36 de *Tears of Steel* pour le test de fichier incomplet et l’image 48 de la sortie paysage et l’image 12 de la sortie portrait. Les deux formes d’onde sont dérivées des fichiers MP3 sauvegardés, chacune sur sa propre échelle temporelle. Le tracé retient les pics et applique la même échelle d’amplitude en racine carrée aux deux fichiers.

Les liens documentaires ont été ouverts et confirmés le 14 décembre 2026. Pour les deux sources vidéo directes, la requête HEAD a renvoyé HTTP 200 et le type vidéo attendu.
