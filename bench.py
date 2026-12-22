import asyncio, json, httpx, app


async def main():
    async with (
        app.life(app.app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app.app), base_url="http://test"
        ) as c,
    ):
        (
            await c.post(
                "/api/login",
                json={
                    "email": "demo@convo.local",
                    "password": open(
                        app.db + ".demo.txt" if app.db != "convo.db" else "demo.txt"
                    ).read(),
                },
            )
        ).raise_for_status()
        (await c.post("/api/lab", json={"workers": 12})).raise_for_status()
        await asyncio.gather(*app.tasks)
        r = (await c.get("/api/dashboard")).json()["runs"][0]
        print(r)
        open("benchmark.json", "w").write(json.dumps(r, indent=2))
        assert r["status"] == "Passed"


if __name__ == "__main__":
    asyncio.run(main())
