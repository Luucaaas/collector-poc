#!/usr/bin/env bash
# Ephemeral AKS cluster carrying the whole POC, with the same chart, images and scripts as the
# local k3d cluster. Create it, deploy, look at it, destroy it: nothing stays billed after `down`.
#
# Usage: deploy/azure/azure.sh check | up [--yes] <tag> | status | down [--yes] | plan <tag>
#   check:  prerequisites only, creates nothing (tools, subscription, region allowed by the
#            Azure policy, vCPU quota, operator IP).
#   up:     runs `check`, shows the estimated cost and asks for `yes` (or --yes), then: resource
#            group, AKS (Free tier), separate kubeconfig, Traefik (official chart), mkcert
#            certificate for the sslip.io domain of the load balancer, deploy/local/deploy.sh
#            all <tag>, smoke.sh. Each step is timed; summary in deploy/azure/resultats/<date>/.
#   status: what exists, since when, estimated cost so far.
#   down:   deletes the resource group (and with it the MC_ node group), then checks that
#            neither exists any more. Exits with an error otherwise.
#   plan:   prints the az, helm and kubectl commands `up` would run. Runs nothing, needs no `az`.
#
# Variables (defaults in parentheses): AZ_LOCATION (spaincentral), RG (rg-collector-poc),
# CLUSTER (aks-collector), NODE_COUNT (2), NODE_VM_SIZE (Standard_B2s_v2), K8S_VERSION (1.35, minor
# alias: AKS picks the latest GA patch), ALLOW_CIDR (operator public IP /32; 0.0.0.0/0 opens
# everything and prints a warning), ALLOW_ANY_SUBSCRIPTION=1 (skips the "Azure for Students" check).
set -euo pipefail

# --- Pinned versions ----------------------------------------------------------------------
# Official Traefik chart (traefik.github.io/charts), published 2026-11-17, Traefik v3.7.19.
TRAEFIK_CHART_VERSION="42.4.1"
TRAEFIK_CHART_REPO="https://traefik.github.io/charts"

AZ_LOCATION="${AZ_LOCATION:-spaincentral}"
RG="${RG:-rg-collector-poc}"
CLUSTER="${CLUSTER:-aks-collector}"
NODE_COUNT="${NODE_COUNT:-2}"
NODE_VM_SIZE="${NODE_VM_SIZE:-Standard_B2s_v2}"
# AKS GA 2026-03, end of life 2027-03 (Microsoft Learn "supported Kubernetes versions"), same minor as the local k3s.
K8S_VERSION="${K8S_VERSION:-1.35}"
EXPECTED_SUBSCRIPTION="Azure for Students"
# ESTIMATE, euros per hour. Measured once (2026-12-06, Cost Management): 0.0816 EUR for a cluster that
# existed about 30 minutes, i.e. about 0.16 EUR per hour. Rounded up to keep a margin.
COST_EUR_PER_HOUR="0.20"

CTX="aks-collector"          # kubeconfig context name (fixed: it is passed to deploy.sh)
NODE_RG="MC_${RG}_${CLUSTER}_${AZ_LOCATION}"   # default name of the node group created by AKS

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "${HERE}/../.." && pwd)"
cd "$REPO"   # every printed path is relative to the repository
KUBECONFIG_REL="deploy/azure/.kubeconfig"   # ignored by Git, never ~/.kube/config
TRAEFIK_VALUES_REL="deploy/azure/traefik-values.yaml"

PLAN=0
EPOCH_NOW="$(date +%s)"
ASSUME_YES=0
TIMINGS=""   # lines "name|seconds"
CIDR=""

ARMED=0        # 1 once `up` may have created billable resources
CREATED_AT=""
CERTDIR=""     # temporary directory holding the certificate (removed on exit)

on_exit() {
  local rc=$?
  [[ -z "$CERTDIR" ]] || rm -rf "$CERTDIR"
  if (( ARMED && rc != 0 )); then
    echo "FAIL up stopped (created ${CREATED_AT}). Resources may exist and be billed: run deploy/azure/azure.sh down" >&2
  fi
}
trap on_exit EXIT
trap 'exit 130' INT TERM   # so that on_exit also runs on Ctrl-C

step() { printf '\n=== %s ===\n' "$*"; }
ok() { printf 'OK   %s\n' "$*"; }
fail() { printf 'FAIL %s\n' "$*" >&2; exit 1; }

