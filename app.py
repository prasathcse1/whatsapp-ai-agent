import os, time, sqlite3, json, hashlib, secrets, hmac, asyncio, io, csv, re, logging, statistics, math, uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Protocol, Literal
from fastapi import FastAPI, HTTPException, Depends, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import create_engine, event
import httpx, aiosqlite
from engine import Local, Index

db = os.getenv("DB", "convo.db")
pool = create_engine(
    "sqlite:///" + db, connect_args={"check_same_thread": False, "timeout": 15}
)


@event.listens_for(pool, "connect")
def connect(c, _):
    c.row_factory = sqlite3.Row
    c.execute("pragma foreign_keys=on")
    c.execute("pragma synchronous=normal")


MYSQL = os.getenv("CONVO_MYSQL") == "1"
if MYSQL:
    from mysql_store import Store, engine as mysql_engine

    pool = mysql_engine()
COOKIE = "mysql_sid" if MYSQL else "sid"


def rows(d, q, *a):
    return list(map(dict, d.execute(q, a)))


def one(d, q, *a):
    return next(iter(rows(d, q, *a)), {})


def uid():
    return uuid.uuid4().hex


def now():
    return time.time()


def check(x, msg="Not found", code=404):
    if not x:
        raise HTTPException(code, msg)


def hashpw(p, s):
    return hashlib.scrypt(p.encode(), salt=s.encode(), n=16384, r=8, p=1).hex()


class Profile(BaseModel):
    model_config = ConfigDict(str_max_length=2000, str_strip_whitespace=True)
    business: str = Field(min_length=1)
    industry: str = ""
    description: str = ""
    products: str = ""
    hours: str = ""
    location: str = ""
    contact: str = ""
    agent: str = "Iris"
    style: Literal["Warm", "Formal", "Direct"] = "Warm"
    welcome: str = "Welcome! How can I help?"
    fallback: str = "I’ll ask a team member to help with this."
    languages: str = "English, Tamil, Hindi"
    threshold: float = Field(0.22, ge=0.01, le=1)


def workspace(d, u, p):
    b = d.execute(
        "insert into businesses(profile) values(?)", (p.model_dump_json(),)
    ).lastrowid
    d.execute("insert into memberships values(?,?)", (u, b))
    return b


