import json
from pathlib import Path
import os
import electronics
import company_chat
from test_app import run, post, get, send


def test_education_switch(run, monkeypatch):
    live = os.getenv("LIVE_OLLAMA") == "1"
    if not live:
        for module in [electronics, company_chat]:
            monkeypatch.setattr(module, "select_answer", lambda q, a: (a, "index"))

    async def case(c):
        await post(c, "profile?create=true", business="electronic", industry="Electronics")
        device = (await get(c, "dashboard"))["b"]
        await post(c, "knowledge", category="Appliances", question="Which refrigerator fridge?",
                   answer="Compare litres and freezer space.")
        await post(c, "profile?create=true", business="Education", industry="Education")
        school = (await get(c, "dashboard"))["b"]
        for row in json.loads(Path("education.json").read_text(encoding="utf8")):
            await post(c, "knowledge", **row)
        dashboard = await get(c,"dashboard")
        assert len(dashboard["knowledge"]) == 60
        for q, word in [("What are the course fees?", "tuition"),
                        ("Do you have scholarships?", "merit"),
                        ("How do I apply for admission?", "application"),
                        ("How do I learn Python?", "variables")]:
            result = await post(c, "company-chat", workspace=school, text=q)
            assert word in result["reply"], (q, result)
            if live:
                assert "Qwen" in result["source"]
        customer = await post(c,"customers",name="Test student",source="Simulator")
        assert "tuition" in (await send(c,customer,"Course fees?"))["reply"]
        assert "Switch" in (await post(c,"company-chat",workspace=school,text="Which fridge?"))["reply"]
        await post(c,f"switch/{device}")
        assert len((await get(c,"dashboard"))["knowledge"]) == 1
        assert "litres" in (await post(c,"company-chat",workspace=device,text="Which fridge?"))["reply"]
        assert "Switch" in (await post(c,"company-chat",workspace=device,text="Course fees?"))["reply"]
        assert (await c.post("/api/company-chat",json={"workspace":school,"text":"fees?"})).status_code == 409
        await post(c,f"switch/{school}")
        assert len((await get(c,"dashboard"))["knowledge"]) == 60
    run(case)