# Runs a command, or only prints it in plan mode.
x() {
  if (( PLAN )); then
    printf '+'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

# Runs a command and records its duration. $1 label, the rest: the command.
timed() {
  local label="$1" start end
  shift
  start=$(date +%s)
  x "$@"
  end=$(date +%s)
  TIMINGS="${TIMINGS}${label}|$((end - start))"$'\n'
}

# Reruns a command until it succeeds. $1 attempts, $2 pause, the rest: the command.
retry() {
  local tries="$1" pause="$2"
  shift 2
  for _ in $(seq 1 "$tries"); do
    "$@" && return 0
    sleep "$pause"
  done
  echo "Failed after ${tries} attempts: $*" >&2
  return 1
}

# Names end up in az commands (and `down` deletes a group): accept only plain Azure names.
validate_names() {
  [[ "$RG" =~ ^[A-Za-z0-9._()-]{1,90}$ && "$RG" != *. ]] \
    || fail "invalid RG '${RG}': 1 to 90 characters among letters, digits, . _ ( ) -, not ending with a dot."
  [[ "$CLUSTER" =~ ^[A-Za-z0-9-]{1,63}$ ]] || fail "invalid CLUSTER '${CLUSTER}'."
}

# Presence of a resource group: 0 present, 1 absent. An az error (signed out, network) stops the script.
group_exists() {
  local out
  out=$(az group exists --name "$1") || fail "az group exists failed for ${1}: is az signed in ('az login')? Nothing is assumed."
  case "$out" in
    true) return 0 ;;
    false) return 1 ;;
    *) fail "unexpected answer from az group exists for ${1}: '${out}'." ;;
  esac
}

# Stops unless the group carries the tag project=collector-poc: a group of another project is never used or deleted.
require_project_tag() {
  local tag
  tag=$(az group show --name "$1" --query tags.project -o tsv) || fail "cannot read the tags of ${1}."
  [[ "$tag" == "collector-poc" ]] || fail "resource group ${1} exists without the tag project=collector-poc: refusing to use or delete it."
}

use_kubeconfig() { export KUBECONFIG="${REPO}/${KUBECONFIG_REL}"; }

# --- check ----------------------------------------------------------------------------------

check_tools() {
  local missing=0
  for tool in az kubectl helm mkcert curl openssl; do
    command -v "$tool" >/dev/null || { echo "Missing tool: ${tool}" >&2; missing=1; }
  done
  if ! command -v az >/dev/null; then
    echo "Install the Azure CLI with 'brew install azure-cli', then sign in with 'az login'." >&2
  fi
  (( missing == 0 )) || exit 1
  ok "tools present (az, kubectl, helm, mkcert, curl, openssl)"
  [[ -f "$(mkcert -CAROOT)/rootCA.pem" ]] || fail "mkcert CA missing: run 'mkcert -install' once (outside this script)."
  ok "mkcert CA present (mkcert -install is NOT run by this script)"
}

check_subscription() {
  local name
  name=$(az account show --query name -o tsv 2>/dev/null) \
    || fail "az is not signed in: run 'az login'."
  if [[ "$name" != "$EXPECTED_SUBSCRIPTION" && "${ALLOW_ANY_SUBSCRIPTION:-0}" != "1" ]]; then
    fail "the active subscription is not '${EXPECTED_SUBSCRIPTION}'. Select it with 'az account set', or set ALLOW_ANY_SUBSCRIPTION=1 knowingly."
  fi
  ok "active subscription: ${name}"
  # A new subscription has its resource providers unregistered: quotas then come back empty.
  local p state
  for p in Microsoft.Compute Microsoft.ContainerService Microsoft.Network Microsoft.Storage; do
    state=$(az provider show -n "$p" --query registrationState -o tsv 2>/dev/null) || fail "az provider show ${p} failed."
    [[ "$state" == Registered ]] \
      || fail "resource provider ${p} is '${state}': run 'az provider register --namespace ${p}' once (free, creates nothing)."
  done
  ok "resource providers registered (Compute, ContainerService, Network, Storage)"
}