def initialize(d):
    if MYSQL:
        d.setup()
    else:
        d.execute("pragma journal_mode=wal")
        d.executescript("""
     create table if not exists users(id integer primary key,email text unique,salt text,password text);
     create table if not exists businesses(id integer primary key,profile text);
     create table if not exists memberships(u references users(id),b references businesses(id),primary key(u,b));
     create table if not exists sessions(token text primary key,u,b,expires real,foreign key(u,b) references memberships(u,b));
     create table if not exists knowledge(id integer primary key,b references businesses(id),question text,answer text,category text,enabled integer,created real default(unixepoch()));
     create table if not exists customers(id integer primary key,b references businesses(id),name text,phone text,tags text default '',source text,stage text default '',created real default(unixepoch()),unique(b,id));
     create table if not exists conversations(c integer primary key references customers(id),state text default '{}',intent text default '',status text default 'Open',owner text default '',unread integer default 0,last real,version integer default 0);
     create table if not exists messages(id integer primary key,b,c,role text,body text,ts real,key text,intent text,unique(b,key),foreign key(b,c) references customers(b,id));
     create index if not exists history on messages(c,id);
     create table if not exists jobs(id integer primary key references messages(id),status text,start real,end real,attempts integer default 0,response integer references messages(id),peak integer);
     create index if not exists pending on jobs(status,id);
     create table if not exists actions(id integer primary key,b,c,kind text,value text,ts real,foreign key(b,c) references customers(b,id));
     create index if not exists actionlist on actions(b,c);
     create table if not exists rules(id integer primary key,b references businesses(id),trigger text,condition text,action text,value text);
     create table if not exists runs(id text primary key,b references businesses(id),report text,ts real);
     """)
        d.execute(
            "create table if not exists dataset_versions(version text primary key)"
        )
    d.execute(
        "update runs set report=json_set(report,'$.status','Interrupted') where json_extract(report,'$.status')='Running'"
    )
    if not one(d, "select id from users"):
        s = uid()
        pwd = secrets.token_urlsafe(9)
        with open(db + ".demo.txt" if db != "convo.db" else "demo.txt", "w") as f:
            f.write(pwd)
        d.execute(
            "insert into users values(1,'demo@convo.local',?,?)", (s, hashpw(pwd, s))
        )
        for name, industry, product, hours, city, price, faq, ans in [
            (
                "Fern Academy",
                "Education",
                "Python course",
                "Mon–Fri · 9 am to 5 pm",
                "Chennai",
                "₹4,500",
                "Do you provide certificates?",
                "A certificate is included after the final assessment.",
            ),
            (
                "Loom & Leaf",
                "Retail",
                "Linen tote",
                "Daily · 10 am to 8 pm",
                "Kochi",
                "₹850",
                "How long is delivery?",
                "Delivery takes 3–5 business days.",
            ),
            (
                "Harbor Cycles",
                "Local services",
                "Bike tune-up",
                "Tue–Sun · 8 am to 6 pm",
                "Pune",
                "₹600",
                "Do you repair brakes?",
                "Yes, bring your bike to the workshop for inspection.",
            ),
        ]:
            b = workspace(
                d,
                1,
                Profile(
                    business=name,
                    industry=industry,
                    products=product,
                    hours=hours,
                    location=city,
                    contact="hello@example.invalid",
                    welcome=f"Welcome to {name}. Ask me about our {product}.",
                ),
            )
            for q, a in [
                (
                    product + " price cost fees how much",
                    product + " costs " + price + ".",
                ),
                (faq, ans),
                (
                    product + " available availability",
                    product + " availability is checked on request.",
                ),
            ]:
                d.execute(
                    "insert into knowledge(b,question,answer,category,enabled) values(?,?,?,'General',1)",
                    (b, q, a),
                )
            for i, (q, a) in enumerate(
                [
                    ("When are you open?", hours),
                    (faq, ans),
                    ("Where are you?", city),
                    (
                        "I'm interested in " + product,
                        "I’ve saved your enquiry for our sales team.",
                    ),
                ]
            ):
                c = customer(
                    d, b, ["Maya Roy", "Arun Das", "Nila Sen", "Sam Lee"][i], "", "Seed"
                )
                stamp = now() - (4 - i) * 600
                message(d, b, c, "Customer", q, stamp)
                message(d, b, c, "Agent", a, stamp + 1)
                d.execute(
                    "update conversations set intent=?,last=?,unread=? where c=?",
                    (["hours", "product", "location", "lead"][i], stamp + 1, i % 2, c),
                )
                if i == 3:
                    action(d, b, c, "lead", q)

    if one(
        d, "select id from users where id=1 and email='demo@convo.local'"
    ) and not one(d, "select version from dataset_versions where version='faq1'"):
        with open("demo-faq.csv", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                b = int(row["business"])
                if one(d, "select b from memberships where u=1 and b=?", b) and not one(
                    d,
                    "select id from knowledge where b=? and question=?",
                    b,
                    row["question"],
                ):
                    d.execute(
                        "insert into knowledge(b,question,answer,category,enabled) values(?,?,?,?,1)",
                        (b, row["question"], row["answer"], row["category"]),
                    )
        d.execute("insert into dataset_versions values('faq1')")


writer = ThreadPoolExecutor(1)


def txn(fn, *a):
    d = pool.raw_connection()
    try:
        result = fn(Store(d) if MYSQL else d, *a)
        d.commit()
        return result
    except:
        d.rollback()
        raise
    finally:
        d.close()


async def write(fn, *a):
    return await asyncio.get_running_loop().run_in_executor(writer, txn, fn, *a)


async def read(fn, *a):
    return await asyncio.to_thread(txn, fn, *a)


def profile(d, b):
    return json.loads(one(d, "select profile from businesses where id=?", b)["profile"])


def customer(d, b, name, phone, source):
    c = d.execute(
        "insert into customers(b,name,phone,source) values(?,?,?,?)",
        (b, name, phone, source),
    ).lastrowid
    d.execute("insert into conversations(c,last) values(?,?)", (c, now()))
    action(d, b, c, "profile", name)
    automate(d, b, c, ["New customer"], "")
    return c


def get(d, b, c):
    x = one(
        d, "select * from customers join conversations on c=id where b=? and id=?", b, c
    )
    check(x)
    x["state"] = json.loads(x["state"])
    return x


def message(d, b, c, role, body, ts=None, key=None):
    return d.execute(
        "insert into messages(b,c,role,body,ts,key) values(?,?,?,?,?,?)",
        (b, c, role, body, ts or now(), key),
    ).lastrowid


stages = ["New", "Contacted", "Qualified", "Interested", "Converted", "Lost"]


def action(d, b, c, kind, v):
    if kind == "lead":
        if not d.execute(
            "update customers set stage='New' where id=? and stage=''", (c,)
        ).rowcount:
            return False
    if kind == "stage":
        d.execute("update customers set stage=? where id=?", (v, c))
    if kind == "tag":
        d.execute(
            "update customers set tags=trim(tags||', '||?,', ') where id=?", (v, c)
        )
    if kind in ("escalate", "resolve", "resume"):
        d.execute(
            "update conversations set status=?,version=version+1 where c=?",
            ({"escalate": "Human", "resolve": "Resolved", "resume": "Open"}[kind], c),
        )
    if kind == "reply":
        message(d, b, c, "Rule", v)
    d.execute(
        "insert into actions(b,c,kind,value,ts) values(?,?,?,?,?)",
        (b, c, kind, v, now()),
    )
    return True


def automate(d, b, c, events, intent):
    rules = rows(d, "select * from rules where b=?", b)
    seen = set()
    for e in events:
        for r in rules:
            if (
                r["id"] in seen
                or r["trigger"] != e
                or r["condition"]
                and r["condition"] != intent
            ):
                continue
            seen.add(r["id"])
            if action(d, b, c, r["action"], r["value"]) and r["action"] == "lead":
                events.append("Lead created")


class Provider(Protocol):
    def send(self, d, b, c, text): ...


class Simulated:
    def send(self, d, b, c, text):
        return message(d, b, c, "Agent", text)


class Tools(Protocol):
    def __call__(self, d, b, c, kind, v): ...


class Queue(Protocol):
    async def put(self, x): ...
    async def get(self): ...


provider = Simulated()
engine = Local()
electronics_business = None
tools: Tools = action
indexes = {}


def rebuild(d, b):
    index = Index(rows(d, "select * from knowledge where b=? and enabled=1", b))
    index.electronics = b == electronics_business
    return index


def accept(d, b, c, q, key):
    prev = one(d, "select id,c,body from messages where b=? and key=?", b, key)
    if prev:
        check(prev["c"] == c and prev["body"] == q, "Conflicting message ID", 409)
        return prev["id"], True
    get(d, b, c)
    i = message(d, b, c, "Customer", q, key=key)
    d.execute("insert into jobs(id,status) values(?,'Pending')", (i,))
    return i, False


def finish(d, b, c, i, x, r, q, start, peak, attempt):
    current = get(d, b, c)
    out = None
    if current["status"] != "Human" and current["version"] == x["version"]:
        events = ["Inbound", "Intent"]
        if current["status"] == "Resolved":
            action(d, b, c, "resume", "Reactivated")
        a = r["action"]
        if a:
            made = tools(d, b, c, a, q)
            if a == "lead" and made:
                events.append("Lead created")
            if a == "resolve":
                events.append("Resolved")
            if a == "ticket":
                events.append("Complaint")
        if r["state"].get("preference") != x["state"].get("preference"):
            action(d, b, c, "preference", r["state"]["preference"])
        out = provider.send(d, b, c, r["reply"])
        automate(d, b, c, events, r["intent"])
    else:
        r = {"intent": "human", "state": current["state"]}
    d.execute(
        "update conversations set state=?,intent=?,unread=1,last=? where c=?",
        (json.dumps(r["state"]), r["intent"], now(), c),
    )
    d.execute("update messages set intent=? where id=?", (r["intent"], i))
    d.execute(
        "update jobs set status='Completed',start=?,end=?,attempts=?,response=?,peak=? where id=?",
        (start, now(), attempt, out, peak, i),
    )


def failed(d, i, start):
    d.execute(
        "update jobs set status='Failed',attempts=3,start=?,end=? where id=?",
        (start, now(), i),
    )


workers = max(1, min(32, int(os.getenv("WORKERS", "12"))))
capacity = max(32, int(os.getenv("QUEUE", "4096")))
from collections import deque

lanes = {}
admitting = 0
active = {}
limits = {}
waiting = {}


async def worker():
    while True:
        i, b, c, q = await queue.get()
        try:
            if lanes[c]:
                async with limits.setdefault(b, asyncio.Semaphore(workers)):
                    active[b] = active.get(b, 0) + 1
                    peak = active[b]
                    start = now()
                    try:
                        for attempt in range(1, 4):
                            try:
                                x, p = await read(
                                    lambda d: (get(d, b, c), profile(d, b))
                                )
                                if start - x["last"] > 1800:
                                    x["state"] = {}
                                r = await asyncio.to_thread(
                                    engine.answer, p, indexes[b], x, q
                                )
                                await write(
                                    finish, b, c, i, x, r, q, start, peak, attempt
                                )
                                break
                            except Exception:
                                logging.exception(
                                    json.dumps(dict(job=i, attempt=attempt))
                                )
                                if attempt == 3:
                                    await write(failed, i, start)
                                else:
                                    await asyncio.sleep(0.05 * attempt)
                    finally:
                        active[b] -= 1
        finally:
            if i in waiting:
                waiting.pop(i).set_result(True)
            # Schedule only the next turn so a single busy sender cannot occupy the pool.
            lanes[c].popleft()
            if lanes[c]:
                queue.put_nowait(lanes[c][0])
            else:
                del lanes[c]
            queue.task_done()


async def enqueue(i, b, c, q):
    waiting[i] = asyncio.get_running_loop().create_future()
    lane = lanes.setdefault(c, deque())
    lane.append((i, b, c, q))
    if len(lane) == 1:
        await queue.put(lane[0])


tasks = set()


@asynccontextmanager
async def life(app):
    global queue
    queue = asyncio.Queue(capacity)
    lanes.clear()
    limits.clear()
    indexes.clear()
    await write(initialize)
    for x in await read(rows, "select id from businesses"):
        indexes[x["id"]] = await read(rebuild, x["id"])
    ws = [asyncio.create_task(worker()) for _ in range(workers)]
    for m in await read(
        rows,
        "select id,b,c,body from messages join jobs using(id) where status='Pending' order by id",
    ):
        while len(waiting) >= capacity:
            await asyncio.wait(
                list(waiting.values()), return_when=asyncio.FIRST_COMPLETED
            )
        await enqueue(*m.values())
    yield
    for t in list(tasks):
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await queue.join()
    for w in ws:
        w.cancel()
    await asyncio.gather(*ws, return_exceptions=True)
    pool.dispose()


from fastapi.openapi.docs import get_swagger_ui_html

app = FastAPI(title="ConvoScale AI", lifespan=life, docs_url=None, redoc_url=None)


@app.get("/docs", include_in_schema=False)
async def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="ConvoScale API",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css",
        swagger_favicon_url="data:,",
    )


