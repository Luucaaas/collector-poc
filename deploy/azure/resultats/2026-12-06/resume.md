# Run of azure.sh up 2026-12-06

No secret, no subscription identifier, no IP in this file.

| Item | Value |
| --- | --- |
| Azure CLI | 2.94.0 |
| AKS Kubernetes (requested 1.35) | 1.35.9 |
| Traefik chart | 42.4.1 |
| Image tag | sha-9823eb4 |
| Region | spaincentral |
| Nodes | 2 x Standard_B2s_v2 (Free tier) |

| Step | Duration (s) |
| --- | ---: |
| AKS creation | 257 |
| Traefik and public IP | 12 |
| certificate | 0 |
| deploy.sh all | 278 |
| smoke.sh | 2 |
| **Total** | **549** |
