#!/usr/bin/env bash
# BTE journal: GeoIP updater.
#   1) GeoLite2 City/Country/ASN from the OFFICIAL MaxMind source (geoipupdate, Docker image),
#      only when AccountID + LicenseKey are written to /etc/bte-geoip/maxmind.env.
#      Until then this step is skipped and the in-app mirror updater keeps working as before.
#   2) Extra lists (same sources as the app used before): Tor exit nodes, X4BNet VPN/datacenter IPv4.
# Every file is downloaded to a staging name, validated, and only then atomically renamed (mv in the
# same directory). A failed download/validation never touches the working file.
# Exit code: 0 = ok / MaxMind skipped (no key); 1 = MaxMind step failed (the unit shows "failed").
# Everything is overridable by environment variables (see below) -- this is what the tests use.
set -uo pipefail

CONF="${BTE_GEOIP_CONF:-/etc/bte-geoip/maxmind.env}"
GEO_DIR="${BTE_GEO_DIR:-/var/www/janeway/src/metrics/geolocation}"   # host path (mounted into the web container)
STAGE_DIR="${BTE_GEO_STAGE:-/var/lib/bte-geoip}"
WEB_CONTAINER="${BTE_WEB_CONTAINER:-janeway_janeway-web_1}"
CONTAINER_GEO_DIR="${BTE_CONTAINER_GEO_DIR:-/vol/janeway/src/metrics/geolocation}"
IMAGE="${BTE_GEOIPUPDATE_IMAGE:-ghcr.io/maxmind/geoipupdate:v7.1}"
EDITIONS="${BTE_GEO_EDITIONS:-GeoLite2-City GeoLite2-Country GeoLite2-ASN}"
TOR_URL="${BTE_TOR_URL:-https://check.torproject.org/torbulkexitlist}"
VPN_URL="${BTE_VPN_URL:-https://raw.githubusercontent.com/X4BNet/lists_vpn/main/ipv4.txt}"
MIN_MMDB_BYTES="${BTE_MIN_MMDB_BYTES:-1000000}"
LOCK="${BTE_GEO_LOCK:-/run/bte-geoip-update.lock}"

log() { echo "[bte-geoip] $*"; }
warn() { echo "[bte-geoip] WARN: $*" >&2; }

{ exec 9>"$LOCK"; } 2>/dev/null || { LOCK=/tmp/bte-geoip-update.lock; exec 9>"$LOCK"; }
flock -n 9 || { log "another update is running, exit"; exit 0; }

mkdir -p "$GEO_DIR" "$STAGE_DIR" || { warn "cannot create dirs"; exit 1; }
rc=0

# --- read the two secrets WITHOUT sourcing the file (plain KEY=value, no quotes) -------------------
conf_get() { [ -r "$CONF" ] && awk -F= -v k="$1" '$1==k {sub(/^[^=]*=/,""); gsub(/^[ \t"\x27]+|[ \t"\x27\r]+$/,""); print; exit}' "$CONF"; }

default_runner() {   # secrets go via the environment (-e NAME without value), never on the command line (ps); runs the official geoipupdate once; writes <edition>.mmdb into $STAGE_DIR
  docker run --rm --pull missing \
    -e GEOIPUPDATE_ACCOUNT_ID -e GEOIPUPDATE_LICENSE_KEY \
    -e GEOIPUPDATE_EDITION_IDS="$EDITIONS" -e GEOIPUPDATE_DB_DIR=/usr/share/GeoIP \
    -v "$STAGE_DIR:/usr/share/GeoIP" "$IMAGE"
}

default_validate() { # $1 = host path of candidate, $2 = edition id; must exit 0 only for a valid DB
  local rel cpath
  rel="$(basename "$1")"; cpath="$CONTAINER_GEO_DIR/$rel"
  docker exec "$WEB_CONTAINER" python -c '
import sys, geoip2.database as d
r = d.Reader(sys.argv[1]); m = r.metadata()
assert m.database_type == sys.argv[2], (m.database_type, sys.argv[2])
assert m.node_count > 1000, m.node_count
print("ok", m.database_type, m.build_epoch)' "$cpath" "$2"
}