from starlette.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "test"]
)


@app.get("/api/health")
async def health():
    if MYSQL:
        await read(one, "select 1")
        return {"ok": True, "workers": workers, "database": "MySQL"}
    async with aiosqlite.connect(db) as d:
        await d.execute("select 1")
    return {"ok": True, "workers": workers}


class Login(BaseModel):
    dataset: Literal["Empty", "Education", "Retail", "Bicycle service"] = "Empty"
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    business: str = Field("", max_length=120)


def login(d, x):
    email = x.email.lower().strip()
    user = one(d, "select * from users where email=?", email)
    if x.business:
        check(
            re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) and x.business.strip(),
            "Enter a valid email and business name",
            422,
        )
        check(not user, "Email already registered", 409)
        s = uid()
        u = d.execute(
            "insert into users(email,salt,password) values(?,?,?)",
            (email, s, hashpw(x.password, s)),
        ).lastrowid
        b = workspace(
            d,
            u,
            Profile(
                business=x.business.strip(),
                industry=x.dataset if x.dataset != "Empty" else "",
            ),
        )
        if x.dataset != "Empty":
            group = ["Empty", "Education", "Retail", "Bicycle service"].index(x.dataset)
            with open("demo-faq.csv", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if int(row["business"]) == group:
                        d.execute(
                            "insert into knowledge(b,question,answer,category,enabled) values(?,?,?,?,1)",
                            (
                                b,
                                row["question"],
                                row["answer"],
                                "Sample · " + row["category"],
                            ),
                        )
        indexes[b] = rebuild(d, b)
    else:
        check(
            user
            and hmac.compare_digest(hashpw(x.password, user["salt"]), user["password"]),
            "Invalid credentials",
            401,
        )
        u = user["id"]
        b = one(d, "select b from memberships where u=? order by b", u)["b"]
    token = secrets.token_urlsafe(32)
    d.execute("insert into sessions values(?,?,?,?)", (token, u, b, now() + 86400))
    return token


@app.post("/api/login")
async def signin(x: Login, response: Response):
    response.set_cookie(COOKIE, await write(login, x), httponly=True, samesite="strict")
    return True


async def auth(request: Request):
    s = await read(
        one,
        "select * from sessions where token=? and expires>?",
        request.cookies.get(COOKIE),
        now(),
    )
    check(s, "Sign in again", 401)
    return s


A = Depends(auth)


@app.post("/api/logout")
async def logout(response: Response, s=A):
    await write(
        lambda d: (
            d.execute("delete from sessions where token=?", (s["token"],)).rowcount
        )
    )
    response.delete_cookie(COOKIE)


@app.post("/api/switch/{b}")
async def switch(b: int, s=A):
    check(await read(one, "select b from memberships where b=? and u=?", b, s["u"]))
    await write(
        lambda d: (
            d.execute("update sessions set b=? where token=?", (b, s["token"])).rowcount
        )
    )


@app.post("/api/profile")
async def update(x: Profile, create: bool = False, s=A):
    if create:
        b = await write(workspace, s["u"], x)
        indexes[b] = Index([])
        await switch(b, s)
    else:
        await write(
            lambda d: (
                d.execute(
                    "update businesses set profile=? where id=?",
                    (x.model_dump_json(), s["b"]),
                ).rowcount
            )
        )


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=3000, pattern=r"\S")


