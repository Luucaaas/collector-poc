# Protocole d'expérimentation 6 — Déploiement du POC sur un Kubernetes managé éphémère (Azure AKS)

Exécution de référence : **06/12/2026**, un cycle complet (`up`, tests, `down`), images `sha-9823eb4`, région `spaincentral`. Sources des chiffres : le résumé écrit par le script, [`resume.md`](../../../deploy/azure/resultats/2026-12-06/resume.md) (versions et durées des étapes de `up`), le journal de la [fiche P14-03](../../suivi/taches/P14-03.md) (tests, `down`, ressources restantes, coût) et le [README de `deploy/azure`](../../../deploy/azure/README.md). Le coût a été relevé le 22/12/2026. **C'est le seul cycle complet exécuté.**

## 1. Objectif et question posée

**Question** : le POC se déploie-t-il sur un Kubernetes managé **sans modification du chart ni des images**, et peut-on créer ce cluster puis le supprimer à la demande pour un coût négligeable ?

- Exigences visées : ENF-31 (le déploiement ne dépend pas d'un fournisseur), critère 5 de la grille (environnement managé).
- Critères de réussite : `up` se termine par `READY` ; `smoke.sh` et les parcours Playwright réussissent sur AKS ; après `down`, aucun groupe de ressources du projet n'existe ; le coût réel est relevé.
- Hors périmètre : montée en charge de l'HPA et suppression d'un pod sous charge (mesurées sur k3d, [protocole 5](../05-charge-disponibilite/protocole.md), **non rejouées sur AKS**) ; services managés d'Azure pour les données et l'identité ; nom de domaine public et certificat d'une autorité publique.
- **Écart à la règle commune** (« cluster k3d jetable ») : le cluster jetable est un AKS réel, payant, créé et détruit par [`deploy/azure/azure.sh`](../../../deploy/azure/azure.sh). Il n'y a donc pas de `run.sh` dans ce dossier.

## 2. Technologies testées et interactions

```mermaid
flowchart LR
    OP["Mac de l'opérateur<br/>azure.sh, deploy.sh, mkcert"] -- "az, kubectl, Helm<br/>(API limitée à son IP)" --> AKS["AKS, niveau Free<br/>plan de contrôle géré par Azure"]
    OP -- "HTTPS (IP de l'opérateur seulement)" --> LB["Load balancer Azure<br/>IP publique"]
    LB --> T["Traefik (chart officiel)<br/>certificat mkcert"]
    T --> A["Services et front<br/>chart collector-service"]
    T --> K["Keycloak"]
    A --> D[("PostgreSQL, RabbitMQ<br/>dans le cluster, volumes managed-csi")]
    K --> D
    A -. "tire les images" .-> G[("GHCR")]
```

Composants en jeu : la CLI Azure (`az`), AKS, un load balancer et une IP publique Azure, des volumes `managed-csi`, Traefik installé par son chart Helm officiel, un certificat mkcert, le domaine `<IP avec des tirets>.sslip.io`, puis les mêmes scripts que sur k3d : `deploy/local/deploy.sh` et `smoke.sh`, pilotés par les variables `KUBE_CONTEXT`, `DOMAIN` et `STORAGE_CLASS`.

**Ce qui est identique à k3d** : le chart Helm `deploy/helm/collector-service`, les images publiées par la CI, les manifestes de PostgreSQL, RabbitMQ et Keycloak, les values de kube-prometheus-stack. Les fichiers versionnés ne changent pas : `deploy.sh` en applique une copie temporaire où le domaine et la classe de stockage sont substitués (préparation faite avant l'exécution, [fiche P14-01](../../suivi/taches/P14-01.md)).

**Ce qui diffère** : Traefik et ses CRD, fournis par k3s en local, sont installés par leur chart ; le trafic entre par un load balancer Azure au lieu de ServiceLB ; les volumes sont des disques managés au lieu de `local-path`.

## 3. Environnement

| Élément | Valeur | Source |
| --- | --- | --- |
| Poste de l'opérateur | Mac de développement, CA mkcert installée | README de `deploy/azure` |
| Azure CLI | 2.94.0 | `resume.md` |
| Abonnement | Azure for Students | fiche P14-03 |
| Région | `spaincentral` | `resume.md` |
| Cluster | AKS niveau Free, Kubernetes 1.35.9 (1.35 demandée) | `resume.md` |
| Nœuds | 2 × `Standard_B2s_v2` (2 vCPU, 8 Gio chacun) | `resume.md`, README de `deploy/azure` |
| Ingress | chart Traefik 42.4.1 (Traefik v3.7.19), 1 réplica | `resume.md`, [fiche P14-02](../../suivi/taches/P14-02.md) |
| Images des services et du front | `sha-9823eb4`, publiées sur GHCR par la CI de `main` | `resume.md` |
| Infrastructure | images officielles et manifestes simples de `deploy/infra` | [ADR 0008](../../02-architecture/adr/0008-infrastructure-images-officielles.md) |

Les versions de `kubectl`, Helm et mkcert n'ont pas été relevées pendant cette exécution.

## 4. Étapes reproductibles

Prérequis, une fois : `brew install azure-cli`, `az login` avec le second facteur, un budget avec alerte, les fournisseurs de ressources enregistrés (voir §6), `mkcert -install` déjà fait.

```bash
deploy/azure/azure.sh check                 # prerequisites only, creates nothing
deploy/azure/azure.sh up sha-9823eb4        # asks for 'yes', then creates, deploys and runs smoke.sh
DOMAIN=<domain printed by up> frontend/e2e/run-cluster.sh
deploy/azure/azure.sh down                  # deletes and checks that nothing is left
deploy/azure/azure.sh status                # "Nothing exists"
```

| Étape | Ce qui est fait |
| --- | --- |
| 1 | `check` : outils, abonnement, fournisseurs de ressources, région autorisée par la stratégie Azure, quota de vCPU, IP de l'opérateur |
| 2 | `up` : groupe de ressources étiqueté, AKS, kubeconfig séparé (`~/.kube/config` n'est pas modifié) |
| 3 | `up` : Traefik, load balancer limité à l'IP de l'opérateur, puis domaine calculé depuis l'IP publique |
| 4 | `up` : certificat mkcert pour `*.<domaine>`, chargé comme Secret TLS |
| 5 | `up` : `deploy.sh all <tag>` puis `smoke.sh`, résumé chronométré dans `deploy/azure/resultats/<date>/` |
| 6 | Parcours Playwright, lancés à la main avec le domaine affiché par `up` |
| 7 | `down` : suppression du groupe de ressources, puis vérification qu'il n'existe plus, ni lui ni le groupe des nœuds `MC_…` |

`azure.sh plan <tag>` affiche les commandes de `up` sans rien exécuter.

## 5. Résultats mesurés

### Durées de `up` (06/12/2026, de 18:46:04 à 18:55:52)

| Étape chronométrée | Durée |
| --- | ---: |
| Création d'AKS | 257 s |
| Traefik et IP publique | 12 s |
| Certificat | 0 s |
| `deploy.sh all sha-9823eb4` | 278 s |
| `smoke.sh` | 2 s |
| **Total des étapes chronométrées** | **549 s** |

Le total ne compte que ces cinq étapes : il ne couvre pas tout l'intervalle entre le lancement et la fin de la commande.

### Contrôles et suppression

| Mesure | Résultat |
| --- | --- |
| Nœuds | 2 sur 2 `Ready` |
| Pods du namespace `collector` | 14 en `Running` |
| `smoke.sh` sur AKS | 25 OK, 0 FAIL |
| Parcours Playwright sur AKS | 9 sur 9, en 1,2 min |
| `down` (19:07:57 à 19:16:20) | 503 s, « nothing left, nothing billed » |
| Groupes du projet après `down` | aucun (`rg-collector-poc` et `MC_…` n'existent plus) |
| Reste hors projet | `NetworkWatcherRG`, créé automatiquement par Azure, laissé en place |
| Durée de facturation du cluster | environ 30 minutes |

À titre de repère, le même tag déployé sur un cluster k3d neuf le même jour a pris 177 s pour `deploy.sh all` ([fiche P14-01](../../suivi/taches/P14-01.md)), contre 278 s sur AKS. Une seule mesure de chaque côté : l'écart n'est pas analysé.

### Coût réel

Relevé le 22/12/2026 par l'API Cost Management (`ActualCost`, du 01/12 au 22/12/2026, abonnement entier) :

| Service | Coût (EUR) |
| --- | ---: |
| Virtual Machines | 0,0527 |
| Storage | 0,0183 |
| Virtual Network | 0,0107 |
| Load Balancer | 0,0000 |
| Bandwidth | 0,000003 |
| **Total** | **0,0816** |

Soit environ 0,16 € par heure de cluster (calcul : 0,0816 € pour environ 30 minutes), contre 0,30 € estimés par le script avant l'exécution. La constante du script est passée à 0,20 €.

### Comparaison aux critères de réussite

| Critère | Mesure | Verdict |
| --- | --- | --- |
| Chart et images inchangés | même chart, mêmes images que sur k3d | Atteint |
| `up` jusqu'à `READY` | 549 s d'étapes chronométrées | Atteint |
| Contrôles sur AKS | 25 sur 25 et 9 sur 9 | Atteint |
| Plus rien après `down` | aucun groupe du projet | Atteint |
| Coût négligeable | 0,0816 € | Atteint |

## 6. Difficultés rencontrées et solutions

Le script avait été écrit sans accès à Azure et essayé avec une fausse commande `az` ([fiche P14-02](../../suivi/taches/P14-02.md)). Le premier contrôle réel a corrigé plusieurs hypothèses.

- **MFA exigée par le tenant.** Le premier `up` s'est arrêté dès `az group create` sur `AADSTS50076` : la stratégie du tenant impose la MFA pour toute écriture. Lire ne la demande pas, donc `check` ne la détecte pas. Aucune ressource n'a été créée. Solution : `az logout`, puis `az login` avec le second facteur.
- **Fournisseurs de ressources non enregistrés** sur l'abonnement neuf : la liste des quotas revenait vide et les tailles de machines manquaient. Solution : `az provider register` pour Compute, ContainerService, Network et Storage (gratuit, fait une fois). `check` le vérifie désormais.
- **Région refusée.** `francecentral`, la valeur prévue, n'est pas autorisée par la stratégie de l'abonnement. Autorisées au 06/12/2026 : `belgiumcentral`, `germanywestcentral`, `spaincentral`, `italynorth`, `norwayeast`. Valeur par défaut : `spaincentral`.
- **Taille de machine refusée.** `Standard_B2ms` n'est proposée dans aucune région autorisée. `Standard_B2s_v2` l'est en Belgique et en Espagne, hors certaines zones.
- **Lecture des quotas fausse.** Au format `tsv`, une liste donne une valeur par ligne et le script ne lisait que la première. Solution : assembler les deux valeurs avec `join` dans la requête.
- **Certificat.** `sslip.io` n'est pas dans la Public Suffix List : la limite de Let's Encrypt par domaine enregistré serait partagée avec tous ses utilisateurs, et cert-manager est écarté ([ADR 0008](../../02-architecture/adr/0008-infrastructure-images-officielles.md)). Solution : certificat mkcert, décidée à la conception du script.

## 7. Limites de l'expérimentation

- **Un seul cycle complet**, le 06/12/2026 : la variabilité des durées et du coût n'est pas connue.
- **Ni l'HPA ni la suppression d'un pod sous charge n'ont été rejoués sur AKS**, et aucun test de charge n'y a été lancé. Ces preuves viennent du [protocole 5](../05-charge-disponibilite/protocole.md), sur k3d.
- **PostgreSQL, RabbitMQ et Keycloak tournent dans le cluster** : ce ne sont pas des services managés d'Azure. Seul l'environnement Kubernetes est managé (plan de contrôle, nœuds fournis par Azure, load balancer, disques).
- **Le certificat mkcert n'est reconnu que par le poste de l'opérateur.** Le site n'est pas utilisable tel quel par un tiers.
- **Accès limité à l'IP de l'opérateur** : les runners de GitHub ne joignent pas ce cluster, et le déploiement reste lancé depuis un poste (L12).
- **Cluster éphémère** : les données disparaissent avec `down`. Les mots de passe sont ceux de `deploy/local/.env`, donc les mêmes qu'en local.
- **Coût** : relevé sur l'abonnement entier et rapporté à une durée approximative ; le taux horaire est un ordre de grandeur. Une démo plus longue ou des disques conservés changeraient le total.
- **Un seul fournisseur essayé** : la portabilité vers un autre Kubernetes managé n'est pas mesurée.
- **L'accord de l'intervenant sur le critère 5 n'est pas obtenu.**

## 8. Décision

**Adoptée.** La réponse est oui aux deux parties de la question : le chart et les images se sont déployés sans modification sur AKS (25 contrôles et 9 parcours réussis), et le cycle a coûté 0,0816 € sans laisser de ressource du projet. **k3d reste l'environnement de référence** du POC et de la démo ; un **AKS éphémère** est l'environnement managé, créé à la demande ([ADR 0009](../../02-architecture/adr/0009-aks-ephemere.md)).

Conditions : toujours terminer par `down` puis `status` ; prévoir une dizaine de minutes pour `up` et une dizaine pour `down` (549 s et 503 s mesurés), donc ne pas compter le créer pendant la soutenance ; rejouer le protocole 5 sur AKS avant d'affirmer quoi que ce soit sur la montée en charge dans cet environnement.
