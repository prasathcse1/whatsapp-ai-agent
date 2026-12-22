import csv
from pathlib import Path

from electronics import CATALOG, appliance_lookup
from engine import Index
from company_chat import answer


def test_india_catalog():
    with Path("appliances.csv").open(encoding="utf-8") as file:
        original = [dict(row, category="Appliances") for row in csv.DictReader(file)]
    index = Index(original + CATALOG)
    for row in CATALOG:
        match, score = appliance_lookup(index, row["question"].casefold())
        assert match == row and score == 1, row["question"]
    for query, term in [
        ("iphone 17 price", "₹99,900"),
        ("how much is boat airdopes 161", "₹1,099"),
        ("samsung washing machine price", "Samsung India"),
        ("is iphone 17 in stock", "confirmed by staff"),
        ("iphone 99 price", "current price"),
        ("graphics card", "graphics memory"),
        ("best gaming laptop", "cooling"),
        ("smartphone", "software support"),
        ("wifi router", "coverage"),
        ("washing machine", "laundry"),
        ("which ac should i buy", "room"),
        ("delivery for a laptop", "PIN code"),
    ]:
        match, score = appliance_lookup(index, query)
        assert score >= .22 and term in match["answer"], (query, match)
    assert "₹" not in appliance_lookup(index, "iphone 17 pro max price")[0]["answer"]
    assert "₹" not in appliance_lookup(index, "iphone 17 512gb price")[0]["answer"]
    assert answer({"threshold":.22},index,"iPhone 17 price","")["source"] == "India price reference"
    other = Index(original)
    assert "₹" not in appliance_lookup(other,"iphone 17 price")[0]["answer"]