class Incoming(Text):
    customer: int
    key: str = Field(default_factory=uid, min_length=1, max_length=100)


rates = {}


def status(d, b, i):
    return one(
        d,
        "select j.*,m.c,a.body reply from jobs j join messages m on m.id=j.id left join messages a on a.id=j.response where m.b=? and j.id=?",
        b,
        i,
    )


@app.post("/api/inbound")
async def inbound(x: Incoming, s=A):
    global admitting
    b = s["b"]
    second = int(now())
    if rates.get(b, [0])[0] != second:
        rates[b] = [second, 0]
    rates[b][1] += 1
    check(
        rates[b][1] <= int(os.getenv("RATE", "5000"))
        and admitting + len(waiting) < capacity,
        "Busy, retry later",
        429,
    )
    admitting += 1

    async def persist():
        global admitting
        try:
            i, dup = await write(accept, b, x.customer, x.text, x.key)
            if not dup:
                await enqueue(i, b, x.customer, x.text)
            return i, dup
        finally:
            admitting -= 1

    i, dup = await asyncio.shield(persist())
    if i in waiting:
        try:
            await asyncio.wait_for(asyncio.shield(waiting[i]), 60)
        except asyncio.TimeoutError:
            pass
    return {**await read(status, b, i), "duplicate": dup}


