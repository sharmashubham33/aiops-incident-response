#!/bin/bash
# Fire a mock alert to trigger the full incident response pipeline.
#
# Usage:
#   ./scripts/fire_alert.sh                      # Default: HighCPUUsage
#   ./scripts/fire_alert.sh crashloop             # PodCrashLooping
#   ./scripts/fire_alert.sh db                    # DatabaseConnectionExhausted
#   ./scripts/fire_alert.sh mock_alerts/custom.json  # Custom alert file

set -euo pipefail

AIOPS_URL="${AIOPS_URL:-http://localhost:8000}"
ALERT_TYPE="${1:-cpu}"

case "$ALERT_TYPE" in
    cpu|high-cpu)
        ALERT_FILE="mock_alerts/sample_alerts.json"
        ;;
    crash|crashloop)
        ALERT_FILE="mock_alerts/crashloop_alert.json"
        ;;
    db|database)
        ALERT_FILE="mock_alerts/db_connection_alert.json"
        ;;
    *.json)
        ALERT_FILE="$ALERT_TYPE"
        ;;
    *)
        echo "Unknown alert type: $ALERT_TYPE"
        echo "Usage: $0 [cpu|crashloop|db|<file.json>]"
        exit 1
        ;;
esac

if [ ! -f "$ALERT_FILE" ]; then
    echo "Alert file not found: $ALERT_FILE"
    exit 1
fi

echo "Firing alert from: $ALERT_FILE"
echo "Target: $AIOPS_URL/webhook/alert"
echo ""

curl -s -X POST \
    "$AIOPS_URL/webhook/alert" \
    -H "Content-Type: application/json" \
    -d @"$ALERT_FILE" | python3 -m json.tool

echo ""
echo "Alert fired. Check the terminal running the AIOps app for the incident response."