# The Azure policy "Allowed resource deployment regions" lists the permitted regions.
check_region() {
  local allowed
  allowed=$(az policy assignment list --query "[].parameters.listOfAllowedLocations.value[]" -o tsv) || allowed=""
  if [[ -z "$allowed" ]]; then
    [[ "${ALLOW_UNVERIFIED_REGION:-0}" == "1" ]] \
      || fail "the list of allowed regions is unreadable or empty: region ${AZ_LOCATION} cannot be checked. Set ALLOW_UNVERIFIED_REGION=1 to go on knowingly."
    echo "WARN allowed regions unreadable or empty: region ${AZ_LOCATION} not verified (ALLOW_UNVERIFIED_REGION=1)." >&2
    return 0
  fi
  if ! grep -qx "$AZ_LOCATION" <<< "$allowed"; then
    echo "Allowed regions: $(tr '\n' ' ' <<< "$allowed")" >&2
    fail "region '${AZ_LOCATION}' is not allowed by the subscription policy: set AZ_LOCATION to one of the regions above."
  fi
  ok "region ${AZ_LOCATION} allowed by the subscription policy"
}

# vCPUs needed (NODE_COUNT x vCPUs of the size) against the quota of the VM family and the regional total.
check_quota() {
  local family vcpus need cur lim
  family=$(az vm list-skus -l "$AZ_LOCATION" --size "$NODE_VM_SIZE" --resource-type virtualMachines \
    --query "[0].family" -o tsv) || fail "az vm list-skus failed (family of ${NODE_VM_SIZE})."
  vcpus=$(az vm list-skus -l "$AZ_LOCATION" --size "$NODE_VM_SIZE" --resource-type virtualMachines \
    --query "[0].capabilities[?name=='vCPUs'].value | [0]" -o tsv) || fail "az vm list-skus failed (vCPUs of ${NODE_VM_SIZE})."
  [[ -n "$family" && -n "$vcpus" ]] || fail "size ${NODE_VM_SIZE} not found in ${AZ_LOCATION}."
  need=$((NODE_COUNT * vcpus))
  for quota in "$family" cores; do
    read -r cur lim < <(az vm list-usage -l "$AZ_LOCATION" \
      --query "[?name.value=='${quota}'] | [0].join(' ', [currentValue, limit])" -o tsv)
    [[ -n "${lim:-}" ]] || fail "quota '${quota}' not found in ${AZ_LOCATION}."
    # Quotas are returned as integers (possibly with a trailing ".0").
    cur=${cur%.*}
    lim=${lim%.*}
    if (( lim - cur < need )); then
      fail "quota '${quota}' in ${AZ_LOCATION}: ${cur}/${lim} used, ${need} vCPU needed. Ask for an increase or pick another size or region."
    fi
    ok "quota ${quota}: ${cur}/${lim} used, ${need} vCPU needed"
  done
}

