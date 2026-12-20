#!/bin/bash
# Disposable hosted runner only. No developer credentials or trust changes.
set -euo pipefail
umask 077
[[ "$(uname)" == Darwin && "$RUNNER_ENVIRONMENT" == github-hosted ]]
loader="$PWD/keychain.sh"
root=$(mktemp -d "$RUNNER_TEMP/keychain-test.XXXXXXXX")
cd "$root"
trap 'rm -f key.pem id.pem identity.p12' EXIT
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
export TEST_IMPORT_PASSWORD=$(openssl rand -hex 24)
openssl pkcs12 -export -inkey key.pem -in id.pem -out identity.p12 -passout env:TEST_IMPORT_PASSWORD \
    -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1
before=$(security list-keychains -d user)
(
source "$loader"
security import identity.p12 -k "$chain" -P "$TEST_IMPORT_PASSWORD" -T /usr/bin/codesign
unset TEST_IMPORT_PASSWORD
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$chain" >/dev/null
printf 'int main(void){return 0;}' | xcrun clang -arch x86_64 -x c - -o sample
sign() {
  codesign --force --options runtime --timestamp=none --keychain "$chain" \
    --identifier com.example.citest --sign "Disposable CI signing test" sample
}
if sign; then
  echo "Explicit keychain alone worked for the disposable identity"
else
  echo "Explicit keychain alone failed for the disposable identity"
fi
activate_chain
sign
codesign --verify --strict sample
echo "Verified signature with the temporary search list"
)
[[ "$(security list-keychains -d user)" == "$before" ]]
set +e
( set -e; source "$loader"; activate_chain; exit 8 )
status=$?
set -e
[[ "$status" == 8 && "$(security list-keychains -d user)" == "$before" ]]
