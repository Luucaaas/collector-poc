# Cluster AKS éphémère (`deploy/azure`)

Le même POC (même chart Helm, mêmes images, mêmes scripts `deploy/local/deploy.sh` et `smoke.sh`) sur un cluster **Azure Kubernetes Service** créé pour une démo ou une preuve, puis détruit. Rien ne reste facturé après `down`. Le cluster local k3d reste la référence ; AKS sert à montrer un environnement **managé** (critère 5).

## Prérequis (à faire par le titulaire du compte Azure, une seule fois)

1. `brew install azure-cli`, puis `az login` (abonnement **Azure for Students**).
2. Un budget Azure à 20 € avec alerte (portail Azure, Cost Management).
3. La CA mkcert installée (`mkcert -install`, déjà faite pour le cluster local).
4. `kubectl`, `helm`, `curl`, `openssl` (déjà présents, voir `deploy/local/check-tools.sh`).

## Commandes

| Commande | Effet |
| --- | --- |
| `deploy/azure/azure.sh check` | prérequis, sans rien créer : outils, abonnement, région autorisée par la stratégie Azure, quota de vCPU, IP de l'opérateur |
| `deploy/azure/azure.sh plan <tag>` | affiche les commandes `az`, `helm` et `kubectl` de `up`, sans rien exécuter (n'a pas besoin d'`az`) |
| `deploy/azure/azure.sh up [--yes] <tag>` | `check`, coût estimé et confirmation, puis création, déploiement et contrôles |
| `deploy/azure/azure.sh status` | ce qui existe, depuis combien de temps, coût estimé |
| `deploy/azure/azure.sh down [--yes]` | supprime le groupe de ressources et vérifie qu'il ne reste rien |

`<tag>` est celui des images publiées par la CI (`sha-<7 caractères>`).

## Ce que fait `up`

