"""Opt-in isolated checks against a real Mosquitto 2.x broker."""
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paho.mqtt.client as mqtt
import random

TOPIC = "sensors/temperature"

def expected_readings():
    rng = random.Random(42)
    return [{"sensor_id": "sensor01", "sequence": n, "temperature": round(rng.uniform(20, 30), 2)} for n in range(1, 11)]
import configure

ROOT = Path(__file__).resolve().parents[1]
ENABLED = os.environ.get('RUN_MQTT_INTEGRATION') == '1'
AVAILABLE = all(shutil.which(x) for x in ('mosquitto', 'mosquitto_passwd', 'openssl'))


def wait_until(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError('Timed out waiting for expected broker/client result')


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class BrokerFixture:
    def __init__(self, secured):
        self.temp = tempfile.TemporaryDirectory(prefix='secure-iot-test-')
        self.root = Path(self.temp.name)
        self.port = free_port()
        self.password = secrets.token_urlsafe(24)
        self.log = None
        self.proc = None
        try:
            if secured:
                for name in ('generate_certs.sh', 'acl'):
                    shutil.copy(ROOT / name, self.root / name)
                subprocess.run(['sh', 'generate_certs.sh'], cwd=self.root, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                # -b is used only for disposable random test credentials, never real user passwords.
                for index, username in enumerate(('sensor01', 'monitor01')):
                    flags = ['-b'] + (['-c'] if index == 0 else [])
                    subprocess.run(['mosquitto_passwd', *flags, str(self.root / 'passwords'),
                                    username, self.password], check=True, capture_output=True)
                config = configure.render(self.root).replace('listener 8883 ', f'listener {self.port} ')
            else:
                config = (ROOT / 'unsecured.conf').read_text().replace('listener 1883 ', f'listener {self.port} ')
            (self.root / 'broker.conf').write_text(config)
            self.log = (self.root / 'broker.log').open('w')
            self.proc = subprocess.Popen(['mosquitto', '-c', str(self.root / 'broker.conf'), '-v'],
                                         stdout=self.log, stderr=subprocess.STDOUT)
            def ready():
                if self.proc.poll() is not None:
                    raise AssertionError((self.root / 'broker.log').read_text())
                try:
                    with socket.create_connection(('127.0.0.1', self.port), timeout=0.1):
                        return True
                except OSError:
                    return False
            wait_until(ready)
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        if self.log:
            self.log.close()
        self.temp.cleanup()


def verify_cli_pair(case, broker, secured):
    sub_name = 'subscriber.py' if secured else 'subscriber_unsecured.py'
    pub_name = 'sensor.py' if secured else 'sensor_unsecured.py'
    extra = ['--port', str(broker.port)]
    if secured:
        extra += ['--ca', str(broker.root / 'certs/ca.crt')]
    target = broker.root / 'monitor-output.txt'
    with target.open('w') as output:
        monitor = subprocess.Popen([sys.executable, str(ROOT / sub_name), *extra],
                                   stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT,
                                   text=True)
        try:
            if secured:
                monitor.stdin.write(broker.password + '\n')
                monitor.stdin.flush()
            monitor.stdin.close()
            wait_until(lambda: 'Subscription accepted;' in target.read_text())
            result = subprocess.run([sys.executable, str(ROOT / pub_name), *extra,
                                     '--interval', '0.02'],
                                    input=broker.password + '\n' if secured else '', text=True,
                                    capture_output=True, timeout=15)
            case.assertEqual(result.returncode, 0, result.stderr)
            case.assertEqual(result.stdout.count('Sent: '), 10)
            wait_until(lambda: target.read_text().count('Received: ') >= 10)
            rows = [json.loads(line.split(' ', 2)[2])
                    for line in target.read_text().splitlines() if line.startswith('Received: ')]
            # QoS 1 can repeat messages. Check all sequences and their contents.
            unique = {row['sequence']: row for row in rows}
            case.assertEqual([unique[n] for n in range(1, 11)], expected_readings())
        finally:
            if monitor.poll() is None:
                monitor.send_signal(signal.SIGINT)
                monitor.wait(timeout=5)


@unittest.skipUnless(ENABLED and AVAILABLE, 'Opt in with RUN_MQTT_INTEGRATION=1; needs Mosquitto and OpenSSL')
class BaselineIntegration(unittest.TestCase):
    def test_both_baseline_scripts_deliver_ten_readings(self):
        broker = BrokerFixture(False)
        try:
            verify_cli_pair(self, broker, False)
        finally:
            broker.close()


@unittest.skipUnless(ENABLED and AVAILABLE, 'Opt in with RUN_MQTT_INTEGRATION=1; needs Mosquitto and OpenSSL')
class ProtectedIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.broker = BrokerFixture(True)

    @classmethod
    def tearDownClass(cls):
        cls.broker.close()

    def setUp(self):
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.disconnect()
            client.loop_stop()

    def connect(self, username, password=None, expect_success=True):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                 client_id='check-' + uuid.uuid4().hex,
                                 protocol=mqtt.MQTTv5, reconnect_on_failure=False)
        client.tls_set_context(ssl.create_default_context(cafile=str(self.broker.root / 'certs/ca.crt')))
        client.username_pw_set(username, self.broker.password if password is None else password)
        event, reason = threading.Event(), []
        def on_connect(client, userdata, flags, code, properties):
            reason.append(code)
            event.set()
        client.on_connect = on_connect
        self.clients.append(client)
        client.connect('127.0.0.1', self.broker.port, 60)
        client.loop_start()
        self.assertTrue(event.wait(5), 'No CONNACK')
        self.assertEqual(not reason[0].is_failure, expect_success, str(reason[0]))
        return client, reason[0]

    def test_both_protected_scripts_deliver_ten_readings(self):
        verify_cli_pair(self, self.broker, True)

    def test_wrong_password_is_rejected(self):
        _, reason = self.connect('monitor01', password='deliberately-wrong-' + uuid.uuid4().hex,
                                 expect_success=False)
        self.assertEqual(reason.value, 0x87)

    def test_protected_scripts_exit_on_wrong_password(self):
        for name in ('sensor.py', 'subscriber.py'):
            with self.subTest(script=name):
                result = subprocess.run(
                    [sys.executable, str(ROOT / name), '--port', str(self.broker.port),
                     '--ca', str(self.broker.root / 'certs/ca.crt')],
                    input='deliberately-wrong-' + uuid.uuid4().hex + '\n',
                    text=True, capture_output=True, timeout=15)
                self.assertEqual(result.returncode, 1)
                self.assertIn('Connection rejected:', result.stderr)
                self.assertNotIn('Sent:', result.stdout)

    def test_monitor_publication_is_denied(self):
        client, _ = self.connect('monitor01')
        event, reasons = threading.Event(), []
        def on_publish(client, userdata, mid, code, properties):
            reasons.append(code)
            event.set()
        client.on_publish = on_publish
        client.publish(TOPIC, 'ACL_DENIED_TEST', qos=1)
        self.assertTrue(event.wait(5), 'No PUBACK')
        self.assertEqual(reasons[0].value, 0x87)

    def test_sensor_cannot_receive_while_monitor_does(self):
        received = {'sensor01': [], 'monitor01': []}
        for username in received:
            client, _ = self.connect(username)
            event = threading.Event()
            client.on_subscribe = lambda *args, event=event: event.set()
            client.on_message = lambda c, u, m, name=username: received[name].append(m.payload)
            client.subscribe(TOPIC, qos=1)
            self.assertTrue(event.wait(5), 'No SUBACK')
        publisher, _ = self.connect('sensor01')
        marker = uuid.uuid4().hex.encode()
        info = publisher.publish(TOPIC, marker, qos=1)
        info.wait_for_publish(5)
        self.assertTrue(info.is_published())
        wait_until(lambda: marker in received['monitor01'])
        time.sleep(0.3)
        self.assertEqual(received['sensor01'], [])

    def test_untrusted_server_certificate_is_rejected(self):
        # Do not load the test CA: trust must fail before MQTT authentication.
        context = ssl.create_default_context()
        with socket.create_connection(('127.0.0.1', self.broker.port), timeout=3) as raw:
            with self.assertRaises(ssl.SSLCertVerificationError):
                with context.wrap_socket(raw, server_hostname='127.0.0.1'):
                    pass

    def test_wrong_server_identity_is_rejected(self):
        context = ssl.create_default_context(cafile=str(self.broker.root / 'certs/ca.crt'))
        with socket.create_connection(('127.0.0.1', self.broker.port), timeout=3) as raw:
            with self.assertRaises(ssl.SSLCertVerificationError):
                with context.wrap_socket(raw, server_hostname='wrong-host.invalid'):
                    pass


if __name__ == '__main__':
    unittest.main()