# Operator's public IP (/32), or ALLOW_CIDR.
resolve_cidr() {
  if [[ -n "${ALLOW_CIDR:-}" ]]; then
    CIDR="$ALLOW_CIDR"
  elif (( PLAN )); then
    CIDR="<operator-public-ip>/32"
  else
    local ip
    ip=$(curl -fsS --max-time 10 https://api.ipify.org) || fail "cannot detect the public IP: set ALLOW_CIDR=<ip>/32."
    [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || fail "unexpected answer when detecting the public IP: set ALLOW_CIDR=<ip>/32."
    CIDR="${ip}/32"
  fi
  if (( ! PLAN )) || [[ -n "${ALLOW_CIDR:-}" ]]; then
    local octet='(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])'
    [[ "$CIDR" =~ ^${octet}(\.${octet}){3}/(3[0-2]|[12]?[0-9])$ ]] \
      || fail "invalid CIDR (IPv4 a.b.c.d/n, prefix 0 to 32 required): set ALLOW_CIDR=<ip>/32."
  fi
  if [[ "$CIDR" == "0.0.0.0/0" ]]; then
    echo "WARN ALLOW_CIDR=0.0.0.0/0: the API server and the application are open to the whole Internet." >&2
  fi
  (( PLAN )) || ok "access restricted to ${CIDR}"
}

check_ssh_option() {
  if grep -q -- '--ssh-access' < <(az aks create --help 2>/dev/null); then
    SSH_ARGS=(--ssh-access disabled --no-ssh-key)
    ok "az supports --ssh-access: SSH to the nodes disabled"
  else
    SSH_ARGS=(--generate-ssh-keys)
    echo "WARN this az version has no --ssh-access: SSH stays enabled (upgrade with 'brew upgrade azure-cli')." >&2
  fi
}

check() {
  step "Prerequisites"
  check_tools
  check_subscription
  check_region
  check_quota
  resolve_cidr
  check_ssh_option
  echo "READY: prerequisites met."
}

# --- up -------------------------------------------------------------------------------------

confirm() {
  echo
  echo "About to create in Azure: resource group ${RG}, AKS ${CLUSTER} (Free tier), region ${AZ_LOCATION},"
  echo "${NODE_COUNT} nodes ${NODE_VM_SIZE}, Kubernetes ${K8S_VERSION}."
  echo "Estimated cost: ~${COST_EUR_PER_HOUR} EUR per hour (ESTIMATION: nodes, disks, load balancer). Remove everything with: deploy/azure/azure.sh down"
  (( ASSUME_YES )) && return 0
  local answer
  read -r -p "Type 'yes' to continue: " answer
  [[ "$answer" == "yes" ]] || fail "cancelled, nothing created."
}

create_cluster() {
  step "Resource group ${RG} and AKS cluster ${CLUSTER}"
  x az group create --name "$RG" --location "$AZ_LOCATION" \
    --tags project=collector-poc ephemeral=true "created_epoch=${EPOCH_NOW}" --only-show-errors -o none
  # No add-on (Container Insights, Azure Policy): they cost money and the POC has its own Prometheus.
  timed "AKS creation" az aks create --resource-group "$RG" --name "$CLUSTER" --location "$AZ_LOCATION" \
    --tier free --kubernetes-version "$K8S_VERSION" \
    --node-count "$NODE_COUNT" --node-vm-size "$NODE_VM_SIZE" --nodepool-name nodepool1 \
    --api-server-authorized-ip-ranges "$CIDR" "${SSH_ARGS[@]}" \
    --tags project=collector-poc ephemeral=true --only-show-errors -o none
  # Separate kubeconfig: ~/.kube/config is never touched.
  (umask 077; x az aks get-credentials --resource-group "$RG" --name "$CLUSTER" \
    --file "$KUBECONFIG_REL" --context "$CTX" --overwrite-existing --only-show-errors)
  use_kubeconfig
  x kubectl --context "$CTX" wait --for=condition=Ready nodes --all --timeout=300s
  x kubectl --context "$CTX" apply -f deploy/k8s/namespace.yaml
}

# Traefik by its official chart (k3s brings it by itself locally; the CRDs come with the chart).
install_traefik() {
  step "Traefik ${TRAEFIK_CHART_VERSION} (official chart), restricted load balancer"
  timed "Traefik and public IP" helm upgrade --install traefik traefik --repo "$TRAEFIK_CHART_REPO" \
    --version "$TRAEFIK_CHART_VERSION" --kube-context "$CTX" --namespace kube-system \
    -f "$TRAEFIK_VALUES_REL" \
    --set-json "service.spec.loadBalancerSourceRanges=[\"${CIDR}\"]" --wait --timeout 10m
  if (( PLAN )); then
    DOMAIN='<lb-public-ip-with-dashes>.sslip.io'
    echo "+ # DOMAIN = IP of 'kubectl -n kube-system get svc traefik' with dots replaced by dashes, then .sslip.io"
    return 0
  fi
  local ip
  # helm --wait already waits for the address; the retry only covers a slow status update.
  retry 60 5 bash -c "kubectl --context ${CTX} -n kube-system get svc traefik -o jsonpath='{.status.loadBalancer.ingress[0].ip}' | grep -q ."
  ip=$(kubectl --context "$CTX" -n kube-system get svc traefik -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
  [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || fail "the load balancer has no public IP."
  DOMAIN="${ip//./-}.sslip.io"
  ok "domain: ${DOMAIN}"
}

# mkcert certificate for *.${DOMAIN}, loaded as the Secret read by the TLSStore. Files are deleted on exit.
install_certificate() {
  step "mkcert certificate for ${DOMAIN}"
  if (( PLAN )); then
    echo "+ (umask 077; mkcert -cert-file <tmp>/tls.crt -key-file <tmp>/tls.key '*.${DOMAIN}' '${DOMAIN}')   # temp dir, removed on exit"
    echo "+ kubectl --context ${CTX} -n kube-system create secret tls mkcert-wildcard --cert <tmp>/tls.crt --key <tmp>/tls.key --dry-run=client -o yaml | kubectl apply --server-side -f -"
    TIMINGS="${TIMINGS}certificate|0"$'\n'
    return 0
  fi
  local start end
  start=$(date +%s)
  CERTDIR=$(umask 077; mktemp -d)
  # umask 077 for the whole generation: the private key is never readable by others.
  (
    umask 077
    cd "$CERTDIR"
    mkcert -cert-file tls.crt -key-file tls.key "*.${DOMAIN}" "$DOMAIN"
    kubectl --context "$CTX" -n kube-system create secret tls mkcert-wildcard \
      --cert tls.crt --key tls.key --dry-run=client -o yaml \
      | kubectl --context "$CTX" apply --server-side -f - >/dev/null
  )
  rm -rf "$CERTDIR"
  CERTDIR=""
  end=$(date +%s)
  TIMINGS="${TIMINGS}certificate|$((end - start))"$'\n'
}

# Same scripts as the local cluster, with the cluster-specific variables. Passwords: deploy/local/.env (never printed).
deploy_poc() {
  step "Deployment of the POC (deploy.sh all ${TAG})"
  timed "deploy.sh all" env "KUBE_CONTEXT=${CTX}" "DOMAIN=${DOMAIN}" "STORAGE_CLASS=managed-csi" \
    deploy/local/deploy.sh all "$TAG"
  step "Smoke test"
  timed "smoke.sh" env "KUBE_CONTEXT=${CTX}" "DOMAIN=${DOMAIN}" "STORAGE_CLASS=managed-csi" \
    deploy/local/smoke.sh
}

write_summary() {
  local day dir az_version aks_version total=0 name secs
  day=$(date +%Y-%m-%d)
  dir="deploy/azure/resultats/${day}"
  mkdir -p "$dir"
  az_version=$(az version --query '"azure-cli"' -o tsv 2>/dev/null || echo unknown)
  aks_version=$(az aks show --resource-group "$RG" --name "$CLUSTER" --query currentKubernetesVersion -o tsv 2>/dev/null || echo unknown)
  {
    echo "# Run of azure.sh up ${day}"
    echo
    echo "No secret, no subscription identifier, no IP in this file."
    echo
    echo "| Item | Value |"
    echo "| --- | --- |"
    echo "| Azure CLI | ${az_version} |"
    echo "| AKS Kubernetes (requested ${K8S_VERSION}) | ${aks_version} |"
    echo "| Traefik chart | ${TRAEFIK_CHART_VERSION} |"
    echo "| Image tag | ${TAG} |"
    echo "| Region | ${AZ_LOCATION} |"
    echo "| Nodes | ${NODE_COUNT} x ${NODE_VM_SIZE} (Free tier) |"
    echo
    echo "| Step | Duration (s) |"
    echo "| --- | ---: |"
    while IFS='|' read -r name secs; do
      [[ -n "$name" ]] || continue
      echo "| ${name} | ${secs} |"
      total=$((total + secs))
    done <<< "$TIMINGS"
    echo "| **Total** | **${total}** |"
  } > "${dir}/resume.md"
  ok "summary written to ${dir}/resume.md"
}

up() {
  [[ -n "${TAG:-}" ]] || { echo "Usage: $0 up [--yes] <tag>" >&2; exit 2; }
  check
  # An existing group is reused only if it already belongs to this project.
  if group_exists "$RG"; then require_project_tag "$RG"; fi
  confirm
  CREATED_AT=$(date '+%d/%m/%Y %H:%M')
  ARMED=1   # from here on, a failure may leave billed resources
  create_cluster
  install_traefik
  install_certificate
  deploy_poc
  write_summary
  step "Done"
  echo "READY: https://app.${DOMAIN} (the site is trusted only by this Mac, which holds the mkcert CA)."
  ARMED=0
  echo "Created on ${CREATED_AT}. Estimated cost: ~${COST_EUR_PER_HOUR} EUR per hour while it exists."
  echo "Remove everything with: deploy/azure/azure.sh down"
}

# --- plan -----------------------------------------------------------------------------------

plan() {
  [[ -n "${TAG:-}" ]] || { echo "Usage: $0 plan <tag>" >&2; exit 2; }
  PLAN=1
  SSH_ARGS=(--ssh-access disabled --no-ssh-key)
  resolve_cidr
  echo "# Plan of 'up ${TAG}': region ${AZ_LOCATION}, ${NODE_COUNT} x ${NODE_VM_SIZE}, Kubernetes ${K8S_VERSION}, allowed range ${CIDR}."
  echo "# Nothing is executed. 'check' also reads: az account show, az policy assignment list, az vm list-skus, az vm list-usage."
  create_cluster
  install_traefik
  install_certificate
  deploy_poc
  echo "# Then: summary in deploy/azure/resultats/<date>/resume.md. Removal: deploy/azure/azure.sh down"
}

# --- status ---------------------------------------------------------------------------------

status() {
  command -v az >/dev/null || fail "az missing: 'brew install azure-cli' then 'az login'."
  step "Resource groups"
  local exists node_rg created now hours
  if group_exists "$RG"; then exists=true; else exists=false; fi
  node_rg=$(az group list --query "[?starts_with(name, 'MC_${RG}_')].name" -o tsv) || fail "cannot list the resource groups."
  if [[ "$exists" != "true" && -z "$node_rg" ]]; then
    echo "Nothing exists (${RG} and MC_${RG}_*): nothing billed."
    return 0
  fi
  [[ "$exists" == "true" ]] && echo "${RG}: exists"
  [[ -n "$node_rg" ]] && echo "Node group: ${node_rg}"
  if [[ "$exists" == "true" ]]; then
    created=$(az group show --name "$RG" --query tags.created_epoch -o tsv 2>/dev/null || true)
    if [[ "$created" =~ ^[0-9]+$ ]]; then
      now=$(date +%s)
      hours=$(awk -v s="$((now - created))" -v c="$COST_EUR_PER_HOUR" 'BEGIN { printf "%.1f h, ~%.2f EUR (estimation)", s / 3600, s / 3600 * c }')
      echo "Existing for ${hours}"
    fi
    step "Resources"
    az resource list --resource-group "$RG" --query "[].{name:name,type:type}" -o table
  fi
  echo
  echo "Everything that exists is billed. Remove it with: deploy/azure/azure.sh down"
}

# --- down -----------------------------------------------------------------------------------

down() {
  command -v az >/dev/null || fail "az missing: 'brew install azure-cli' then 'az login'."
  # Before any question or deletion: the group must be ours.
  if group_exists "$RG"; then require_project_tag "$RG"; fi
  if (( ! ASSUME_YES )); then
    local answer
    read -r -p "Delete resource group ${RG} and ${NODE_RG} (everything inside)? Type 'yes': " answer
    [[ "$answer" == "yes" ]] || fail "cancelled."
  fi
  step "Deleting ${RG}"
  local node_rg
  node_rg=$(az aks show --resource-group "$RG" --name "$CLUSTER" --query nodeResourceGroup -o tsv 2>/dev/null || true)
  node_rg="${node_rg:-$NODE_RG}"
  if group_exists "$RG"; then az group delete --name "$RG" --yes; fi
  rm -f "${REPO}/${KUBECONFIG_REL}"
  step "Verification"
  local left=0 name leftovers
  for name in "$RG" "$node_rg"; do
    if group_exists "$name"; then
      echo "FAIL ${name} still exists" >&2
      left=1
    else
      ok "${name} does not exist"
    fi
  done
  # Any other node group of the cluster (renamed or recreated): same prefix.
  leftovers=$(az group list --query "[?starts_with(name, 'MC_${RG}_')].name" -o tsv) || fail "cannot list the resource groups: cannot confirm that nothing is left."
  for name in $leftovers; do
    echo "FAIL leftover group ${name}" >&2
    left=1
  done
  (( left == 0 )) || fail "resources are left: look in the Azure portal, they are still billed."
  echo "READY: nothing left, nothing billed."
}

# --- entry point ----------------------------------------------------------------------------

cmd="${1:-}"
shift || true
validate_names
TAG=""
for arg in "$@"; do
  case "$arg" in
    --yes) ASSUME_YES=1 ;;
    *) TAG="$arg" ;;
  esac
done

case "$cmd" in
  check) check; echo "Nothing created." ;;
  up) up ;;
  status) use_kubeconfig; status ;;
  down) down ;;
  plan) plan ;;
  *) echo "Usage: $0 check | up [--yes] <tag> | status | down [--yes] | plan <tag>" >&2; exit 2 ;;
esac
