# Migration de VidFetch sur le ThinkCentre

Le kit s'applique par phase après le « go » de l'éditeur. La branche de préparation n'active ni publication ni déploiement. La référence de départ est la release OVH 83f039a3b00c92daa6021454deb8d7d89aa4c006. Les trois empreintes figurent dans production-reference.json.

## Construire et vérifier sur le poste de travail

- Installer les dépendances du dépôt avec npm ci --ignore-scripts.
- Exécuter bash deploy/home/check.sh avec Python 3.11+, Node 22 et ShellCheck. Sur un environnement Linux de test doté de nft, VIDFETCH_CHECK_NETLINK=1 ajoute la validation des règles par le noyau. Avec systemd et les droits de lancer une unité transitoire, VIDFETCH_CHECK_PROC=1 vérifie les lectures de /proc/self sous le durcissement du moteur et du relais.
- Construire les trois bundles de référence avec bash deploy/home/build-reference.sh build/home-reference. Le script utilise un checkout temporaire au commit de production et compare chaque empreinte.
- Sur Linux x86_64 et Node 22, construire la release de la branche validée avec node deploy/home/build-release.mjs. Cette commande reprend le builder OVH pour le frontend et ajoute le bundle public-worker au manifeste. Créer l'archive depuis la racine du dossier de release et conserver son SHA-256. Une release de la branche est nécessaire pour le socket d'admission et le diagnostic de santé privé.
- Les tests backend et passerelle utilisent des médias ou des sources de test. L'activation physique du macvlan, le contrôle des UID sur Ubuntu et les téléchargements de recette restent réservés aux phases prévues.

## Périmètre et retour arrière

L'exécution se fait depuis un checkout du kit, via SSH avec la clé et l'empreinte d'hôte déjà approuvées. Utiliser sudo -n et s'arrêter si sudo demande un mot de passe. Le kit prend une sauvegarde privée avant les changements, sous /var/lib/vidfetch-home/rollback. La sauvegarde phase 0 de chaque hôte reste disponible pour la restauration manuelle.

Le point d'entrée est python3 deploy/home/control.py. Le même script est installé dans /opt/vidfetch-home/kit/control.py. Toutes les phases locales ci-dessous acceptent --dry-run et --rollback. La commande rollback-all déroule ces retours arrière en ordre inverse. À partir de la bascule publique, remettre d'abord le DNS vers OVH dans Cloudflare.

Les opérations lisent avant et après l'état des unités et des conteneurs protégés, la route du tunnel Kitchen by Lola et le statut HTTP de Ghost sur 127.0.0.1:2368. La route est relevée dans la dernière configuration du connecteur ou par son fichier d'ingress local. Les valeurs d'authentification restent hors des rapports. Pour les étapes manuelles des phases 5, 7 et 8, encadrer l'opération avec les commandes services --save <fichier-root> et services --compare <fichier-root>. Un écart est signalé à l'éditeur. La politique de redémarrage de coolify-proxy appartient à Coolify.

## Phase 2 · Installer à l'arrêt

1. Vérifier la disponibilité des binaires root existants. Sous Ubuntu, prévoir Python 3.11+, iproute2, nft, dig, curl et systemd-socket-proxyd. iputils-arping est nécessaire à partir de la phase 3. Les options --node, --yt-dlp, --ffmpeg, --caddy et --cloudflared sélectionnent les exécutables root à copier dans le répertoire d'outils dédié. La configuration a été validée avec Caddy 2.11. Le binaire cloudflared doit gérer --token-file (2025.4.0 ou ultérieur).
2. Lancer phase2 --release <archive> --sha256 <somme> en dry-run, puis en mode normal après validation. L'ancienne préparation versionnée sur l'hôte est sauvegardée et ses unités inactives sont retirées. La phase 0 a constaté l'absence du namespace, de son veth et de vidfetch_ns_guard. Si l'un de ces objets a réapparu, inventorier son propriétaire avant de le retirer.
3. Vérifier les UID système distincts, le garde de boucle locale et les trois services : Next sur 3001, passerelle sur 8789, Caddy sur 8080. Le moteur, le relais, le namespace, le macvlan et le tunnel dédié seront activés aux phases suivantes.

Le garde autorise uniquement Caddy vers 3001 et 8789, la passerelle vers 18788, et le compte du tunnel dédié vers 8080. L'admission et le diagnostic privés de Next passent par un socket Unix de Caddy à accès de groupe. Caddy retire Authorization vers Next et conserve le Bearer nécessaire aux contrôles de la passerelle, comme sur OVH. Le Host et le schéma HTTPS sont transmis explicitement. Les routes de transfert sont limitées dans Caddy et contrôlées par la passerelle via Host, Origin, preuve et ticket.

## Phase 3 · Activer et vérifier le réseau

