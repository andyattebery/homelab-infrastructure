#!/bin/bash
# Makes a self-signed code-signing certificate in the login keychain, unless one with this name is there.
#   create-signing-certificate.sh <name> [days, default 3650]
# Prints the certificate's name, its end date and whether it can sign. The private key is never printed:
# it exists as a file only until it's imported, in a folder only this user can read.
set -euo pipefail
NAME=$1
DAYS=${2:-3650}
KEYCHAIN="$HOME/Library/Keychains/login.keychain-db"
if security find-certificate -c "$NAME" "$KEYCHAIN" >/dev/null 2>&1; then
  echo "already there: $NAME"
  exit 0
fi
umask 077
DIR=$(mktemp -d)
trap 'rm -rf "$DIR"' EXIT
cat > "$DIR/openssl.cnf" <<EOF
[req]
distinguished_name = dn
x509_extensions = ext
prompt = no
[dn]
CN = $NAME
[ext]
basicConstraints = critical, CA:false
keyUsage = critical, digitalSignature
extendedKeyUsage = critical, codeSigning
EOF
# macOS's own openssl (LibreSSL): `security import` reads its PKCS#12 files without extra flags.
/usr/bin/openssl req -x509 -newkey rsa:2048 -nodes -days "$DAYS" -config "$DIR/openssl.cnf" \
  -keyout "$DIR/key.pem" -out "$DIR/cert.pem" 2>/dev/null
PASS=$(/usr/bin/openssl rand -hex 16)
/usr/bin/openssl pkcs12 -export -inkey "$DIR/key.pem" -in "$DIR/cert.pem" -name "$NAME" \
  -passout "pass:$PASS" -out "$DIR/identity.p12"
security import "$DIR/identity.p12" -k "$KEYCHAIN" -f pkcs12 -P "$PASS" -T /usr/bin/codesign >/dev/null
security find-certificate -c "$NAME" -p "$KEYCHAIN" | /usr/bin/openssl x509 -noout -subject -enddate
# Sign a copy of a system program with it. macOS may ask here whether codesign can use the key.
cp /usr/bin/true "$DIR/probe"
codesign --force --sign "$NAME" --timestamp=none "$DIR/probe"
if codesign -d -r- "$DIR/probe" 2>&1 | grep -q 'certificate leaf'; then echo "signs: yes"; else echo "signs: NO"; exit 1; fi
