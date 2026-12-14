#!/usr/bin/env bash
set -euo pipefail

RELEASE_NAME="dggdb5hw"
NAMESPACE="dggdb5"
CHART_PATH="./helm/dggdb5hw"

if ! command -v helm >/dev/null 2>&1; then
  echo "HIBA"
  exit 1
fi

echo "Deployment indítása: Release: $RELEASE_NAME, Namespace: $NAMESPACE"
helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" \
  --namespace "$NAMESPACE" \
  --create-namespace

echo ""
echo "Helm release állapota"
helm status "$RELEASE_NAME" -n "$NAMESPACE"

echo ""
echo "Kubernetes állapota"
kubectl get all,hpa -n "$NAMESPACE"
