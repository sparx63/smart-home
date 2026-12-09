#!/usr/bin/env bash
# Automate Home Assistant onboarding + MQTT broker + verify relay switch.
set -euo pipefail

HA_URL="${HA_URL:-http://127.0.0.1:8123}"
CLIENT_ID="${HA_URL}/"
OWNER_NAME="${HA_OWNER_NAME:-Smart Home}"
OWNER_USER="${HA_OWNER_USER:-admin}"
OWNER_PASS="${HA_OWNER_PASS:-ChangeMeSmartHome1}"
MQTT_BROKER="${MQTT_BROKER:-127.0.0.1}"
MQTT_PORT="${MQTT_PORT:-1883}"
TOKEN_FILE="${TOKEN_FILE:-/home/pi/homeassistant/.ha_access_token}"

log() { printf '[ha_setup] %s\n' "$*"; }

wait_ha() {
  local deadline=$((SECONDS + ${1:-600}))
  while (( SECONDS < deadline )); do
    if curl -sf "$HA_URL/" >/dev/null 2>&1; then
      log "HA UI responding"
      return 0
    fi
    sleep 5
  done
  log "TIMEOUT waiting for HA"
  return 1
}

json_get() {
  python3 - "$1" <<'PY'
import json,sys
path=sys.argv[1].split('.')
data=json.load(sys.stdin)
cur=data
for p in path:
    if p=='':
        continue
    if isinstance(cur, list):
        cur=cur[int(p)]
    else:
        cur=cur[p]
print(cur if not isinstance(cur,(dict,list)) else json.dumps(cur))
PY
}

wait_ha 900

# Check onboarding status
ONBOARD=$(curl -sf "$HA_URL/api/onboarding" || echo '[]')
log "onboarding steps: $ONBOARD"