@app.get("/api/jobs/{i}")
async def job(i: int, s=A):
    r = await read(status, s["b"], i)
    check(r)
    return r


class Contact(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field("", max_length=80)
    source: Literal["Manual", "Simulator"] = "Manual"


@app.post("/api/customers")
async def add(x: Contact, s=A):
    return await write(customer, s["b"], x.name, x.phone, x.source)


@app.get("/api/conversations/{c}")
async def history(c: int, s=A):
    b = s["b"]
    return await read(
        lambda d: dict(
            customer=get(d, b, c),
            messages=rows(
                d,
                "select m.*,j.status as processing from messages m left join jobs j using(id) where m.b=? and m.c=? order by m.id",
                b,
                c,
            ),
            actions=rows(
                d, "select * from actions where b=? and c=? order by id desc", b, c
            ),
        )
    )


class Change(BaseModel):
    kind: Literal[
        "escalate",
        "resume",
        "resolve",
        "lead",
        "stage",
        "tag",
        "note",
        "assign",
        "manual",
        "read",
        "ticket",
        "task",
    ]
    value: str = Field("", max_length=3000)


def change(d, b, c, x):
    y = get(d, b, c)
    k = x.kind
    v = x.value.strip()
    if k == "read":
        d.execute("update conversations set unread=0 where c=?", (c,))
        return
    if k == "stage":
        check(v in stages, "Bad stage", 422)
    if k in ("manual", "note", "tag"):
        check(v, "Text required", 422)
    if k == "manual":
        message(d, b, c, "Human", v)
        d.execute("update conversations set last=? where c=?", (now(), c))
    if k == "assign":
        d.execute("update conversations set owner=? where c=?", (v, c))
    if action(d, b, c, k, v) and k in ("lead", "resolve"):
        automate(d, b, c, ["Lead created" if k == "lead" else "Resolved"], y["intent"])


@app.post("/api/conversations/{c}")
async def edit(c: int, x: Change, s=A):
    return await write(change, s["b"], c, x)


class Entry(BaseModel):
    id: int = 0
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=8000)
    category: str = Field("General", max_length=180)
    enabled: bool = True