1. Groupe de ressources `rg-collector-poc` (tags `project=collector-poc`, `ephemeral=true`).
2. AKS au **niveau Free** (plan de contrôle gratuit), 2 nœuds `Standard_B2s_v2` (2 vCPU, 8 Gio ; `Standard_B2ms` n'est proposée à l'abonnement dans aucune région autorisée, constat du 06/12/2026), sans module complémentaire (ni Container Insights ni Azure Policy), accès SSH aux nœuds désactivé (`--ssh-access disabled`, si la version d'`az` le propose), API Kubernetes limitée à l'IP de l'opérateur.
3. Kubeconfig **séparé** `deploy/azure/.kubeconfig` (ignoré par Git, contexte `aks-collector`) : `~/.kube/config` n'est jamais modifié.
4. **Traefik** par son chart Helm officiel, version épinglée (`traefik-values.yaml`) : redirection permanente HTTP vers HTTPS, `TLSStore` `default` sur le Secret `mkcert-wildcard`, un seul réplica, Service `LoadBalancer` limité à l'IP de l'opérateur. Sur k3s, Traefik et ses CRD sont fournis par la distribution ; ici le chart apporte ses CRD (`traefik.io`).
5. Domaine `<IP du load balancer, points remplacés par des tirets>.sslip.io`, calculé une fois l'IP attribuée.
6. Certificat **mkcert** `*.<domaine>` généré sur le Mac (fichiers temporaires en `umask 077`, supprimés à la sortie), chargé comme Secret TLS `mkcert-wildcard`.
7. `KUBE_CONTEXT=aks-collector DOMAIN=<domaine> STORAGE_CLASS=managed-csi deploy/local/deploy.sh all <tag>` puis `smoke.sh` avec les mêmes variables. Les mots de passe sont ceux de `deploy/local/.env` et ne sont jamais affichés.
8. Résumé chronométré, sans secret ni IP, dans `deploy/azure/resultats/<date>/resume.md`.

## Choix à connaître

- **Certificat mkcert, pas Let's Encrypt** : `sslip.io` n'est pas dans la Public Suffix List, donc la limite de Let's Encrypt est partagée avec tous les utilisateurs de sslip.io ; cert-manager est écarté (ADR 0008). Conséquence assumée : seul le Mac qui détient la CA mkcert fait confiance au site.
- **Exposition minimale** : rien n'est ouvert à tout Internet. `ALLOW_CIDR=0.0.0.0/0` le permet, avec un avertissement.
- **Pas de Terraform ni de Bicep** : la CLI `az` en bash, comme les autres scripts.
- **Région** : `AZ_LOCATION` (par défaut `spaincentral` : régions autorisées au 06/12/2026 `belgiumcentral`, `germanywestcentral`, `spaincentral`, `italynorth`, `norwayeast` ; les tailles B v2 ne sont proposées qu'en Belgique et en Espagne, hors certaines zones, et le quota est de 6 vCPU par région). `check` lit la stratégie « Allowed resource deployment regions » et refuse une région non autorisée.
- **Quota** : `check` refuse si les vCPU nécessaires dépassent le quota restant de la famille de la VM ou le total régional.
- **Abonnement** : `up` refuse de créer quoi que ce soit si l'abonnement actif n'est pas « Azure for Students » (sauf `ALLOW_ANY_SUBSCRIPTION=1`).

## Variables

`AZ_LOCATION` (`spaincentral`), `RG` (`rg-collector-poc`), `CLUSTER` (`aks-collector`), `NODE_COUNT` (2), `NODE_VM_SIZE` (`Standard_B2s_v2`), `K8S_VERSION` (`1.35`, alias de version mineure : AKS prend le dernier correctif GA), `ALLOW_CIDR` (CIDR IPv4 strict avec préfixe ; IP publique de l'opérateur en `/32` par défaut), `ALLOW_ANY_SUBSCRIPTION`, `ALLOW_UNVERIFIED_REGION`.

## Garde-fous

- `down` et `up` refusent tout groupe de ressources qui ne porte pas le tag `project=collector-poc` ; le nom du groupe est validé (`^[A-Za-z0-9._()-]{1,90}$`, sans point final ni joker).
- Une erreur d'`az` (non connecté, réseau) est une erreur, jamais « il ne reste rien ».
- Si `up` échoue après la création du groupe, il affiche « Resources may exist and be billed: run deploy/azure/azure.sh down » avec l'heure de création.

## Coûts

Estimation : environ **0,30 € par heure** tant que le cluster existe (2 nœuds, disques, load balancer standard et IP publique ; plan de contrôle gratuit). Constante `COST_EUR_PER_HOUR` dans le script, à vérifier dans Cost Management lors du premier vrai `up` (P14-03). Une démo de 30 minutes coûte donc de l'ordre de 0,15 €. **Toujours terminer par `down`**, puis `status` : « Nothing exists ».

## À confirmer au premier lancement réel (P14-03)

`azure.sh` n'a été vérifié qu'avec un faux `az` (sans réseau). Au premier vrai `check` puis `up`, confirmer :

- **Version de Kubernetes** : `az aks get-versions --location <région>` doit proposer `1.35` (alias de version mineure) ; sinon régler `K8S_VERSION`.
- **Champs de sortie** : `az vm list-skus` (`family`, `capabilities[name=vCPUs]`), `az vm list-usage` (`name.value`, `currentValue`, `limit`, famille `standardBSFamily`) et la stratégie de régions (`az policy assignment list`, paramètre `listOfAllowedLocations`). Si la liste des régions est illisible ou vide, `check` s'arrête, sauf `ALLOW_UNVERIFIED_REGION=1`.
- **`--ssh-access disabled` avec `--no-ssh-key`** : acceptés ensemble par `az aks create` ; sinon `check` retombe sur `--generate-ssh-keys` avec un avertissement.
- **Nom exact de l'abonnement** : `az account show --query name -o tsv` doit valoir « Azure for Students ».

**Constats du premier `check` réel (06/12/2026, azure-cli 2.94.0)** :
- **Fournisseurs de ressources** : sur l'abonnement neuf, ils n'étaient pas enregistrés. `az vm list-usage` renvoyait une liste vide, et les tailles de machines manquaient. Ils ont été enregistrés une fois avec `az provider register` (gratuit). `check` le vérifie désormais.
- **Régions** : les régions autorisées sont `belgiumcentral`, `germanywestcentral`, `spaincentral`, `italynorth` et `norwayeast` (pas `francecentral`).
- **Taille de machine** : `Standard_B2ms` n'est proposée nulle part. `Standard_B2s_v2` l'est en Belgique et en Espagne, hors certaines zones (`NotAvailableForSubscription` de type `Zone`). D'où les nouvelles valeurs par défaut, `spaincentral` et `Standard_B2s_v2`.
- **Quotas** : 6 vCPU par région, 10 pour la famille `standardBsv2Family`.
- **Lecture des quotas** : `az vm list-usage ... -o tsv` sur `[currentValue,limit]` renvoie une valeur par ligne. La requête utilise donc `join(' ', ...)`.
- **Version de Kubernetes** : `az aks get-versions` propose bien 1.35, ainsi que 1.34 à 1.37 (1.36 par défaut).
- **Options** : `--ssh-access` est accepté. Le nom de l'abonnement est bien « Azure for Students ».
- **MFA** : la stratégie du tenant exige la MFA pour toute opération d'écriture (`AADSTS50076` sur `az group create`). Si `up` s'arrête sur cette erreur, relancer `az logout` puis `az login` en validant le second facteur. `check` ne la détecte pas, car il ne fait que lire.
- **Premier cycle complet** (06/12/2026), en `sha-9823eb4` :
  - `up` en 549 s, dont 257 s pour la création d'AKS et 278 s pour `deploy.sh all` ;
  - `smoke.sh` 25/25 ;
  - Playwright 9/9 ;
  - `down` en 503 s ;
  - cluster facturé environ 30 minutes.
- **Network Watcher** : après `down`, il reste le groupe `NetworkWatcherRG` (ressource `NetworkWatcher_spaincentral`). Azure le crée automatiquement avec le premier réseau virtuel de la région. Il est hors projet, sans coût tant qu'il n'est pas utilisé, et `down` n'y touche pas.

## Limites

- Le script n'a pas été exécuté contre Azure (tâche P14-02) : le premier `up` réel est P14-03.
- Les runners de GitHub ne joignent pas ce cluster (API et load balancer limités à l'IP de l'opérateur).
- `deploy.sh` réutilise `deploy/local/.env` : les mots de passe sont ceux du cluster local.
