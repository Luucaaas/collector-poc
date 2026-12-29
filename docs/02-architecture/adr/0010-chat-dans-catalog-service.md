---
statut: acceptée
date: 2026-12-29
décideurs: Lucas (Lead Developer)
---

# 0010 — Chat acheteur-vendeur : un module de catalog-service, par interrogation périodique

Cet ADR met à jour l'[ADR 0007](0007-simplification-perimetre-poc.md) sur un point : le chat (EF-21), retiré du POC, y entre dans une version minimale. La modération par l'administrateur (EF-22) reste dans la cible.

## Contexte et problème

EF-21 demande un chat à propos d'un article, avec le même blocage des emails et des téléphones que pour les articles. L'[architecture cible](../architecture-cible.md) prévoit un service `chat` en temps réel. Où placer ce chat dans le POC, et comment livrer les messages ?

## Facteurs de décision

- Le chat a besoin de l'article, de son vendeur et du moteur de contrôle RM-02 : les trois sont dans `catalog-service`.
- Aucun appel HTTP entre services (ADR 0001).
- Le POC tourne à plusieurs réplicas : la livraison ne doit pas dépendre du pod qui reçoit la requête.
- Le moins de composants nouveaux à exploiter et à défendre.

## Options étudiées

1. **Module dans `catalog-service`, interrogation périodique** par le front.
2. **Service `chat` dédié**, interrogation périodique.
3. **Service `chat` dédié avec WebSocket** et Redis (cible).

## Décision

**Option 1.** Deux tables dans `catalog_db`, des routes `/conversations`, et un front qui interroge l'API tant que l'onglet est visible, comme pour les notifications.

### Conséquences

- ✅ Le moteur RM-02 est réutilisé tel quel, sans copie ni appel réseau.
- ✅ Aucun composant, base, image ou secret de plus. Les messages sont dans PostgreSQL : n'importe quel réplica peut répondre.
- ❌ Le découpage est moins pur : `catalog-service` porte aussi la conversation. Le module garde ses propres tables et routes, ce qui prépare son extraction.
- ❌ Un message apparaît après quelques secondes, pas instantanément, et l'interrogation ajoute des requêtes de lecture.
- ❌ Ni modération, ni signalement, ni indicateur de message non lu, ni notification d'un nouveau message.

### Confirmation

Les critères d'acceptation de [US-07](../../03-backlog/user-stories.md) passent en CI.

## Avantages et inconvénients des options

- **Service dédié (option 2)** : bon découpage, mais il faudrait lui transmettre les articles par événements, dupliquer RM-02 et ajouter une base, une image et un déploiement.
- **Service dédié avec WebSocket (option 3)** : vrai temps réel, mais il faut en plus un relais entre réplicas (Redis) et gérer l'authentification et la reprise des connexions longues. C'est la cible, quand le volume ou l'usage le justifie.

> [!TIP]
> **À défendre à l'oral.** Le chat est dans le catalogue parce que tout ce dont il a besoin y est déjà : l'article, le vendeur et le contrôle des coordonnées. Un service séparé aurait coûté une base, une image et une copie des règles pour deux tables. J'accepte quelques secondes de délai. Le jour où il faut du temps réel, j'extrais le module et j'ajoute WebSocket et Redis.
