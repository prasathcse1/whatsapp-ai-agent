import os, subprocess, time, secrets, sys, threading, webbrowser, urllib.request
from pathlib import Path
from mysql_store import root, port, engine
import uvicorn


def boot():
    exe = Path(
        os.getenv("MYSQLD", r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe")
    )
    if not exe.is_file():
        raise RuntimeError(
            "Install MySQL Community Server 8.0 or set MYSQLD to mysqld.exe"
        )
    root.mkdir(exist_ok=True)
    if (root / "ready").exists():
        from sqlalchemy.exc import OperationalError

        db = engine()
        try:
            with db.connect() as conn:
                conn.exec_driver_sql("SELECT 1")
            return None
        except OperationalError:
            pass
        finally:
            db.dispose()
    data = root / "data"
    base = [
        str(exe),
        "--no-defaults",
        f"--basedir={exe.parent.parent}",
        f"--datadir={data}",
        f"--log-error={root / 'server.log'}",
    ]
    if not data.exists():
        subprocess.run(base + ["--initialize"], check=True)
        (root / "app.secret").write_text(secrets.token_urlsafe(32))
        (root / "admin.secret").write_text(secrets.token_urlsafe(32))
    init = root / "bootstrap.sql"
    params = [
        "--bind-address=127.0.0.1",
        f"--port={port}",
        "--mysqlx=OFF",
        "--skip-log-bin",
        "--character-set-server=utf8mb4",
        "--collation-server=utf8mb4_bin",
        "--innodb-buffer-pool-size=64M",
    ]
    if not (root / "ready").exists():
        admin = (root / "admin.secret").read_text()
        password = (root / "app.secret").read_text()
        init.write_text(f"""ALTER USER 'root'@'localhost' IDENTIFIED BY '{admin}';
CREATE DATABASE IF NOT EXISTS convoscale CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER IF NOT EXISTS 'convoscale'@'127.0.0.1' IDENTIFIED BY '{password}' REQUIRE SSL;
GRANT SELECT,INSERT,UPDATE,DELETE,CREATE,INDEX,REFERENCES ON convoscale.* TO 'convoscale'@'127.0.0.1';
""")
        params.append("--init-file=" + init.as_posix())
    proc = subprocess.Popen(
        base + params, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
    )
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("Check mysql-local/server.log or port 33316")
        try:
            db = engine()
            with db.connect() as conn:
                conn.exec_driver_sql("SELECT 1")
            db.dispose()
            (root / "ready").touch()
            init.unlink(missing_ok=True)
            return proc
        except Exception as exc:
            if _ == 99:
                raise
            time.sleep(0.3)


def stop(proc):
    import pymysql

    if proc is not None and proc.poll() is None:
        conn = pymysql.connect(
            host="127.0.0.1",
            port=port,
            user="root",
            password=(root / "admin.secret").read_text(),
            ssl={"ca": str(root / "data/ca.pem"), "check_hostname": False},
        )
        conn.query("SHUTDOWN")
        conn.close()
        proc.wait(timeout=30)


def show():
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8766/api/health", timeout=2):
                webbrowser.open("http://127.0.0.1:8766")
                return
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    if "--check" not in sys.argv:
        try:
            import json

            with urllib.request.urlopen(
                "http://127.0.0.1:8766/api/health", timeout=1
            ) as response:
                if json.load(response).get("database") == "MySQL":
                    webbrowser.open("http://127.0.0.1:8766")
                    sys.exit(0)
        except (OSError, ValueError):
            pass
    if not Path("convo.db").exists():
        subprocess.run(
            [sys.executable, "-c", "import app; app.txn(app.initialize)"],
            check=True,
            env={k: v for k, v in os.environ.items() if k not in ("CONVO_MYSQL", "DB")},
        )
    os.environ["CONVO_MYSQL"] = "1"
    proc = boot()
    try:
        if "--check" in sys.argv:
            import app

            app.txn(app.initialize)
            print(app.txn(app.rows, "select b,count(*) n from knowledge group by b"))
            app.pool.dispose()
        else:
            threading.Thread(target=show, daemon=True).start()
            uvicorn.run("app:app", host="127.0.0.1", port=8766)
    finally:
        stop(proc)
