r"""Run with .venv\Scripts\python.exe check_store.py [--live]"""
import csv
import sys
from unittest.mock import patch
from pathlib import Path
from engine import Local, Index
import electronics

with Path(__file__).with_name("electronics.csv").open(encoding="utf-8-sig") as f:
    rows = [dict(r, category="Electronics") for r in csv.DictReader(f)]
index = Index(rows)
index.electronics = True
profile = dict(threshold=.12, style="Direct", fallback="Check with staff", hours="10 am to 8 pm", location="Chennai", products="Catalog")
agent = Local()
cases = [
    ("How much is the Nova N5?", "14999"),
    ("Is Nova N8 in stock?", "22999"),
    ("Compare N5 and N8", "22999"),
    ("Aero 14 price", "42999"),
    ("Is the Forge 16 available?", "out of stock"),
    ("How much are Echo Buds?", "1799"),
    ("USB C charger", "999"),
    ("Do you deliver?", "₹99"),
    ("Do you accept UPI?", "UPI"),
    ("What is your return policy?", "7 days"),
    ("What is your address?", "Chennai"),
    ("Do you have iPhone 99?", "Check with staff"),
    ("Do you sell iPhone 99?", "Check with staff"),
    ("Do you sell iPhone?", "Check with staff"),
    ("What is the weather?", "Check with staff"),
]
with patch("electronics.select_answer", side_effect=lambda q, a: (a, "index")):
    for query, expected in cases:
        result = agent.answer(profile, index, {}, query)
        assert expected in result["reply"], (query, result)
    state = agent.answer(profile, index, {}, "Nova N5")["state"]
    assert "14999" in agent.answer(profile, index, {"state": state}, "What is the price?")["reply"]
    assert agent.answer(profile, index, {}, "human")["action"] == "escalate"
print(f"Trained on {len(rows)} FAQs. Passed {len(cases)+2} checks.")
if "--live" in sys.argv:
    for q, expected in (cases[0], cases[4], cases[7]):
        result = agent.answer(profile, index, {}, q)
        assert expected in result["reply"] and result.get("source") == electronics.MODEL, result
        print(q, result["reply"], result["source"])
