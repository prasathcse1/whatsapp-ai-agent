import re, time
from typing import Protocol
from sklearn.feature_extraction.text import TfidfVectorizer


class Knowledge(Protocol):
    def search(self, q: str) -> tuple: ...


class Engine(Protocol):
    def answer(self, p, k, c, q) -> dict: ...


class Index:
    def __init__(self, items):
        self.items = items
        self.electronics = False
        self.appliances = any(i.get("category") == "Appliances" for i in items)
        self.education = any(i.get("category", "").startswith("Education · ") for i in items)
        if items:
            self.v = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b", sublinear_tf=True)
            self.m = self.v.fit_transform(
                [
                    i["question"]
                    + " "
                    + i["question"]
                    + " "
                    + i["answer"]
                    + " tokenplaceholder"
                    for i in items
                ]
            )

    def search(self, q):
        if not self.items:
            return {}, 0
        scores = (self.m @ self.v.transform([q]).T).toarray().ravel()
        return self.items[scores.argmax()], round(float(scores.max()), 4)


patterns = [
    ("human", "human|representative|real person|speak to an agent"),
    ("complaint", "complain\\w*|broken|angry|refund|damaged|not working"),
    ("appointment", "book\\w*|appointment|schedule"),
    ("lead", "interested|buy|enroll?|call me|sign up|contact me|purchase"),
    ("hours", "open|close|timings?|hours|working days"),
    ("location", "where|address|location"),
    ("pricing", "price\\w*|fees?|cost\\w*|how much|pricing|விலை|कीमत"),
    ("availability", "available|availability|stock|slots?"),
    ("farewell", "bye|goodbye|see you"),
    ("follow-up", "what about|tell me more|again|that one|my reference|repeat"),
    ("product", "product\\w*|service\\w*|offer\\w*|course\\w*|catalog|sell"),
    ("greeting", "hello|hi|hey|வணக்கம்|नमस्ते"),
]


