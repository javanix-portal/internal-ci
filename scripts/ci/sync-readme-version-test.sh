#!/bin/sh
# Run: sh scripts/ci/sync-readme-version-test.sh
set -eu
script=$(cd "$(dirname "$0")" && pwd)/sync-readme-version.sh
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cat > "$dir/r.md" <<'MD'
    implementation("com.javanix.portal:identity:0.1.0")
    implementation("com.javanix.portal:web:0.1.0")
    version: 0.3.1          # pin exactly
MD
sh "$script" sync "$dir/r.md" 'com.javanix.portal:identity:' 0.1.7
grep -q 'identity:0.1.7")' "$dir/r.md" || { echo "FAIL identity"; exit 1; }
grep -q 'web:0.1.0")' "$dir/r.md" || { echo "FAIL web touched"; exit 1; }
sh "$script" sync "$dir/r.md" '    version: ' 0.4.0
grep -q 'version: 0.4.0 ' "$dir/r.md" || { echo "FAIL helm"; exit 1; }
out=$(sh "$script" check "$dir/r.md" 'com.javanix.portal:web:' 0.1.2)
case $out in *warning*0.1.0*0.1.2*) ;; *) echo "FAIL check: $out"; exit 1 ;; esac
[ -z "$(sh "$script" check "$dir/r.md" 'com.javanix.portal:identity:' 0.1.7)" ] || { echo "FAIL quiet"; exit 1; }
if sh "$script" sync "$dir/r.md" 'nope:' 1.0.0 2>/dev/null; then echo "FAIL missing prefix"; exit 1; fi
echo ok
