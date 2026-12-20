# Sourced by the hosted Apple job and its disposable test. Owns the EXIT trap.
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
  status=$?
  trap - EXIT
  security list-keychains -d user -s "${original[@]}" || status=1
  if [[ -e "$chain" ]]; then
    security delete-keychain "$chain" || status=1
  fi
  rm -f "$dir/application.p12" "$dir/installer.p12" "$dir/notary.p8" || status=1
  rmdir "$dir" || status=1
  if [[ "$(security list-keychains -d user)" != "$saved" ]]; then
    echo "Runner keychain search list was not restored" >&2
    status=1
  fi
  exit "$status"
}
trap cleanup EXIT
password=$(openssl rand -hex 32)
security create-keychain -p "$password" "$chain"
security set-keychain-settings -lut 5400 "$chain"
security unlock-keychain -p "$password" "$chain"
activate_chain() {
  security list-keychains -d user -s "$chain" "${original[@]}"
}