def knowledge(d, b, entries):
    for x in entries:
        if x.id:
            check(
                d.execute(
                    "update knowledge set question=?,answer=?,category=?,enabled=? where b=? and id=?",
                    (x.question, x.answer, x.category, x.enabled, b, x.id),
                ).rowcount
            )
        else:
            d.execute(
                "insert into knowledge(b,question,answer,category,enabled) values(?,?,?,?,?)",
                (b, x.question, x.answer, x.category, x.enabled),
            )
    return rebuild(d, b)


@app.post("/api/knowledge")
async def save(x: Entry, s=A):
    b = s["b"]
    indexes[b] = await write(knowledge, b, [x])


@app.post("/api/playground")
async def test_question(x: Text, s=A):
    b = s["b"]
    return await asyncio.to_thread(
        engine.answer, await read(profile, b), indexes[b], {}, x.text
    )


class ChatTurn(BaseModel):
    question: str = Field(max_length=600)
    reply: str = Field(max_length=900)


class CompanyQuestion(Text):
    workspace: int
    previous: str = Field("", max_length=3000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=3)


@app.post("/api/company-chat")
async def company_chat(x: CompanyQuestion, s=A):
    from company_chat import answer
    b = s["b"]
    check(x.workspace == b, "Workspace changed. Refresh before continuing.", 409)
    return await asyncio.to_thread(answer, await read(profile, b), indexes[b],
                                   x.text.strip(), x.previous, x.history)


def parse(data, name, contacts):
    ext = name.lower().split(".")[-1]
    if contacts or ext == "csv":
        data = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        if data and data[0][0].lower() in ("name", "question"):
            data.pop(0)
        if not 0 < len(data) <= 500:
            raise ValueError
        if contacts:
            return [Contact(name=a, phone=b) for a, b in data]
        return [Entry(question=a, answer=b, category=name) for a, b in data]
    if ext == "pdf":
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(data))
        if len(pdf.pages) > 40:
            raise ValueError
        body = "\n".join(p.extract_text() for p in pdf.pages)
    elif ext == "txt":
        body = data.decode("utf-8-sig")
    else:
        raise ValueError
    body = re.sub(r"<[^>]*>|\x00", "", body).strip()
    if not body or len(body) > 150000:
        raise ValueError
    return [
        Entry(question=body[i : i + 90], answer=body[i : i + 900], category=name)
        for i in range(0, len(body), 900)
    ]


@app.post("/api/upload")
async def upload(file: UploadFile, contacts: bool = False, s=A):
    data = await file.read(2000001)
    check(len(data) <= 2000000, "2 MB maximum", 413)
    try:
        items = await asyncio.to_thread(parse, data, file.filename, contacts)
    except Exception:
        raise HTTPException(422, "Invalid document or two-column CSV")
    b = s["b"]
    if contacts:
        await write(
            lambda d: [customer(d, b, x.name, x.phone, "Import") for x in items]
        )
    else:
        indexes[b] = await write(knowledge, b, items)
    return len(items)


class Rule(BaseModel):
    trigger: Literal[
        "New customer", "Inbound", "Intent", "Lead created", "Complaint", "Resolved"
    ]
    condition: str = Field("", max_length=40)
    action: Literal["reply", "tag", "lead", "stage", "ticket", "escalate", "task"]
    value: str = Field("", max_length=1000)


@app.post("/api/rules")
async def rule(x: Rule, s=A):
    check(
        x.value.strip() or x.action in ("lead", "ticket", "escalate"),
        "Value required",
        422,
    )
    if x.action == "stage":
        check(x.value in stages, "Invalid lead stage", 422)
    await write(
        lambda d: (
            d.execute(
                "insert into rules(b,trigger,condition,action,value) values(?,?,?,?,?)",
                (s["b"], x.trigger, x.condition, x.action, x.value),
            ).rowcount
        )
    )


@app.delete("/api/{table}/{i}")
async def remove(table: Literal["knowledge", "rules"], i: int, s=A):
    b = s["b"]
    check(
        await write(
            lambda d: (
                d.execute(
                    "delete from " + table + " where b=? and id=?", (b, i)
                ).rowcount
            )
        )
    )
    if table == "knowledge":
        indexes[b] = await read(rebuild, b)


