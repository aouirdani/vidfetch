# Hébergement et confidentialité

**Brouillon de relecture.** La bascule du site public a eu lieu le 12 décembre 2026 à 14 h 08, heure de Paris. Les coordonnées d’hébergement sont à compléter après le choix de l’éditeur.

## Mentions légales

Diff du texte français. La version actuelle provient de la fiche hébergeur de `src/lib/publisher.ts`, affichée par le composant commun aux mentions légales.

```diff
- Hébergeur
- OVH SAS
- 2 rue Kellermann, 59100 Roubaix, France
- Téléphone : 1007 (+33 9 72 10 10 07)
+ Hébergement : assuré par l’éditeur
+ Adresse : [À COMPLÉTER]
+ Téléphone : [À COMPLÉTER]
```

Équivalent anglais proposé.

```text
Hosting: provided by the publisher
Address: [TO COMPLETE]
Phone: [TO COMPLETE]
```

## Notice de confidentialité

Le diff porte sur la rubrique « Infrastructure et vérification » des notices française et anglaise dans `content/trust-pages.json`. Le site reprend aussi cette rubrique dans le résumé de confidentialité de ses mentions légales. La localisation en France concerne le traitement effectué sur le serveur de l’éditeur. [Documentation sur le traitement des données par Cloudflare](https://www.cloudflare.com/cloudflare-customer-dpa/)

### Pendant le maintien du VPS OVH

**Français**

```diff
- Cloudflare distribue le site et traite des requêtes réseau. La vérification du téléchargement utilise Turnstile : le widget contacte Cloudflare et le serveur valide le jeton.
+ Les demandes de téléchargement sont traitées sur le serveur de l’éditeur, situé en France.
+ Cloudflare assure la diffusion et la protection du site. Il traite les requêtes réseau et fournit Turnstile pour la vérification des demandes de téléchargement. Le widget contacte Cloudflare et le serveur de VidFetch valide le jeton.
+ OVH SAS héberge le VPS de secours. Cloudflare et OVH SAS sont les sous-traitants d’infrastructure de VidFetch jusqu’à la résiliation de ce VPS.
```

**English**

```diff
- Cloudflare delivers the site and processes network requests. The download verification flow uses Cloudflare Turnstile; its widget contacts Cloudflare and the server verifies the challenge token.
+ Download requests are processed on the publisher’s server in France.
+ Cloudflare delivers and protects the site. It handles network requests and provides Turnstile to verify download requests. The widget contacts Cloudflare, and the VidFetch server validates the token.
+ OVH SAS hosts the fallback VPS. Cloudflare and OVH SAS are VidFetch’s infrastructure processors until the VPS service ends.
```

### Après la résiliation effective du VPS

Le paragraphe sur le serveur en France reste identique. Ce diff s’applique au texte de la période de transition.

**Français**

```diff
- Cloudflare assure la diffusion et la protection du site. Il traite les requêtes réseau et fournit Turnstile pour la vérification des demandes de téléchargement. Le widget contacte Cloudflare et le serveur de VidFetch valide le jeton.
- OVH SAS héberge le VPS de secours. Cloudflare et OVH SAS sont les sous-traitants d’infrastructure de VidFetch jusqu’à la résiliation de ce VPS.
+ Cloudflare est le seul sous-traitant d’infrastructure de VidFetch. Il assure la diffusion et la protection du site, traite les requêtes réseau et fournit Turnstile pour la vérification des demandes de téléchargement. Le widget contacte Cloudflare et le serveur de VidFetch valide le jeton.
```

**English**

```diff
- Cloudflare delivers and protects the site. It handles network requests and provides Turnstile to verify download requests. The widget contacts Cloudflare, and the VidFetch server validates the token.
- OVH SAS hosts the fallback VPS. Cloudflare and OVH SAS are VidFetch’s infrastructure processors until the VPS service ends.
+ Cloudflare is VidFetch’s sole infrastructure processor. It delivers and protects the site, handles network requests, and provides Turnstile to verify download requests. The widget contacts Cloudflare, and the VidFetch server validates the token.
```
