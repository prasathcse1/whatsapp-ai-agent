# WhatsApp Cloud API · one-number test

This connects the local **electronic** workspace to Meta's test sender. It is opt-in and accepts only the verified tester's incoming text messages. No outbound campaign, chatbot subscription or production number is configured.

1. Sign in to [Meta for Developers](https://developers.facebook.com/apps/). Create or select a business app with the WhatsApp use case. Open WhatsApp API Setup, select the Meta test sender, add your own WhatsApp number to the recipient list and complete Meta's verification. Use the provided test message if needed to start the conversation.
2. Have the **test phone number ID** (not the WABA ID), temporary access token, Graph API version shown in the sample URL and App Secret from App Settings → Basic ready. Keep these private. Do not send them in chat, store them in source files or share screenshots of them.
3. Start Ollama and start-electronics.bat if the dashboard is stopped. Use your own login at http://127.0.0.1:18765/ and select **electronic**. The dashboard remains a local simulator. Do not expose its port or the Ollama port.
4. Double-click **start-whatsapp-test.bat**. Enter the values when prompted. Your personal tester number includes country code, digits only. Secret inputs are hidden. The launcher starts a separate local webhook and a temporary Cloudflare Quick Tunnel. If the tunnel client is missing, run install-tunnel.ps1 from PowerShell first.
5. In the WhatsApp webhook configuration, copy the console's full HTTPS callback URL ending in /webhook and the generated verify token. Verify and save, subscribe to **messages**, and ensure the app is subscribed to the test WhatsApp Business Account. Restarting changes both URL and verify token.
6. From the verified phone send “Which fridge should I choose?” to the test number. Check the reply and the Local contacts view in Live Inbox. Then try “How much?” and “human”. Human takeover pauses the bot. Resume automation from the dashboard for further tests. The simulated manual reply button does not send over WhatsApp.
7. Ctrl+C in the test console stops the tunnel and webhook. Remove the temporary callback in Meta when finished. Renew expired tokens in Meta and restart. Do not run multiple bridges.

## Boundaries

The bridge checks the signature over the raw body, phone ID, sender, message ID and timestamp. Only inbound text less than 24 hours old can trigger an automatic reply. Other message types and delivery updates are ignored. The queue is in electronics.db. The dashboard shows generated responses, not proof of delivery. A Meta acknowledgement means accepted, not delivered. Failures and interrupted sends require manual review to avoid duplicate replies.

Use synthetic questions only. The workspace is in a OneDrive folder. Local records, including tester numbers and messages, may sync. The test sends traffic through Meta and Cloudflare, while Qwen runs locally. Confirm real policies and inventory, storage controls, staff handoff, business-number setup and production hosting before handling real customers.

For isolated regression tests run the following in PowerShell from this folder. Meta calls are intercepted by a test transport.

~~~powershell
$env:LIVE_OLLAMA='1'
.\.venv\Scripts\python.exe -X utf8 -m pytest -q test_wa.py test_appliances.py test_app.py
~~~

[Meta webhook verification](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/) · [Meta text messages](https://www.postman.com/meta/whatsapp-business-platform/request/8gvd47s/send-text-message) · [Cloudflare Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/)
