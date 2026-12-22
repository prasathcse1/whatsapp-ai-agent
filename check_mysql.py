"""Create an isolated, disposable MySQL data directory for integration checks."""

import tempfile, os, shutil, asyncio, secrets, httpx
from pathlib import Path


async def test():
    import app

    async with (
        app.life(app.app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app.app), base_url="http://test"
        ) as c,
    ):

        async def post(path, **x):
            r = await c.post("/api/" + path, json=x)
            r.raise_for_status()
            return r.json()

        await post(
            "login", email="demo@convo.local", password=Path("demo.txt").read_text()
        )
        assert len((await c.get("/api/dashboard")).json()["knowledge"]) == 13
        await post("lab", customers=1000, workers=12)
        await asyncio.gather(*app.tasks)
        run = (await c.get("/api/dashboard")).json()["runs"][0]
        print(run)
        (original / "mysql-benchmark.json").write_text(
            __import__("json").dumps(run, indent=2)
        )
        assert run["status"] == "Passed"
        pwd = secrets.token_urlsafe(16)
        credentials = dict(
            email="demo-" + secrets.token_hex(6) + "@gmail.com", password=pwd
        )
        await post("login", **credentials, business="Test", dataset="Education")
        await post("logout")
        await post("login", **credentials)
        d = (await c.get("/api/dashboard")).json()
        assert len(d["knowledge"]) == 10 and not d["clients"]
        await post("rules", trigger="Lead created", action="tag", value="Warm")
        u = await post("customers", name="Sana")
        await post("inbound", customer=u, text="Interested")
        r = await post("inbound", customer=u, text="What is in the syllabus?")
        assert "SQLite project" in r["reply"], r
        h = (await c.get("/api/conversations/" + str(u))).json()
        assert h["customer"]["tags"] == "Warm"
        print("MySQL login, dataset, isolation, rules and inbox OK")


if __name__ == "__main__":
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        for f in ("demo-faq.csv", "mysql.sql"):
            shutil.copy(f, tmp)
        os.chdir(tmp)
        import mysql_launch

        proc = mysql_launch.boot()
        try:
            os.environ["CONVO_MYSQL"] = "1"
            asyncio.run(test())
        finally:
            mysql_launch.stop(proc)
            os.chdir(original)
