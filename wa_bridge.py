"""Isolated Meta test-number webhook for the electronic workspace."""
import asyncio
import hashlib
import hmac
import json
import logging
import re
import ssl
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

import app as core


@dataclass(frozen=True, repr=False)
class Config:
    phone_id: str
    tester: str
    secret: str
    token: str
    verify: str
    version: str

    def __post_init__(self):
        if not (re.fullmatch(r"\d{5,30}", self.phone_id)
                and re.fullmatch(r"[1-9]\d{6,14}", self.tester)
                and re.fullmatch(r"v\d{2}\.0", self.version)
                and all(x.isascii() and len(x.strip()) >= 16
                        for x in (self.secret, self.token, self.verify))):
            raise ValueError("Check Meta test settings")


def setup(d):
    stores = core.rows(d, "select id from businesses where lower(json_extract(profile,'$.business'))='electronic'")
    if len(stores) != 1 or not core.rebuild(d, stores[0]["id"]).appliances:
        raise ValueError("Expected one electronic workspace with appliance FAQs")
    d.execute("""create table if not exists wa_test_queue(
        id integer primary key, b integer, phone_id text, sender text, mid text,
        body text, sent_at integer, status text default 'new',
        unique(phone_id,mid))""")
    return stores[0]["id"]


def events(payload, cfg):
    if payload.get("object") != "whatsapp_business_account":
        return
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if (change.get("field") != "messages"
                    or value.get("metadata", {}).get("phone_number_id") != cfg.phone_id):
                continue
            for msg in value.get("messages", []):
                if msg.get("from") != cfg.tester or msg.get("type") != "text":
                    continue
                mid, body = msg["id"], msg["text"]["body"].strip()
                ts = int(msg["timestamp"])
                if (0 < len(mid) <= 512 and 0 < len(body) <= 3000
                        and -60 <= time.time() - ts < 86400):
                    yield mid, body, ts


def save(d, b, cfg, batch):
    for mid, body, ts in batch:
        d.execute("""insert into wa_test_queue(b,phone_id,sender,mid,body,sent_at)
                     values(?,?,?,?,?,?) on conflict(phone_id,mid) do nothing""",
                  (b, cfg.phone_id, cfg.tester, mid, body, ts))


def prepare(d, b, cfg):
    d.execute("begin immediate")
    row = core.one(d, """select * from wa_test_queue where b=? and phone_id=?
        and sender=? and status='new' order by id limit 1""", b, cfg.phone_id, cfg.tester)
    if not row:
        return
    found = core.one(d, "select id from customers where b=? and phone=? and source='WhatsAppTest'",
                     b, cfg.tester)
    c = found["id"] if found else core.customer(d, b, "WhatsApp tester", cfg.tester, "WhatsAppTest")
    i = core.message(d, b, c, "Customer", row["body"])
    d.execute("insert into jobs(id,status) values(?,'WhatsApp')", (i,))
    d.execute("update wa_test_queue set status='processing' where id=?", (row["id"],))
    return row, i, core.get(d, b, c), core.profile(d, b), core.rebuild(d, b)


def commit_reply(d, b, row, i, x, answer, start):
    d.execute("begin immediate")
    core.finish(d, b, x["id"], i, x, answer, row["body"], start, 1, 1)
    reply = core.one(d, "select body from messages join jobs on jobs.response=messages.id where jobs.id=?", i)
    d.execute("update wa_test_queue set status=? where id=?",
              ("sending" if reply else "paused", row["id"]))
    return reply


async def process(b, cfg, client):
    work = await core.write(prepare, b, cfg)
    if not work:
        return False
    row, i, x, profile, index = work
    start = time.time()
    try:
        if start - x["last"] > 1800:
            x["state"] = {}
        answer = ({} if x["status"] == "Human" else
                  await asyncio.to_thread(core.engine.answer, profile, index, x, row["body"]))
        reply = await core.write(commit_reply, b, row, i, x, answer, start)
        if not reply:
            return True
        if time.time() - row["sent_at"] >= 86400:
            raise ValueError("Window expired")
        response = await client.post(
            f"https://graph.facebook.com/{cfg.version}/{cfg.phone_id}/messages",
            headers={"Authorization": "Bearer " + cfg.token},
            json={"messaging_product": "whatsapp", "to": cfg.tester, "type": "text",
                  "text": {"body": reply["body"][:4096], "preview_url": False}})
        response.raise_for_status()
        if not response.json()["messages"][0]["id"]:
            raise ValueError("Missing Meta acknowledgement")
        status = "accepted"
    except Exception:
        logging.warning("WhatsApp test reply failed or unconfirmed. Check Meta before retrying.")
        status = "failed"
    def mark(d):
        d.execute("update wa_test_queue set status=? where id=?", (status, row["id"]))
        d.execute("update jobs set status='Failed' where id=? and status='WhatsApp'", (i,))
    await core.write(mark)
    return True


def webhook(cfg, b):
    @asynccontextmanager
    async def life(_):
        async with httpx.AsyncClient(timeout=15, trust_env=False, verify=ssl.create_default_context()) as client:
            async def drain():
                while True:
                    try:
                        if not await process(b, cfg, client):
                            await asyncio.sleep(1)
                    except Exception:
                        logging.error("WhatsApp worker error. Check local database.")
                        await asyncio.sleep(3)
            task = asyncio.create_task(drain())
            try:
                yield
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    api = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None,
                  redirect_slashes=False)

    @api.get("/webhook")
    async def challenge(request: Request):
        q = request.query_params
        if q.get("hub.mode") != "subscribe" or not hmac.compare_digest(
                q.get("hub.verify_token", "").encode(), cfg.verify.encode()):
            raise HTTPException(403)
        return PlainTextResponse(q.get("hub.challenge", ""))

    @api.post("/webhook")
    async def receive(request: Request):
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 1048576:
                raise HTTPException(413)
            raw.extend(chunk)
        signature = "sha256=" + hmac.new(cfg.secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature.encode(), request.headers.get("x-hub-signature-256", "").encode()):
            raise HTTPException(403)
        try:
            batch = list(events(json.loads(raw), cfg))
        except (TypeError, AttributeError, KeyError, ValueError, RecursionError):
            raise HTTPException(400) from None
        if batch:
            await core.write(save, b, cfg, batch)
        return {"ok": True}

    return api
