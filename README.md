# Secure IoT Messaging with MQTT

A laboratory comparison of anonymous plaintext MQTT with MQTT protected by
server-authenticated TLS, username/password authentication and topic ACLs.

This package is based on the original Python and Mosquitto source pasted by the
project owner, with the reviewed error-handling changes applied. It supersedes the
earlier reconstructed package. All source files and documentation are in English.

## Files

| File | Purpose |
| --- | --- |
| sensor.py | Protected publisher, sensor01, loopback port 8883 |
| subscriber.py | Protected monitor, monitor01, loopback port 8883 |
| sensor_unsecured.py | Plaintext baseline publisher, loopback port 1883 |
| subscriber_unsecured.py | Plaintext baseline monitor, loopback port 1883 |
| secure.conf | Original broker configuration supplied by the owner |
| acl | Original write-only sensor and read-only monitor policy |
| unsecured.conf | Added explicit loopback-only baseline configuration |
| configure.py | Optional generation of a machine-local secure.local.conf |
| generate_certs.sh | Optional generation of new local lab certificates |
| evidence/nmap-secured.txt | Historical scan text supplied by the owner |
| tests/ | Unit and optional real-broker checks for this revised package |

The four client files are standalone. There is no mqtt_common.py dependency.

## Preserved experiment settings

- Host: 127.0.0.1. Topic: sensors/temperature.
- Ten JSON messages per publisher run: sensor_id, sequence and temperature.
- Sensor ID sensor01; sequences 1–10; random.Random(42); values 20–30 rounded to two decimals.
- QoS 1, keepalive 60 seconds, five-second publication acknowledgement wait.
- Two-second sleep after each message by default.
- Paho callback API version 2 and explicit MQTT 3.1.1 for application clients.
- TLS verifies the server's CA chain and identity. Client certificates are not required.

## Installation on Kali/Debian

Open a terminal inside the extracted project folder:

```bash
sudo apt update
sudo apt install python3-venv mosquitto mosquitto-clients openssl
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

If the system Mosquitto service occupies the required port, stop it for the lab
with `sudo systemctl stop mosquitto`. Run the manual broker as the same normal
user who owns the lab files, without sudo. Restart the system service after the
experiment only if it was previously in use.

## Plaintext baseline

Open three terminals in the project folder. Activate .venv in each Python terminal.

1. `mosquitto -c unsecured.conf -v`
2. `python subscriber_unsecured.py`
3. After the monitor prints `Subscription accepted`, run `python sensor_unsecured.py`.

The monitor should display all ten readings. Stop the broker and monitor with
Ctrl+C before starting the protected experiment. The baseline deliberately has
no TLS or MQTT authentication and is bound to loopback only.

## Protected configuration

Existing lab credentials and certificates may be reused locally. Keep them out
of GitHub. For a fresh setup only, run:

```bash
sh generate_certs.sh
mosquitto_passwd -c passwords sensor01
mosquitto_passwd passwords monitor01
chmod 600 passwords
```

Enter each password at its prompt. Use -c only for the first account in a new
password file: using it again overwrites the file. The certificate helper creates
RSA 2048-bit lab keys and certificates valid for 365 days, with localhost and
127.0.0.1 server identities. It refuses to overwrite existing certificate outputs.

The supplied secure.conf preserves the owner's /home/omar/mqtt-lab paths. For a
checkout in a different directory, generate a separate local configuration:

```bash
python configure.py
```

This creates secure.local.conf with the actual project directory; it does not
modify secure.conf and refuses to replace an existing secure.local.conf. If the
folder moves, update the local paths before starting the broker.

Run three terminals:

1. `mosquitto -c secure.local.conf -v` (or `-c secure.conf` at the original location).
2. `python subscriber.py` and enter the monitor01 password.
3. After subscription acceptance, `python sensor.py` and enter the sensor01 password.

Protected clients load certs/ca.crt relative to their script location by default.
This replaces the original hardcoded Python CA path and resolves to the same
location when the project is in /home/omar/mqtt-lab. Use `--ca /path/to/ca.crt`
to select another CA. All clients accept --port; publishers also accept --interval.
Defaults preserve the original endpoints and timing. Only tests override these
settings to use temporary ports and shorter waits.

## Permissions

| Authenticated account | Publish to sensors/temperature | Receive from sensors/temperature |
| --- | --- | --- |
| sensor01 | Allowed | Not granted |
| monitor01 | Not granted | Allowed |

The broker's ACL uses the authenticated username, not the client ID. A SUBACK
alone is not proof that the account may receive publications. Check actual
message delivery as well. QoS 1 can repeat messages and does not by itself prove
subscriber receipt. MQTT 3.1.1 publication acknowledgements do not expose the
MQTT 5 diagnostic reason codes used by the automated ACL tests.

## Verification

```bash
python -m unittest discover -s tests -v
RUN_MQTT_INTEGRATION=1 python -m unittest discover -s tests -v
```

Integration tests need mosquitto, mosquitto_passwd and openssl on PATH. They use
temporary credentials, certificates and loopback ports without changing existing
lab credentials. The test fixtures deliberately use disposable random passwords;
the application clients prompt with getpass. See REVIEW.md and tests/validation.txt
for results actually obtained for this package.

## Historical evidence and capture procedure

The supplied historical scan shows port 1883 closed and 8883 open as ssl/mqtt.
It was not rerun to create evidence/nmap-secured.txt. It is a port observation,
not independent proof of authentication, ACLs, certificate validation or message delivery.

For new evidence, capture `lo` before connecting clients. Wireshark filters:
`tcp.port == 1883` for plaintext, `mqtt.msgtype == 3` for MQTT publications,
and `tcp.port == 8883` for the protected run. Save pcapng captures separately
from text exported by Follow TCP Stream. Inspect TLS without loading session
secrets. For a fresh local port check, use `nmap -sV -p 1883,8883 127.0.0.1`.
Stop the baseline before the protected run so both listeners are not available
at the same time.

TLS terminates at the broker; the broker can read messages. This laboratory
does not provide application-level end-to-end secrecy or a performance benchmark.

## GitHub upload

Upload the project contents, including .gitignore. Do not upload passwords,
certs/, private keys, .env files or raw packet captures. secure.conf contains paths
only and is safe to include; secure.local.conf is machine-specific and ignored.
For an existing repository, use its normal feature-branch workflow. Review staged
files with `git diff --cached` before committing. .gitignore does not remove secrets
that were already tracked. No repository URL or license is invented in this package.

## Documentation

- https://eclipse.dev/paho/files/paho.mqtt.python/html/
- https://mosquitto.org/man/mosquitto-conf-5.html
