# Secure IoT Messaging with MQTT

A lab project comparing unsecured MQTT with TLS encryption, username/password authentication, and topic access control using Python and Mosquitto.

The sensor sends ten temperature readings to `sensors/temperature`. Both setups run on `127.0.0.1`: unsecured MQTT on port **1883** and secured MQTT on port **8883**.

## Setup (Kali/Debian)

Run from the project folder:

```bash
sudo apt update
sudo apt install python3-venv mosquitto mosquitto-clients openssl
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Unsecured MQTT

Use three terminals, activating `.venv` in each Python terminal:

1. Start the broker: `mosquitto -c unsecured.conf -v`
2. Start the monitor: `python subscriber_unsecured.py`
3. After subscription acceptance, start the sensor: `python sensor_unsecured.py`

Stop the broker and clients with Ctrl+C before switching setups.

## Secured MQTT

For a fresh setup, generate local certificates, create accounts, and configure paths:

```bash
sh generate_certs.sh
mosquitto_passwd -c passwords sensor01
mosquitto_passwd passwords monitor01
chmod 600 passwords
python configure.py
```

Use `-c` only when creating a new password file; it overwrites an existing file.

Run in three terminals:

1. `mosquitto -c secure.local.conf -v`
2. `python subscriber.py` — enter the `monitor01` password.
3. After subscription acceptance, `python sensor.py` — enter the `sensor01` password.

The ACL allows `sensor01` to publish and `monitor01` to receive on `sensors/temperature`. Clients verify the server certificate; client certificates are not required. Keep passwords and private keys out of Git.

## Tests

```bash
python -m unittest discover -s tests -v
RUN_MQTT_INTEGRATION=1 python -m unittest discover -s tests -v
```

Integration tests require Mosquitto and OpenSSL.
