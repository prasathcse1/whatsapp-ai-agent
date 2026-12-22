import threading, uvicorn, time, subprocess, os

import tempfile

directory = tempfile.TemporaryDirectory()
os.environ["DB"] = os.path.join(directory.name, "browser.db")
os.environ["PASSFILE"] = os.environ["DB"] + ".demo.txt"
server = uvicorn.Server(uvicorn.Config("app:app", port=8765, access_log=False))
t = threading.Thread(target=server.run)
t.start()
try:
    while not server.started and t.is_alive():
        time.sleep(0.1)
    subprocess.run(["node", "browser-test.cjs"], check=True)
finally:
    server.should_exit = True
    t.join()
    directory.cleanup()
