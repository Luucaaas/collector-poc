# Front React de Collector.shop

Application web en **React + TypeScript** (outil de build : Vite), interface **MUI** en français. Elle couvre les user stories US-01 à US-05 et US-07 (chat) : connexion à Keycloak, appels aux deux API, et 8 pages : accueil, catalogue, détail d'un article, espace vendeur, centres d'intérêt, messages, conversation et catégories (voir ci-dessous).

## Prérequis

- **Node 22** (`node --version` doit afficher `v22.x`) et npm 10.
- Pour se connecter en développement : la pile locale lancée par `deploy/compose/up.sh` (Keycloak sur `http://localhost:8080`, `catalog-service` sur le port 8001, `notification-service` sur le 8002).

## Commandes

Depuis le dossier `frontend/` :

| Commande | Effet |
| --- | --- |
| `npm ci` | Installe exactement les versions du `package-lock.json` (à préférer à `npm install`) |
| `npm run dev` | Serveur de développement sur `http://localhost:5173` (le port est imposé : Keycloak n'accepte que lui) |
| `npm run lint` | ESLint, aucun avertissement toléré |
| `npm test` | Tests Vitest (une seule exécution) |
| `npm run e2e` | Parcours Playwright (Chromium), **hors CI** : voir « Tests de bout en bout » |
| `npm run build` | Vérification des types (`tsc -b`) puis build de production dans `dist/` |

Les comptes de démonstration (`alice`, `bob`, `chloe`, `admin`) ont leurs mots de passe dans `deploy/compose/.env` (jamais versionné).

## Configuration au démarrage

L'application charge `/config.json` **avant** de démarrer : `authority` (adresse du realm Keycloak), `clientId`, `catalogApiUrl` et `notificationApiUrl`. Ainsi, une même image servira partout, seul ce fichier change.

- `public/config.json` : valeurs du cluster (`*.127.0.0.1.sslip.io`). C'est lui que le build copie dans `dist/`.
- `config.dev.json` : valeurs de la pile docker compose. En `npm run dev`, le serveur Vite le sert à la place, sur `/config.json`. Il n'est pas dans `public/`, donc jamais dans `dist/`.
- Fichier absent ou invalide : un message d'erreur en français s'affiche, jamais un écran blanc.

## Les dossiers de `src/`

| Dossier ou fichier | Rôle |
| --- | --- |
| `main.tsx`, `Bootstrap.tsx` | Point d'entrée ; charge la configuration, puis monte le routeur et l'authentification |
| `config.ts` | Lecture et validation de `/config.json` |
| `auth/` | `oidc.ts` (réglages OIDC), `roles.ts` (lecture des rôles), `RequireRole.tsx` (garde de route) |
| `api/` | `client.ts` (fonction unique `apiRequest`), `errors.ts` (erreurs RFC 9457 traduites en français), `types.ts` (réponses, d'après `docs/02-architecture/contrats.md`), `useApi.ts` et `useAsync.ts` (hooks maison) |
| `theme.ts`, `usePageTitle.ts` | Thème MUI unique (palette, typographie système sans police externe, formes) ; titre de l'onglet par page |
| `components/` | `Layout.tsx` (en-tête, navigation par rôle, menu mobile, lien d'évitement), `Logo`, `PageHeader` (seul `h1` + titre de page), `EmptyState`, `LoadingSkeleton`, `ItemCard` (illustration générée localement : couleur et initiales), `Toast` (notifications globales, `useToast`), `Notifications.tsx` (source unique de l'interrogation périodique des notifications d'un acheteur, lue par la page et par le badge de la navigation) |
| `pages/` | Une page par route (détail ci-dessous) ; `pages/sell/` : formulaire de mise en vente et liste des articles du vendeur |
| `chat/` | Chat acheteur-vendeur : formulaire de message, bouton « Contacter le vendeur », fil défilant, fusion des messages reçus (`messages.ts`) |
| `format.ts`, `money.ts`, `reasons.ts` | Montants en euros et dates en `fr-FR` ; validation des montants saisis (chaîne décimale, jamais de `number`) ; motifs de rejet traduits |
| `api/usePolling.ts` | Interrogation périodique des messages : une requête à la fois, arrêt quand l'onglet est caché ou au démontage, et définitif sur un 404 |
| `api/useAction.ts` | Hook d'envoi de formulaire : bouton désactivé pendant l'envoi, erreur traduite, pas de double soumission |
| `test/` | Réglages des tests (jest-dom, nettoyage des stockages) |

Les tests sont à côté du code qu'ils vérifient (`*.test.ts` et `*.test.tsx`).

## Les pages

Chaque page est chargée à la demande (`React.lazy` + `Suspense` dans `App.tsx`) : le fichier principal du build passe de 609 Ko à 399 Ko, sans avertissement de Vite.

| Route | Rôle | Contenu |
| --- | --- | --- |
| `/` Accueil | public | Présentation et raccourcis selon les rôles |
| `/catalogue` Catalogue | public | Articles `PUBLISHED`, filtre par catégorie, pagination |
| `/categories` Catégories | `admin` (US-01) | Liste et création ; nom déjà utilisé ou invalide affiché en français |
| `/vendre` Vendre | `seller` (US-02 à US-04) | Mes boutiques et création ; mise en vente avec le résultat du contrôle automatique (`Article publié`, `Article rejeté` avec motifs, ou `Saisie à corriger` pour un 422) ; mes articles par boutique, modification du prix et historique |
| `/centres-interet` Mes centres d'intérêt | `buyer` (US-05) | Catégories suivies, préférences `new_article` et `price_changed`, notifications mises à jour toutes les 10 s sans recharger la page (arrêt quand l'onglet est caché, une requête à la fois, bouton « Actualiser » pour forcer) ; badge du nombre de notifications dans la navigation |

| `/messages` Messages | `buyer` ou `seller` (US-07) | Conversations, la plus récente d'abord, marquées « Achat » ou « Vente » ; mise à jour toutes les 10 s ; pagination |
| `/messages/:conversationId` Conversation | `buyer` ou `seller`, participant (US-07) | Fil du plus ancien au plus récent, bouton « Afficher les messages précédents », réponse ; mise à jour toutes les 5 s |

Un prix identique au prix actuel n'est pas envoyé à l'API : l'interface dit qu'aucune modification n'a été enregistrée (RM-04 : pas de ligne d'historique).

## Chat acheteur-vendeur (US-07)

- **Ouvrir** : sur la page d'un article publié, un acheteur connecté a le bouton « Contacter le vendeur » ; après l'envoi, la conversation s'ouvre. Le propriétaire de l'article (`seller_id` égal au `sub` connecté) ne voit rien, un visiteur est invité à se connecter.
- **Anonymat** : l'API ne renvoie aucun identifiant d'utilisateur. L'autre partie est désignée par le nom de la boutique ou par « Acheteur » ; le vendeur distingue ses acheteurs par la date d'ouverture de la conversation.
- **Coordonnées** : l'avertissement en direct (`contact.ts`) n'est qu'une aide, il ne bloque pas l'envoi. Le serveur décide (422) et le brouillon est conservé.
- **Mise à jour** : les messages reçus sont fusionnés par identifiant. Si plus d'une page est arrivée entre deux mises à jour, les pages suivantes sont lues jusqu'à un message déjà connu. Le fil ne défile vers un nouveau message que si le lecteur est déjà en bas (ou s'il vient de l'écrire). Les nouveaux messages reçus sont annoncés (`aria-live`).
- **Affichage** : le texte d'un message est rendu comme du texte, jamais comme du HTML.

## Accessibilité (passe de P12-04, sans internationalisation)

- Contrastes : toutes les paires texte et fond du thème atteignent 4,5:1 (WCAG AA), contrôlées par `src/theme.test.ts` ; les couleurs d'avertissement et d'information par défaut de MUI (3,1:1 et 3,9:1 sous un texte blanc) sont remplacées. L'état « éteint » d'un interrupteur atteint 3:1.
- Clavier : lien « Aller au contenu », anneau de focus de 3 px sur tous les éléments interactifs (blanc dans l'en-tête), focus ramené au contenu après chaque navigation, menu mobile (sous 1 050 px, pour qu'un compte à plusieurs rôles ne déborde pas de l'en-tête) qui garde et rend le focus. Mouvements réduits respectés (`prefers-reduced-motion`).
- Lecteurs d'écran : un seul `h1` par page, titre d'onglet par page, formulaires nommés, erreurs reliées à leur champ (`aria-invalid`, `aria-describedby`), compteurs et badge annoncés en texte (« Mes centres d'intérêt (3 notifications) »), liens « Voir l'article « titre » » distincts.
- Contrôle automatique : axe-core 4.10.2 (règles WCAG 2.0 et 2.1 A et AA, plus bonnes pratiques) lancé hors dépôt pendant la refonte (P12-04), puis rendu reproductible par `@axe-core/playwright` 4.13.0 dans le test 8 des parcours (P12-05), sur les sept pages à 1280 px et 375 px, menu mobile ouvert compris : 0 violation après correction de deux écarts (liste du menu mobile invalide, boîte de dialogue sans nom). Les lecteurs d'écran eux-mêmes n'ont pas été essayés.

## Image Docker (nginx)

`frontend/Dockerfile` (multi-stage) construit `dist/` sur `node:22.23.4-alpine3.24` (`npm ci --ignore-scripts`, `npm run build`), puis le sert avec `nginxinc/nginx-unprivileged` : utilisateur 101, port **8080**, bases épinglées par digest, `apk upgrade` pour les CVE de la base, puis `nginx` 1.30.7 et ses 4 modules installés depuis nginx.org (même clé que la base ; voir `docs/01-qualite/cicd.md`, la limite L25 et `docs/06-securite/rapport-scans.md` section 11). `/healthz` répond 200 (sondes). `index.html` et `config.json` ne sont jamais mis en cache ; `assets/` l'est un an.

Les en-têtes de sécurité (CSP, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS) viennent des modèles `nginx/*.template`, traités par `envsubst` au démarrage. Les origines de l'API et de Keycloak ne sont pas dans l'image : variable `CSP_CONNECT_SRC` (adresses séparées par un espace, sans joker ; défaut = celles du cluster local). `style-src` garde `'unsafe-inline'` car MUI (Emotion) injecte des styles : limite connue.

```bash
docker build --build-arg GIT_SHA=$(git rev-parse HEAD) -t collector/frontend:local frontend
docker run --rm --read-only --tmpfs /tmp --tmpfs /etc/nginx/conf.d:uid=101,gid=101 -p 8080:8080 \
  -e CSP_CONNECT_SRC="http://localhost:8001 http://localhost:8002 http://localhost:8080" \
  -v "$PWD/frontend/config.dev.json:/usr/share/nginx/html/config.json:ro" collector/frontend:local
```

Avec un système de fichiers en lecture seule, `/tmp` et `/etc/nginx/conf.d` doivent être des volumes inscriptibles. Le workflow `.github/workflows/frontend.yml` (ESLint, Vitest, `npm audit`, build, Trivy, publication sur `ghcr.io/luucaaas/frontend:sha-<7>`) est décrit dans `docs/01-qualite/cicd.md`.

## Tests de bout en bout (Playwright)

Six parcours dans `e2e/parcours.spec.ts` : (1) `admin` crée une catégorie, (2) `chloe` la choisit, (3) `alice` crée une boutique, publie un article accepté puis un article rejeté (téléphone dans la description), change le prix et voit l'historique, (4) `chloe` voit les notifications `NEW_ARTICLE` et `PRICE_CHANGED`, (5) la déconnexion revient sur l'application, (6) aucun jeton dans `localStorage` ni `sessionStorage`. Les noms contiennent un suffixe horodaté : les parcours se relancent sans réinitialiser la base.

Deux tests complètent les parcours : (7) `chloe` voit arriver seule une notification publiée par `alice` pendant qu'elle regarde sa page (au plus 10 s, sans clic ni rechargement), puis les interrupteurs activés en couleur primaire et les puces de filtre au clavier (Entrée, Espace) sont vérifiés ; (8) **contrôle d'accessibilité reproductible** avec `@axe-core/playwright` (fonction `expectNoAccessibilityViolation` de `e2e/helpers.ts`, règles WCAG 2.0, 2.1 et 2.2 de niveaux A et AA) sur chaque page, connecté et non connecté, à 1280 px puis à 375 px (menu mobile ouvert compris), avec 0 violation attendue. Les tests 7 et 8 s'appuient sur la catégorie, la boutique et les articles créés par les parcours 1 à 3 : on lance donc toujours la suite entière (pas de `-g`).

```bash
deploy/compose/up.sh                      # pile locale (une fois)
cd frontend && npm ci
npx playwright install chromium           # une fois ; Chromium est stocké dans ~/Library/Caches/ms-playwright, hors du dépôt
./e2e/run-compose.sh                      # lance Vite (npm run dev) puis les parcours et le contrôle axe
```

`run-compose.sh` lit les mots de passe des comptes de démonstration dans `deploy/compose/.env` et les exporte (`E2E_ADMIN_PASSWORD`, `E2E_ALICE_PASSWORD`, `E2E_CHLOE_PASSWORD`) pour ce seul processus. Ils ne sont ni affichés ni écrits. La configuration Playwright coupe les traces, captures et vidéos et n'écrit pas de rapport HTML, car ils reprennent les valeurs saisies ; la saisie du mot de passe passe par `evaluate`, dont les arguments n'apparaissent pas dans les messages d'erreur. Pour viser une autre adresse : `E2E_BASE_URL=...`, avec les trois variables définies.

### Sur le cluster k3d

```bash
./e2e/run-cluster.sh                 # les parcours et le contrôle d'accessibilité sur https://app.127.0.0.1.sslip.io (cluster déjà déployé)
CAPTURES=1 ./e2e/run-cluster.sh      # la spécification des captures d'écran (e2e/resultats/captures/) : ordre imposé, voir ci-dessous
```

`run-cluster.sh` lit les mots de passe dans `deploy/local/.env` (même principe que `run-compose.sh`), vérifie que `https://app.` et `https://auth.` répondent, puis lance Playwright. La vérification TLS n'est jamais désactivée : le certificat mkcert doit être reconnu par Chromium (`mkcert -install`). Les parcours créent des données de démonstration (catégories, boutiques, articles) et se relancent sans réinitialisation.

Contrôles ajoutés à chaque test (`watchBrowser` dans `e2e/helpers.ts`, pile compose et cluster) : aucune violation de la Content-Security-Policy (événement `securitypolicyviolation` et messages de console) et aucune erreur sur les appels `/api/v1/` (échec réseau ou statut 4xx/5xx). À la connexion, la page de Keycloak doit être en français (`lang="fr"`) et, sur le cluster, servie par `https://auth.127.0.0.1.sslip.io`.

Captures d'écran de la soutenance : elles montrent le jeu de données de démonstration, donc l'**ordre est imposé** :

1. cluster neuf : `deploy/local/cluster.sh delete`, puis `deploy/local/cluster.sh create` ;
2. `deploy/local/deploy.sh all sha-<7>` (un tag publié par la CI) ;
3. `docs/07-soutenance/demo/donnees-demo.sh` (5 catégories, 2 boutiques, 11 articles, `chloe` suit « Figurines ») ;
4. `cd frontend && CAPTURES=1 ./e2e/run-cluster.sh` (la spécification `e2e/captures.spec.ts`, qui vérifie que les données de démonstration sont là et qu'elle n'a pas déjà tourné) ;
5. seulement ensuite, si on le veut, les parcours (`./e2e/run-cluster.sh`), qui ajoutent des données « E2E ».

Les captures publient un article (« Figurine Boba Fett Kenner 1979 », prix passé à 95 €) et créent 2 notifications pour `chloe` : le catalogue n'est plus celui de la démonstration. **Après les captures (et les parcours), recréer le cluster** (étapes 1 à 3) avant de répéter la démonstration.

Preuves versionnées dans `e2e/resultats/` : `journal-cluster.txt` (exécutions 6 sur 6 puis 9 sur 9, tags `sha-cd5751f`, `sha-6f1f63b` et `sha-1123688`, digests des images), `journal-compose.txt`, et `captures/` (10 PNG : 9 en 1280 de large et le catalogue sur mobile en 375 : catalogue public, connexion Keycloak champs vides, article publié, article rejeté, historique des prix, notifications de `chloe`, catégories de `admin`, accueil, page d'un article, catalogue mobile). La spécification des captures ne tourne jamais avec les parcours ; aucune capture n'est prise après la saisie d'un mot de passe.

## La connexion en 5 lignes (Authorization Code + PKCE)

1. L'utilisateur clique sur « Connexion » : le front génère un secret aléatoire (`code_verifier`) et envoie son empreinte SHA-256 (`code_challenge`) à Keycloak, avec une valeur `state` anti-falsification.
2. Keycloak affiche sa page de connexion (le front ne voit jamais le mot de passe) puis renvoie le navigateur vers le front avec un `code` à usage unique.
3. Le front échange ce `code` contre les jetons en présentant le `code_verifier` : sans lui, un code volé est inutilisable (c'est tout l'intérêt de PKCE).
4. Chaque appel d'API porte `Authorization: Bearer <jeton d'accès>` ; les API vérifient la signature et les rôles.
5. Le jeton dure 5 minutes et est renouvelé automatiquement avec le jeton de rafraîchissement ; « Déconnexion » termine aussi la session Keycloak.

## Où sont les jetons, et pourquoi

Les jetons (accès, rafraîchissement, identité) sont gardés **en mémoire JavaScript** (`InMemoryWebStorage`), et nulle part dans `localStorage` ni `sessionStorage` : un script malveillant injecté dans la page (XSS) ne peut pas les y récupérer après coup. Conséquence assumée : recharger la page déconnecte, mais le cookie de session Keycloak rend la reconnexion immédiate.

Seul l'état de la redirection (`state` et `code_verifier`, sans aucun jeton) passe par `sessionStorage` de l'onglet (`stateStore`, qui vaut `localStorage` par défaut dans oidc-client-ts) : la page est quittée pour Keycloak, donc cet état ne peut pas rester en mémoire. Il est supprimé par la bibliothèque dès le retour. Le `code_verifier` seul ne permet rien sans le code d'autorisation. Un test Vitest (`src/auth/oidc.test.ts`) vérifie qu'aucune clé `oidc.*` n'est écrite après une connexion.

Le nom affiché vient du claim `preferred_username` (scope `profile` du realm, limité à ce seul champ). Les rôles affichés dans la barre et les menus viennent du jeton d'accès (`realm_access.roles`) **pour l'affichage seulement** : masquer un lien n'est pas un contrôle d'accès, les API refusent (403) ce que le rôle n'autorise pas.

## Chaîne d'approvisionnement

Versions **exactes** dans `package.json` (`.npmrc` : `save-exact=true`), `package-lock.json` versionné, chaque version publiée depuis au moins 14 jours à l'installation (`npm install --before=<date>`). Aucune dépendance au-delà de la liste décidée (pas d'axios, de TanStack Query ni de bibliothèque de formulaires) : `fetch` et des hooks maison suffisent.
