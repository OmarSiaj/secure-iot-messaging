import argparse
import getpass
import json
from pathlib import Path
import random
import sys
import threading
import time

import paho.mqtt.client as mqtt


def main():
    parser = argparse.ArgumentParser(description="Protected MQTT sensor")
    parser.add_argument("--port", type=int, default=8883)
    parser.add_argument("--ca", type=Path, default=Path(__file__).resolve().parent / "certs/ca.crt")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 0 <= args.interval < float("inf"):
        parser.error("interval must be finite and nonnegative")

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="sensor01",
        protocol=mqtt.MQTTv311,
        reconnect_on_failure=False
    )

    connection_ready = threading.Event()
    connection = {"reason": None}
    loop_started = False

    def on_connect(client, userdata, flags, reason_code, properties):
        connection["reason"] = reason_code
        connection_ready.set()

    client.on_connect = on_connect
    client.connect_timeout = 10

    try:
        password = getpass.getpass("Sensor password: ")
        client.username_pw_set("sensor01", password)
        client.tls_set(ca_certs=str(args.ca))
        client.connect("127.0.0.1", args.port, 60)

        loop_result = client.loop_start()
        if loop_result != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Network loop failed: {mqtt.error_string(loop_result)}")
        loop_started = True

        if not connection_ready.wait(timeout=10):
            raise TimeoutError("Connection acknowledgement timed out")
        if connection["reason"].is_failure:
            raise RuntimeError(f"Connection rejected: {connection['reason']}")

        print("Connected successfully.", flush=True)
        generator = random.Random(42)

        for number in range(1, 11):
            reading = {
                "sensor_id": "sensor01",
                "sequence": number,
                "temperature": round(generator.uniform(20, 30), 2)
            }
            message = json.dumps(reading)
            result = client.publish("sensors/temperature", message, qos=1)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError(f"Publishing failed: {mqtt.error_string(result.rc)}")

            result.wait_for_publish(timeout=5)
            if not result.is_published():
                raise TimeoutError("Publishing timed out")

            print("Sent:", message, flush=True)
            time.sleep(args.interval)
        return 0

    except KeyboardInterrupt:
        print("\nSensor stopped.")
        return 130
    except (OSError, RuntimeError, ValueError, EOFError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        client.disconnect()
        if loop_started:
            client.loop_stop()


if __name__ == "__main__":
    raise SystemExit(main())