Demander au préalable la plage DHCP, les redirections de ports, l'UPnP et l'accès distant de la Bbox. Choisir avec l'éditeur une IPv4 fixe dans 192.168.1.0/24, hors DHCP. Lancer phase3 --address <IP> --dhcp-first <début> --dhcp-last <fin> --bbox-reviewed. Le kit vérifie le conflit d'adresses avant de lever le lien.

Le namespace désactive IPv6, installe et relit les règles, puis configure le macvlan eno1. Linux exige un lien administrativement levé pour installer la route par défaut. Les règles bloquent encore tout trafic IP et ARP sur le lien jusqu'à la confirmation de la route et du voisin. Un échec abaisse immédiatement le lien. La passerelle Bbox a un voisin ARP permanent et le filtrage ARP limite les échanges à cette passerelle. Le moteur ne dispose que de TCP 80/443 vers IPv4 publiques, et de DNS TCP/UDP vers 1.1.1.1 et 8.8.8.8. Deux réponses HTTPS concordantes via eno1 servent à connaître l'adresse publique de la Bbox. Le minuteur bloque les adresses successives et vérifie l'empreinte et les compteurs d'isolation. Une vérification échouée coupe le lien et arrête le moteur. Seul le vérificateur écrit le profil vidfetch-netns-v1 après la suite complète.

Le port 18788 est ouvert par systemd sur la boucle locale hôte. Le processus de relais reprend le descripteur dans le namespace, conserve seulement les variables d'activation de socket et atteint 127.0.0.1:8788. Le moteur lance yt-dlp avec --ignore-config et un environnement vide puis explicitement reconstruit. La sonde de refus vers 9.9.9.9:53 envoie une requête DNS A valide en UDP et vérifie aussi le compteur de refus.

L'éditeur choisit le moment du reboot. Au démarrage, le kit réessaie la détection concordante de l'IPv4 publique avant de créer le namespace. Le moteur attend ensuite la vérification d'isolation. L'unité vidfetch-home-observe-boot.service relève le statut de coolify-proxy, les éventuelles écoutes génériques sur [::]:80/443 et 0.0.0.0:80/443, la route Kitchen by Lola, le statut Ghost local et la santé du moteur. Lire le résultat avec journalctl -b -u vidfetch-home-observe-boot.service. Toute réapparition de Traefik ou d'une écoute est signalée à l'éditeur.

## Phase 4 · État, secrets et conformité

- Lancer phase4 --ovh-identity <clé-SSH-autorisée-sur-le-ThinkCentre> depuis le ThinkCentre. SSH utilise l'empreinte d'hôte OVH connue et sudo -n côté OVH. Les trois fichiers d'environnement et une copie SQLite cohérente transitent de serveur à serveur. Pour un transfert préalablement déposé dans un fichier root privé, utiliser --archive <export>. Les fichiers d'origine restent en sauvegarde privée. Le runtime conserve les clés de signature et Turnstile et applique ses propres paramètres d'isolation.
- L'audit SEO compare l'origine publique et Caddy via curl --resolve sous l'UID du tunnel dédié. Il exige exactement 154 URL, le même statut, les mêmes redirections, les mêmes champs SEO, le même périmètre AdSense 114/40 et les mêmes octets pour robots.txt, ads.txt et sitemap.xml. Un écart bloque la phase et restaure la configuration et la base précédentes.
- Exécuter les contrôles négatifs de la passerelle côté recette locale. Les tests de la passerelle couvrent les refus pour origine différente, absence de preuve ou de cookie, et ticket consommé. Les contrôles automatisés de phase 1 utilisent des tickets de test et une base éphémère.

## Phase 5 · Publication pull

Le workflow de production déploie sur OVH et publie, après son audit public, une release `home-<commit>` avec l'application Linux x86_64, la somme SHA-256 et le bundle de provenance GitHub. Les deux serveurs utilisent le même frontend. La passerelle maison ajoute le contrôle de santé du moteur isolé au build, tandis que le garde d'empreinte OVH vérifie les deux bundles de production existants. Le ThinkCentre lit la tête publique de `main` et vérifie le bundle avec `gh` sans jeton. L'attestation doit identifier `aouirdani/vidfetch`, `.github/workflows/deploy.yml`, `refs/heads/main` et le commit exact avant toute extraction.

Installer avec `phase5-install.sh --apply <répertoire-root-du-kit>`. Le minuteur s'exécute chaque minute après validation de l'isolation. Le kit installé prend le verrou de changement, compare les 154 URL et les ressources SEO via Caddy local, puis journalise la version validée. Un échec pendant la promotion rétablit la version précédente. Une promotion interrompue au redémarrage est rétablie avant de lancer les unités applicatives. Consultez `journalctl -u vidfetch-home-pull.service` et `systemctl list-timers vidfetch-home-pull.timer`. Pour annuler la phase, utiliser `/opt/vidfetch-home/kit/phase5-install.sh --rollback` avant le retour de la phase 4.

