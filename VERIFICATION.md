# Verification

- APK SHA-256: `8ea0325e50b073a6173c4a19d561fa135c74716670dc965845d16198bd972224`
- Offline API/model tests: 16 passed (`python -B -m unittest discover -s tests -v`).
- Static parsing: all 9 Python files and all 5 JSON files passed.
- Live China public time endpoint: HTTP 200, code 0.
- Live China public RSA negotiation: passed, both clientId and decrypted secret present. Values were neither printed nor saved.
- Personal account login: completed by user in international App.
- Authenticated US cloud family list, device inventory and device information: PASSED with user session. One Wi-Fi fountain, product 982443e6, firmware 1.0.34.
- Home Assistant 2026.11.3 real runtime: config flow PASSED, 17 entities loaded with valid live states, unload PASSED.
- 15 cloud property reports: normalized values match the 15 corresponding live App panel states.
- Direct cloud controls, hassfest and HACS repository validation: NOT performed.
- Native App indicator control: toggled successfully and restored to its original state; direct API transport remains under investigation.
- US endpoint: authenticated API verified. EU endpoint: NOT live tested.
- GitHub codeowner: @TWei-1101. Planned repository: TWei-1101/miaoxiang-hacs; public repository created; initial source upload prepared.
- Target: Miaoxiang Wi-Fi pet water fountain.
- Main APK version: 1.2.0 (44), parsed from binary AndroidManifest.xml.
- LDPlayer index 0: APK installed successfully; launch intent sent. User login completed. ROOT was temporarily enabled to read only this App cache, then disabled after App restart loops were observed.
- HAR schema helper: synthetic credential-value omission and unrelated-host filtering checks passed.

This is an experimental read-only implementation. It is not a completed device-control integration or a published HACS repository.

- v0.2.0: 7 sensors and 10 binary sensors; read-only status reports polled every 5 minutes.
- No commands sent to change water, heat, restart, reset, or modify UV settings. Indicator was tested through the native App and restored.
- Native Android ADB and the App-owned WebView debugging endpoint were used after Windows capture timed out.