ACCESS_TOKEN=""
if echo "$ONBOARD" | grep -q '"user"'; then
  log "Creating owner user..."
  AUTH_CODE=$(curl -sf -X POST "$HA_URL/api/onboarding/users" \
    -H 'Content-Type: application/json' \
    -d "{\"client_id\":\"$CLIENT_ID\",\"name\":\"$OWNER_NAME\",\"username\":\"$OWNER_USER\",\"password\":\"$OWNER_PASS\",\"language\":\"en\"}" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["auth_code"])')
  ACCESS_TOKEN=$(curl -sf -X POST "$HA_URL/auth/token" \
    -H 'Content-Type: application/x-www-form-urlencoded' \
    -d "client_id=${CLIENT_ID}&grant_type=authorization_code&code=${AUTH_CODE}" \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
  curl -sf -X POST "$HA_URL/api/onboarding/core_config" \
    -H "Authorization: Bearer $ACCESS_TOKEN" >/dev/null || true
  curl -sf -X POST "$HA_URL/api/onboarding/analytics" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H 'Content-Type: application/json' \
    -d '{}' >/dev/null || true
  curl -sf -X POST "$HA_URL/api/onboarding/integration" \
    -H "Authorization: Bearer $ACCESS_TOKEN" >/dev/null || true
  log "Onboarding complete"
else
  log "Onboarding already done; logging in for token..."
  # Create a temp token via auth login flow if possible; else require existing token file
  if [[ -f "$TOKEN_FILE" ]]; then
    ACCESS_TOKEN=$(cat "$TOKEN_FILE")
  else
    log "Need existing token at $TOKEN_FILE — attempting password login flow"
    # HA login: get flow, submit credentials
    FLOW=$(curl -sf -X POST "$HA_URL/auth/login_flow" \
      -H 'Content-Type: application/json' \
      -d "{\"client_id\":\"$CLIENT_ID\",\"handler\":[\"homeassistant\",null],\"redirect_uri\":\"$CLIENT_ID\"}")
    FLOW_ID=$(echo "$FLOW" | python3 -c 'import json,sys; print(json.load(sys.stdin)["flow_id"])')
    AUTH_CODE=$(curl -sf -X POST "$HA_URL/auth/login_flow/$FLOW_ID" \
      -H 'Content-Type: application/json' \
      -d "{\"username\":\"$OWNER_USER\",\"password\":\"$OWNER_PASS\",\"client_id\":\"$CLIENT_ID\"}" \
      | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("result",""))')
    if [[ -z "$AUTH_CODE" ]]; then
      log "ERROR: cannot obtain token; set HA_OWNER_PASS or place token in $TOKEN_FILE"
      exit 1
    fi
    ACCESS_TOKEN=$(curl -sf -X POST "$HA_URL/auth/token" \
      -H 'Content-Type: application/x-www-form-urlencoded' \
      -d "client_id=${CLIENT_ID}&grant_type=authorization_code&code=${AUTH_CODE}" \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
  fi
fi

umask 077
printf '%s' "$ACCESS_TOKEN" > "$TOKEN_FILE"
log "Access token saved to $TOKEN_FILE"

auth=(-H "Authorization: Bearer $ACCESS_TOKEN" -H 'Content-Type: application/json')

# Skip MQTT if already configured
ENTRIES=$(curl -sf "${auth[@]}" "$HA_URL/api/config/config_entries/entry" || echo '[]')
if echo "$ENTRIES" | python3 -c 'import json,sys; print(any(e.get("domain")=="mqtt" for e in json.load(sys.stdin)))' | grep -q True; then
  log "MQTT integration already present"
else
  log "Starting MQTT config flow..."
  FLOW=$(curl -sf -X POST "$HA_URL/api/config/config_entries/flow" "${auth[@]}" \
    -d '{"handler":"mqtt"}')
  echo "$FLOW" | python3 -m json.tool || true
  FLOW_ID=$(echo "$FLOW" | python3 -c 'import json,sys; print(json.load(sys.stdin)["flow_id"])')
  TYPE=$(echo "$FLOW" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("type",""))')
  if [[ "$TYPE" == "menu" ]]; then
    FLOW=$(curl -sf -X POST "$HA_URL/api/config/config_entries/flow/$FLOW_ID" "${auth[@]}" \
      -d '{"next_step_id":"broker"}')
    FLOW_ID=$(echo "$FLOW" | python3 -c 'import json,sys; print(json.load(sys.stdin)["flow_id"])')
  fi
  RESULT=$(curl -sf -X POST "$HA_URL/api/config/config_entries/flow/$FLOW_ID" "${auth[@]}" \
    -d "{\"broker\":\"$MQTT_BROKER\",\"port\":$MQTT_PORT,\"protocol\":\"3.1.1\",\"other_settings\":{\"set_client_cert\":false,\"set_ca_cert\":\"off\",\"transport\":\"tcp\"}}")
  echo "$RESULT" | python3 -m json.tool || true
  RTYPE=$(echo "$RESULT" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("type",""))')
  if [[ "$RTYPE" != "create_entry" ]]; then
    # Try simpler payload for older HA
    RESULT=$(curl -sf -X POST "$HA_URL/api/config/config_entries/flow/$FLOW_ID" "${auth[@]}" \
      -d "{\"broker\":\"$MQTT_BROKER\",\"port\":$MQTT_PORT}")
    echo "$RESULT" | python3 -m json.tool || true
    RTYPE=$(echo "$RESULT" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("type",""))')
  fi
  if [[ "$RTYPE" != "create_entry" ]]; then
    log "ERROR: MQTT flow did not create entry"
    exit 1
  fi
  log "MQTT integration created"
fi

# Wait for discovery entity
ENTITY=""
for i in $(seq 1 36); do
  STATES=$(curl -sf "${auth[@]}" "$HA_URL/api/states")
  ENTITY=$(echo "$STATES" | python3 -c '
import json,sys
states=json.load(sys.stdin)
for s in states:
    eid=s.get("entity_id","")
    name=(s.get("attributes") or {}).get("friendly_name","")
    if eid.startswith("switch.") and ("relay" in eid.lower() or "relay" in name.lower() or "smarthome" in eid.lower()):
        print(eid); break
' || true)
  if [[ -n "$ENTITY" ]]; then
    log "Found switch entity: $ENTITY"
    break
  fi
  log "Waiting for MQTT discovery entity... ($i)"
  # Nudge discovery by republishing retained config via mosquitto if available
  if command -v mosquitto_pub >/dev/null; then
    mosquitto_pub -h "$MQTT_BROKER" -t smarthome/relay1/set -m OFF || true
  fi
  sleep 5
done

if [[ -z "$ENTITY" ]]; then
  log "Discovery entity missing; injecting YAML mqtt switch and restarting..."
  CONFIG=/home/pi/homeassistant/configuration.yaml
  if [[ -f "$CONFIG" ]] && ! grep -q 'smarthome_relay1' "$CONFIG"; then
    cat >> "$CONFIG" <<'YAML'

# Smart Home relay1 (manual MQTT switch)
mqtt:
  switch:
    - name: "Smart Home Relay 1"
      unique_id: smarthome_relay1
      command_topic: "smarthome/relay1/set"
      state_topic: "smarthome/relay1/state"
      availability_topic: "smarthome/relay1/availability"
      payload_on: "ON"
      payload_off: "OFF"
      payload_available: "online"
      payload_not_available: "offline"
      retain: true
YAML
    curl -sf -X POST "${auth[@]}" "$HA_URL/api/services/homeassistant/restart" -d '{}' || true
    sleep 30
    wait_ha 300
    for i in $(seq 1 24); do
      STATES=$(curl -sf "${auth[@]}" "$HA_URL/api/states")
      ENTITY=$(echo "$STATES" | python3 -c '
import json,sys
states=json.load(sys.stdin)
for s in states:
    eid=s.get("entity_id","")
    if eid.startswith("switch.") and ("relay" in eid.lower() or "smarthome" in eid.lower()):
        print(eid); break
' || true)
      [[ -n "$ENTITY" ]] && break
      sleep 5
    done
  fi
fi

if [[ -z "$ENTITY" ]]; then
  log "ERROR: no relay switch entity found"
  curl -sf "${auth[@]}" "$HA_URL/api/states" | python3 -c 'import json,sys; [print(s["entity_id"]) for s in json.load(sys.stdin) if s["entity_id"].startswith("switch.")]' || true
  exit 1
fi

toggle() {
  local svc=$1
  curl -sf -X POST "${auth[@]}" "$HA_URL/api/services/switch/$svc" \
    -d "{\"entity_id\":\"$ENTITY\"}" >/dev/null
}

log "Toggling $ENTITY ON (expect relay click)..."
toggle turn_on
sleep 1.5
STATE=$(curl -sf "${auth[@]}" "$HA_URL/api/states/$ENTITY" | python3 -c 'import json,sys; print(json.load(sys.stdin)["state"])')
log "HA state after ON: $STATE"
MQTT_STATE=$(timeout 2 mosquitto_sub -h "$MQTT_BROKER" -t smarthome/relay1/state -C 1 2>/dev/null || true)
log "MQTT state after ON: ${MQTT_STATE:-unknown}"

log "Toggling $ENTITY OFF..."
toggle turn_off
sleep 1.5
STATE=$(curl -sf "${auth[@]}" "$HA_URL/api/states/$ENTITY" | python3 -c 'import json,sys; print(json.load(sys.stdin)["state"])')
log "HA state after OFF: $STATE"
MQTT_STATE=$(timeout 2 mosquitto_sub -h "$MQTT_BROKER" -t smarthome/relay1/state -C 1 2>/dev/null || true)
log "MQTT state after OFF: ${MQTT_STATE:-unknown}"

log "COMPLETE entity=$ENTITY ha=$HA_URL user=$OWNER_USER"
