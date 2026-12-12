import contextlib
import io
import json
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sensor_unsecured as sensor


class FakeInfo:
    def __init__(self, rc=0, published=True):
        self.rc = rc
        self.published = published
    def wait_for_publish(self, timeout):
        pass
    def is_published(self):
        return self.published


class FakeClient:
    def __init__(self, rejected=False, info=None):
        self.rejected = rejected
        self.info = info or FakeInfo()
        self.sent = []
        self.cleaned = False
        self.stopped = False
    def connect(self, *args):
        pass
    def loop_start(self):
        class Reason:
            is_failure = self.rejected
            def __str__(self): return 'Not authorized' if self.is_failure else 'Success'
        self.on_connect(self, None, None, Reason(), None)
        return sensor.mqtt.MQTT_ERR_SUCCESS
    def publish(self, topic, payload, qos):
        self.sent.append((topic, json.loads(payload), qos))
        return self.info
    def disconnect(self):
        self.cleaned = True
    def loop_stop(self):
        self.stopped = True


class PublisherChecks(unittest.TestCase):
    def run_client(self, client):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['sensor_unsecured.py']), \
             patch.object(sensor.mqtt, 'Client', return_value=client), \
             patch.object(sensor.time, 'sleep'), \
             contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sensor.main()
        self.assertTrue(client.cleaned)
        self.assertTrue(client.stopped)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_ten_repeatable_readings_and_qos_one(self):
        client = FakeClient()
        code, output, errors = self.run_client(client)
        self.assertEqual(code, 0)
        self.assertEqual(errors, '')
        rng = random.Random(42)
        expected = [{'sensor_id': 'sensor01', 'sequence': n,
                     'temperature': round(rng.uniform(20, 30), 2)} for n in range(1, 11)]
        self.assertEqual([row[1] for row in client.sent], expected)
        self.assertTrue(all(row[0] == 'sensors/temperature' and row[2] == 1 for row in client.sent))
        self.assertEqual(output.count('Sent: '), 10)

    def test_rejected_connection_does_not_publish(self):
        client = FakeClient(rejected=True)
        code, output, errors = self.run_client(client)
        self.assertEqual(code, 1)
        self.assertFalse(client.sent)
        self.assertIn('Connection rejected', errors)

    def test_failed_publish_return_code_is_not_printed_as_sent(self):
        client = FakeClient(info=FakeInfo(rc=sensor.mqtt.MQTT_ERR_NO_CONN))
        code, output, errors = self.run_client(client)
        self.assertEqual(code, 1)
        self.assertNotIn('Sent: ', output)
        self.assertIn('Publishing failed', errors)

    def test_publish_timeout_is_not_printed_as_sent(self):
        client = FakeClient(info=FakeInfo(published=False))
        code, output, errors = self.run_client(client)
        self.assertEqual(code, 1)
        self.assertNotIn('Sent: ', output)
        self.assertIn('Publishing timed out', errors)


if __name__ == '__main__':
    unittest.main()
