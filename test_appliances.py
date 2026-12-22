import csv
import os
from pathlib import Path

import electronics
from test_app import run, post, get, send


def test_customer_appliances(run, monkeypatch):
    live = os.getenv("LIVE_OLLAMA") == "1"
    if not live:
        monkeypatch.setattr(electronics, "select_answer", lambda q, a: (a, "index"))

    async def case(c):
        await post(c, "profile?create=true", business="electronic")
        target = next(b["b"] for b in (await get(c, "dashboard"))["businesses"]
                      if b["name"] == "electronic")
        await post(c, f"switch/{target}")
        with Path("appliances.csv").open(encoding="utf8") as f:
            for row in csv.DictReader(f):
                await post(c, "knowledge", **row, category="Appliances")
        assert len((await get(c, "dashboard"))["knowledge"]) == 40
        for text, term in [
            ("Hi, I need a fridge", "refrigerator"),
            ("washing machine", "laundry"),
            ("which AC should I buy?", "room"),
            ("How much is a 7 kg washer?", "price"),
            ("is it available?", "stock"),
            ("Can you deliver?", "PIN code"),
            ("What about warranty?", "invoice"),
            ("Can I pay by UPI?", "payment"),
            ("mixer grinder", "jar"),
            ("ceiling fan", "blade"),
            ("LED bulbs", "lumens"),
        ]:
            result = await post(c, "playground", text=text)
            assert term.casefold() in result["reply"].casefold(), (text, result)
            if live:
                assert result["source"] == electronics.MODEL
        for name, text, term in [("Test A", "fridge", "refrigerator"),
                                 ("Test B", "washing machine", "laundry")]:
            customer = await post(c, "customers", name=name, source="Simulator")
            reply = await send(c, customer, text)
            assert term in reply["reply"], reply
            assert "price" in (await send(c, customer, "How much?"))["reply"]
        unknown = await post(c, "playground", text="Do you sell iPhone 99?")
        assert unknown["action"] == "escalate"

    run(case)
