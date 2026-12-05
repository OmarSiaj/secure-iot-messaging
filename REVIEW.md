# Review and validation

Date: 2026-12-05.

## Scope and source

The owner supplied sensor.py, subscriber.py, sensor_unsecured.py,
subscriber_unsecured.py, secure.conf, acl and historical Nmap output in the
conversation. This package reviews and improves those sources. It replaces the
earlier reconstructed implementation. See CHANGES.md for every functional change.
All packaged text is in English.

## Findings addressed

| Finding in the supplied code | Reviewed behavior |
| --- | --- |
| Publishers start publishing without explicitly checking CONNACK | Wait for connection acceptance and report refusal or acknowledgement timeout |
| publish() return code is not checked | Reject immediate publication errors before waiting for acknowledgement |
| Connection setup occurs before try/finally | Setup errors are handled; network-loop cleanup is performed if started |
| Monitors do not check subscribe() or SUBACK | Check request status and subscription acknowledgement |
| Message decode may fail on invalid UTF-8 | Replace invalid sequences when displaying received payloads |
| Python CA path depends on one username | Script-relative default with optional --ca override |
| Unsecured publisher lacks a Ctrl+C message | Consistent shutdown message and exit status |

The supplied ACL correctly separates publisher write permission from monitor read
permission. secure.conf disables anonymous connections and binds the TLS listener
to loopback. require_certificate false means MQTT credentials authenticate clients;
it does not disable server-authenticated TLS. Both files retain the owner's values.

## Executed checks

Python 3.12, Paho 2.1.0 and Mosquitto 2.0.21 on Debian were used. Mosquitto ran as
a normal user from extracted Debian packages. Fixtures used temporary credentials,
certificates and available loopback ports, without changing the owner's original
lab data. Positive application tests use the scripts' --port/--ca options and
--interval 0.02 to shorten the test; the default workload interval stays two seconds.

**12 tests passed, no integration skips:**

1. Both plaintext scripts deliver all ten expected readings.
2. Both TLS-protected scripts deliver all ten expected readings.
3. Authenticated monitor publication is denied with MQTT 5 reason 0x87.
4. Sensor-role subscription receives no test publication while the authorized monitor receives it.
5. An untrusted CA is rejected by TLS verification.
6. An incorrect MQTT password is rejected with reason 0x87.
7. A trusted certificate with the wrong server identity is rejected by TLS verification.
8. Both protected application scripts exit with status 1 on an incorrect password without printing Sent.
9. Publisher readings match seed 42, sequences 1–10, the expected topic and QoS 1.
10. Connection rejection prevents publication and cleans up the loop.
11. An immediate publish return-code failure is not reported as successful sending.
12. A publication acknowledgement timeout is not reported as successful sending.

Python compilation and shell syntax checks passed. tests/validation.txt contains
the passing test output. The package is scanned for Arabic text, unexpected
generated credential files and private-key blocks before delivery.

## Boundaries

- New packet captures and Nmap scans were not generated. evidence/nmap-secured.txt
  reproduces the owner's supplied historical text and is clearly labeled as such.
- TLS ends at the broker. This is not payload encryption hiding content from Mosquitto.
- MQTT 5 is used for explicit ACL/authentication diagnostics in tests; normal scripts
  use MQTT 3.1.1, as in the supplied originals.
- A PUBACK is not proof of monitor delivery, and a SUBACK is not proof of ACL read permission.
- The interactive monitor waits for data until interrupted; it is not a supervised
  production service. Automatic reconnect is disabled in the reviewed clients.
- No original secret, certificate, or packet capture is included. Repository publication is separate from these recorded tests.
