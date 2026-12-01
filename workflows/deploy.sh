#!/usr/bin/env bash
# Deploy workflow JSON files to the n8n server.
#
#   ./deploy.sh WF8_invoice_document_to_drive.json WF13_app_webhook.json
#   ./deploy.sh --publish ERPwf16Something1 WF16_something.json   # also publish a new workflow
#
# Why: `n8n import:workflow` unpublishes every workflow it imports (n8n 2.x). This script remembers
# which workflows were active, imports, republishes exactly those (plus any --publish ids),
# restarts n8n and prints the active list so a silently-off workflow is visible right away.
#
# Server: N8N_SSH (default ubuntu@16.16.176.66), compose project in /opt/n8n.
set -euo pipefail
cd "$(dirname "$0")"

SSH_TARGET="${N8N_SSH:-ubuntu@16.16.176.66}"
EXTRA=()
FILES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --publish) EXTRA+=("$2"); shift 2 ;;
    *) FILES+=("$1"); shift ;;
  esac
done
[ ${#FILES[@]} -gt 0 ] || { echo "usage: $0 [--publish ID]... WF*.json..."; exit 1; }

# the ids being imported, read from the files themselves
IDS=$(python -c "import json,sys; print(' '.join(json.load(open(f,encoding='utf-8'))['id'] for f in sys.argv[1:]))" "${FILES[@]}")

ssh "$SSH_TARGET" 'rm -rf /tmp/wf_deploy && mkdir /tmp/wf_deploy'
scp -q "${FILES[@]}" "$SSH_TARGET:/tmp/wf_deploy/"

ssh "$SSH_TARGET" "IDS='$IDS' EXTRA='${EXTRA[*]:-}' bash -s" <<'REMOTE'
set -euo pipefail
cd /opt/n8n
dc() { sudo docker compose "$@" </dev/null; }   # exec reads stdin - it would swallow the rest of this script
ACTIVE=$(dc exec -T n8n n8n list:workflow --active=true | cut -d'|' -f1)
# republish what was active among the imported ones, plus explicit --publish ids
REPUBLISH=""
for id in $IDS; do echo "$ACTIVE" | grep -qx "$id" && REPUBLISH="$REPUBLISH $id"; done
REPUBLISH="$REPUBLISH $EXTRA"
dc exec -T n8n rm -rf /tmp/wf_deploy
dc cp /tmp/wf_deploy n8n:/tmp/wf_deploy >/dev/null 2>&1
dc exec -T n8n n8n import:workflow --separate --input=/tmp/wf_deploy | tail -1
for id in $REPUBLISH; do
  dc exec -T n8n n8n publish:workflow --id="$id" >/dev/null && echo "published $id"
done
dc restart n8n >/dev/null 2>&1
for i in $(seq 1 30); do dc exec -T n8n n8n list:workflow --active=true >/dev/null 2>&1 && break; sleep 2; done
echo "--- active workflows:"
dc exec -T n8n n8n list:workflow --active=true
REMOTE
