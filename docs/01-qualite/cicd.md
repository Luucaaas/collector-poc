# Schéma CI/CD

Ce document décrit le pipeline de livraison continue de Collector, du commit au déploiement. C'est le **contrat** que les workflows GitHub Actions de la phase 5 devront suivre à l'identique : chaque job, chaque condition de blocage et chaque artefact ci-dessous doit se retrouver dans `.github/workflows`. Le workflow `backend.yml` est écrit (phase 5) et sa conformité à ce contrat est prouvée, ligne par ligne, dans [conformite-pipeline.md](conformite-pipeline.md) ; `frontend.yml` (phase 7) l'est aussi, ainsi que les trois workflows à la demande ou planifiés de la phase 13 (`e2e.yml`, `security-scan.yml`, `trivy-nightly.yml`, voir la fin de la section 3). « POC » désigne, comme dans [devsecops.md](devsecops.md), une mesure dans le périmètre du POC mise en œuvre pendant les phases 3 à 9, et « cible » une mesure documentée comme limite (L1 à L25 de [architecture-poc.md](../02-architecture/architecture-poc.md#8-limites-assumées-du-poc)).

## 1. Vue d'ensemble

### Environnements

| Environnement | Où | Rôle |
| --- | --- | --- |
| Poste du développeur | Mac, `docker compose` (PostgreSQL, RabbitMQ, Keycloak, services) | Développer et exécuter les tests avant de pousser |
| Intégration continue | Exécuteurs GitHub Actions (Ubuntu), GHCR | Valider chaque modification, construire et publier les images |
| « Production » | Cluster k3d local sur le Mac, déployé par `deploy/local/deploy.sh` | Exécuter l'application pour la démonstration et les tests de charge |

Il n'y a pas d'environnement de recette distinct dans le POC (voir la section 5).

### Flux de branches

