# État du projet

> Fichier maintenu **uniquement par le chef** (session principale). C'est le point d'entrée de toute reprise après interruption : voir la section « Reprise après interruption » de `CLAUDE.md`.

## Phase en cours

**Phase 15 ouverte le 29/12/2026** (décision de Lucas) : chat acheteur-vendeur, EF-21, issue #35. P15-01 (API) et P15-02 (front) en parallèle sur le contrat figé dans `contrats.md` §2.1, puis P15-03 (Playwright, documentation). Choix : module de `catalog-service`, interrogation périodique (ADR 0010).

**Phase 14 terminée le 22/12/2026**, ouverte le 06/12/2026 (décision de Lucas) : déploiement éphémère sur Azure AKS (abonnement Azure for Students, 90 € de crédit jusqu'au 20/11/2027). Le cluster est créé à la demande, déployé avec le même chart, puis supprimé après usage. Tâches : P14-00 (CVE du scan nocturne, préalable), P14-01 (déploiement paramétré), P14-02 (`deploy/azure/azure.sh`), P14-03 (premier déploiement réel, en présence de Lucas), P14-04 (protocole 6, ADR 0009, documentation).

**Phase 10 terminée le 12/11/2026** (soutenance) pour la part du chef et des agents : README et guide du jury (P10-01), démo de 6 min outillée (P10-02), support de 20 min et diaporama de 23 diapositives (P10-03, https://claude.ai/artifact/MdhpZcHvTz1qiuib1BMHoU, privé), 68 questions probables et glossaire de 79 termes (P10-04), protocole 5 rejoué le 11/11. **Restent à Lucas** : vidéo de secours, 2 ou 3 répétitions minutées, réponse à « avez-vous réalisé ce POC seul, avec quels outils ? », relecture des références juridiques « à confirmer » et des montants des échelles d'impact, acceptation des risques résiduels R-01, R-30 et R-34, cluster reconstruit la veille (liste « La veille » de `docs/07-soutenance/demo/script-demo.md`).

Phase 9 terminée le 11/11/2026 : audit, corrections (`sha-1be69a1`), 62 risques, plan de 58 actions.

Phase 8 terminée le 06/11/2026 : charge, disponibilité et 5 indicateurs mesurés, cluster en `sha-20e080b`.

Phase 7 terminée le 06/11/2026 : front React sur le cluster en HTTPS, tout au tag `sha-cd5751f`.

Phase 6 terminée le 06/11/2026. Phase 5 terminée le 05/11/2026. Phase 4 terminée le 04/11/2026. Phase 3 terminée le 03/11/2026.

## Tâches

Identifiant : `P<phase>-<numéro>` (ex. `P2-01`). Branche : `phase-<N>/<nom-tache>`. Fiche : `docs/suivi/taches/<id>.md`.

| Id | Titre | Agent | Branche | Statut |
| --- | --- | --- | --- | --- |
| P2-01 | Indicateurs qualité | developpeur | `phase-2/indicateurs` | fusionnée |
| P2-02 | Cycle DevSecOps | developpeur | `phase-2/devsecops` | fusionnée |
| P2-03 | Schéma CI/CD détaillé | developpeur | `phase-2/schema-cicd` | fusionnée |
| P2-04 | Processus de test | developpeur | `phase-2/processus-test` | fusionnée |
| P2-05 | Matrice de compétences et recrutements | developpeur | `phase-2/matrice-competences` | fusionnée |
| P2-06 | Plan d'une action de formation | developpeur | `phase-2/plan-formation` | fusionnée |
| P2-07 | Index et cohérence de fin de phase | developpeur | `phase-2/coherence` | fusionnée |
| P3-01 | Exp. 1 : RabbitMQ sur k3d | developpeur | `phase-3/exp-rabbitmq` | fusionnée |
| P3-02 | Exp. 3 : observabilité (kube-prometheus-stack) | developpeur | `phase-3/exp-observabilite` | fusionnée |
| P3-03 | Exp. 2 : Keycloak, Traefik et TLS mkcert | developpeur | `phase-3/exp-keycloak-tls` | fusionnée |
| P3-06 | Exp. 1 refaite sans opérateur ni cert-manager | developpeur | `phase-3/exp-rabbitmq-simple` | fusionnée |
| P3-05 | Synthèse, ADR 0008 et cohérence de fin de phase | developpeur | `phase-3/synthese` | fusionnée |
| P4-01 | Socle de catalog-service | developpeur | `phase-4/socle-catalog` | fusionnée |
| P4-02 | Catégories et boutiques (US-01, US-02) | developpeur | `phase-4/categories-boutiques` | fusionnée |
| P4-03 | Articles, prix et événements (US-03, US-04) | developpeur | `phase-4/articles-prix` | fusionnée |
| P4-04 | notification-service (US-05) | developpeur | `phase-4/notification` | fusionnée |
| P4-05 | Pile docker compose et 17 tests d'acceptation | developpeur | `phase-4/acceptance` | fusionnée |
| P5-01 | Workflow backend : déclencheurs, `lint` et `test` | developpeur | `phase-5/ci-lint-test` | fusionnée |
| P5-02 | Jobs `build-scan` et `acceptance`, épinglage des images | developpeur | `phase-5/ci-build-acceptance` | fusionnée |
| P5-03 | Job `publish` : images multi-architecture sur GHCR | developpeur | `phase-5/ci-publish` | fusionnée |
| P5-04 | Job `sonar` : SonarCloud, un projet par service | developpeur | `phase-5/ci-sonar` | fusionnée |
| P5-05 | Conformité pipeline / schéma, preuves et mesures | developpeur | `phase-5/conformite` | fusionnée |
| P5-06 | Corriger les constats SonarCloud de `main` | developpeur | `phase-5/sonar-constats` | fusionnée |
| P6-01 | Cluster k3d et HTTPS | developpeur | `phase-6/cluster-tls` | fusionnée |
| P6-02 | Infrastructure : PostgreSQL, RabbitMQ, Keycloak | developpeur | `phase-6/infra` | fusionnée |
| P6-03 | Chart Helm des services et déploiement par tag | developpeur | `phase-6/chart` | fusionnée |
| P6-04 | Observabilité : Prometheus, Grafana, tableau de bord | developpeur | `phase-6/observabilite` | fusionnée |
| P6-05 | Preuves du déploiement et documentation | developpeur | `phase-6/preuves` | fusionnée |
| P7-01 | Socle du front et connexion | developpeur | `phase-7/socle-front` | fusionnée |
| P7-02 | Pages métier, tests Vitest et parcours Playwright | developpeur | `phase-7/pages` | fusionnée |
| P7-03 | Image nginx et `frontend.yml` | developpeur | `phase-7/ci-front` | fusionnée |
| P7-04 | Déploiement du front sur le cluster | developpeur | `phase-7/deploiement-front` | fusionnée |
| P7-05 | Parcours Playwright sur le cluster et preuves | developpeur | `phase-7/e2e` | fusionnée |
| P8-01 | Délai des notifications mesuré (ENF-14) | developpeur | `phase-8/delai-notifications` | fusionnée |
| P8-02 | Scénarios Locust | developpeur | `phase-8/locust` | fusionnée |
| P8-03 | Protocole 5 : charge et disponibilité | developpeur | `phase-8/charge-disponibilite` | fusionnée |
| P8-04 | Relevé des indicateurs et axes d'amélioration | developpeur | `phase-8/indicateurs` | fusionnée |
| P9-01 | Audit dynamique (ZAP) et rapports de scans | developpeur | `phase-9/audit-zap` | fusionnée |
| P9-02 | Corrections prioritaires du POC (dont L19) | developpeur | `phase-9/corrections` | fusionnée |
| P9-03 | Analyse de risques STRIDE et OWASP (POC et SI) | developpeur | `phase-9/analyse-risques` | fusionnée |
| P9-04 | Plan de remédiation priorisé | developpeur | `phase-9/plan-remediation` | fusionnée |
| P10-01 | README complet et guide du jury | developpeur | `phase-10/readme-guide` | fusionnée |
| P10-02 | Démo de 6 min outillée | developpeur | `phase-10/demo` | fusionnée |
| P10-03 | Contenu du support et diaporama | developpeur, chef | `phase-10/support` | fusionnée (diaporama terminé par le chef) |
| P10-04 | Questions probables et glossaire | developpeur | `phase-10/questions` | fusionnée |
| P11-01 | Pipeline CI/CD en anglais | developpeur | `phase-11/ci-english` | fusionnée |
| P11-02 | Image du front : nginx 1.30.7 (6 CVE) | developpeur | `phase-11/nginx-1-30-7` | fusionnée |
| P11-03 | Services backend en anglais | developpeur | `phase-11/en-services` | fusionnée |
| P11-04 | Front en anglais (code, pas l'interface) | developpeur | `phase-11/en-frontend` | fusionnée |
| P11-05 | Déploiement en anglais | developpeur | `phase-11/en-deploy` | fusionnée |
| P11-06 | Tests d'acceptation et de charge en anglais | developpeur | `phase-11/en-tests` | fusionnée |
| P11-07 | Scripts de la documentation en anglais | developpeur | `phase-11/en-docs-scripts` | fusionnée |
| P12-01 | Front : socle visuel, navigation et performance | developpeur | `phase-12/front-socle` | fusionnée |
| P12-02 | Front : catalogue et page de détail d'un article | developpeur | `phase-12/front-catalogue` | fusionnée |
| P12-03 | Front : espace vendeur et formulaires | developpeur | `phase-12/front-vendeur` | fusionnée |
| P12-04 | Front : centres d'intérêt, notifications et catégories | developpeur | `phase-12/front-acheteur-admin` | fusionnée |
| P12-05 | Front refondu sur le cluster : Playwright, captures et démo | developpeur | `phase-12/front-demo` | fusionnée |
| P13-01 | Workflow manuel : tests de bout en bout Playwright | developpeur | `phase-13/wf-e2e` | fusionnée |
| P13-02 | Workflow manuel : scan de sécurité dynamique (OWASP ZAP) | developpeur | `phase-13/wf-zap` | fusionnée |
| P13-03 | Workflow planifié : Trivy quotidien sur les images publiées | developpeur | `phase-13/wf-trivy-nightly` | fusionnée |
| P13-04 | Documentation de la CI : schéma, contrat, conformité et plan | developpeur | `phase-13/doc-ci` | fusionnée |
| P14-00 | CVE du scan Trivy nocturne (OpenSSL, BusyBox) et cache de build | developpeur | `phase-14/cve-nocturne` | fusionnée |
| P14-01 | Déploiement paramétré : domaine, contexte, classe de stockage | developpeur | `phase-14/deploiement-parametre` | fusionnée |
| P14-03 | Premier déploiement réel sur AKS | chef (avec Lucas) | main | terminée |
| P14-04 | Documentation AKS : protocole 6, ADR 0009, architecture, soutenance | developpeur | `phase-14/doc-aks` | fusionnée |
| P14-02 | Script `deploy/azure/azure.sh` : cluster AKS éphémère | developpeur | `phase-14/azure-script` | fusionnée |
| P15-01 | Chat : API dans catalog-service | developpeur | `phase-15/chat-api` | fusionnée |
| P15-02 | Chat : front | developpeur | `phase-15/chat-front` | fusionnée |
| P15-03 | Chat : intégration, Playwright et documentation | developpeur | `phase-15/chat-integration` | en cours |

Statuts possibles : à faire / en cours / en audit / fusionnée.

## Prochaine action exacte

Attendre P15-03, l'auditer et la fusionner, vérifier la CI, mettre à jour le diaporama, puis proposer à Lucas le déploiement sur le cluster local. Ensuite restent les actions de Lucas (fin de l'avancement dans `CLAUDE.md`). À proposer : reconstruction hebdomadaire des images, protocole 5 rejoué sur AKS.

## Décisions en attente

| Sujet | Qui décide | Remarque |
| --- | --- | --- |
| Acceptation du cluster local k3d pour le critère 5 | Lucas (question à l'intervenant) | Repli préparé en phase 14 : AKS éphémère sur Azure for Students (remplace Oracle OKE, ADR 0009 à venir) |
| Réponse à « avez-vous réalisé ce POC seul, avec quels outils ? » | Lucas | Le chef ne la rédige pas : question d'honnêteté personnelle, à préparer avant les répétitions |
| Ancien cache npm `~/.npm-ancien` (fichiers de root) | Lucas (mot de passe) | Non bloquant, à supprimer avec `sudo` quand il veut. Node 22 et `check-tools.sh --cluster` faits le 04/11/2026 |

## Dernière mise à jour

29/12/2026 11:26 — P15-02 fusionnée (`2d32322`) : front du chat. P15-03 lancée (Playwright, documentation).

29/12/2026 11:23 — P15-01 fusionnée (`aa5b5fd`) : API du chat, 308 tests, couverture 99 %. P15-02 en cours.

29/12/2026 11:14 — Phase 15 ouverte (chat EF-21) : contrat, US-07, ADR 0010 et fiches P15-01 à P15-03 écrits ; P15-01 et P15-02 lancées en parallèle.

23/12/2026 08:44 — Soutenance, organisation des agents (demande de Lucas) : annexe A7, Q72 (parallélisme, branches, pull requests) et Q73 (reprise après coupure, cas du 19/11/2026), notes de la diapositive 15 complétées. 16 diapositives, 7 annexes, 73 questions, toujours 20:00.

22/12/2026 16:14 — Utilisation de l'IA ajoutée à la soutenance (demande de l'intervenant) : diapositive 15 (`support.md` et diaporama), Q71 ; diapositives 1, 10, 11 et 14 ramenées à 0:45, total toujours 20:00 ; notes de la diapositive 11 mises aux chiffres actuels (221 tests Vitest, 9 Playwright) ; Q63 et Q64 corrigées. 16 diapositives, 71 questions.

22/12/2026 14:36 — `questions.md` : Q20 appuyée sur les consignes (orchestrateur ou cloud, Minikube cité), Q70 ajoutée (photos par adresse web), Q69 corrigée (scan de nuit prouvé). 70 questions.

22/12/2026 14:32 — Cluster local mis à jour en `sha-7805c54` (images corrigées) : `smoke.sh` 25/25, Playwright 9/9. Diaporama et `support.md` : nouvelle diapositive 9 « Passer au cloud change le cluster, pas l'application » (Azure en exemple), 15 diapositives, toujours 20 min (15 s retirées aux diapositives 2, 8, 10 et 15). Le catalogue local contient les données des tests Playwright : le cluster reste à reconstruire la veille.

22/12/2026 14:23 — Répétition sur AKS lancée à 14:09 puis arrêtée par le chef : Lucas a décidé qu'une démo cloud n'est pas nécessaire, seule l'explication du déploiement sur le cloud l'est (Q20, Q52, protocole 6). Cluster supprimé à 14:23, vérifié : aucun groupe, cluster ou ressource du projet sur l'abonnement. Aucun nouveau résultat à citer : le cycle du 06/12/2026 reste le seul complet. Commandes `proof`, `load` et `allow` d'`azure.sh` non fusionnées et non éprouvées (branche locale `phase-14/demo-cloud`).

22/12/2026 14:04 — `trivy-nightly` 51064291507 vert sur les images reconstruites (`sha-a6b0907`) ; issues #69 à #74 fermées.

22/12/2026 13:58 — P14-04 fusionnée (un écart de l'audit écarté, trois corrigés par le chef) ; diaporama mis à jour (diapositives 5, 8 et 14) ; phase 14 terminée.

22/12/2026 13:50 — P14-03 terminée (coût réel : 0,08 € pour le cycle) ; brief P14-04, tâche lancée ; issues Trivy #69 à #74 constatées.

06/12/2026 19:16 — P14-03 : premier déploiement réel sur AKS. Un premier `up` a été bloqué par la MFA du tenant, sans aucune ressource créée ; après reconnexion, `up` en 549 s, smoke 25/25, Playwright 9/9 ; `down` en 503 s, plus rien du projet n'est facturé (reste `NetworkWatcherRG`, créé automatiquement par Azure et gratuit).

06/12/2026 18:42 — P14-03 ouverte : prérequis de Lucas faits (azure-cli, `az login`, budget de 20 $US) ; fournisseurs enregistrés ; premier `check` réel vert après trois corrections de `azure.sh` (région, taille, lecture des quotas).

06/12/2026 18:23 — P14-01 fusionnée (audit CONFORME, regex de `DOMAIN` durcie par le chef) ; cluster local reconstruit en `sha-9823eb4`, smoke 25/25, Playwright 9/9.

06/12/2026 18:16 — P14-02 fusionnée après deux audits (trois écarts mineurs corrigés par le chef) ; issues #62 à #68 fermées après le scan Trivy vert sur les images `sha-9823eb4`.

06/12/2026 18:03 — Brief P14-02 (TLS par mkcert : sslip.io absent de la Public Suffix List) ; P14-01 et P14-02 lancées.

06/12/2026 17:57 — P14-00 fusionnée après deux audits (le dernier écart corrigé par le chef) : `apt-get upgrade` complet, étape `runtime` sans cache de build, `react-router` 8.5.2 ; CI de la branche entièrement verte (acceptance 17/17, Trivy et `npm audit` à 0).

06/12/2026 17:36 — Phase 14 ouverte : briefs P14-00 (7 issues Trivy nocturnes, cause : cache de build) et P14-01 ; P14-00 lancée.

29/11/2026 14:22 — P13-04 fusionnée (documentation de la CI à jour, PA-21 et PA-33 réalisées en partie). Phase 13 terminée.

29/11/2026 14:03 — Les trois workflows de la phase 13 ont un run vert sur GitHub (ZAP après deux corrections : cookies Keycloak en HTTP, sonde HTTPS de la règle 10106) ; P13-04 lancée.

29/11/2026 13:43 — P13-02 fusionnée (scan ZAP manuel sur la pile compose du runner, portée bornée, rapports masqués).

29/11/2026 13:35 — P13-01 et P13-03 fusionnées, correctif `libzstd1` fusionné ; P13-02 en correction.

29/11/2026 13:16 — Phase 13 ouverte : briefs P13-01 à P13-04.

21/11/2026 11:42 — P12-05 fusionnée : refonte du front déployée sur un cluster neuf en `sha-1123688`, `smoke.sh` 25/25, Playwright 9/9 avec axe (0 violation), 10 captures de soutenance refaites sur les données de démonstration, documents à jour. Phase 12 terminée.

21/11/2026 11:01 — P12-04 fusionnée (notifications toutes les 10 s sans rechargement, badge, pages acheteur et admin refondues, passe d'accessibilité, 221 tests) ; P12-05 lancée.

21/11/2026 10:39 — P12-03 fusionnée (espace vendeur, validation en direct, aperçu, rejets expliqués, détection des coordonnées identique au serveur, 181 tests) ; P12-04 lancée.

21/11/2026 10:20 — P12-02 fusionnée (catalogue en cartes, filtre par catégorie, page de détail avec historique des prix, 89 tests) ; P12-03 lancée.

21/11/2026 10:13 — P12-01 fusionnée (socle visuel, navigation par rôle, accueil, toasts, bundle 609 → 401 Ko, 80 tests) ; P12-02 lancée.

21/11/2026 10:01 — Phase 12 ouverte : issue #61 découpée en P12-01 à P12-05.

20/11/2026 21:32 — CI verte sur `703dc54` (runs 44811062718 et 44811062431) : 17 tests d'acceptation passés, les trois images publiées au tag `sha-703dc54`.

20/11/2026 21:24 — P11-03 à P11-07 fusionnées (5 zones traduites en anglais, audits tracés dans les fiches). Contrôles sur main : 294 et 206 tests des services (98,66 % et 97,67 %), 17 tests d'acceptation collectés, 37 tests de charge, 62 tests du front, Ruff, mypy, ESLint, `bash -n`, Helm et vérificateurs (612/0, 0 échec) verts.

19/11/2026 14:28 — P11-03 à P11-07 ouvertes : traduction du reste du code en anglais, en 5 zones.

19/11/2026 14:26 — CI verte sur `88ca4fe` (backend et frontend) : Trivy 0 vulnérabilité sur l'image du front (amd64 et arm64), mesure ajoutée à `indicateurs.md`.

19/11/2026 14:18 — P11-02 fusionnée (deux audits NON CONFORME sur la documentation, tranchée par le chef) : nginx 1.30.7 et ses 4 modules installés depuis nginx.org dans l'image du front.

19/11/2026 13:56 — P11-02 ouverte : run frontend 44526621928 bloqué par Trivy (nginx 1.30.6).

19/11/2026 13:43 — P11-01 fusionnée (audit CONFORME, 5 écarts de forme corrigés par le chef) : workflows `backend.yml` et `frontend.yml` en anglais ligne pour ligne, table de correspondance dans `conformite-pipeline.md` §7.

19/11/2026 13:38 — P11-01 ouverte (pipeline CI/CD en anglais).

12/11/2026 13:38 — P10-04 fusionnée (`cff5795`) après un aller-retour d'audit ; documents d'architecture alignés sur le code (`9144f03`) ; protocole 5 rejoué et support mis à jour (`cfc22f8`) ; diaporama terminé ; **phase 10 terminée** pour la part du chef.
