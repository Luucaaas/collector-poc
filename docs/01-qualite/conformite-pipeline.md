# Conformité du pipeline CI/CD au schéma

Ce document prouve que le pipeline réel ([`backend.yml`](../../.github/workflows/backend.yml)) suit le contrat décrit dans [cicd.md](cicd.md) : pour chaque élément du schéma, la ligne du workflow qui l'implémente et une exécution qui le démontre. Il sert de guide au jury pour passer d'une case du schéma à son exécution réelle.

- **Dépôt** : https://github.com/Luucaaas/collector-poc
- **Run de référence** (`main`, commit `49df273`, avec publication) : https://github.com/Luucaaas/collector-poc/actions/runs/41825781085. Toutes les durées et mesures ci-dessous en sont tirées (API `gh run view --json jobs`, journaux `gh run view --log`, artefacts `gh run download`), relevées le 04/11/2026.
- **Les références `backend.yml:<ligne>`** désignent le fichier tel qu'il est après la fusion de P5-04 (branche `phase-5/ci-sonar`, job `sonar` compris). Elles sont à revérifier (`grep -n`) si le workflow change.
- **État** : le pipeline complet du contrat est en place, `sonar` compris (P5-04). Le run de référence ci-dessous date d'avant `sonar` ; les preuves propres à `sonar` viennent des runs de la pull request n°1, et le run de `main` qui suit la fusion de P5-04 est relevé en section 1.
- **Second run de référence** (`main`, commit `32c68df`, pipeline complet **avec `sonar`**) : [42039814860](https://github.com/Luucaaas/collector-poc/actions/runs/42039814860). Tentative 1 : `sonar` rouge pour les deux services (« QUALITY GATE STATUS: FAILED » alors que l'API renvoie `status: NONE` : première analyse de la branche principale, sans période de référence pour le nouveau code). Tentative 2 (`gh run rerun --failed`) : 11 jobs verts, de `lint` à `publish` (images `sha-32c68df`, amd64 et arm64). Il montre le pipeline conforme au schéma de bout en bout, `sonar` compris, ce que le run 41825781085 (d'avant `sonar`) ne pouvait pas faire. Son analyse complète a relevé 3 constats, corrigés par la pull request n°2 (P5-06, run [42043594738](https://github.com/Luucaaas/collector-poc/actions/runs/42043594738)).
- **Runs de la pull request n°1** (branche `phase-5/ci-sonar`) : **PR-V** = [42037655092](https://github.com/Luucaaas/collector-poc/actions/runs/42037655092) (pull_request, 10 jobs dont `sonar` verts, `publish` sauté), **PR-ROUGE** = [42037061364](https://github.com/Luucaaas/collector-poc/actions/runs/42037061364) (quality gate en échec), **TRIVY-OS** = [42034598196](https://github.com/Luucaaas/collector-poc/actions/runs/42034598196) (apt, CVE-2026-109518).

## 1. Déroulé du run de référence

Durées calculées à partir de `startedAt` et `completedAt` des jobs (UTC, 04/11/2026). Durée totale : 5 min 47 s (12:02:06 → 12:07:53), 9 jobs verts.

| Job | Durée | Lien |
| --- | --- | --- |
| `lint (catalog-service)` | 14 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560013996) |
| `lint (notification-service)` | 19 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560014323) |
| `test (catalog-service)` | 1 min 9 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560183833) |
| `test (notification-service)` | 58 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560183707) |
| `build-scan (catalog-service)` | 40 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560764497) |
| `build-scan (notification-service)` | 43 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126560765812) |
| `acceptance` | 1 min 24 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126561138776) |
| `publish (catalog-service)` | 1 min 48 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126561848379) |
| `publish (notification-service)` | 1 min 58 s | [job](https://github.com/Luucaaas/collector-poc/actions/runs/41825781085/job/126561848665) |

Le chemin critique (jobs enchaînés par `needs`, chacun attendant le plus lent de l'étape précédente) est : lint 19 s, test 1 min 9 s, build-scan 43 s, acceptance 1 min 24 s, publish 1 min 58 s, soit environ 5 min 30 s de temps de calcul, le reste étant l'attente des exécuteurs.

**Artefacts du run** (API `actions/runs/41825781085/artifacts`) : `coverage-catalog-service`, `coverage-notification-service`, `junit-catalog-service`, `junit-notification-service`, `junit-acceptance`, `image-catalog-service` (72 Mo), `image-notification-service` (72 Mo), plus deux fichiers `*.dockerbuild` (journaux de build créés par `docker/build-push-action` pour son résumé ; ils ne sont pas dans le contrat et sont sans conséquence).

**Images publiées** (`docker buildx imagetools inspect ghcr.io/luucaaas/<service>:sha-49df273`, relevé le 04/11/2026) :

| Image | Digest de l'index multi-architecture | Plateformes |
| --- | --- | --- |
| `ghcr.io/luucaaas/catalog-service` | `sha256:87bf19b121dc1a27f9c7f28a3aa9eb06ed8eb14f7272d14ec3c56ae0c2fbba92` | `linux/amd64`, `linux/arm64` (plus 2 manifestes `unknown/unknown`, attestations de provenance ajoutées par Buildx) |
| `ghcr.io/luucaaas/notification-service` | `sha256:e9eca6496f5d7184ef4d9ee9b760c1a9e10ccf61d1d33b61030c0abc2d114373` | idem |

Au relevé qui a suivi ce run, le tag `main` pointait sur le même digest que `sha-49df273` (même commande avec `:main`). Ce tag est déplacé à chaque publication sur `main` : dès le run suivant (41826801260, commit 154eb6d), il pointe sur une autre image, alors que `sha-49df273` ne bouge pas. C'est la raison pour laquelle on déploie par tag `sha-…` et par digest (`cicd.md`, section 4). Les labels de l'image publiée, lus avec `docker buildx imagetools inspect --format '{{json .Image}}'`, sont identiques en amd64 et en arm64 : `org.opencontainers.image.revision = 49df273dbe46c00bd082a730ee99f58e3aac5724` (SHA complet), `source = https://github.com/Luucaaas/collector-poc`, `version = main`, utilisateur `10001` (non root).

## 2. Tableau de conformité

Légende des preuves : **R** = run de référence 41825781085 ; **ROUGE-LINT** = [41818132153](https://github.com/Luucaaas/collector-poc/actions/runs/41818132153), **ROUGE-TRIVY** = [41821035266](https://github.com/Luucaaas/collector-poc/actions/runs/41821035266), **BR** = [41824083640](https://github.com/Luucaaas/collector-poc/actions/runs/41824083640) (branche, `publish` sauté).

| Élément du contrat (`cicd.md`) | Implémentation | Preuve |
| --- | --- | --- |
| Déclencheur `push` sur les branches | `backend.yml:7-8` (`branches: ["**"]`) | Runs sur toutes les branches de tâche (BR, ROUGE-LINT) |
| Déclencheur `pull_request` vers `main` | `backend.yml:9-10` | PR-V : run déclenché par l'événement `pull_request` de la pull request n°1 (https://github.com/Luucaaas/collector-poc/pull/1). Écart E12 clos |
| Une exécution à la fois par ref | `backend.yml:15-17` (`concurrency`, annulation sauf sur `main`) | Run 41824633761, branche `phase-5/ci-publish`, conclusion `cancelled` : annulé par le run 41824958780 du push suivant sur la même branche (commit f745828) |
| Moindre privilège | `backend.yml:21-22` (`contents: read`), `backend.yml:262-264` (`packages: write` dans `publish` seulement) | Lecture du fichier |
| Environnement figé | `ubuntu-24.04` (`backend.yml:34, 62, 114, 145, 198, 257`), `UV_PYTHON` (`:25`), actions épinglées par SHA (18 lignes `uses:`) | `grep -n "uses:"` : aucun tag flottant |
| **`lint`** : matrice sur les 2 services | `backend.yml:32-38` | R : `lint (catalog-service)` 14 s, `lint (notification-service)` 19 s |
| `lint` : `ruff check`, `ruff format --check`, `mypy --strict src` | `backend.yml:52-57` | R : « All checks passed! », « 36 files already formatted » (catalog) et « 31 » (notification), « Success: no issues found in 19 source files » et « 15 » |
| `lint` : bloque si une erreur | Code de sortie de chaque étape | ROUGE-LINT : `import os` inutilisé (F401) placé avant d'autres imports, d'où `Found 5 errors` (1 F401 et 4 E402), `lint (catalog-service)` en échec, les 2 `test` sautés |
| **`test`** : `needs: lint`, matrice | `backend.yml:61, 63-70` | R : `test` démarré à 12:02:28, après la fin des `lint` (12:02:25) |
| `test` : pytest, couverture ≥ 80 %, JUnit, `coverage.xml` | `backend.yml:85-92` | R : « Required test coverage of 80% reached. Total coverage: 99.06% » (270 passed) et « 98.43% » (186 passed) |
| `test` : artefacts `coverage.xml` et `junit.xml` obligatoires | `backend.yml:93-106` (`if: always()`, `if-no-files-found: error`) | R : artefacts `coverage-*` et `junit-*` présents pour les 2 services |
| `test` : bloque si test KO ou couverture < 80 % | `--cov-fail-under=80` (`backend.yml:89`) | **Non démontré par un run rouge** : seul le blocage du `lint` l'est (ROUGE-LINT). Le seuil est une option de pytest-cov, documentée et exécutée à chaque run (« Required test coverage … reached ») |
| **`sonar`** : `needs: test`, matrice, `fetch-depth: 0` | `backend.yml:110-138` | PR-V : `sonar` démarré après les `test`, 2 projets SonarCloud (une clé par service) |
| `sonar` : `coverage.xml` du job `test`, `SONAR_TOKEN` depuis les secrets, `sonar.qualitygate.wait=true` | `backend.yml:125-138` ; `services/<service>/sonar-project.properties` | PR-V : « QUALITY GATE STATUS: PASSED » pour chaque service ; couverture SonarCloud 98,5 % et 97,6 % contre 98 % pour pytest-cov |
| `sonar` : exécuté sur `main` et les pull requests seulement. Écart E14 | `backend.yml:113` | Push de branche [42037647157](https://github.com/Luucaaas/collector-poc/actions/runs/42037647157) : `sonar` sauté, suite verte ; PR [42037655092](https://github.com/Luucaaas/collector-poc/actions/runs/42037655092) : `sonar` exécuté |
| `sonar` : bloque si le quality gate échoue | Code de sortie du scanner (`sonar.qualitygate.wait=true`) | PR-ROUGE : [42037061364](https://github.com/Luucaaas/collector-poc/actions/runs/42037061364), voir section 4 |
| **`build-scan`** : `needs: sonar`, matrice, `if: !failure() && !cancelled()` | `backend.yml:140-151` | PR-V : démarré après la fin de `sonar` ; push de branche (`sonar` sauté) : exécuté ; PR-ROUGE : sauté parce que `sonar` échoue |
| `build-scan` : image amd64 non root, `GIT_SHA` | `backend.yml:157-162` (`docker build`) ; Dockerfile `ARG GIT_SHA`, `LABEL`, `USER 10001` | R : journal « Afficher les labels OCI » ; image publiée : utilisateur 10001 |
| `build-scan` : Trivy `vuln,secret`, `CRITICAL,HIGH`, `--ignore-unfixed`, `--exit-code 1` | `backend.yml:175-182` | R : « Report Summary » : `debian 13.7` 0 vulnérabilité et 41 cibles `python-pkg` à 0, colonne Secrets sans constat, pour chaque service |
| Trivy : version et intégrité | `backend.yml:28-29, 165-174` (0.76.0, SHA-256 vérifié, `sha256sum --check --strict`) | R : `trivy_0.76.0_Linux-64bit.tar.gz: OK`. Écart E6 |
| `build-scan` : bloque si CRITICAL ou HIGH corrigeable | Code de sortie 1 de Trivy | ROUGE-TRIVY : `h11` 0.14.0 forcée, `CVE-2025-43859` CRITICAL, corrigée en 0.16.0, `Total: 1 (HIGH: 0, CRITICAL: 1)`, `build-scan (notification-service)` en échec, `acceptance` sauté |
| `build-scan` : artefact image tar | `backend.yml:183-191` (`docker save`, `upload-artifact`, `retention-days: 7`) | R : `image-catalog-service` et `image-notification-service`, 72 Mo chacun |
| **`acceptance`** : `needs: build-scan` des 2 services | `backend.yml:194` (et `if: !failure() && !cancelled()`, `:197`) | R : démarré à 12:04:27, après la fin des `build-scan` (12:04:24) |
| `acceptance` : récupération et `docker load` des images construites | `backend.yml:210-218` | R : journal « Récupérer les images » (2 artefacts), « Charger les images » |
| `acceptance` : lint de `tests/acceptance` | `backend.yml:222-230` | R : « All checks passed! », « 9 files already formatted », « Success: no issues found in 8 source files ». Écart E8 |
| `acceptance` : pile `docker compose`, attente des sondes | `backend.yml:231-232` (`up.sh --no-build`) | R : étape verte (le script échoue si une sonde ne répond pas dans le délai) |
| `acceptance` : `pytest tests/acceptance` (17 critères) | `backend.yml:233-235` | R : « 17 passed in 9.50s » ; `junit-acceptance` : 17 tests, 0 échec, 0 erreur, 0 ignoré, 5 stories |
| `acceptance` : artefact JUnit | `backend.yml:236-242` | R : `junit-acceptance` (artefact zippé de 818 octets, `junit.xml` de 2 897 octets) |
| `acceptance` : journaux des conteneurs si échec, arrêt de la pile | `backend.yml:243-249` | R : étape « Arrêter la pile » exécutée (`if: always()`) |
| `acceptance` : bloque si un critère échoue | Code de sortie de pytest | **Non démontré par un run rouge** (aucun critère n'a été volontairement cassé) |
| **`publish`** : `needs: acceptance`, matrice | `backend.yml:255, 258-261` | R : démarré à 12:05:54, après la fin d'`acceptance` (12:05:51) |
| `publish` : condition `main` | `backend.yml:256` (`github.ref == 'refs/heads/main' && github.event_name == 'push'`). Écart E9 | R : exécuté sur `main` ; BR : `publish` sauté sur une branche |
| `publish` : Buildx + QEMU, amd64 + arm64, cache | `backend.yml:272-273, 288-300` (`platforms: linux/amd64,linux/arm64`, cache `gha`) | R : `imagetools inspect` : `linux/amd64` et `linux/arm64` pour les 2 images (section 1) |
| `publish` : connexion à GHCR sans secret personnel | `backend.yml:274-279` (`GITHUB_TOKEN`) | R : push réussi ; aucun secret ajouté au dépôt pour GHCR |
| `publish` : tags `sha-<7>` et `main` | `backend.yml:280-287` (`docker/metadata-action`) | `imagetools inspect` sur `:sha-49df273` et `:main` : même digest juste après ce run (le tag `main` est ensuite déplacé par chaque publication, voir section 1) |
| `publish` : digest dans le résumé du job | `backend.yml:301-317` (`GITHUB_STEP_SUMMARY`) | R : digests de la section 1 (le journal du build affiche le même `containerimage.digest`) |
| Labels OCI `revision` et `source` | Dockerfile (`ARG GIT_SHA`, `LABEL`) et `backend.yml:295-297` (`build-args`, `labels`) | Image publiée : `revision` = SHA complet du commit, `source` = URL du dépôt |
| Paquets GHCR lisibles sans secret | Visibilité des paquets réglée sur « public » | Lecture anonyme du manifeste : HTTP 200 pour les 2 paquets (relevé du chef, fiche P5-03) |
| **Déploiement** (manuel) : `deploy.sh <tag sha>` (`helm upgrade --install --wait`), puis `rollout status` et sondes ; échec : `helm rollback` | `deploy/local/deploy.sh` (fonctions `check_images`, `services`, `rollback_all`) ; image déployée par `tag@digest` | [Protocole 4](../04-experimentations/04-deploiement/protocole.md), exécution du 06/11/2026 : déploiement à froid en 199 s, `smoke.sh` 8/8 ; version défaillante (`DEPLOY_VALUES`, limite mémoire de 24 Mi) : `UPGRADE FAILED`, code de sortie 1, `helm history` `failed` puis `Rollback to 1`, 2 113 requêtes sur 2 113 servies pendant l'opération. [Journal](../04-experimentations/04-deploiement/resultats/run-20261106-0039.log) |
| Traçabilité (`cicd.md` §4) : pod → `imageID` → tag `sha-…` → commit → run | `kubectl get pod -o jsonpath`, `docker buildx imagetools inspect`, `git rev-parse`, `gh run list --commit` | Protocole 4, section « Traçabilité » : `imageID` = digest du tag `sha-bec38ed` sur GHCR (`sha256:81a09f74…`), label OCI `revision` = `bec38edd…`, run 42046581865 `success` |
| charge (phase 8), audit (phase 9) | Hors de cette tâche | — |

## 3. Écarts trouvés et traitement

Les écarts E15 à E18, propres à `frontend.yml`, sont décrits en section 6. Les écarts E1 à E14 ont été tranchés par le chef et ramenés à un état conforme (E12 et E13 clos par P5-04). Sens de la correction : **contrat** = `cicd.md` mis à jour pour refléter le workflow ; **workflow** = `backend.yml` corrigé.

| # | Écart | Sens | Pourquoi |
| --- | --- | --- | --- |
| E1 | `--cov-report=term` ajouté à pytest | Contrat (section 3) | Le taux de couverture se lit dans le journal du job, source de la mesure d'I1 |
| E2 | `ruff check .` et `ruff format --check .` | Contrat (précision) | `.` est le chemin par défaut : commande strictement équivalente |
| E3 | `push` limité aux branches (`branches: ["**"]`) | Workflow conforme, contrat précisé | Les tags ne déclenchent pas la CI, comme dans le schéma |
| E4 | `ubuntu-24.04` au lieu de `ubuntu-latest`, actions épinglées par SHA, `persist-credentials: false` | Contrat (section 1) | Environnement reproductible, chaîne d'approvisionnement maîtrisée (compromission des actions Trivy en mars 2026), jeton non laissé dans `.git/config` |
| E5 | Artefacts obligatoires (`if-no-files-found: error`) | Contrat (section 3) | Un job ne doit pas être vert sans produire son artefact (`coverage.xml` alimentera `sonar`) |
| E6 | `build-scan` par `docker build` et Trivy 0.76.0 en binaire vérifié par SHA-256, sans `trivy-action` | Contrat (section 3 et précisions) | Buildx n'est utile qu'au `publish` (multi-architecture, lent) ; aucune action tierce avec accès au jeton pour le scanner de sécurité |
| E7 | Rétention de 7 jours pour les archives d'image (`retention-days: 7`) | Contrat (section 3) | Les images ne servent qu'au job `acceptance` (72 Mo chacune) |
| E8 | Lint de `tests/acceptance` (Ruff, `mypy --strict .`) fait dans le job `acceptance` et non dans `lint` | Contrat (section 3) et schéma | Les dépendances des tests d'acceptation y sont déjà installées ; le schéma `pipeline-backend` est mis à jour |
| E9 | Condition de `publish` complétée par `github.event_name == 'push'` | Contrat (section 1) et schéma | Une pull request ne peut jamais obtenir `packages: write` ni publier |
| E10 | `concurrency` : pas d'annulation sur `main` | Contrat (section 1) | Annuler un `publish` en cours laisserait un service publié et l'autre non |
| E11 | Paquets GHCR publics | Contrat (section 3) | Le cluster k3d tire les images sans `imagePullSecret` (phase 6) |
| E12 | Déclencheur `pull_request` jamais exercé | **Clos** | Exercé par la pull request n°1 (https://github.com/Luucaaas/collector-poc/pull/1) : run [42037655092](https://github.com/Luucaaas/collector-poc/actions/runs/42037655092), événement `pull_request`, `sonar` exécuté, `publish` sauté |
| E13 | Job `sonar` absent du workflow | **Clos** | Ajouté par P5-04 (`backend.yml:110`) |
| E14 | `sonar` exécuté seulement sur `main` et les pull requests (`if: github.ref == 'refs/heads/main' \|\| github.event_name == 'pull_request'`) ; `build-scan` et `acceptance` portent `if: !failure() && !cancelled()` | Contrat (section 1 et ligne `sonar`) à mettre à jour à la fusion | Le plan Free de SonarCloud n'analyse que la branche principale et les pull requests : sur un push de branche de tâche, l'organisation n'a pas accès aux données de la branche (« Organization is not allowed to access data from non main branches », run [42034154273](https://github.com/Luucaaas/collector-poc/actions/runs/42034154273)). Un `sonar` sauté ne bloque pas la suite, un `sonar` en échec la bloque. |

Le schéma `img/pipeline-backend.svg` a été régénéré (sources Mermaid modifiées : lint des tests d'acceptation, condition de `publish`, rétention de l'image). `img/pipeline-cicd.svg` (vue d'ensemble) est inchangé.

## 4. Preuves de blocage

| Blocage | Run | Résultat |
| --- | --- | --- |
| `lint` bloque la suite (P5-01) | [41818132153](https://github.com/Luucaaas/collector-poc/actions/runs/41818132153) (commit temporaire, `import os` inutilisé) | `lint (catalog-service)` en échec (Ruff F401), `test` sautés |
| `build-scan` bloque sur une vulnérabilité CRITICAL (P5-02) | [41821035266](https://github.com/Luucaaas/collector-poc/actions/runs/41821035266) (commit temporaire, `h11` 0.14.0 forcée) | `build-scan (notification-service)` en échec : CVE-2025-43859, CRITICAL ; `acceptance` sauté ; aucune publication possible |
| `publish` ne s'exécute pas hors `main` (P5-03) | [41824083640](https://github.com/Luucaaas/collector-poc/actions/runs/41824083640) (branche `phase-5/ci-publish`) | 7 jobs verts, `publish` sauté |
| Quality gate SonarCloud (P5-04) | [42037061364](https://github.com/Luucaaas/collector-poc/actions/runs/42037061364) (PR n°1, commit temporaire : module `catalog/demo_gate.py` de 33 lignes sans test) | `sonar (catalog-service)` en échec ; `api/qualitygates/project_status?projectKey=Luucaaas_collector-poc_catalog-service&pullRequest=1` : condition `new_coverage` en ERROR (0,0 % pour un seuil de 80 %) ; les deux `build-scan`, `acceptance` et `publish` sautés. Couverture pytest globale inchangée (94,70 % ≥ 80 %), donc c'est bien SonarCloud qui bloque. Annulé par `git revert`, run vert [42037655092](https://github.com/Luucaaas/collector-poc/actions/runs/42037655092) |
| `build-scan` bloque sur une vulnérabilité de l'OS (P5-04, constat fortuit) | [42034598196](https://github.com/Luucaaas/collector-poc/actions/runs/42034598196) (PR n°1) | Trivy : CVE-2026-109518 (HIGH) dans `apt` 3.0.3 de l'image de base `python:3.12-slim` (correctif 3.0.4) ; les 2 `build-scan` en échec. Corrigé par la mise à jour du digest de l'image de base (relevé du 05/11/2026), run vert [42037655092](https://github.com/Luucaaas/collector-poc/actions/runs/42037655092) |
| `build-scan` bloque sur une vulnérabilité de l'OS (29/11/2026, constat réel sur `main`) | [46261431117](https://github.com/Luucaaas/collector-poc/actions/runs/46261431117) (`backend`, commit `24c7d04`) | Trivy : `libzstd1` 1.5.7+dfsg-1, CVE-2026-124851 (HIGH, correctif `1.5.7+dfsg-1+deb13u1`) ; les 2 `build-scan` en échec, `acceptance` et `publish` sautés. Corrigé dans les `Dockerfile` (`--only-upgrade libzstd1`, [rapport-scans.md § 12](../06-securite/rapport-scans.md#12-constat-de-la-ci-du-29112026--libzstd1-dans-les-images-des-services)), run vert [46263077167](https://github.com/Luucaaas/collector-poc/actions/runs/46263077167) (commit `13b41e1`, 11 jobs verts) |
| Test en échec ou couverture < 80 %, critère d'acceptation en échec | — | Non démontrés par un run rouge (voir tableau de conformité) |

Les commits temporaires des runs rouges ont été annulés par `git revert` sur leur branche ; aucun n'a été poussé sur `main`, et le run de référence n'en contient pas l'effet.

## 5. Questions ouvertes

Les deux questions ouvertes par P5-05 sont tranchées (journal des décisions) :

1. Déclencheur `pull_request` : prouvé par la pull request n°1 (E12 clos).
2. Runs rouges de `test` et d'`acceptance` : non provoqués. Un test en échec ou une couverture sous 80 % rend pytest non nul, donc le job rouge ; `failure()` est vrai dès qu'un job ancêtre échoue (documentation de GitHub Actions), ce qui saute `sonar`, `build-scan`, `acceptance` et `publish`. Le même mécanisme est démontré par les runs rouges de `lint`, Trivy et du quality gate. Le blocage peut être montré en direct à la soutenance.

## 6. Conformité de `frontend.yml` (P7-03)

Les références `frontend.yml:<ligne>` désignent [`.github/workflows/frontend.yml`](../../.github/workflows/frontend.yml) tel qu'il est sur la branche `phase-7/ci-front`. Runs de preuve : **FV** = [42184993666](https://github.com/Luucaaas/collector-poc/actions/runs/42184993666) (branche, vert, `publish` sauté), **F-ESLINT** = [42185384274](https://github.com/Luucaaas/collector-poc/actions/runs/42185384274) (rouge), **F-TRIVY** = [42184547804](https://github.com/Luucaaas/collector-poc/actions/runs/42184547804) (rouge). La publication réelle sur `main` est relevée après la fusion.

| Élément du contrat | Implémentation | Preuve |
| --- | --- | --- |
| Déclencheurs `push` (toutes branches) et `pull_request` vers `main` | `frontend.yml:6-9` | Runs sur la branche de tâche (FV) |
| Une exécution à la fois par ref, pas d'annulation sur `main` | `frontend.yml:13-15` | Note sous le tableau (annulation d'un run précédent sur la même ref) |
| Moindre privilège | `frontend.yml:18-19` (`contents: read`), `frontend.yml:90-92` (`packages: write` dans `publish` seulement) | Lecture du fichier |
| Environnement figé, actions épinglées par SHA | `ubuntu-24.04` (`:29, :89`), 8 lignes `uses:` à SHA complet (`:36, :39, :96, :100, :101, :103, :110, :122`) | `grep -n "uses:" frontend.yml` : aucun tag flottant ; `setup-node` v7.1.0 publié le 08/10/2026 (29 jours) |
| Dossier de travail `frontend` | `frontend.yml:30-32` | FV |
| `npm ci`, ESLint, Vitest | `frontend.yml:44-49` | FV : 11 fichiers, 62 tests passés |
| ESLint bloque | Code de sortie de `npm run lint --max-warnings 0` | F-ESLINT : `'inutilise' is assigned a value but never used`, étape ESLint en échec, `publish` sauté |
| `npm audit --omit=dev --audit-level=high` (ajout au contrat) | `frontend.yml:53-54` | FV : « found 0 vulnerabilities » |
| Image : build amd64, `GIT_SHA`, labels OCI, non root | `frontend.yml:57-64` ; `frontend/Dockerfile` (`ARG GIT_SHA`, `LABEL`, `USER 101`) | Journal « Afficher les labels OCI » ; essai local : `uid=101(nginx)`, démarrage `--read-only` |
| Trivy 0.76.0 vérifié par SHA-256 (dans `frontend` et dans `publish`) | `frontend.yml:22-25, 65-74` et `132-141` | FV : `sha256sum --check` OK |
| Trivy `vuln,secret`, `CRITICAL,HIGH`, `--ignore-unfixed`, `--exit-code 1` sur l'image amd64 construite | `frontend.yml:75-82` | FV : cible `alpine 3.24.2` du tableau de Trivy, 0 vulnérabilité, colonne Secrets `-` |
| Trivy bloque | Code de sortie 1 | F-TRIVY : brotli-libs CVE-2026-111497 (CRITICAL), curl, libexpat, zlib (HIGH) sur la base nginx publiée le 19/10/2026 ; corrigé par `apk upgrade` (écart E15) |
| **`publish`** : `needs: frontend`, condition `main` et `push` | `frontend.yml:86-88` | FV : `publish` sauté sur la branche |
| `publish` : QEMU, Buildx, connexion par `GITHUB_TOKEN`, metadata (tags calculés), index amd64 + arm64 poussé **par digest, sans tag**, cache `gha` | `frontend.yml:100-131` | Run [42187473293](https://github.com/Luucaaas/collector-poc/actions/runs/42187473293) sur `main` (commit `cd5751f`, 06/11/2026), job `publish` de 7 min 47 s : index `sha256:cf281c7c86c1b7a935ad71d10abb8e865fb5c83b374ef45781d1b989ff12736c`, plateformes linux/amd64 et linux/arm64 (`docker buildx imagetools inspect ghcr.io/luucaaas/frontend:sha-cd5751f`) ; paquet public (lecture anonyme du manifeste : HTTP 200) |
| `publish` : Trivy on the published digest, amd64 puis arm64, mêmes options bloquantes | `frontend.yml:143-153` (amd64), `154-164` (arm64) | Run [42187473293](https://github.com/Luucaaas/collector-poc/actions/runs/42187473293) : `ghcr.io/luucaaas/frontend@sha256:cf281c7c…` analysé deux fois, 70 paquets Alpine, 0 vulnérabilité CRITICAL ou HIGH corrigeable pour chaque plateforme |
| `publish` : étiquetage `sha-<7>` et `main` par `docker buildx imagetools create`, seulement si les deux scans passent (tags passés par `env`), puis garde-fou : chaque tag doit désigner le digest scanné, sinon échec | `frontend.yml:166-187` | Run [42187473293](https://github.com/Luucaaas/collector-poc/actions/runs/42187473293) : `ghcr.io/luucaaas/frontend:main` et `:sha-cd5751f` → `sha256:cf281c7c…` (digest scanné), garde-fou passé ; sur la branche, `publish` est sauté (FV) |
| Digest, tags et résultat des scans dans `GITHUB_STEP_SUMMARY`, valeurs passées par `env` | `frontend.yml:189-205` | Résumé du run [42187473293](https://github.com/Luucaaas/collector-poc/actions/runs/42187473293) |

Note sur la concurrence : un push de la branche annule le run précédent de la même ref (backend 42184897635, `cancelled`).

Écarts : **E15** `apk upgrade --no-cache` dans l'image finale (voir `cicd.md`, précisions ; contenu dépendant des dépôts Alpine, le digest publié fait foi), complété le 19/11/2026 par l'installation de `nginx` 1.30.7 et de ses 4 modules depuis nginx.org, avec la même clé que la base (L25, `rapport-scans.md` section 11). **E16** `npm audit --omit=dev --audit-level=high` ajouté au contrat. **E18** `publish` du front en « publier par digest, scanner, puis étiqueter » (le backend scanne l'amd64 avant `publish` et reconstruit ensuite ; voir `cicd.md`, « Pourquoi Trivy avant toute étiquette »). **E17** `actionlint` n'est pas installé sur le poste : le workflow n'a pas été analysé par cet outil, sa validité est établie par l'exécution réelle sur GitHub (runs ci-dessus). Les 10 vulnérabilités modérées de la chaîne ESLint (outillage de développement, `minimatch`) sont hors seuil et notées sans mise à jour forcée.

## 7. Noms des étapes traduits en anglais le 19/11/2026

Le 19/11/2026 (tâche P11-01), les deux workflows ont été traduits en anglais (commentaires, valeurs `name:` des étapes, messages `echo` et résumé du job), **ligne pour ligne** : `backend.yml` compte toujours 316 lignes et `frontend.yml` 204, donc toutes les références `backend.yml:<ligne>` et `frontend.yml:<ligne>` de ce document restent exactes. Le comportement est inchangé : identifiants et `name:` des jobs, noms des artefacts, `id:`, conditions `if:` et SHA des actions n'ont pas bougé. Le 06/12/2026 (tâche P14-00), une ligne `no-cache-filters: runtime` a été ajoutée à chaque étape de build des deux workflows (`backend.yml:300`, `frontend.yml:131`) : les références de ce document situées après ces lignes ont été décalées de 1.

Les runs cités avant cette date (par exemple 42184897635, 42187473293, 42219458005) affichent les **noms français** ; leurs citations de journaux ci-dessus sont conservées telles qu'observées. Les runs suivants affichent les noms anglais ci-dessous.

| Nom français (runs antérieurs) | Nom anglais (depuis le 19/11/2026) | Workflow |
| --- | --- | --- |
| Installer les dépendances | Install dependencies | backend, frontend |
| Ruff (analyse) | Ruff (lint) | backend |
| mypy (strict, code du service) | mypy (strict, service code) | backend |
| pytest (couverture minimale 80 %) | pytest (minimum coverage 80%) | backend |
| Publier coverage.xml | Upload coverage.xml | backend |
| Publier junit.xml | Upload junit.xml | backend (`test`, `acceptance`) |
| Récupérer coverage.xml | Download coverage.xml | backend |
| Rapport reçu | Check coverage.xml | backend |
| Analyse SonarCloud | SonarCloud analysis | backend |
| Construire l'image | Build the image | backend, frontend |
| Afficher les labels OCI | Show OCI labels | backend, frontend |
| Installer Trivy (release officielle, somme SHA-256 vérifiée) | Install Trivy (official release, SHA-256 checksum verified) | backend (1 fois), frontend (2 fois) |
| Trivy (dépendances, paquets de l'OS, secrets) | Trivy (dependencies, OS packages, secrets) | backend |
| Trivy (paquets de l'OS, secrets) | Trivy (OS packages, secrets) | frontend |
| Exporter l'image | Export the image | backend |
| Publier l'image (artefact) | Upload the image (artifact) | backend |
| Récupérer les images | Download the images | backend |
| Charger les images | Load the images | backend |
| Installer les dépendances des tests | Install the test dependencies | backend |
| Ruff (analyse, tests d'acceptation) | Ruff (lint, acceptance tests) | backend |
| Ruff (format, tests d'acceptation) | Ruff (format, acceptance tests) | backend |
| mypy (strict, tests d'acceptation) | mypy (strict, acceptance tests) | backend |
| Démarrer la pile (docker compose) | Start the stack (docker compose) | backend |
| pytest (17 critères d'acceptation) | pytest (17 acceptance criteria), devenu « 21 » avec le chat (P15-01) | backend |
| Journaux des conteneurs | Container logs | backend |
| Arrêter la pile | Stop the stack | backend |
| Connexion à GHCR (GITHUB_TOKEN, aucun secret personnel) | Log in to GHCR (GITHUB_TOKEN, no personal secret) | backend, frontend |
| Tags et labels OCI | Tags and OCI labels | backend, frontend |
| Construire et publier (amd64 + arm64) | Build and publish (amd64 + arm64) | backend |
| Résumé (image, tags, digest) | Summary (image, tags, digest) | backend |
| ESLint (aucun avertissement toléré) | ESLint (no warnings tolerated) | frontend |
| npm audit (dépendances embarquées, HIGH et plus) | npm audit (bundled dependencies, HIGH and above) | frontend |
| Construire et pousser par digest (amd64 + arm64, sans tag) | Build and push by digest (amd64 + arm64, no tag) | frontend |
| Trivy sur le digest publié (amd64) | Trivy on the published digest (amd64) | frontend |
| Trivy sur le digest publié (arm64) | Trivy on the published digest (arm64) | frontend |
| Étiqueter le digest (sha-<7> et main) | Tag the digest (sha-<7> and main) | frontend |
| Résumé (image, tags, digest, scans) | Summary (image, tags, digest, scans) | frontend |

Inchangés : « Vitest » (frontend), « Ruff (format) » et les noms des étapes sans texte français. Le résumé du job (`GITHUB_STEP_SUMMARY`) s'intitule désormais « Published image » (au lieu de « Image publiée »), avec les lignes « Digest », « Commit », « Platforms », « Tags » et « Immutable reference ». Le message d'erreur du garde-fou (`frontend.yml:183`) devient « ... points to ... instead of the scanned digest ... ». Dans le texte de ce document, les noms français entre guillemets désignent les étapes telles qu'elles apparaissent dans les journaux des runs cités.

## 8. Workflows à la demande et planifié (phase 13)

Trois workflows complètent la CI de chaque push (`backend.yml`, `frontend.yml`) : [`e2e.yml`](../../.github/workflows/e2e.yml), [`security-scan.yml`](../../.github/workflows/security-scan.yml) et [`trivy-nightly.yml`](../../.github/workflows/trivy-nightly.yml). Leur contrat est la fin de la section 3 de [cicd.md](cicd.md#workflows-à-la-demande-et-planifié-phase-13). Un workflow `workflow_dispatch` ou `schedule` ne peut être lancé qu'une fois son fichier présent sur `main` : toutes les preuves ci-dessous datent donc du 29/11/2026, après la fusion de P13-01 à P13-03. Les durées sont calculées à partir de `createdAt` et `updatedAt` du run (UTC) ; chaque run se relit par `gh run view <id>` et son lien est cité.

### 8.1 Éléments communs au contrat (les trois workflows)

| Élément du contrat | `e2e.yml` | `security-scan.yml` | `trivy-nightly.yml` |
| --- | --- | --- | --- |
| Déclenchement hors push et pull request | `workflow_dispatch` seul (`:8`) | `workflow_dispatch` seul (`:17`) | `schedule` `17 3 * * *` (`:13-15`) et `workflow_dispatch` (`:16`) |
| Concurrence par workflow et ref, sans annulation | `:17-19` | `:39-41` | `:25-27` |
| Moindre privilège | `contents: read` (`:23-24`) | `contents: read` (`:44-45`) | `contents: read` (`:30-31`) ; `issues: write` pour le seul job `issues` (`:230-232`) |
| Exécuteur figé, durée bornée | `ubuntu-24.04`, 30 min (`:28-29`) | `ubuntu-24.04`, 60 min (`:53-54`) | `ubuntu-24.04`, 20 min (`scan`, `:45-46`) et 10 min (`issues`, `:228-229`) |
| Actions épinglées par SHA, `persist-credentials: false` | `:34-37`, `:117` (mêmes SHA que `backend.yml`) | `:56-59`, `:114` | `:189`, `:237-241` |
| Trivy en binaire vérifié par SHA-256, sans action tierce | — | — | `:67` (`sha256sum --check --strict`, version 0.76.0 comme la CI) |
| Aucun secret de dépôt | Aucun `secrets.` | Aucun `secrets.` | `GITHUB_TOKEN` seul, dans le job `issues` |
| Arrêt de la pile même en échec | `down.sh --volumes` sous `if: always()` (`:131`) | idem (`:128`) | — (pas de pile) |

Le contrôle de pinning (`verifier-plan.py`, section « GitHub actions pinned ») parcourt tous les fichiers de `.github/workflows` : les trois nouveaux workflows n'ont aucun `uses:` flottant.

### 8.2 `e2e.yml` : tests de bout en bout (critère 7)

| Élément du contrat | Preuve |
| --- | --- |
| Pile `docker compose` du runner puis 9 tests Playwright (`parcours.spec.ts`, axe compris) par `frontend/e2e/run-compose.sh` | Run [46263760032](https://github.com/Luucaaas/collector-poc/actions/runs/46263760032) (`workflow_dispatch` sur `main`, commit `13b41e1`, sans `image_tag`, donc images construites par `up.sh`) : **vert, 9 tests passés en 1,3 min**, durée du run 3 min 18 s |
| Artefact sans donnée sensible | Un seul artefact, `playwright-results` (1,3 Ko : `junit.xml` et journal), conservé 14 jours ; ni trace, ni rapport HTML, ni capture, ni vidéo (`e2e.yml:80-88`, les traces et `error-context.md` archivent les valeurs saisies et le dépôt est public) |
| Pile arrêtée | Dernière étape `Stop the stack` exécutée (`always()`) |

Limite : l'entrée `image_tag` (images GHCR exécutées par digest) n'a pas été lancée en conditions réelles ; seule la variante « images construites depuis le commit » l'a été. `captures.spec.ts` et `grafana.spec.ts` dépendent du cluster et ne sont jamais sélectionnés.

### 8.3 `security-scan.yml` : audit dynamique OWASP ZAP (critère 8, PA-33)

Quatre runs, dont deux en échec qui ont mis au jour un défaut réel du workflow, corrigé ensuite (la mise au point fait partie de la preuve : le garde-fou de périmètre a fait échouer le job quand il l'a dû).

| Run | Entrée et commit | Résultat |
| --- | --- | --- |
| [46263790336](https://github.com/Luucaaas/collector-poc/actions/runs/46263790336) | `scan_type=passive`, `03bb02c` | **Vert**, 2 min 57 s. Rapports passifs ; 0 jeton et 0 mot de passe dans les rapports |
| [46264137090](https://github.com/Luucaaas/collector-poc/actions/runs/46264137090) | `both`, `03bb02c` | **Échec** : connexion PKCE d'`alice` refusée (`login form: HTTP 400`). Cause : Keycloak 26 marque ses cookies de session `Secure`, que la bibliothèque `requests` ne renvoie pas en HTTP. Correction de `pkce_login.py` (commit `be1bba7`) |
| [46264531618](https://github.com/Luucaaas/collector-poc/actions/runs/46264531618) | `both`, `6f043f9` | **Échec du garde-fou de périmètre** : ZAP a vu `https://localhost:8001` et `:8002` (sonde HTTPS de la règle 10106 « HTTP Only Site » sur les ports de la pile du runner). Le contrôle de `zap_report.py` (tout site hors de la pile fait échouer le job) a joué son rôle ; la liste blanche accepte désormais `http` et `https` sur ces ports (commits `f954bac` et `b098675`) |
| [46264965615](https://github.com/Luucaaas/collector-poc/actions/runs/46264965615) | `both`, `b098675` | **Vert**, 5 min 12 s, les 5 passes (2 passifs sur les API, 1 passif Keycloak, 2 actifs authentifiés). Durées des passes : 32 s, 32 s, 40 s, 49 s, 36 s (`zap-durations.txt`). Artefact `zap-reports` (150 Ko, 30 jours) |

**Alertes du run 46264965615** (comptées dans les JSON de l'artefact, par type d'alerte et par passe) : **0 alerte haute, 7 moyennes, 14 basses, 13 informatives**.

| Passe | Moyennes | Basses | Ce qu'elles sont |
| --- | --- | --- | --- |
| Actif `catalog-service` (jeton d'`alice`) | 1 | 2 | « HTTP Only Site » (pas de TLS sur la pile compose) ; CORP et `nosniff` absents |
| Actif `notification-service` (jeton d'`alice`) | 1 | 2 | idem |
| Passif `catalog-service` et `notification-service` | 0 | 2 chacun | CORP et `nosniff` absents |
| Passif Keycloak (page de connexion) | 5 | 6 | CSP de la page de connexion de Keycloak (4 alertes : directive sans repli, joker, `script-src` et `style-src` `unsafe-inline`), absence de jeton anti-CSRF détecté sur le formulaire, cookie sans `HttpOnly`, cookies `SameSite=None`, COEP, COOP, CORP et `Permissions-Policy` absents |

Les alertes ne sont pas des régressions du POC : la pile `docker compose` n'a ni TLS ni Middleware Traefik (le cluster pose HSTS, `nosniff` et CORP, mesure S9) et la page de connexion est celle de Keycloak 26.8.0 (L19 et le plan de remédiation). Détail et explication de chaque alerte : [fiche P13-02](../suivi/taches/P13-02.md) et [rapport-scans.md § 13](../06-securite/rapport-scans.md#13-rejeu-dans-github-actions-le-29112026--security-scan-et-trivy-nightly). Sites vus par ZAP dans tous les rapports : `localhost:8001`, `8002` et `8080` seulement (en HTTP, plus la sonde HTTPS de la règle 10106 sur 8001 et 8002).

Limite : la variante `image_tag` (images GHCR résolues en digest) de `security-scan` n'a pas été lancée en réel. L'exclusion globale de ZAP et le paramètre `url` de la règle Replacer (jeton envoyé aux seules API) ne se prouvent que par un run réel. Le garde-fou de périmètre a été éprouvé par le run 46264531618 ; les rapports du run vert ne contiennent aucun jeton ni mot de passe (compteurs de `mask-results.sh` à 0).

### 8.4 `trivy-nightly.yml` : scan des images publiées, programmé chaque nuit (critère 8, PA-21)

| Élément du contrat | Preuve |
| --- | --- |
| Trois images, amd64 et arm64, scan complet et scan porte | Run [46263777493](https://github.com/Luucaaas/collector-poc/actions/runs/46263777493) (`workflow_dispatch`, tag `main`, commit `03bb02c`) : 3 jobs `scan` verts en 30 s environ, durée du run 34 s. Chaque image est scannée à l'identique en amd64 et en arm64 |
| Décomptes archivés (scan complet, sans `--ignore-unfixed`) | `catalog-service` et `notification-service` : 256 lignes chacun (30 avec correctif, 226 sans ; 53 HIGH, 105 MEDIUM, 83 LOW, 15 UNKNOWN, 0 CRITICAL, 0 secret) ; `frontend` : 1 ligne (MEDIUM, avec correctif). Trois artefacts `trivy-<image>` (408 Ko, 90 Ko, 408 Ko, 30 jours) |
| Porte (options de la CI) : CRITICAL et HIGH corrigeables | 0 sur les six scans : le run est vert. La veille, le rejeu local de ce workflow avait trouvé `libzstd1` (services, CVE-2026-124851) et `libxml2` (front) dans les images publiées : les services ont été corrigés par `13b41e1` (rapport § 12), le front reconstruit par sa CI (run [46261431053](https://github.com/Luucaaas/collector-poc/actions/runs/46261431053)) |
| Job `issues` limité à la vraie panne | Sauté dans ce run (`needs.scan.result` ≠ `failure`) ; son comportement (une issue `sécurité` par image et par identifiant, sans doublon ni création si une issue existe ouverte ou fermée) est prouvé par des essais à sec (fiche P13-03) puis par un run réel : les issues #62 à #68 du 01/12/2026 |
| Déclencheur planifié | Prouvé par le run [46743393565](https://github.com/Luucaaas/collector-poc/actions/runs/46743393565) (événement `schedule`, 01/12/2026) ; le run ci-dessus est un `workflow_dispatch`. Le scan est programmé chaque nuit à 03:17 UTC (premier run planifié observé le 01/12/2026 : échec, issues #62 à #68) ; le critère de PA-21 (« vert pendant 14 jours ») n'est donc pas atteint |

Remarque : le journal du run signale que Trivy 0.76.2 est disponible, alors que le workflow épingle la 0.76.0 par somme SHA-256, comme la CI de chaque push. Monter la version se fait dans les trois workflows à la fois, avec la nouvelle somme.

### 8.5 Conformité au contrat

Le contrat de [cicd.md](cicd.md) est tenu : les trois workflows ne se déclenchent pas à chaque push, n'ont aucune dépendance avec `publish`, ont le même durcissement que la CI, et produisent des artefacts dont la conservation et le contenu sont décrits dans le tableau du contrat. Écarts assumés, sans correction dans le POC : pile `docker compose` et non cluster (le runner ne joint pas le Mac), pas de TLS ni de Middleware Traefik sur cette pile, artefacts sans trace ni rapport HTML Playwright (dépôt public), concurrence sans annulation, issues non ouvertes en conditions réelles, déclencheur `schedule` non encore éprouvé.
