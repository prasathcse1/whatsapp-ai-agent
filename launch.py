import os, webbrowser, threading, urllib.request, time
import uvicorn


def open_app():
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=2):
                webbrowser.open("http://127.0.0.1:8765")
                return
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    if not os.getenv("NO_BROWSER"):
        threading.Thread(target=open_app, daemon=True).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8765, timeout_keep_alive=10)