1. Une branche par tâche (`phase-<N>/<nom-tache>`), poussée sur GitHub : le pipeline tourne à chaque `push`.
2. La branche est auditée, puis fusionnée sur `main` par le Lead Developer uniquement (voir l'étape Code de [devsecops.md](devsecops.md)).
3. Le `push` sur `main` relance le pipeline complet et, s'il est entièrement vert, publie les images sur GHCR.
4. Le déploiement sur le cluster est lancé à la main avec le tag `sha-<7 caractères>` du commit publié.

### Déclencheurs

- `push` sur toutes les branches (`branches: ["**"]`, les tags ne déclenchent rien) : jobs `lint` à `acceptance`.
- `pull_request` vers `main` : mêmes jobs, afin que le résultat apparaisse sur la pull request.
- Le job `sonar` ne s'exécute que sur `main` et sur les pull requests (`if: github.ref == 'refs/heads/main' || github.event_name == 'pull_request'`) : le plan gratuit de SonarCloud n'analyse que la branche principale et les pull requests. Sur une branche de tâche, `sonar` est donc sauté ; `build-scan` et `acceptance` portent `if: ${{ !failure() && !cancelled() }}` pour s'exécuter malgré ce saut, tout en étant sautés si un job précédent échoue (`failure()` tient compte de tous les jobs ancêtres). Le quality gate s'applique ainsi là où le code entre dans `main` : sur la pull request, puis sur `main`.
- Le job `publish` ne s'exécute que sur un `push` sur `main`, grâce à la condition `if: github.ref == 'refs/heads/main' && github.event_name == 'push'`. Une pull request ou une branche de tâche ne publie jamais d'image ; le test de `event_name` garantit en plus qu'une pull request n'obtient jamais le droit d'écrire sur GHCR.
- **Exécutions concurrentes** (`concurrency`, groupe `workflow + ref`) : sur une branche de tâche, une nouvelle exécution annule l'ancienne ; sur `main`, elle attend la fin de la précédente, car annuler un `publish` en cours laisserait une publication partielle (un service publié, l'autre non).
- **Workflows à la demande et planifié** (phase 13) : `e2e.yml` et `security-scan.yml` ne se lancent que par `workflow_dispatch` (onglet Actions de GitHub, ou `gh workflow run <fichier>`) ; `trivy-nightly.yml` est programmé chaque nuit à 03:17 UTC (`schedule`, cron `17 3 * * *` ; premier run planifié observé le 01/12/2026 : échec, issues #62 à #68) et se lance aussi par `workflow_dispatch`. Aucun des trois ne répond à un `push` ni à une `pull_request`. Un workflow `workflow_dispatch` ou `schedule` n'existe pour GitHub que lorsque son fichier est sur la branche par défaut (`main`).
- **Durcissement des exécuteurs** : tous les jobs tournent sur `ubuntu-24.04` (et non `ubuntu-latest`, dont l'image change sans prévenir) ; chaque action tierce est épinglée par son SHA de commit (le tag n'est qu'un commentaire), choisie parmi des versions publiées depuis plus de deux semaines ; `permissions: contents: read` par défaut, `packages: write` seulement dans `publish` ; `actions/checkout` avec `persist-credentials: false`, car aucune étape ne réutilise le jeton après le checkout. Même logique pour les images : `python:3.12-slim` et `ghcr.io/astral-sh/uv` dans les Dockerfile, PostgreSQL, RabbitMQ et Keycloak dans `deploy/compose/compose.yaml` sont épinglées par le digest de leur index multi-architecture (`tag@sha256:…`).

Cinq workflows, en deux familles. **CI de chaque push** : `backend.yml` (matrice sur `catalog-service` et `notification-service`) et `frontend.yml` (phase 7 : jobs `frontend` puis `publish`, mêmes déclencheurs, concurrence et permissions). **À la demande ou planifiés** (phase 13) : `e2e.yml`, `security-scan.yml` et `trivy-nightly.yml`, qui ont le même durcissement (actions épinglées par SHA, `ubuntu-24.04`, `persist-credentials: false`, Trivy en binaire vérifié, `timeout-minutes`, aucun secret de dépôt) mais ne bloquent jamais une fusion ni une publication. Dans le backend, l'enchaînement est exprimé par `needs`, et la matrice `strategy.matrix.service` exécute les jobs `lint` à `build-scan` une fois par service, en parallèle.

## 2. Schémas du pipeline

### Vue d'ensemble

![Pipeline CI/CD de Collector, vue d'ensemble](img/pipeline-cicd.svg)

```mermaid
flowchart LR
    %% id: pipeline-cicd
    TRIG(["Déclencheurs<br/>push,<br/>toutes branches<br/><br/>pull_request<br/>vers main"])
    BACK["CI backend<br/>matrice sur<br/>catalog-service et<br/>notification-service<br/><br/>6 jobs : lint, test,<br/>sonar, build-scan,<br/>acceptance, publish<br/>(détail : schéma<br/>suivant)"]
    FRONT["CI front<br/><br/>npm ci, ESLint,<br/>Vitest, npm audit,<br/>image nginx, Trivy"]
    GHCR[("GHCR<br/><br/>ghcr.io/luucaaas/<br/>service<br/><br/>tags sha-xxxxxxx<br/>et main<br/><br/>seul le digest<br/>est immuable")]
    DEP["deploy.sh<br/>tag-sha<br/><br/>helm upgrade<br/>--install<br/><br/>lancé à la main"]
    K3D["Cluster k3d<br/>local<br/><br/>kubectl rollout<br/>status<br/>+ sondes /health<br/><br/>BLOQUE si rollout<br/>ou sonde KO :<br/>helm rollback"]
    OPS["Exploitation,<br/>hors pipeline<br/><br/>Locust (I3)<br/>OWASP ZAP (I4)<br/>Grafana"]
    TRIG --> BACK
    TRIG --> FRONT
    MANU["Hors CI de chaque push<br/><br/>À la demande :<br/>workflow_dispatch<br/>(Actions ou gh workflow run)<br/><br/>Planifié (schedule) :<br/>chaque nuit, 03:17 UTC<br/>(trivy-nightly)"]
    E2E["e2e<br/>9 tests Playwright,<br/>contrôle axe<br/>pile compose du runner<br/><br/>artefact : résultats JUnit<br/>(14 jours)"]
    ZAP["security-scan<br/>OWASP ZAP passif et actif<br/>pile compose du runner<br/><br/>fail_on : none par défaut<br/>artefact : rapports ZAP<br/>(30 jours)"]
    NIGHT["trivy-nightly<br/>3 images GHCR,<br/>amd64 et arm64<br/><br/>BLOQUE (run rouge)<br/>si CRITICAL ou HIGH<br/>corrigeable : issue sécurité<br/>artefact : 30 jours"]
    MANU --> E2E
    MANU --> ZAP
    MANU --> NIGHT
    GHCR -.->|"image lue<br/>(tag ou digest)"| NIGHT
    BACK -->|"publish<br/>(main, tout vert)"| GHCR
    FRONT -->|"push<br/>(main)"| GHCR
    GHCR ==>|"manuel"| DEP
    DEP --> K3D --> OPS
```

### Détail du job backend

![Pipeline CI backend, détail des 6 jobs](img/pipeline-backend.svg)

```mermaid
%%{init: {"flowchart": {"defaultRenderer": "elk"}}}%%
flowchart TB
    %% id: pipeline-backend
    subgraph R1["CI backend (1/2) : matrice catalog-service et notification-service, chaque job attend le précédent (needs)"]
        direction LR
        TRIG(["push, toutes branches<br/>pull_request vers main"]) --> LINT["1. lint<br/>ruff check, ruff format --check,<br/>mypy --strict src<br/>BLOQUE si erreur"] --> TEST["2. test<br/>pytest, testcontainers<br/>PostgreSQL et RabbitMQ<br/>--cov-fail-under=80<br/>BLOQUE si test KO ou couverture &lt; 80 %<br/>artefacts : coverage.xml, JUnit"] --> SONAR["3. sonar (main et pull_request)<br/>SonarCloud, un projet par service<br/>(sonar.projectKey distinct)<br/>sonar.qualitygate.wait=true<br/>BLOQUE si quality gate KO<br/>sauté sur une branche de tâche"]
    end
    subgraph R2["CI backend (2/2)"]
        direction LR
        BS["4. build-scan (matrice)<br/>image amd64 non-root<br/>trivy image --scanners vuln,secret<br/>--severity CRITICAL,HIGH<br/>--ignore-unfixed --exit-code 1<br/>BLOQUE si CRITICAL ou HIGH corrigeable<br/>ou secret CRITICAL ou HIGH<br/>artefact : image tar<br/>(docker save, upload-artifact,<br/>conservé 7 jours)"] --> ACC["5. acceptance (une fois)<br/>needs : build-scan des 2 services<br/>download-artifact, docker load,<br/>lint de tests/acceptance<br/>(ruff, mypy --strict),<br/>docker compose up : PostgreSQL,<br/>RabbitMQ, Keycloak, 2 services<br/>attente /health/ready<br/>pytest tests/acceptance<br/>BLOQUE si lint ou critère KO<br/>artefact : JUnit"] --> PUB{"6. publish<br/>if: github.ref == refs/heads/main<br/>et event_name == push<br/>et jobs précédents verts ?"}
        PUB -->|"oui : Buildx + QEMU"| GHCR[("GHCR : ghcr.io/luucaaas/service<br/>tags sha-xxxxxxx et main<br/>amd64 + arm64<br/>seul le digest est immuable")]
        PUB -->|"non"| FIN(["aucune image publiée"])
    end
    R1 --> R2
```

## 3. Détail des étapes

Les indicateurs I1 à I5 sont définis dans [indicateurs.md](indicateurs.md) ; les mesures de sécurité renvoient aux étapes de [devsecops.md](devsecops.md). « — » signifie qu'il n'y a pas d'indicateur ou de mesure associé.

| Job | Outil et commande | Condition de blocage | Artefact | Indicateur | Mesure DevSecOps |
| --- | --- | --- | --- | --- | --- |
| `lint` (matrice) | `ruff check .`, `ruff format --check .` (`.` est le chemin par défaut de Ruff : même commande que `ruff check`), `mypy --strict src` (code du service ; les tests ne sont pas typés strictement). Le lint de `tests/acceptance` (Ruff, `mypy --strict .`) est fait dans le job `acceptance`, où ses dépendances sont installées | Une erreur de l'un des trois outils | — | I2 | 2. Code (Ruff, mypy) |
| `test` (matrice) | `pytest --cov=<paquet> --cov-fail-under=80 --cov-report=term --junitxml=junit.xml --cov-report=xml` (`<paquet>` : `catalog` ou `notification`) : tests unitaires et tests d'intégration (testcontainers PostgreSQL et RabbitMQ) | Un test en échec, ou couverture inférieure à 80 % | `coverage.xml`, `junit.xml` (obligatoires : le job échoue s'ils sont absents) | I1 | 4. Test (tests de sécurité 401/403/422, couverture) |
| `sonar` (matrice, sur `main` et les pull requests seulement) | Action `SonarSource/sonarqube-scan-action` (épinglée par SHA) avec le `coverage.xml` du job `test` (lignes et branches), un projet SonarCloud par service (`sonar.projectKey` distinct, `services/<service>/sonar-project.properties`), `sonar.qualitygate.wait=true`, jeton `SONAR_TOKEN` dans les secrets du dépôt | Quality gate en échec (note de maintenabilité, duplication, complexité, problèmes de sécurité sur le code nouveau) | Résultat consultable sur SonarCloud | I1, I2, I4 | 3. Build (SAST, quality gate) |
| `build-scan` (matrice) | `docker build` de l'image amd64, chargée dans le Docker local (Dockerfile multi-stage, utilisateur non root, `GIT_SHA` en argument de build), puis Trivy 0.76.0 installé depuis la release officielle (binaire dont la somme SHA-256, écrite dans le workflow, est vérifiée avant usage ; aucune action tierce) : `trivy image --scanners vuln,secret --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1` (dépendances, paquets de l'OS, secrets) | Une vulnérabilité CRITICAL ou HIGH avec correctif disponible, ou un secret de sévérité CRITICAL ou HIGH (`--ignore-unfixed` ne concerne que les vulnérabilités). Le résultat se lit dans le journal du job | Image au format tar (`docker save`, `actions/upload-artifact`, rétention de 7 jours), transmise au job `acceptance` | I4 | 3. Build (image non root), 4. Test (SCA, secrets) |
| `acceptance` (une fois, `needs` : `build-scan` des 2 services) | `actions/download-artifact` et `docker load` des 2 images, puis lint de `tests/acceptance` (`ruff check .`, `ruff format --check .`, `mypy --strict .`), puis `deploy/compose/up.sh --no-build` avec `CATALOG_IMAGE` et `NOTIFICATION_IMAGE` (PostgreSQL, RabbitMQ, Keycloak avec le realm importé, les 2 services ; attente de toutes les sondes : `/health/ready` des services, configuration OpenID du realm pour Keycloak), puis `pytest tests/acceptance` (httpx), qui attend aussi un premier jeton | Une erreur de lint des tests d'acceptation, un des 17 critères en échec, ou une sonde qui ne répond pas dans le délai | Rapport JUnit des tests d'acceptation | I5 | 4. Test (comportements métier et sécurité de bout en bout) |
| `publish` (matrice, `needs` : `acceptance`, `if: github.ref == 'refs/heads/main' && github.event_name == 'push'`) | Docker Buildx avec QEMU et cache GitHub Actions : build amd64 + arm64, connexion à GHCR par le `GITHUB_TOKEN`, push sur `ghcr.io/luucaaas/<service>` avec les tags `sha-<7 caractères>` et `main` et les labels OCI de `docker/metadata-action` | Échec du build multi-architecture ou du push. N'est jamais lancé si un job précédent a échoué | Image multi-architecture dans GHCR, digest dans le résumé du job (`GITHUB_STEP_SUMMARY`) ; paquets GHCR publics, donc lisibles sans `imagePullSecret` | I4 (aucune publication hors seuil) | 5. Release |
| `frontend` puis `publish` (`publish` : `needs: frontend`, `if: github.ref == 'refs/heads/main' && github.event_name == 'push'`) | Job `frontend` (dans `frontend/`, Node 22 par `actions/setup-node`, cache npm) : `npm ci`, `npm run lint` (ESLint, aucun avertissement), `npm test` (Vitest), `npm audit --omit=dev --audit-level=high`, `docker build` de l'image amd64 (`GIT_SHA`), puis Trivy 0.76.0 en binaire vérifié par SHA-256 (mêmes options bloquantes que `build-scan`). L'image (Dockerfile multi-stage, `npm run build` dedans) est servie par nginx non root (uid 101, port 8080) avec en-têtes de sécurité et CSP (origines de l'API et de Keycloak lues dans `CSP_CONNECT_SRC` au démarrage). Job `publish` : Buildx + QEMU, index amd64 + arm64 poussé par digest sans tag (cache `gha`, `scope=frontend`), Trivy 0.76.0 (même installation vérifiée, mêmes options bloquantes) sur le digest publié en `linux/amd64` puis `linux/arm64`, puis seulement si les deux scans passent `docker buildx imagetools create` pose les tags `sha-<7>` et `main` ; digest, tags et résultat des scans dans `GITHUB_STEP_SUMMARY`, sur `ghcr.io/luucaaas/frontend` | Erreur ESLint, test Vitest en échec, échec du build (types ou Vite), vulnérabilité HIGH ou plus dans les dépendances embarquées (`npm audit`, **ajout au contrat** : Trivy analyse l'image nginx, qui ne contient plus les paquets npm, seul `npm audit` voit le bundle), CVE CRITICAL ou HIGH corrigeable ou secret dans l'image (scan de l'amd64 dans `frontend`, puis du digest publié en amd64 et arm64 dans `publish` : un échec laisse un digest sans tag, sans tag donc non déployable). Pas de Playwright ni de SonarCloud pour le front | Image GHCR multi-architecture (résultat de Trivy et de `npm audit` dans le journal du job) | I4 | 3. Build, 4. Test, 5. Release |
| Déploiement (manuel) | `deploy/local/deploy.sh <tag sha>` (`helm upgrade --install`), puis `kubectl rollout status` et sondes | `rollout status` échoue ou sonde en échec : retour arrière par `helm rollback` | — | — | 6. Deploy |
| Tests de charge (phase 8) | Locust sur le cluster, Prometheus et Grafana | Seuils de I3 non respectés : ticket de dette, pas de blocage automatique | Résultats dans `tests/load` | I3 | 8. Monitor |
| Audit dynamique (phase 9) | OWASP ZAP lancé ponctuellement contre le cluster (`docs/06-securite/scans/run-scans.sh`) ; rejouable à la demande dans GitHub sur une pile `docker compose` par `security-scan.yml` (phase 13, voir la fin de cette section) | — (constats vers le plan de remédiation) | Rapport dans `docs/06-securite` ; artefact `zap-reports` pour le workflow | I4 (complément) | 8. Monitor |