maxmind_step() {
  ACCOUNT_ID="$(conf_get GEOIPUPDATE_ACCOUNT_ID)"; LICENSE_KEY="$(conf_get GEOIPUPDATE_LICENSE_KEY)"
  case "${ACCOUNT_ID}${LICENSE_KEY}" in
    ""|*CHANGE_ME*|*changeme*) log "MaxMind AccountID/LicenseKey not set in $CONF -> step skipped (in-app mirror updater stays active)"; return 0;;
  esac
  [ -z "$ACCOUNT_ID" ] || [ -z "$LICENSE_KEY" ] && { warn "only one of AccountID/LicenseKey is set in $CONF"; return 1; }

  export GEOIPUPDATE_ACCOUNT_ID="$ACCOUNT_ID" GEOIPUPDATE_LICENSE_KEY="$LICENSE_KEY"
  log "geoipupdate: editions=[$EDITIONS]"
  if ! "${BTE_GEOIP_RUNNER:-default_runner}"; then warn "geoipupdate failed (bad key / limit / network?) -- working files untouched"; return 1; fi

  local ed ok=0 bad=0 src dst tmp
  for ed in $EDITIONS; do
    src="$STAGE_DIR/$ed.mmdb"; dst="$GEO_DIR/$ed.mmdb"; tmp="$GEO_DIR/$ed.mmdb.new"
    if [ ! -s "$src" ] || [ "$(stat -c %s "$src")" -lt "$MIN_MMDB_BYTES" ]; then warn "$ed: missing or too small in stage"; bad=$((bad+1)); continue; fi
    if [ -f "$dst" ] && cmp -s "$src" "$dst"; then touch "$dst"; log "$ed: unchanged"; ok=$((ok+1)); continue; fi   # touch: fresh mtime keeps the in-app 30-day mirror updater dormant
    cp -f "$src" "$tmp" && chmod 644 "$tmp"
    if "${BTE_GEO_VALIDATE:-default_validate}" "$tmp" "$ed" >/dev/null 2>&1; then
      mkdir -p "$STAGE_DIR/prev"; [ -f "$dst" ] && cp -p "$dst" "$STAGE_DIR/prev/$ed.mmdb"   # one previous version for rollback
      mv -f "$tmp" "$dst" && log "$ed: updated" && ok=$((ok+1))
    else
      warn "$ed: validation failed, kept the previous file"; rm -f "$tmp"; bad=$((bad+1))
    fi
  done
  [ "$bad" -eq 0 ]
}

list_step() {  # name url min_lines
  local name="$1" url="$2" min="$3" tmp="$GEO_DIR/$1.new"
  if ! curl -fsSL --max-time 90 --retry 2 -A "BTE GeoIP Updater" -o "$tmp" "$url"; then warn "$name: download failed, kept previous"; rm -f "$tmp"; return 0; fi
  local n; n="$(grep -c -v -E '^\s*(#|$)' "$tmp" || true)"
  if [ "${n:-0}" -lt "$min" ]; then warn "$name: only $n entries (<$min), rejected"; rm -f "$tmp"; return 0; fi
  if [ -f "$GEO_DIR/$name" ] && cmp -s "$tmp" "$GEO_DIR/$name"; then touch "$GEO_DIR/$name"; log "$name: unchanged ($n entries)"; rm -f "$tmp"; return 0; fi
  chmod 644 "$tmp"; mv -f "$tmp" "$GEO_DIR/$name" && log "$name: updated ($n entries)"
}

maxmind_step || rc=1
list_step tor_exit_nodes.txt "$TOR_URL" 100
list_step vpn_datacenter_ipv4.txt "$VPN_URL" 1000
log "done rc=$rc"
exit $rc
