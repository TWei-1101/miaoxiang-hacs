"""Probe public v5 negotiation only; never uses APK-bundled tokens."""
import asyncio
import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("miaoxiang_api", root / "custom_components/miaoxiang/api.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

def post(url, body, headers):
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)

async def main():
    async def transport(url, body, headers):
        return await asyncio.to_thread(post, url, body, headers)
    client = api.MiaoxiangClient("https://api-cn.uascent-iot.com", "", "", transport)
    await client._negotiate()
    print(json.dumps({"region": "cn", "negotiation": "passed", "client_id_present": bool(client._key["clientId"]), "secret_present": bool(client._key["secret"])}, indent=2))

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as err:
        print(type(err).__name__ + ": negotiation failed (no credentials printed)", file=sys.stderr)
        raise SystemExit(1)