class Local:
    def answer(self, p, k: Knowledge, c, q):
        start = time.perf_counter()
        t = " ".join(q.casefold().split())
        intent = next(
            (a for a, b in patterns if re.search(r"(?<!\w)(" + b + r")(?!\w)", t)),
            "unknown",
        )
        state = dict(c.get("state", {}))
        for key, rx in [
            ("name", r"my name is ([\w-]+)"),
            ("ref", r"(?:ref(?:erence)?|order)[ #:-]+([\w-]*\d[\w-]*)"),
            ("preference", r"i prefer ([^.!?]+)"),
        ]:
            m = re.search(rx, q, re.I)
            if m:
                state[key] = m[1][:120]
        topic = state.get("topic", "")
        query = t
        if intent == "follow-up":
            query += " " + topic
        if intent in ("pricing", "availability"):
            subject = re.sub(
                r"\b(price|cost|fees|how|much|available|availability|stock)\b",
                "",
                topic.lower(),
            )
            hints = (
                "price cost fees"
                if intent == "pricing"
                else "available availability stock"
            )
            query += " " + hints + " " + subject
        item, score = k.search(query)
        hit = score >= float(p["threshold"]) and item
        source = "index"
        electronics = getattr(k, "electronics", False)
        if (electronics and intent not in ("human", "appointment", "complaint", "lead", "farewell", "greeting")
                and "reference" not in t and "i prefer" not in t):
            from electronics import lookup
            item, score = lookup(k, t, topic, intent)
            hit = bool(item) and score >= float(p["threshold"])
            if intent not in ("hours", "location") or hit:
                intent = "product" if hit else "unknown"
        if getattr(k, "appliances", False) and intent not in (
            "human", "complaint", "appointment", "farewell"
        ) and "reference" not in t and "i prefer" not in t:
            from electronics import appliance_lookup
            item, score = appliance_lookup(k, t)
            hit = bool(item) and score >= float(p["threshold"])
            if hit:
                intent = "product"
                electronics = True
            elif intent not in ("greeting", "hours", "location", "lead"):
                intent = "unknown"
        if getattr(k, "education", False) and intent not in (
            "human", "complaint", "farewell", "greeting", "appointment"
        ) and "reference" not in t and "i prefer" not in t:
            item, score = education_lookup(k, t)
            hit = bool(item) and score >= float(p["threshold"])
            if hit:
                intent = "product"
                electronics = True
            elif intent not in ("hours", "location", "lead"):
                intent = "unknown"
        if hit and intent == "unknown":
            intent = "product"
        action = ""
        reply = ""
        if intent == "greeting":
            reply = p["welcome"]
            for rx, lang, msg in [
                (r"[஀-௿]", "Tamil", "வணக்கம்! எப்படி உதவலாம்?"),
                (r"[ऀ-ॿ]", "Hindi", "नमस्ते! कैसे मदद करें?"),
            ]:
                if re.search(rx, t) and lang.lower() in p["languages"].lower():
                    reply = msg
        elif intent == "hours":
            reply = p["hours"]
        elif intent == "location":
            reply = p["location"]
        elif intent == "appointment":
            action = "appointment"
            reply = "Your appointment request is pending review."
        elif intent == "complaint":
            action = "ticket"
            reply = "I’ve recorded a support ticket for review."
        elif intent == "lead":
            action = "lead"
            reply = "I’ve saved your enquiry for our sales team."
        elif intent == "human":
            action = "escalate"
            reply = "I’ve routed this conversation to our team."
        elif intent == "farewell":
            action = "resolve"
            reply = "Thanks for visiting " + p["business"] + "!"
        elif intent == "follow-up" and "reference" in t:
            reply = (
                "Your reference is " + state["ref"]
                if state.get("ref")
                else "What is your reference number?"
            )
        elif "i prefer" in t:
            reply = "I’ve noted your preference."
        elif hit:
            reply = item["answer"]
            if electronics:
                from electronics import select_answer
                reply, source = select_answer(q, reply)
            state["topic"] = item["question"]
        elif intent == "product":
            reply = p["products"]
        elif intent in ("pricing", "availability", "follow-up") and not topic:
            reply = "Which product or service do you mean?"
        if not reply:
            action = "escalate"
            reply = p["fallback"]
        name = state.get("name", c.get("name", ""))
        if name:
            reply = name + (", " if p["style"] != "Formal" else " — ") + reply
        if p["style"] == "Warm":
            reply = "👋 " + reply if intent == "greeting" else reply
        return dict(
            source=source,
            intent=intent,
            reply=reply,
            action=action,
            state=state,
            score=score,
            retrieved=item if hit else None,
            ms=round((time.perf_counter() - start) * 1000, 2),
        )


def education_lookup(index, text):
    text = text.casefold()
    for row in index.items:
        if text == row["question"].casefold():
            return row, 1.0
    for pattern, topic in [
        ("scholarships?|financial aid", "scholarships"),
        ("install?ments?|emi", "installments"),
        ("refunds?|cancellation", "refund policy"),
        ("fees?|cost|pricing|price|how much|tuition", "course fees"),
        ("documents?|paperwork", "documents admission"),
        ("eligibility|eligible", "eligibility criteria"),
        ("deadline|last date", "last date apply"),
        ("apply|admissions?|enroll?ment", "apply admission"),
        ("placements?|job guarantee", "placement assistance"),
        ("certificates?|certification", "certificate completion"),
        ("courses available|courses do you offer|list of courses|courses", "courses available"),
    ]:
        if re.search(r"\b(?:" + pattern + r")\b", text):
            return index.search(topic)
    words = [w for w in re.findall(r"\w+", text) if w not in
             "what when where how do does can i you your my a the which is are me about tell for to in".split()]
    if not words:
        return {}, 0
    row, score = index.search(" ".join(words))
    return (row, score) if set(words).intersection(re.findall(r"\w+", row["question"].lower())) else ({}, 0)
