import os
import company_chat
from engine import Index
from types import SimpleNamespace
from test_app import run, post, get


def test_company_chat(run, monkeypatch):
    if not os.getenv("LIVE_OLLAMA"):
        monkeypatch.setattr(company_chat, "select_answer", lambda q, a: (a, "index"))

    async def case(c):
        assert (await c.post("/api/company-chat", json={"workspace":2,"text":"hello"})).status_code == 409
        for b, city in [(1, "Chennai"), (2, "Kochi")]:
            await post(c, f"switch/{b}")
            reply = await post(c,"company-chat",workspace=b,text="Where are you located?")
            assert city in reply["reply"]
        await post(c,"profile?create=true",business="Store",industry="Electrical appliances")
        await post(c,"knowledge",category="Appliances", question="Which refrigerator fridge?",
                   answer="Compare litres and freezer space.")
        before = await get(c,"dashboard")
        b = before["b"]
        response = await post(c,"company-chat",workspace=b,text="Which fridge?")
        assert "litres" in response["reply"]
        assert "verify" in (await post(c,"company-chat",workspace=b,text="Do you sell phones?"))["reply"]
        if os.getenv("LIVE_OLLAMA"):
            assert "Qwen" in response["source"]
            general = await post(c,"company-chat",workspace=b,text="How does a refrigerator work?")
            assert general["source"].startswith("General") and general["reply"]
        assert before["clients"] == (await get(c,"dashboard"))["clients"]
        await post(c,"logout")
        assert (await c.post("/api/company-chat",json={"workspace":b,"text":"Hello"})).status_code==401
    run(case)


def test_conversational_follow_up(monkeypatch):
    index = Index([dict(category="Appliances", question="Which refrigerator fridge?",
                        answer="Compare litres and freezer space.")])
    calls = []
    def chat(url, **kwargs):
        calls.append(kwargs["json"]["messages"])
        return SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: {"message": {"content": "Consider freezer space."}})
    monkeypatch.setattr(company_chat.httpx, "post", chat)
    history = [SimpleNamespace(question="Which fridge?", reply="How many people?")]
    result = company_chat.answer({"threshold": .22}, index, "Five people", "", history)
    assert result["reply"] == "Consider freezer space."
    assert [m["content"] for m in calls[0][1:]] == ["Which fridge?", "How many people?", "Five people"]
    company_chat.answer({"threshold": .22}, index, "Explain a compressor", "")
    assert len(calls[1]) == 2
    assert company_chat.answer({"threshold": .22}, index, "Do you sell phones?", "")["source"] == "Unverified"
    assert len(calls) == 2
