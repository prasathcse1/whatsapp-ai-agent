# Electrical appliance store

Open http://127.0.0.1:18765/ with your existing account and select
**electronic**. The local database contains the original 40 entries from
`appliances.csv` and 102 entries from `india_catalog.json`. Open **Knowledge Base** to edit them.
The Indian manufacturer prices are dated references. Check the linked
listing before quoting a price. There is no automatic price or stock feed.
Ask “iPhone 17 price”, “Which gaming laptop?”, or “Is iPhone 17 in stock?”
to compare market references, buying guidance and store enquiries.
To add missing entries on another local copy with an existing electronic
workspace, stop the app, run `node import_catalog.cjs` with Node 24 and
restart. It skips existing questions, including disabled entries and edited
answers. Keep the question text intact for exact model and alias matching.
The index rebuilds on save. Keep the **Appliances** category on the store
FAQs to enable appliance matching. The separate Circuit Corner example
below has different products and credentials.

Use **Simulator** to create a test customer and ask “Which fridge should I
choose?” followed by “How much?”. Contacts are separate from the FAQ list.
There is no live WhatsApp connection. Staff must confirm prices, stock,
delivery, installation and returns. Add your actual hours and location in
Settings. Use the launcher below after restarting Windows.

## Circuit Corner · local electronics demo

This fictional store runs inside ConvoScale's simulated WhatsApp dashboard.
It sends no real WhatsApp messages. Replace all example prices, inventory,
addresses and policies before using the answers with customers.

## Start on this Windows machine

1. Start Ollama. Check that `ollama list` includes `qwen2.5:1.5b`.
2. Double-click `start-electronics.bat`. Keep its console open.
3. Open http://127.0.0.1:18765/ and sign in as `demo@convo.local`.
   The first run generates a private password in `electronics.db.demo.txt`.
4. Select **Circuit Corner (Demo)** in the workspace selector. Open
   **Knowledge Base → Retrieval playground** for single questions or use
   **Simulator** with a new customer for follow-ups.
5. Stop the console with Ctrl+C. Reopening the launcher keeps your data.

Try “How much is the Nova N5?”, “Is Forge 16 available?”, “Do you accept
UPI?” and “What is the return policy?”. Ask for a human to pause automation.

## Knowledge and inference

On first launch, the launcher imports `electronics.csv` once into a separate
`electronics.db`. Edit, disable or add entries in Knowledge Base after that.
Saving rebuilds the workspace's TF-IDF index. Editing the CSV alone will not
overwrite an existing database. The sample products have model-specific
search hints in `electronics.py`. Test any new catalog with the playground.

For a matching question, local Qwen selects sentences from the retrieved
answer. The app keeps the lead fact and policy conditions. A busy or
unavailable Ollama server falls back to the stored answer. Low-confidence
questions go to staff. Greetings and actions still use app rules. No model
weights change. The dashboard stores chat history locally. Keep the database
and its password file private, including in synced folders.

## Reproduce setup

From this directory in PowerShell with Python 3.11, if the environment is missing:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.in "httpx>=0.27,<0.29" "pydantic>=2"
ollama pull qwen2.5:1.5b
```

Skip the pull if already installed. To check the sample index, live model and original app:

```powershell
$env:PYTHONUTF8="1"
.\.venv\Scripts\python.exe check_store.py --live
.\.venv\Scripts\python.exe -m pytest -q test_app.py
```
