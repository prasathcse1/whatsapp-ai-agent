import hashlib
import hmac
import json
import time
import httpx
import pytest
import electronics
import wa_bridge as wa
from test_app import run, post


@pytest.mark.parametrize("paused", [True, False])
def test_signed_inbound(run, monkeypatch, paused):
    monkeypatch.setattr(electronics, "select_answer", lambda q, a: (a, "index"))
    cfg = wa.Config("12345678", "919999999999", "s"*32, "t"*32, "v"*32, "v24.0")

    async def case(c):
        await post(c, "profile?create=true", business="electronic")
        await post(c, "knowledge", question="Which refrigerator or fridge?",
                   answer="Compare litres and clearance.", category="Appliances")
        b = await wa.core.write(wa.setup)
        if paused:
            def takeover(d):
                cust = wa.core.customer(d,b,"Test",cfg.tester,"WhatsAppTest")
                wa.core.action(d,b,cust,"escalate","")
            await wa.core.write(takeover)
        sent = []
        def graph(request):
            assert request.url.host == "graph.facebook.com"
            assert request.headers["authorization"] == "Bearer "+cfg.token
            sent.append(json.loads(request.content))
            return httpx.Response(200,json={"messages":[{"id":"wamid.result"}]})
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=wa.webhook(cfg,b)),
                                     base_url="http://test") as api:
            assert (await api.get("/api/dashboard")).status_code == 404
            assert (await api.get("/webhook")).status_code == 403
            check = await api.get("/webhook",params={"hub.mode":"subscribe","hub.verify_token":cfg.verify,"hub.challenge":"123"})
            assert check.text=="123"
            msg = {"id":"wamid.one","from":cfg.tester,"timestamp":str(int(time.time())),
                   "type":"text","text":{"body":"Which fridge?"}}
            value = {"metadata":{"phone_number_id":cfg.phone_id},"messages":[msg,
                     dict(msg,id="wrong",**{"from":"123456789"}),
                     dict(msg,id="expired",timestamp="1")]}
            raw=json.dumps({"object":"whatsapp_business_account","entry":[{"changes":[
                {"field":"messages","value":value},
                {"field":"messages","value":{"statuses":[]}},
                {"field":"messages","value":dict(value,metadata={"phone_number_id":"other"},messages=[dict(msg,id="other")])}]}]}).encode()
            sig={"X-Hub-Signature-256":"sha256="+hmac.new(cfg.secret.encode(),raw,hashlib.sha256).hexdigest()}
            assert (await api.post("/webhook",content=raw+b" ",headers=sig)).status_code==403
            for _ in range(2):
                assert (await api.post("/webhook",content=raw,headers=sig)).status_code==200
        async with httpx.AsyncClient(transport=httpx.MockTransport(graph)) as client:
            assert await wa.process(b,cfg,client)
            assert not await wa.process(b,cfg,client)
        if paused:
            assert not sent
        else:
            assert len(sent)==1 and sent[0]["to"]==cfg.tester
            assert "litres" in sent[0]["text"]["body"]
    run(case)
