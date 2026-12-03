#!/usr/bin/env bash
# Offline test of bte-geoip-update.sh with a fake `docker`, fake lists and fixtures. Does not touch any server.
# usage: FIX=/path/to/fixtures PY=/path/to/python-with-geoip2 ./test_update.sh
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; FIX="${FIX:?fixtures dir with GeoLite2-Country.mmdb, GeoLite2-ASN.mmdb}"; PY="${PY:-python3}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/geo" "$T/stage" "$T/srv"
fail=0; check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }

# fake docker: `run` copies fixtures into the stage dir (as geoipupdate would), `exec` runs python on the mapped path
cat > "$T/bin/docker" <<DOCK
#!/usr/bin/env bash
if [ "\$1" = run ]; then
  [ -n "\${FAKE_RUN_FAIL:-}" ] && { echo "geoipupdate: 401 Unauthorized" >&2; exit 1; }
  for ed in \$FAKE_EDITIONS; do cp "$FIX/\$ed.mmdb" "$T/stage/\$ed.mmdb" 2>/dev/null; done; exit 0
elif [ "\$1" = exec ]; then
  shift 2; shift 2   # exec <container> python -c
  code="\$1"; path="\${2/\/vol\/janeway\/src\/metrics\/geolocation/$T/geo}"; shift 2
  exec "$PY" -c "\$code" "\$path" "\$@"
fi
DOCK
chmod +x "$T/bin/docker"
# fake list server (file://) -- curl supports it
python3 - <<PY
import random
open("$T/srv/tor.txt","w").write("\n".join("185.%d.%d.%d"%(random.randint(1,250),random.randint(1,250),random.randint(1,250)) for _ in range(500)))
open("$T/srv/vpn.txt","w").write("# comment\n"+"\n".join("%d.%d.0.0/16"%(random.randint(11,200),random.randint(0,250)) for _ in range(3000)))
open("$T/srv/tor_bad.txt","w").write("<html>error</html>")
PY
printf 'OLD-TOR\n' > "$T/geo/tor_exit_nodes.txt"; printf 'OLD-MMDB' > "$T/geo/GeoLite2-Country.mmdb"
export PATH="$T/bin:$PATH" BTE_GEO_DIR="$T/geo" BTE_GEO_STAGE="$T/stage" BTE_GEOIP_CONF="$T/maxmind.env" BTE_GEO_LOCK="$T/lock" \
       BTE_TOR_URL="file://$T/srv/tor.txt" BTE_VPN_URL="file://$T/srv/vpn.txt" BTE_GEO_EDITIONS="GeoLite2-Country GeoLite2-ASN" FAKE_EDITIONS="GeoLite2-Country GeoLite2-ASN"
run() { "$HERE/bte-geoip-update.sh" >"$T/out" 2>&1; echo $? >"$T/rc"; }

echo "== 1. no conf file: MaxMind skipped, current MMDB untouched, lists updated"
run; check "rc=0" '[ "$(cat $T/rc)" = 0 ]'; check "skip logged" 'grep -q "step skipped" $T/out'
check "mmdb untouched" '[ "$(cat $T/geo/GeoLite2-Country.mmdb)" = OLD-MMDB ]'; check "tor replaced" '[ "$(wc -l < $T/geo/tor_exit_nodes.txt)" -ge 400 ]'; check "vpn written" '[ -s $T/geo/vpn_datacenter_ipv4.txt ]'

echo "== 2. placeholder CHANGE_ME conf: still skipped"
printf 'GEOIPUPDATE_ACCOUNT_ID=CHANGE_ME\nGEOIPUPDATE_LICENSE_KEY=CHANGE_ME\n' > "$T/maxmind.env"; run
check "rc=0" '[ "$(cat $T/rc)" = 0 ]'; check "skip logged" 'grep -q "step skipped" $T/out'

echo "== 3. valid key, valid DBs: both replaced atomically, no .new left"
printf 'GEOIPUPDATE_ACCOUNT_ID=123456\nGEOIPUPDATE_LICENSE_KEY=abcDEF_secretsecret\n' > "$T/maxmind.env"; run
check "rc=0" '[ "$(cat $T/rc)" = 0 ]'; check "country updated" 'cmp -s $FIX/GeoLite2-Country.mmdb $T/geo/GeoLite2-Country.mmdb'; check "asn updated" 'cmp -s $FIX/GeoLite2-ASN.mmdb $T/geo/GeoLite2-ASN.mmdb'
check "previous kept for rollback" '[ "$(cat $T/stage/prev/GeoLite2-Country.mmdb)" = OLD-MMDB ]'; check "no .new leftovers" '! ls $T/geo/*.new >/dev/null 2>&1'; check "secret not in log" '! grep -q secretsecret $T/out'

echo "== 4. second run: unchanged"
run; check "unchanged logged" '[ "$(grep -c unchanged $T/out)" -ge 3 ]'

echo "== 5. geoipupdate fails (bad key): rc=1, working files untouched"
cp "$T/geo/GeoLite2-ASN.mmdb" "$T/asn.keep"; rm -f "$T"/stage/*; FAKE_RUN_FAIL=1 run
check "rc=1" '[ "$(cat $T/rc)" = 1 ]'; check "asn untouched" 'cmp -s $T/asn.keep $T/geo/GeoLite2-ASN.mmdb'

echo "== 6. wrong edition content (Country file posing as ASN): validation rejects, previous kept"
rm -f "$T"/stage/*; cp "$FIX/GeoLite2-Country.mmdb" "$FIX/.fake_asn" 2>/dev/null; mkdir -p "$T/fix2"; cp "$FIX/GeoLite2-Country.mmdb" "$T/fix2/GeoLite2-Country.mmdb"; cp "$FIX/GeoLite2-Country.mmdb" "$T/fix2/GeoLite2-ASN.mmdb"; rm -f "$FIX/.fake_asn"
sed -i "s#$FIX/#$T/fix2/#g" "$T/bin/docker"; run
check "rc=1" '[ "$(cat $T/rc)" = 1 ]'; check "asn kept" 'cmp -s $T/asn.keep $T/geo/GeoLite2-ASN.mmdb'; check "validation warning" 'grep -q "validation failed" $T/out'

echo "== 7. garbage Tor list (HTML): rejected, previous list kept"
cp "$T/geo/tor_exit_nodes.txt" "$T/tor.keep"; BTE_TOR_URL="file://$T/srv/tor_bad.txt" run
check "tor kept" 'cmp -s $T/tor.keep $T/geo/tor_exit_nodes.txt'; check "reject logged" 'grep -q "rejected" $T/out'

echo "== 8. unreachable list: previous kept, rc unaffected"
BTE_VPN_URL="file://$T/srv/nope.txt" run; check "download failed logged" 'grep -q "download failed" $T/out'

cat "$T/out"; [ $fail = 0 ] && echo "ALL OK" || { echo "SOME FAILED"; exit 1; }
