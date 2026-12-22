"""Interactive test-only launcher. No credentials are stored in the repo."""
import getpass
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import threading
import sys
import time
import httpx

import uvicorn


def main():
    os.chdir(Path(__file__).resolve().parent)
    os.environ["DB"] = "electronics.db"
    os.environ["CONVO_MYSQL"] = "0"
    import wa_bridge as wa

    client = Path(".venv/Scripts/cloudflared.exe").resolve()
    if not client.exists():
        raise SystemExit("Run install-tunnel.ps1 first.")
    if "--check" in sys.argv:
        # A disposable challenge-only test, without a database worker or Graph calls.
        cfg = wa.Config("10000000", "919999999999", secrets.token_hex(),
                        secrets.token_hex(), secrets.token_hex(), "v24.0")
        serve(client, wa.webhook(cfg, 0), cfg.verify, True)
        return
    if not Path("electronics.db").is_file():
        raise SystemExit("Start the electronics dashboard first.")
    business = wa.core.txn(wa.setup)
    print("Meta test number only. Use a consenting, verified test recipient.")
    cfg = wa.Config(input("Meta test phone number ID: ").strip(),
                    input("Your verified WhatsApp number with country code (digits only): ").strip(),
                    getpass.getpass("Meta App Secret (hidden): ").strip(),
                    getpass.getpass("Temporary WhatsApp access token (hidden): ").strip(),
                    secrets.token_urlsafe(32),
                    input("Graph version from Meta's sample request (vNN.0): ").strip())
    serve(client, wa.webhook(cfg, business), cfg.verify, False)


def serve(client, api, verify, check):
    passed = threading.Event()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(api, access_log=False, lifespan="off" if check else "on",
                                               proxy_headers=False, limit_concurrency=32))
        tunnel = subprocess.Popen([str(client), "tunnel", "--no-autoupdate", "--protocol", "http2", "--url",
                                   f"http://127.0.0.1:{port}"], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace")
        def monitor():
            for line in tunnel.stdout:
                if check:
                    print(re.sub(r"https?://\S+", "[url]", line[:160]).strip(), flush=True)
                match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                if match:
                    if check:
                        url = match.group()
                        trust = ssl.create_default_context()
                        for _ in range(10):
                            time.sleep(3)
                            try:
                                r = httpx.get(url + "/webhook", verify=trust, params={"hub.mode":"subscribe",
                                    "hub.verify_token":verify, "hub.challenge":"challenge-ok"})
                                if r.text != "challenge-ok":
                                    print("Challenge status", r.status_code, flush=True)
                                    continue
                                if (httpx.get(url + "/api/dashboard", verify=trust).status_code == 404
                                        and httpx.post(url + "/webhook", verify=trust, json={}).status_code == 403):
                                    passed.set()
                                    print("HTTPS challenge passed. Dashboard isolated. Unsigned POST blocked.")
                                break
                            except httpx.HTTPError as error:
                                print(type(error).__name__, str(error.__cause__)[:100], flush=True)
                                continue
                        server.should_exit = True
                        return
                    print("\nMeta callback URL:", match.group()+"/webhook")
                    print("Private verify token:", verify)
                    print("Subscribe to messages. Keep this window open. Ctrl+C stops the tunnel.")
                elif " ERR " in line:
                    print("Tunnel connection error. Check network connectivity.")
            server.should_exit = True
        threading.Thread(target=monitor, daemon=True).start()
        if check:
            timer = threading.Timer(65, tunnel.terminate)
            timer.start()
        try:
            server.run(sockets=[listener])
        finally:
            if check:
                timer.cancel()
            tunnel.terminate()
            tunnel.wait(timeout=10)
        if check and not passed.is_set():
            raise SystemExit("No successful public tunnel check.")


if __name__ == "__main__":
    main()
