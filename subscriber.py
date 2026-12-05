import argparse
import getpass
from pathlib import Path
import sys

import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description="Protected MQTT monitor")
    parser.add_argument("--port", type=int, default=8883)
    parser.add_argument("--ca", type=Path, default=Path(__file__).resolve().parent / "certs/ca.crt")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    status = {"code": 0}

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="monitor01",
        protocol=mqtt.MQTTv311,
        reconnect_on_failure=False
    )
    client.connect_timeout = 10

    def fail(message):
        status["code"] = 1
        print(message, file=sys.stderr, flush=True)
        client.disconnect()

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            fail(f"Connection rejected: {reason_code}")
            return
        result, _ = client.subscribe("sensors/temperature", qos=1)
        if result != mqtt.MQTT_ERR_SUCCESS:
            fail(f"Subscription request failed: {mqtt.error_string(result)}")
            return
        print("Connected securely; requesting subscription...", flush=True)

    def on_subscribe(client, userdata, mid, reason_codes, properties):
        if not reason_codes or any(code.is_failure for code in reason_codes):
            fail("Subscription rejected.")
            return
        print("Subscription accepted; waiting for sensor readings...", flush=True)

    def on_message(client, userdata, message):
        print(
            "Received:", message.topic,
            message.payload.decode("utf-8", errors="replace"),
            flush=True
        )

    def on_disconnect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            status["code"] = 1
            print(f"Connection lost: {reason_code}", file=sys.stderr, flush=True)

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    try:
        password = getpass.getpass("Monitor password: ")
        client.username_pw_set("monitor01", password)
        client.tls_set(ca_certs=str(args.ca))
        client.connect("127.0.0.1", args.port, 60)
        client.loop_forever()
        return status["code"]
    except KeyboardInterrupt:
        print("\nSubscriber stopped.")
        return 130
    except (OSError, RuntimeError, ValueError, EOFError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        client.disconnect()


if __name__ == "__main__":
    raise SystemExit(main())
