#!/usr/bin/env bash
# Prueba de humo: con TaskHUD desplegado en Kubernetes, registra un usuario, entra,
# crea un proyecto y lo lee de vuelta. Comprueba app + base de datos + migraciones.
# Uso: k8s/smoke-test.sh   (necesita kubectl apuntando al clúster)
set -euo pipefail

NS=taskhud
PORT=18080
kubectl -n "$NS" port-forward svc/taskhud "$PORT":80 >/tmp/port-forward.log 2>&1 &
PF=$!
trap 'kill $PF 2>/dev/null || true' EXIT

for _ in $(seq 1 30); do
  curl -fs "http://localhost:$PORT/healthz" >/dev/null && break
  sleep 1
done
curl -fs "http://localhost:$PORT/healthz" >/dev/null || { echo "healthz no responde"; cat /tmp/port-forward.log; exit 1; }
echo "OK healthz"

USER_NAME="smoke$(date +%s)"
EMAIL="$USER_NAME@example.com"
PASS="smoke-password-123"
BASE="http://localhost:$PORT/api"

curl -fs -X POST "$BASE/auth/register" -H 'Content-Type: application/json' \
  -d "{\"username\":\"$USER_NAME\",\"email\":\"$EMAIL\",\"password\":\"$PASS\"}" >/dev/null
echo "OK registro"

TOKEN=$(curl -fs -X POST "$BASE/auth/login" -H 'Content-Type: application/json' \
  -d "{\"identifier\":\"$EMAIL\",\"password\":\"$PASS\"}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')
echo "OK login"

curl -fs -X POST "$BASE/projects" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Proyecto de humo"}' >/dev/null
curl -fs "$BASE/projects" -H "Authorization: Bearer $TOKEN" | grep -q "Proyecto de humo"
echo "OK proyecto creado y leido desde la base"
echo "Prueba de humo superada"