Précisions sur les points que le jury peut interroger :

- **Matrice** : `lint`, `test`, `sonar` et `build-scan` sont exécutés une fois par service. `acceptance` est unique car les critères traversent les deux services et Keycloak : il dépend (`needs`) de la fin du `build-scan` des deux entrées de la matrice et réutilise les images construites : chaque `build-scan` les exporte (`docker save`, `actions/upload-artifact`), `acceptance` les récupère (`actions/download-artifact`, `docker load`).
- **Pourquoi Trivy en binaire vérifié** : en mars 2026, des tags de `aquasecurity/trivy-action` et de `setup-trivy` ont été réécrits avec du code malveillant (avis GHSA-69fq-xp46-6x23). Le workflow n'utilise donc aucune action tierce pour Trivy : il télécharge la release officielle `v0.76.0` et refuse tout fichier dont la somme SHA-256 diffère de celle versionnée dans le dépôt. Résiduel : la base de vulnérabilités est téléchargée à l'exécution (limite pour le plan de remédiation).
- **Pourquoi Trivy avant toute étiquette (les deux workflows)** : le principe est qu'**aucune image non scannée ne reçoit de tag**, donc qu'aucune n'est déployable. Le **backend** scanne l'image amd64 construite dans `build-scan` (avant `publish`) ; `publish` reconstruit ensuite l'index multi-architecture à partir du même Dockerfile, des mêmes bases épinglées par digest et des mêmes dépendances figées, mais l'étage `runtime` est refait sans cache (`no-cache-filters: runtime`, P14-00) : ses paquets de la distribution sont donc mis à jour au moment du `publish`. L'image publiée peut ainsi contenir des paquets plus récents que l'image scannée par `build-scan` (écart accepté par le chef le 06/12/2026, pipeline inchangé). Pour les services, ce risque est couvert par le scan nocturne du digest publié (`trivy-nightly`) ; l'étape Trivy sur le digest publié (amd64 et arm64) dans le `publish` du backend reste à faire (PA-21). Le **front** ne peut pas s'appuyer sur cette équivalence, car son Dockerfile exécute `apk upgrade` (contenu dépendant des dépôts Alpine au moment du build). Son job `publish` suit donc le schéma « publier par digest, scanner, puis étiqueter » : `build-push-action` pousse l'index amd64 + arm64 **sans tag** (`push-by-digest`), Trivy scanne `ghcr.io/luucaaas/frontend@<digest>` pour `linux/amd64` puis `linux/arm64`, et seulement si les deux scans passent `docker buildx imagetools create` pose les tags `sha-<7>` et `main` sur ce digest. C'est exactement l'objet publié qui est scanné, arm64 compris. Si un scan échoue, le digest sans tag reste sur GHCR : c'est inoffensif, car `deploy.sh` ne déploie que par tag puis par digest. L'option `--ignore-unfixed` écarte les vulnérabilités sans correctif, que l'on ne peut pas corriger : elles vont au plan de remédiation (I4). Pour le backend, l'arm64 non scanné reste une limite (section 5).
- **Paquets Alpine de l'image du front** : la base officielle `nginx-unprivileged` la plus récente contenait encore des CVE CRITICAL et HIGH corrigées par Alpine (brotli, curl, expat, zlib : run [42184547804](https://github.com/Luucaaas/collector-poc/actions/runs/42184547804), Trivy bloquant). Le Dockerfile exécute donc `apk upgrade --no-cache` dans l'étage final (base épinglée par digest, retour à l'utilisateur 101 ensuite). Limite : le contenu dépend des dépôts Alpine au moment du build, deux builds du même commit peuvent différer ; c'est le **digest publié** qui fait foi (section 4). La ligne pourra disparaître quand une image de base corrigée sera publiée. Le 19/11/2026, six CVE du paquet `nginx` 1.30.6 (corrigées en 1.30.7) ont de nouveau bloqué Trivy : `apk upgrade` ne peut pas les corriger, car `nginx` et ses 4 modules sont figés par `apk` à une version exacte. Le Dockerfile installe donc `nginx` 1.30.7 et ses 4 modules depuis nginx.org, avec le dépôt et la clé de signature déjà présents dans la base (limite L25 d'`architecture-poc.md`, `rapport-scans.md` section 11). Depuis le 06/12/2026 (P14-00), l'étape d'exécution de chaque Dockerfile s'appelle `runtime` et les étapes de build qui publient (`publish` du backend, `publish` du front) passent `no-cache-filters: runtime` à `docker/build-push-action` : la couche de mise à jour des paquets (`apt-get upgrade`, `apk upgrade`) est refaite à chaque build au lieu d'être reprise du cache `gha`, alors que l'étape `builder` (uv, npm) reste en cache. Sans cela, une couche dont le texte n'a pas changé masquait les correctifs publiés depuis.
- **Multi-architecture** : QEMU émule arm64 sur l'exécuteur amd64, Buildx produit un manifeste unique. Le `build-scan` ne construit que l'amd64 car la construction émulée est lente : elle n'est faite qu'une fois, au `publish`. Le scan porte donc sur l'amd64 ; les paquets arm64 viennent de la même base et des mêmes dépendances (limite assumée du POC).
- **Absence de déploiement automatique** : le cluster k3d est sur le Mac, inaccessible depuis GitHub. Les consignes de l'évaluation acceptent l'absence d'étape de déploiement automatique ; le déploiement est donc lancé à la main, reproductible par script. La cible est Argo CD (L12).

### Workflows à la demande et planifié (phase 13)

Demande de Lucas du 29/11/2026 : une CI avec tests à chaque push pour le back et le front, et d'autres workflows qui ne se lancent pas à chaque fois. Ils ne font **pas** partie de la chaîne qui mène à `publish` : aucun n'est une condition de la publication ni de la fusion. Leurs preuves d'exécution (runs) et leur conformité à ce contrat sont dans [conformite-pipeline.md](conformite-pipeline.md#8-workflows-à-la-demande-et-planifié-phase-13).

| Workflow | Déclencheur | Permissions | Ce qu'il fait | Artefacts (conservation) | Ce qu'il bloque |
| --- | --- | --- | --- | --- | --- |
| `e2e.yml` (job `e2e`, 30 min) | `workflow_dispatch` seul ; entrée facultative `image_tag` (`sha-<7 hex>`, validée par expression régulière) | `contents: read` | Démarre la pile `docker compose` (`deploy/compose/up.sh`) avec les images construites depuis le commit, ou avec les images GHCR de `image_tag` (tirées puis exécutées par digest), installe le front et Chromium (version de Playwright du `package-lock.json`), lance `frontend/e2e/run-compose.sh` : les 9 tests de `parcours.spec.ts`, contrôle d'accessibilité axe compris ; arrête la pile (`down.sh --volumes`, toujours) | `playwright-results` : `junit.xml` et journal (14 jours) ; résumé dans `GITHUB_STEP_SUMMARY` | Rien d'autre que son propre run : un test en échec rend le run rouge, sans conséquence sur la fusion ni la publication |
| `security-scan.yml` (job `zap`, 60 min) | `workflow_dispatch` seul ; entrées `scan_type` (`both`, `passive`, `active`), `fail_on` (`none`, `low`, `medium`, `high`), `max_scan_minutes` (1 à 20), `image_tag` (digest résolu puis tiré) | `contents: read` | Démarre la pile `docker compose` ; `docs/06-securite/scans/zap-compose.sh` lance OWASP ZAP (même image épinglée par digest que `run-scans.sh`, plafonnée à 2 CPU et 2 Gio) : scans de base passifs (OpenAPI des deux services, page de connexion Keycloak) puis scan actif authentifié des deux API (jeton d'`alice` par le vrai flux PKCE). Portée bornée aux ports de la pile du runner ; jetons et mots de passe masqués puis recherchés dans les rapports (`mask-results.sh`) ; `zap_report.py` résume les alertes par niveau et applique `fail_on` | `zap-reports` : HTML, JSON, Markdown et journaux (30 jours) ; résumé par niveau dans `GITHUB_STEP_SUMMARY` | Par défaut rien (`fail_on: none`). Échec du run si une alerte du niveau `fail_on` ou au-dessus existe, si une passe ne produit pas de rapport, si un jeton ou un mot de passe est retrouvé dans les rapports (ils sont alors supprimés avant l'envoi), ou si ZAP a vu un site hors de la pile |
| `trivy-nightly.yml` (jobs `scan` en matrice sur 3 images, 20 min ; `issues`, 10 min) | `schedule` (`17 3 * * *`, programmé chaque nuit à 03:17 UTC ; premier run planifié observé le 01/12/2026 : échec, issues #62 à #68) et `workflow_dispatch` (entrée `tag`, `main` par défaut) | `contents: read` ; `issues: write` pour le seul job `issues` | Résout le tag en digest, puis Trivy 0.76.0 (binaire vérifié par SHA-256) sur `ghcr.io/luucaaas/{catalog-service,notification-service,frontend}@<digest>` en amd64 et en arm64 : scan **complet** (sans `--ignore-unfixed`, décompte archivé) et scan **porte** (options de la CI : CRITICAL et HIGH avec correctif). `trivy_issues.py` ouvre une issue `sécurité` par image et par identifiant de vulnérabilité si la porte échoue (ouverture prouvée par un run réel : issues #62 à #68, rapport-scans.md § 14) | `trivy-<image>` : rapports JSON des scans complets et des portes (30 jours) ; décomptes dans `GITHUB_STEP_SUMMARY` | Le run devient rouge si la porte trouve une vulnérabilité CRITICAL ou HIGH corrigeable ou si Trivy échoue ; ce rouge ne retire, ne bloque ni ne déploie aucune image : il alerte (run rouge, issue) |

Règles communes :

- **Concurrence** : groupe `workflow + ref`, **sans annulation** (`cancel-in-progress: false`) : une exécution manuelle en cours n'est jamais annulée par une autre, qui attend son tour. C'est l'inverse des branches de tâche de la CI de chaque push, où une nouvelle exécution annule l'ancienne.
- **Aucun secret de dépôt** : les mots de passe de la pile `docker compose` sont générés sur l'exécuteur (`up.sh`, `deploy/compose/.env`), jamais affichés ; `GITHUB_TOKEN` (`issues: write`) est la seule identité utilisée, par le seul job `issues`. Les entrées des workflows manuels sont validées puis passées au shell par l'environnement, jamais interpolées dans un script.
- **Pile `docker compose` du runner, pas le cluster** : l'exécuteur GitHub ne joint pas le cluster k3d du Mac. `e2e` et `security-scan` testent donc la pile de la CI (comme le job `acceptance`), non le cluster déployé ; l'écart est détaillé dans la section 5.
- **Rapports sans données sensibles** : le dépôt est public, donc les artefacts le sont. `e2e` ne publie ni trace, ni rapport HTML, ni capture, ni vidéo (ils archivent les valeurs saisies, dont le champ du mot de passe) mais seulement le journal et le `junit.xml` ; `security-scan` masque les jetons et vérifie l'absence des mots de passe avant l'envoi.

## 4. Traçabilité

Pouvoir remonter de ce qui tourne dans le cluster jusqu'au commit qui l'a produit.

1. **Tag `sha-<7 caractères>`** : propre à un commit, jamais réécrit par la CI. C'est le tag utilisé pour le déploiement. Le tag `main`, lui, est déplacé à chaque publication : il sert de repère de confort, pas au déploiement.
2. **Digest** : un tag est modifiable (n'importe qui ayant le droit d'écriture peut le faire pointer vers une autre image) ; seul le **digest** (`sha256:…`) est immuable, car il est calculé à partir du contenu de l'image. Le digest est relevé dans le résumé du job `publish` et au déploiement (`kubectl get pod -o jsonpath` sur `imageID`), et peut être consigné dans le compte rendu du déploiement.
3. **Labels OCI** : le Dockerfile reçoit `GIT_SHA` en argument de build et pose `org.opencontainers.image.revision=<sha complet>` et `org.opencontainers.image.source=<URL du dépôt>`. `docker inspect` sur l'image déployée donne le commit.
4. **Chemin complet** : pod → `imageID` (digest) → tag `sha-…` → commit → exécution du workflow (rapports Trivy, JUnit, quality gate SonarCloud).

La signature des images n'est pas dans le POC : la référence par digest suffit à garantir que l'image déployée est celle qui a passé les contrôles.

## 5. Écarts entre le POC et la cible

| Sujet | POC | Cible | Limite |
| --- | --- | --- | --- |
| Déploiement | Lancé à la main depuis le Mac (`deploy.sh`), sans détection de dérive | Argo CD synchronise le cluster depuis Git, sans identifiants du cluster dans la CI | L12 |
| Environnement de recette | Aucun : la « production » est le cluster local | Environnement de recette séparé, où tournent les tests et l'audit dynamique avant la production | L12, L13 |
| Scan des images | Backend : amd64 seul, l'arm64 est construit au `publish` sans être scanné. Front : le digest publié est scanné en amd64 et en arm64 avant d'être étiqueté | Scan de chaque architecture publiée, pour tous les services | — (limite propre au pipeline) |
| Analyse SonarCloud | `main` et pull requests (plan gratuit) | Chaque branche analysée | — (limite du plan gratuit) |
| Analyses de sécurité en CI | SonarCloud et Trivy à chaque push ; OWASP ZAP (`security-scan`) et Trivy planifié (`trivy-nightly`) à la demande, ou programmé chaque nuit (premier run planifié observé le 01/12/2026 : échec, issues #62 à #68), hors chaîne de publication | Semgrep, Bandit, pip-audit et Gitleaks sur l'historique Git en CI, OWASP ZAP baseline sur la recette | L13 |
| Tests de bout en bout et audit dynamique dans GitHub | `e2e` et `security-scan` à la demande, sur la pile `docker compose` du runner (HTTP sur `localhost`, sans TLS, sans Middleware Traefik) : les alertes ZAP « HTTP Only Site », `X-Content-Type-Options` (`nosniff`) et `Cross-Origin-Resource-Policy` y apparaissent, alors que le cluster les traite (mesure S9) ; aucun artefact de trace ni de rapport HTML Playwright (dépôt public) ; concurrence sans annulation | À chaque modification du front et des API sur un environnement de recette fidèle (TLS, bordure), avec rapports dans un stockage privé | L13, L12 |
| Scan planifié des images publiées | `trivy-nightly` : programmé une fois par jour (premier run planifié observé le 01/12/2026 : échec, issues #62 à #68), amd64 et arm64 des trois images ; l'`arm64` du `publish` du backend reste non scanné avant l'étiquetage (la ligne « Scan des images » ci-dessus) | Scan de chaque architecture avant l'étiquetage pour tous les services, et abonnement aux nouvelles CVE de la base | — (PA-21, partie réalisée) |
| Protection de `main` | Fusion faite par le Lead Developer après audit | Pull request obligatoire et checks requis | — (règle d'organisation, voir [devsecops.md](devsecops.md)) |
