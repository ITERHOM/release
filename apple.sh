#!/bin/bash
# Run only in the isolated hosted macOS job after Azure OIDC login.
set -euo pipefail
umask 077
[[ "$APPLE_VAULT" =~ ^[a-z][a-z0-9-]{2,23}$ ]] || exit 2
[[ "$APPLE_TEAM" =~ ^[A-Z0-9]{10}$ ]] || exit 2
[[ "$KEY_ID" =~ ^[A-Z0-9]{10}$ ]] || exit 2
[[ "$ISSUER" =~ ^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$ ]] || exit 2
# Preserve the runner search list, including paths with spaces (macOS Bash 3).
original=()
saved=$(security list-keychains -d user)
while IFS= read -r item; do
  if [[ "$item" =~ ^[[:space:]]*\"(.*)\"[[:space:]]*$ ]]; then
    original+=("${BASH_REMATCH[1]}")
  elif [[ -n "$item" ]]; then
    echo "Unrecognized keychain search list" >&2
    exit 1
  fi
done <<< "$saved"
[[ ${#original[@]} -gt 0 ]] || exit 1
dir=$(mktemp -d "$RUNNER_TEMP/apple.XXXXXXXX")
chain="$dir/signing.keychain-db"
cleanup() {
  security list-keychains -d user -s "${original[@]}" || echo "Failed to restore search list" >&2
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
security list-keychains -d user -s "$chain" "${original[@]}"
for role in application installer; do
  # Key Vault exports an imported PKCS#12 through its backing secret with a blank password.
  secret "developer-id-$role" | base64 -D > "$dir/$role.p12"
  security import "$dir/$role.p12" -k "$chain" -P "" -T /usr/bin/codesign -T /usr/bin/pkgbuild -T /usr/bin/productsign
done
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$chain" >/dev/null
unset password
secret notary-p8 | base64 -D > "$dir/notary.p8"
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
