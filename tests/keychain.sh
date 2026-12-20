#!/bin/bash
# Disposable hosted runner only. No developer credentials or trust changes.
set -euo pipefail
umask 077
[[ "$(uname)" == Darwin && "$RUNNER_ENVIRONMENT" == github-hosted ]]
root=$(mktemp -d "$RUNNER_TEMP/keychain-test.XXXXXXXX")
cd "$root"
chain="$root/test.keychain-db"
trap 'security delete-keychain "$chain" >/dev/null 2>&1 || true; rm -f key.pem id.pem identity.p12' EXIT
cat > test.cnf <<'EOF'
[req]
prompt = no
distinguished_name = dn
x509_extensions = leaf
[dn]
CN = Disposable CI signing test
[leaf]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = critical,codeSigning
EOF
openssl req -new -newkey rsa:2048 -nodes -x509 -days 1 -config test.cnf -keyout key.pem -out id.pem 2>/dev/null
openssl pkcs12 -export -inkey key.pem -in id.pem -out identity.p12 -passout pass: \
    -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1
password=$(openssl rand -hex 24)
security create-keychain -p "$password" "$chain"
security unlock-keychain -p "$password" "$chain"
security import identity.p12 -k "$chain" -P "" -T /usr/bin/codesign
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$chain" >/dev/null
fingerprint=$(openssl x509 -in id.pem -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)
[[ "$fingerprint" =~ ^[A-Fa-f0-9]{40}$ ]]
printf 'int main(void){return 0;}' | xcrun clang -arch x86_64 -x c - -o sample
sign() {
  codesign --force --options runtime --timestamp=none --keychain "$chain" \
    --identifier com.example.citest --sign "$fingerprint" sample
}
if sign; then
  echo "Explicit keychain alone worked for the disposable identity"
else
  echo "Explicit keychain alone failed for the disposable identity"
fi
security list-keychains -d user -s "$chain"
sign
codesign --verify --strict sample
echo "Verified signature with the temporary search list"