Pour confirmer la parité, comparer le champ `release` de `/api/health` sur OVH et via Caddy local. Pour mesurer le délai, relever l'heure de publication de la release GitHub et l'heure de `Promotion VidFetch validée` dans le journal de `vidfetch-home-pull.service`.

## Phase 6 · Recette

1. Utiliser `phase6 --prepare-only` pour sauvegarder et configurer le seul hôte de recette. Le kit vérifie `X-Robots-Tag: noindex, nofollow`, `robots.txt` avec `Disallow: /`, les chemins de téléchargement et la conformité de l'origine de production.
2. Dans Cloudflare, créer le tunnel géré à distance `vidfetch-home`. L'éditeur dépose le jeton dans `/etc/vidfetch-home/tunnel-token`, propriété `root:root` et mode `0600`. Le kit vérifie les métadonnées du fichier et le service `cloudflared-vidfetch` obtient le secret par les credentials de systemd.
3. Créer une application Access auto-hébergée sur `recette.vidfetch.app` avec le code à usage unique et une seule adresse e-mail autorisée. Ajouter ce nom au widget Turnstile existant. Ensuite, ajouter une route **Published application** au tunnel, de `recette.vidfetch.app` vers `http://127.0.0.1:8080`, en gardant le Host d'origine. Seul le CNAME proxifié de recette est créé. Lancer `phase6` après confirmation de l'éditeur et vérifier que l'accès anonyme est redirigé vers Access.
4. Tester MP4 et MP3 en mode direct (`/?transfer=direct`) et popup (`/?transfer=popup`) sur iPhone, Android et ordinateur. Comparer `vidfetch_transfer_timing` avec le même fichier, le même format et le même mode sur OVH. Le quota existant autorise huit téléchargements par jour UTC et par IP sur chaque passerelle.

## Phase 7 · Bascule et retour DNS

**Condition préalable à la bascule.** Planifier un second démarrage à froid en heure creuse, avec l'accord de l'éditeur. Laisser VidFetch redevenir opérationnel automatiquement. Relever depuis le démarrage le délai jusqu'au premier HTTP 200 du moteur avec le profil `vidfetch-netns-v1` et `rulesVerified=true`. Confirmer la réussite automatique de la batterie d'isolation, puis vérifier les services existants et la route Kitchen by Lola. Bloquer la bascule tant que le démarrage à froid n'a pas satisfait ces critères sans intervention.

1. Prendre un instantané SEO depuis le poste de travail avec python3 deploy/home/seo.py --save-public build/home-seo-before.json. Relever dans DNS > Records le type, la cible, le proxy et le TTL des trois noms. La phase 0 a observé un A DNS uniquement (nuage gris) pour dl.vidfetch.app vers 15.235.127.165.
2. Rétablir les origines de production du kit avec phase7. Dans le tableau de bord Zero Trust, ajouter les routes de ce **même tunnel dédié VidFetch** pour vidfetch.app, www.vidfetch.app et dl.vidfetch.app. Chacune vise http://127.0.0.1:8080, avec le Host d'origine. Désactiver le cache pour les routes de téléchargement et garder la politique d'accès de recette limitée à son propre nom.
3. Dans DNS > Records, remplacer les enregistrements correspondants par des CNAME proxifiés vers <UUID-du-tunnel-dédié>.cfargotunnel.com. Si un enregistrement existant bloque la création par l'assistant, le retirer pendant la fenêtre après l'avoir relevé et réessayer aussitôt. Rétablir l'enregistrement d'origine si la création échoue. **dl.vidfetch.app doit avoir le nuage orange et pour cible le tunnel. Aucune adresse de la maison ne doit figurer dans ses enregistrements A, AAAA ou CNAME.**
4. Exécuter python3 deploy/home/seo.py --public-against build/home-seo-before.json. Tester les téléchargements et surveiller une heure. Confirmer pour chacun des trois noms les en-têtes Cloudflare et que le tunnel dédié reçoit les requêtes. En cas d'écart, appliquer immédiatement le retour DNS.
5. Pour le retour, rétablir les trois enregistrements exactement comme relevés avant bascule. En particulier, remettre dl.vidfetch.app en A DNS uniquement vers 15.235.127.165. Vérifier le retour avec le même audit public. OVH demeure la cible de secours pendant l'observation. Publier les mentions légales seulement après réception du texte et de l'adresse éventuelle validés par l'éditeur.

## Phase 8 · Observation

Surveiller le site, le tunnel dédié, la passerelle et le moteur. Vérifier l'isolation au quotidien et sauvegarder de manière chiffrée la configuration et SQLite. Après deux à trois semaines sans incident ni hausse des erreurs serveur Search Console, effectuer la dernière sauvegarde OVH et retirer son déploiement continu avec l'accord de l'éditeur.
