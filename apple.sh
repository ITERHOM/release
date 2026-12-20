#!/bin/bash
# Run only in the isolated hosted macOS job after Azure OIDC login.
set -euo pipefail
umask 077
[[ "$APPLE_VAULT" =~ ^[a-z][a-z0-9-]{2,23}$ ]]
dir=$(mktemp -d "$RUNNER_TEMP/apple.XXXXXXXX")
chain="$dir/signing.keychain-db"
cleanup() {
  security delete-keychain "$chain" >/dev/null 2>&1 || true
  rm -f "$dir/application.p12" "$dir/installer.p12" "$dir/notary.p8"
  rmdir "$dir" 2>/dev/null || true
}
trap cleanup EXIT
secret() {
  az keyvault secret show --vault-name "$APPLE_VAULT" --name "apple-$1" --query value -o tsv --only-show-errors
}
password=$(openssl rand -hex 32)
security create-keychain -p "$password" "$chain"
security set-keychain-settings -lut 5400 "$chain"
security unlock-keychain -p "$password" "$chain"
for role in application installer; do
  secret "$role-p12" | base64 -D > "$dir/$role.p12"
  pass=$(secret "$role-password")
  security import "$dir/$role.p12" -k "$chain" -P "$pass" -T /usr/bin/codesign -T /usr/bin/pkgbuild -T /usr/bin/productsign
  unset pass
done
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$chain" >/dev/null
unset password
secret notary-p8 | base64 -D > "$dir/notary.p8"
APPLE_TEAM=$(secret team-id)
KEY_ID=$(secret notary-key-id)
ISSUER=$(secret notary-issuer-id)
[[ "$APPLE_TEAM" =~ ^[A-Z0-9]{10}$ && "$KEY_ID" =~ ^[A-Z0-9]{10}$ && "$ISSUER" =~ ^[a-fA-F0-9-]{36}$ ]]
for kind in Application Installer; do
  security find-identity -v "$chain" | grep -Fq "Developer ID $kind: ITERHOM LTD ($APPLE_TEAM)"
done
if [[ "$1" == preflight ]]; then
  xcrun notarytool history --key "$dir/notary.p8" --key-id "$KEY_ID" --issuer "$ISSUER" --output-format json >/dev/null
  echo "Both Developer ID identities and Apple notary authentication verified."
elif [[ "$1" == sign ]]; then
  export APPLE_TEAM KEY_ID ISSUER
  python3 policy/apple.py "$chain" "$dir/notary.p8"
else
  exit 1
fi