def stats(data):
    times = sorted(
        (r["end"] - r["ts"]) * 1000 for r in data if r["status"] == "Completed"
    )

    def mean(a):
        return round(statistics.mean(a), 2) if a else None

    def pct(p):
        return round(times[math.ceil(len(times) * p) - 1], 2) if times else None

    return dict(
        received=len(data),
        completed=len(times),
        failed=sum(r["status"] == "Failed" for r in data),
        pending=sum(r["status"] == "Pending" for r in data),
        averageMs=mean(times),
        p50Ms=pct(0.5),
        p95Ms=pct(0.95),
        p99Ms=pct(0.99),
        queueMs=mean([(r["start"] - r["ts"]) * 1000 for r in data if r["start"]]),
        processingMs=mean([(r["end"] - r["start"]) * 1000 for r in data if r["end"]]),
        peakWorkers=max([r["peak"] or 0 for r in data] + [0]),
    )


def dashboard(d, s, source):
    b = s["b"]
    clients = rows(
        d,
        "select * from customers join conversations on id=c where b=? and source not like 'Lab%' order by last desc",
        b,
    )
    subset = [x for x in clients if (x["source"] == "Seed") == (source == "Seed")]
    data = rows(
        d,
        "select ts,role,m.intent,j.* from messages m join customers u on u.id=m.c left join jobs j on m.id=j.id where m.b=? and u.source not like 'Lab%' and (u.source='Seed')=? order by ts",
        b,
        source == "Seed",
    )
    jobs = [r for r in data if r["status"]]
    metrics = stats(jobs)
    metrics.update(
        customers=len(subset),
        conversations=len(subset),
        active=sum(
            x["last"] > now() - 1800 and x["status"] != "Resolved" for x in subset
        ),
        incoming=sum(r["role"] == "Customer" for r in data),
        outgoing=sum(r["role"] != "Customer" for r in data),
        leads=sum(bool(x["stage"]) for x in subset),
        handovers=one(
            d,
            "select count(*) n from actions a join customers u on a.c=u.id where a.b=? and kind='escalate' and source not like 'Lab%' and (source='Seed')=?",
            b,
            source == "Seed",
        )["n"],
        autoResolved=sum(
            r["intent"] == "farewell" and bool(r["response"]) for r in jobs
        ),
        perSecond60s=round(sum((r["end"] or 0) > now() - 60 for r in jobs) / 60, 3),
    )
    return dict(
        b=b,
        database="MySQL" if MYSQL else "SQLite",
        profile=profile(d, b),
        businesses=rows(
            d,
            "select b,json_extract(profile,'$.business') name from memberships join businesses on id=b where u=?",
            s["u"],
        ),
        clients=clients,
        knowledge=rows(d, "select * from knowledge where b=? order by id desc", b),
        rules=rows(d, "select * from rules where b=?", b),
        actions=rows(
            d,
            "select a.*,name from actions a join customers on customers.id=c where a.b=? and source not like 'Lab%' order by a.id desc limit 80",
            b,
        ),
        metrics=metrics,
        series=[
            [
                r["ts"],
                r["role"],
                round((r["end"] - r["ts"]) * 1000) if r["end"] else None,
                r["status"],
            ]
            for r in data[-2000:]
        ],
        runs=[
            json.loads(x["report"])
            for x in rows(
                d, "select report from runs where b=? order by ts desc limit 20", b
            )
        ],
        workers=workers,
    )


@app.get("/api/dashboard")
async def home(source: str = "Seed", s=A):
    return await read(dashboard, s, source)


@app.get("/api/leads")
async def leads(s=A):
    return await read(
        rows,
        "select * from customers where b=? and stage!='' and source not like 'Lab%'",
        s["b"],
    )


@app.get("/api/tickets")
async def tickets(s=A):
    return await read(
        rows,
        "select a.* from actions a join customers u on a.c=u.id where a.b=? and kind='ticket' and source not like 'Lab%'",
        s["b"],
    )


class Lab(BaseModel):
    customers: Literal[100, 250, 500, 1000, 2000] = 1000
    turns: int = Field(3, ge=3, le=10)
    interval: int = Field(0, ge=0, le=3000)
    workers: int = Field(8, ge=1, le=32)
    scenario: Literal["Mixed", "Context"] = "Mixed"


def report(d, id, r):
    d.execute("update runs set report=? where id=?", (json.dumps(r), id))


