import asyncio, pytest, httpx
from pathlib import Path
import app as a
from sqlalchemy import create_engine, event


@pytest.fixture
def run(tmp_path, monkeypatch):
    db = str(tmp_path / "test.db")
    pool = create_engine("sqlite:///" + db, connect_args={"check_same_thread": False})
    event.listen(pool, "connect", a.connect)
    monkeypatch.setattr(a, "db", db)
    monkeypatch.setattr(a, "pool", pool)

    def run_case(case):
        async def wrapper():
            async with (
                a.life(a.app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=a.app), base_url="http://test"
                ) as c,
            ):
                assert (await c.get("/api/dashboard")).status_code == 401
                credentials = {
                    "email": "demo@convo.local",
                    "password": Path(db + ".demo.txt").read_text(),
                }
                assert (await c.post("/api/login", json=credentials)).status_code == 200
                await case(c)

        asyncio.run(wrapper())

    return run_case


async def post(c, path, **x):
    r = await c.post("/api/" + path, json=x)
    r.raise_for_status()
    return r.json()


async def send(c, customer, text, **x):
    return await post(c, "inbound", customer=customer, text=text, **x)


async def get(c, path):
    r = await c.get("/api/" + path)
    r.raise_for_status()
    return r.json()


def test_auth_isolation(run):
    async def case(c):
        u = await post(c, "customers", name="Private")
        await post(c, "switch/2")
        assert (await c.get(f"/api/conversations/{u}")).status_code == 404
        assert "Kochi" in (await post(c, "playground", text="Where are you?"))["reply"]
        await post(c, "logout")
        assert (await c.get("/api/dashboard")).status_code == 401
        await post(
            c,
            "login",
            business="Other",
            email="test@example.invalid",
            password="test-only-" + a.uid(),
        )
        assert (await c.post("/api/switch/1")).status_code == 404
        assert not (await get(c, "dashboard"))["knowledge"]

    run(case)


def test_knowledge(run):
    async def case(c):
        await post(c, "knowledge", question="parking permit", answer="Use gate seven")
        r = await post(c, "playground", text="parking permit")
        assert r["reply"] == "Use gate seven" and r["score"] > 0
        await c.delete("/api/knowledge/" + str(r["retrieved"]["id"]))
        assert (await post(c, "playground", text="parking permit"))[
            "action"
        ] == "escalate"
        assert (
            await c.post("/api/upload", files={"file": ("bad.exe", b"abc")})
        ).status_code == 422
        assert (
            await c.post(
                "/api/upload",
                files={"file": ("sample.csv", b"question,answer\nparking,garage")},
            )
        ).json() == 1

    run(case)


def test_workflow_handover_duplicate(run):
    async def case(c):
        u = await post(c, "customers", name="Amy")
        await post(c, "rules", trigger="Lead created", action="tag", value="Warm")
        r, s = await asyncio.gather(
            *(send(c, u, "Interested", key="unique") for _ in range(2))
        )
        assert r["id"] == s["id"] and r["duplicate"] != s["duplicate"]
        path = f"conversations/{u}"
        x = await get(c, path)
        assert (
            x["customer"]["stage"] == "New"
            and x["customer"]["tags"] == "Warm"
            and len(x["messages"]) == 2
        )
        await post(c, path, kind="escalate")
        assert (await send(c, u, "Hello"))["reply"] is None
        await post(c, path, kind="resume")
        assert (await send(c, u, "Hello"))["reply"]

    run(case)


def test_recovery(run):
    async def seed(c):
        u = await post(c, "customers", name="Pat")
        await a.write(a.accept, 1, u, "Hello", "pending")

    async def restart(c):
        await a.queue.join()
        assert (await get(c, "dashboard?source=Local"))["metrics"]["completed"] == 1

    run(seed)
    run(restart)


def test_failure(run, monkeypatch):
    def fail(*args):
        raise ValueError("simulated failure")

    monkeypatch.setattr(a.engine, "answer", fail)

    async def case(c):
        x = await send(c, 1, "Hello")
        assert x["status"] == "Failed" and x["attempts"] == 3

    run(case)


def test_concurrency(run):
    async def case(c):
        async def pair(i):
            u = await post(c, "customers", name=str(i))
            await send(c, u, f"Hello reference Z{i}")
            ans = await asyncio.gather(
                *(send(c, u, "Repeat my reference") for _ in range(3))
            )
            assert all(x["reply"].endswith(f"Z{i}") for x in ans)
            assert [
                x["response"] for x in sorted(ans, key=lambda x: x["id"])
            ] == sorted(x["response"] for x in ans)

        await asyncio.gather(*(pair(i) for i in range(25)))

    run(case)


@pytest.mark.parametrize(
    "text,intent",
    [
        ("Hi", "greeting"),
        ("products", "product"),
        ("price", "pricing"),
        ("in stock", "availability"),
        ("where", "location"),
        ("open", "hours"),
        ("appointment", "appointment"),
        ("buy", "lead"),
        ("broken", "complaint"),
        ("tell me more", "follow-up"),
        ("human", "human"),
        ("bye", "farewell"),
        ("xyz", "unknown"),
    ],
)
def test_intent(text, intent):
    assert (
        a.engine.answer(a.Profile(business="Test").model_dump(), a.Index([]), {}, text)[
            "intent"
        ]
        == intent
    )


def test_followup_actions(run):
    async def case(c):
        u = await post(c, "customers", name="Arun")
        assert "4,500" in (await send(c, u, "Python course price"))["reply"]
        assert "availability" in (await send(c, u, "is it available?"))["reply"]
        await send(c, u, "I prefer evenings")
        assert "pending" in (await send(c, u, "Book an appointment"))["reply"]
        await send(c, u, "I have a complaint")
        assert (await get(c, "tickets"))[0]["c"] == u
        assert (await get(c, "conversations/" + str(u)))["customer"]["state"][
            "preference"
        ] == "evenings"

    run(case)


def test_lab(run):
    async def case(c):
        await post(c, "lab", customers=100, workers=4)
        await asyncio.gather(*a.tasks)
        r = (await get(c, "dashboard"))["runs"][0]
        assert r["status"] == "Passed" and r["peakWorkers"] <= 4

    run(case)
