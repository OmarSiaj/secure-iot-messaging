# Source and review changes

The project owner supplied the four original Python scripts, secure.conf, acl and
nmap-secured.txt directly in the conversation. These supplied sources now form the
basis of this package, replacing the earlier reconstructed/shared-module design.

Changes applied to the original Python scripts:

1. Wait for accepted CONNACK before publishers send data; report refusal explicitly.
2. Check publish() return codes and publication completion after the existing timeout.
3. Keep connection setup and network-loop cleanup within structured error handling.
4. Check subscription request return codes and SUBACK in both monitors.
5. Decode received payloads without crashing on invalid UTF-8.
6. Return nonzero status on failures and stop cleanly on Ctrl+C.
7. Use main() guards and explicit MQTT 3.1.1 / callback API VERSION2.
8. Disable automatic reconnection so failure is visible and the lab run can be restarted deliberately.
9. Resolve Python CA paths relative to the script; optional --ca overrides this path.
10. Add optional --port and publisher --interval settings for repeatable testing;
    original default ports, message count, workload and interval are preserved.

secure.conf and acl preserve the supplied configuration content. Configuration
generation, certificate setup, unsecured.conf, requirements, tests and documentation
are supporting additions. No original passwords, private keys or certificates are
included or reconstructed. The supplied Nmap text is historical evidence, not new
test output. The code was reviewed before repository publication.
