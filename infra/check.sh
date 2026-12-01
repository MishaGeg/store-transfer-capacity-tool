#!/bin/bash
set -euo pipefail

LIMIT="${DISK_LIMIT:-80}"
USED=$(df --output=pcent / | tail -n 1 | tr -dc '0-9')
URL="${READY_URL:-https://storetransfer.click/ready}"
PING_URL="${PING_URL:?Set PING_URL}"

if ! [ "$USED" -lt "$LIMIT" ]; then
    echo "Disk check failed: used=${USED}%, limit=${LIMIT}%"
    exit 1
fi

curl -fsS -m 10 -o /dev/null "$URL"
echo "Checks passed: disk ${USED}%, site ready"
curl -fsS -m 10 --retry 3 -o /dev/null "$PING_URL"
