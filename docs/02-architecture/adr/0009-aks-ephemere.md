---
statut: acceptée, sous réserve de la validation de l'intervenant (critère 5)
date: 2026-12-06
décideurs: Lucas (Lead Developer)
---

# 0009 — Environnement managé : un AKS éphémère, k3d reste la référence

Cet ADR met à jour l'[ADR 0006](0006-kubernetes-local-k3d-argocd.md) sur un seul point : le repli prévu si le cluster local ne suffit pas comme « environnement managé ». Le reste de l'ADR 0006 ne change pas.

## Contexte et problème

Le POC tourne sur un cluster k3d local (ADR 0006). Son plan de contrôle est sur le poste : **ce n'est pas un environnement managé au sens strict**, alors que le critère 5 de la grille en demande un. La question posée à l'intervenant n'a pas de réponse. L'ADR 0006 prévoyait un repli sur Oracle OKE Always Free, jamais essayé.

Comment montrer le POC sur un Kubernetes managé, sans coût permanent et sans remplacer l'environnement de démonstration ?

## Facteurs de décision

- Un **environnement managé réel**, essayé et pas seulement prévu.
- **Coût** faible et borné : rien ne doit rester facturé entre deux usages.
- **Même chart, mêmes images, mêmes scripts** que le cluster local (ENF-31).
- La démonstration doit rester possible sans dépendre du réseau de la salle.
- Le moins de composants et d'outils nouveaux à défendre.

## Options étudiées

1. **k3d seul**.
2. **AKS permanent** : un cluster Azure qui tourne en continu.
3. **AKS éphémère** : créé pour une démo ou une preuve, puis détruit.
4. **Oracle OKE Always Free** (jamais testé).

## Décision

**Option 3, en complément de k3d.** k3d reste l'environnement de référence du POC et de la démonstration. Un **AKS éphémère** (niveau Free, 2 nœuds `Standard_B2s_v2`), créé et détruit par `deploy/azure/azure.sh`, est l'environnement managé, à la demande. **Il remplace Oracle OKE comme repli** de l'ADR 0006.

La décision s'appuie sur le [protocole 6](../../04-experimentations/06-aks/protocole.md) : un cycle complet le 06/12/2026, `up` en 549 s d'étapes chronométrées, `smoke.sh` 25 sur 25, Playwright 9 sur 9, `down` en 503 s, **0,0816 €**.

### Conséquences

- ✅ Le POC a été exécuté sur un Kubernetes dont le plan de contrôle est géré par le fournisseur, sans modification du chart ni des images.
- ✅ Coût négligeable pour un usage ponctuel : 0,0816 € pour environ 30 minutes, pris sur le crédit Azure for Students. `down` vérifie qu'aucun groupe du projet ne reste.
- ✅ La démonstration reste locale et utilisable hors ligne.
- ❌ **Une seule exécution.** La montée en charge de l'HPA et la suppression d'un pod sous charge n'ont pas été rejouées sur AKS : ces preuves viennent du [protocole 5](../../04-experimentations/05-charge-disponibilite/protocole.md), sur k3d.
- ❌ PostgreSQL, RabbitMQ et Keycloak restent dans le cluster (ADR 0008) : les données et l'identité ne sont pas des services managés.
- ❌ Le certificat mkcert n'est reconnu que par le poste de l'opérateur, et l'accès est limité à son adresse IP.
- ❌ Créer le cluster prend une dizaine de minutes : il ne se crée pas pendant la soutenance.
- ❌ Dépend d'un abonnement à crédit limité (90 €, jusqu'au 20/11/2027) et de ses restrictions de région et de taille de machine.
- Cette décision **ne choisit pas l'hébergeur de production** : la cible reste un Kubernetes managé chez un hébergeur européen ([architecture cible](../architecture-cible.md)).

### Confirmation

- `deploy/azure/azure.sh check`, puis `up <tag>`, rejouent le protocole 6 ; `down` puis `status` confirment qu'il ne reste rien.
- Le relevé de Cost Management confirme le coût de chaque cycle (délai d'environ 24 h).
- L'accord de l'intervenant sur le critère 5 **reste à obtenir**.

## Avantages et inconvénients des options

### k3d seul

- ✅ Gratuit, hors ligne, déjà démontré (protocoles 4 et 5).
- ❌ Le critère 5 reste exposé : aucun environnement managé essayé.

### AKS permanent

- ✅ Toujours disponible, montrable à tout moment.
- ❌ Coût continu : au taux mesuré d'environ 0,16 € par heure, environ 3,9 € par jour (extrapolation d'une mesure de 30 minutes), soit le crédit de 90 € consommé en environ 23 jours.

### AKS éphémère

- ✅ Environnement managé réel, pour quelques centimes par cycle, même chart et mêmes images.
- ❌ À créer avant usage ; dépend d'Azure et du réseau.
- **Retenu.**

### Oracle OKE Always Free

- ✅ Kubernetes managé gratuit sans limite de durée.
- ❌ **Jamais testé** : ni l'inscription, ni la disponibilité des instances, ni le déploiement du chart. Un repli non essayé ne prouve rien.

> [!TIP]
> **À défendre à l'oral.** La référence reste k3d, gratuit et hors ligne. Pour le critère « environnement managé », j'ai déployé une fois le même chart et les mêmes images sur Azure AKS : 25 contrôles et 9 parcours réussis, puis tout a été supprimé, pour 8 centimes. Je n'y ai pas rejoué la montée en charge : elle est mesurée sur k3d. Les bases, le broker et Keycloak restent dans le cluster, et le certificat n'est reconnu que par mon poste.