def validate(d, b, id, n, turns):
    data = rows(
        d,
        "select j.*,m.ts,m.c,m.key,a.c recipient,a.body,a.role from messages m join jobs j on m.id=j.id left join messages a on a.id=j.response join customers u on m.c=u.id where m.b=? and u.source=? order by m.id",
        b,
        "Lab" + id,
    )
    clients = rows(
        d,
        "select id,name,(select count(*) from actions where c=customers.id and kind='lead') leads from customers where b=? and source=?",
        b,
        "Lab" + id,
    )
    groups = {x["id"]: [] for x in clients}
    for r in data:
        groups[r["c"]].append(r)
    valid = 0
    for x in clients:
        group = groups[x["id"]]
        name = x["name"]
        if (
            len(group) == turns
            and x["leads"] == 1
            and all(
                r["recipient"] == x["id"]
                and r["key"] == id + name + "-" + str(j)
                and re.findall(r"\bV\d+\b", r["body"]) == [name]
                and (j != turns - 1 or r["body"].endswith("X" + name[1:]))
                and (not j or group[j - 1]["response"] < r["id"])
                for j, r in enumerate(group)
            )
        ):
            valid += 1
    return dict(
        **stats(data), established=sum(bool(g) for g in groups.values()), verified=valid
    )


running = set()


async def benchmark(s, id, x, r):
    b = s["b"]
    token = uid()
    start = time.perf_counter()
    limits[b] = asyncio.Semaphore(x.workers)
    try:

        def setup(d):
            d.execute(
                "insert into sessions values(?,?,?,?)", (token, s["u"], b, now() + 7200)
            )
            return [
                customer(d, b, "V" + str(i), "", "Lab" + id) for i in range(x.customers)
            ]

        ids = await write(setup)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            cookies={COOKIE: token},
        ) as client:

            async def turn(i, c, j):
                name = "V" + str(i)
                q = (
                    f"My name is {name}, interested in buying, reference X{i}"
                    if not j
                    else "Repeat my reference"
                    if j == x.turns - 1
                    else [
                        "When are you open?",
                        "Where are you?",
                        "What products do you offer?",
                        "Hello",
                    ][i % 4]
                    if x.scenario == "Mixed"
                    else "Repeat my reference"
                )
                payload = dict(customer=c, text=q, key=id + name + "-" + str(j))
                a = await client.post("/api/inbound", json=payload)
                if a.status_code != 200 or a.json()["status"] != "Completed":
                    return False
                if not j:
                    dup = await client.post("/api/inbound", json=payload)
                    return (
                        dup.status_code == 200
                        and dup.json()["duplicate"]
                        and dup.json()["id"] == a.json()["id"]
                    )
                return True

            errors = 0
            for j in range(x.turns):
                if j:
                    await asyncio.sleep(x.interval / 1000)
                results = await asyncio.gather(
                    *(turn(i, c, j) for i, c in enumerate(ids)), return_exceptions=True
                )
                errors += sum(a is not True for a in results)
                r.update(rounds=j + 1, requestErrors=errors)
                await write(report, id, r)
        duration = time.perf_counter() - start
        r.update(await read(validate, b, id, x.customers, x.turns))
        r.update(
            seconds=round(duration, 3),
            perSecond=round(r["completed"] / duration, 2),
            successPercent=round(100 * r["completed"] / (x.customers * x.turns), 2),
            status="Passed"
            if not errors
            and r["verified"] == x.customers
            and r["completed"] == x.customers * x.turns
            else "Failed",
        )
    except Exception:
        logging.exception("Lab failed")
        r.update(status="Error")
    finally:
        limits.pop(b, None)
        running.discard(b)
        await write(
            lambda d: d.execute("delete from sessions where token=?", (token,)).rowcount
        )
        await write(report, id, r)


@app.post("/api/lab")
async def start(x: Lab, s=A):
    b = s["b"]
    check(x.workers <= workers, "Worker count exceeds configured pool", 422)
    check(not running, "Test already running", 409)
    running.add(b)
    id = uid()
    r = dict(id=id, status="Running", **x.model_dump(), started=now())
    await write(
        lambda d: (
            d.execute(
                "insert into runs values(?,?,?,?)", (id, b, json.dumps(r), now())
            ).rowcount
        )
    )
    t = asyncio.create_task(benchmark(s, id, x, r))
    tasks.add(t)
    t.add_done_callback(tasks.discard)
    return r


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
