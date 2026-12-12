#!/bin/sh
# Create fresh local lab certificates; refuse to replace existing files.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
umask 077
mkdir -p certs
for name in ca.key ca.crt ca.srl server.key server.csr server.crt; do
    if [ -e "certs/$name" ]; then
        echo "Refusing to overwrite certs/$name" >&2
        exit 1
    fi
done
ext_file=$(mktemp)
trap 'rm -f "$ext_file"' EXIT HUP INT TERM
cat > "$ext_file" <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
EOF
openssl genrsa -out certs/ca.key 2048
openssl req -x509 -new -sha256 -days 365 -key certs/ca.key \
    -out certs/ca.crt -subj '/CN=Secure IoT Lab CA' \
    -addext 'basicConstraints=critical,CA:TRUE' \
    -addext 'keyUsage=critical,keyCertSign,cRLSign'
openssl genrsa -out certs/server.key 2048
openssl req -new -key certs/server.key -out certs/server.csr -subj '/CN=localhost'
openssl x509 -req -in certs/server.csr -CA certs/ca.crt -CAkey certs/ca.key \
    -CAcreateserial -out certs/server.crt -days 365 -sha256 -extfile "$ext_file"
openssl verify -CAfile certs/ca.crt -purpose sslserver \
    -verify_ip 127.0.0.1 certs/server.crt
echo 'Created local certificates; do not commit certs/.'
