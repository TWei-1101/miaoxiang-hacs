# Verification — 0.4.0

- 25 offline API, property-model and control tests passed.
- Home Assistant 2026.11.3: real config flow, 23 entity states and unload passed.
- HA switch service: indicator physically changed and restored, with matching device reports.
- Direct WebSocket: newly issued access token, independent connection ID, subscription and WRITE_PROPERTY verified without the emulator.
- UV, AI water change, drinking disturbance and heating: same-value writes received matching final device acknowledgements. Their settings were preserved; changing heating temperature was not tested.
- HA button service: one immediate water-change command executed; device reported state_huanshui=1. Later fresh cloud state returned to 0 with errorCode2=0. No automatic command retry was performed.
- A validation run exposed stale HA water-change state because latest-property timestamps are zero; the implementation now treats zero timestamps as unknown and accepts subsequent fresh snapshots. The original observation run therefore failed its completion assertion; independent latest-state reading verified completion. The pump was not triggered again solely to repeat the test.
- Queue acknowledgement alone is rejected as success. A complete transport message does not clear the command messageId before the device reply arrives; regression covered.
- Latest-property device identity validated; unknown/zero timestamp normalized to None.
- Physical target: Wi-Fi fountain product 982443e6, firmware 1.0.34, international App 1.2.0 (44), US data center.
- Controls supported only on the verified US data center. CN/EU control endpoints are not guessed.
- Official HACS Action and hassfest PASSED on 2026-11-30: https://github.com/TWei-1101/miaoxiang-hacs/actions/runs/46378494861 . Repository description, topics, MIT license and local brand icon added; manifest ordering corrected. This is an experimental HACS custom repository, not a HACS default-list entry.
- Public source excludes APKs, extracted App resources, tokens, diagnostic logs and personal device identifiers.
- GitHub repository: https://github.com/TWei-1101/miaoxiang-hacs

Local-only integration test: tools/check_homeassistant.py. Default loads entities without operating hardware. MIAOXIANG_TEST_CONTROL=1 opts into indicator change-and-restore; MIAOXIANG_TEST_WATER_CHANGE=1 opts into one real water change.

- v0.4.0 live push: an external control connection changed the indicator; the independent HA subscription received the report and updated the switch in 2.31 seconds, without calling the HA control coordinator or requesting an inventory refresh. Original indicator state restored by external connection and received through push.
- v0.4.0 HA config flow, 23 entity states, background-task cancellation and unload passed. Push filtering, reconnect backoff, auth backoff and cancellation covered by offline tests.
- 60-second inventory poll remains independent of live reports. In-flight snapshots do not overwrite newer pushed values. US region enables push; other regions retain polling.
