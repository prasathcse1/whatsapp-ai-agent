# ConvoScale AI

An offline customer-engagement prototype for Windows x64. WhatsApp delivery is simulated. The agent selects local text and applies rules. No external model, API key, Meta account, Node server or hosted database is involved in the demonstration.

## Run from GitHub

Install Python 3.12 x64 with the Windows Python launcher. From the cloned repository run `setup.bat` once with internet access, then `start.bat` for SQLite or `start-mysql.bat` for MySQL 8.0. The compiled frontend is included. The portable Python runtime, local credentials and databases are excluded from Git. On first launch the demo password is generated in demo.txt.

## Present it from a separately packaged Windows ZIP

1. Extract the entire Windows ZIP into a short, writable local folder such as `C:\Demo`. Open the extracted ConvoScale folder. Keep portable, packages and dist together.
2. Double-click **start.bat**. The first start creates convo.db and demo.txt beside the script. Allow a few seconds for scientific libraries to load.
3. Open [the local dashboard](http://127.0.0.1:8765/) if the browser did not open. Use **demo@convo.local** and the randomly generated password in **demo.txt**. Keep that file private. New businesses can register from the login screen.
4. Keep the console open. Press Ctrl+C there for graceful shutdown. Run one server only. With the server stopped, copy the folder including the database and password file to retain your demo.

PowerShell from this project folder:

```powershell
.\setup.bat
.\start.bat
```

Setup checks the bundled runtime. A source-only copy without the runtime requires the Windows Python launcher, CPython 3.12 x64 and internet for initial pip installation. Run setup.bat before starting that copy. The compiled frontend is included. The Node development path uses Node 22, `npm.cmd ci` and `npm.cmd run build`. The browser smoke test also requires installed Google Chrome. The bundled Python and third-party packages carry their own licenses. Do not run the app from inside the ZIP.

If startup fails, check write access, free port 8765, Windows x64 compatibility and the console output. Avoid long nested paths when extracting. See .env.example for environment names. Set them in the launching shell, for example `$env:WORKERS="8"`. No dotenv loader is required.

## Problem and approach

Businesses need to answer recurring questions, capture requests and involve staff without mixing one customer's context with another. A modular FastAPI application handles each turn, stores its outcome, and gives the operator a shared inbox. A local benchmark measures session independence under bursts. It does not establish a capacity guarantee for an Internet-facing service.

```mermaid
flowchart LR
  UI[React simulator] --> API[Authenticated inbound route]
  Lab[HTTPX lab] --> API
  API --> DB[(SQLite WAL)]
  API --> Q[Bounded per-customer queues]
  Q --> W[Async workers]
  W --> E[Intent rules and TF-IDF]
  DB --> E
  E --> A[Templates and actions]
  A --> O[Simulated outbound]
  O --> DB
  DB --> D[Inbox and analytics polling]
```

**Implementation.** React 18, TypeScript, Vite, Tailwind, Lucide and Recharts render the dashboard. Python 3.12 runs FastAPI, Uvicorn, Pydantic, asyncio, scikit-learn and pypdf. SQLAlchemy provides pooled SQLite connections for parameterized SQL. Database work runs on threads, with one writer executor for SQLite transactions. aiosqlite is used for the health probe. See app.py for service boundaries and engine.py for retrieval.

## Demo walkthrough

- **Overview** defaults to demo contacts. Select Local contacts for new simulator, manual and imported customers. Seed totals include later activity on those sample records. Test customers are excluded. Queue counts apply to inbound jobs, so static seed transcripts have no latency. Active means unresolved with activity within 30 minutes. The throughput card uses the last 60 seconds. The intent chart counts the latest intent per customer.
- **Settings** edits business information or creates a workspace. Use the sidebar selector to switch among Fern Academy, Loom & Leaf and Harbor Cycles. Ask “When are you open?” in each. Settings also explains future official WhatsApp integration.
- **AI Agent** sets the name, style, welcome, fallback, threshold and languages. English is primary. Tamil and Hindi have greeting templates and limited price keyword recognition. Knowledge answers stay in their original language. Style affects greeting and salutation. Description and contact fields are profile metadata.
- **Knowledge Base** accepts FAQs, UTF-8 CSV with question,answer columns, TXT and text PDFs up to 2 MB. Text is sliced into 900-character entries under the file name. PDFs are limited to 40 pages. No OCR. Edit, disable or delete individual entries. The playground displays a proposed action without writing a customer record. Try “Python course price” and “Do you provide certificates?”.
- **Simulator** creates or selects a customer. Send “My name is Mira, interested in buying, reference X42”, “When are you open?” and “Repeat my reference”. Switch customers and repeat with another reference. “I prefer evenings” saves a preference. “Book an appointment” creates a pending request. “My item is broken” records a ticket. “Human” pauses automation. “Bye” resolves an automated conversation.
- **Live Inbox** filters unread or priority conversations. Priority means complaint or human handover. Select a customer to mark it read. Take over before replying manually to pause automatic replies. Assign by staff label, record private notes, add tags or tasks, resolve and reopen. The activity list shows business actions. Polling runs about every three seconds in visible tabs.
- **Contacts** accepts two-column UTF-8 name,phone CSV up to 500 rows. Export respects filters. Click a customer to open their history. **Lead CRM** uses a stage selector on each Kanban card.
- **Automations** match a trigger and optional exact intent. Try Complaint → tag → Urgent. A rule runs at most once per event chain. A new lead may trigger another rule. Automated replies never re-enter inbound processing.
- **Performance Lab** uses distinct synthetic customers and the same authenticated /api/inbound route. Use a quiet seeded workspace with default rules for comparable results. Select 1,000 customers, 3 turns, 12 workers, 0 ms, Mixed. Download the JSON when complete. Rounds wait for all clients before continuing. The interval applies between rounds. Additional load, custom rules or a missing hours/location field can change results.

## Persistence and concurrency

```mermaid
erDiagram
 USERS ||--o{ MEMBERSHIPS : joins
 BUSINESSES ||--o{ MEMBERSHIPS : authorizes
 MEMBERSHIPS ||--o{ SESSIONS : authenticates
 BUSINESSES ||--o{ CUSTOMERS : owns
 CUSTOMERS ||--|| CONVERSATIONS : retains
 CUSTOMERS ||--o{ MESSAGES : exchanges
 MESSAGES ||--o| JOBS : queues
 CUSTOMERS ||--o{ ACTIONS : records
 BUSINESSES ||--o{ KNOWLEDGE : indexes
 BUSINESSES ||--o{ RULES : configures
 BUSINESSES ||--o{ RUNS : measures
```

The schema combines agent configuration with business JSON, state with the conversation, and current lead stage with the customer. A typed action log records leads, tickets, appointment requests, preferences, notes and follow-ups. Document chunks are knowledge rows. Customer IDs also identify their single persistent conversation. Session context resets after 30 minutes of inactivity on the next automated turn. History and handover settings persist.

A unique (business, message key) prevents duplicate acceptance. Conflicting reuse returns 409. Pending jobs and messages commit together. Only the first turn of each customer lane enters the ready queue. Completion schedules the next turn, preserving database acceptance order. Retrieval runs off the event loop. State, actions, response and job completion commit together. Up to three attempts use 50 and 100 ms retry delays. Terminal failures are recorded. Restart requeues pending rows in order. Incoming requests may return Pending after 60 seconds. Check /api/jobs/{id} before retrying. Backpressure and per-business rate limits return 429. Defaults are 12 workers, 4,096 admitted turns and 5,000 requests per second. Workers are bounded to 1–32.

## API and tests

[Offline Swagger](http://127.0.0.1:8765/docs) and [OpenAPI JSON](http://127.0.0.1:8765/openapi.json) are served locally. Sign in in the same browser. All paths below have the /api prefix.

| Method | Routes | Purpose |
|---|---|---|
| POST | login, logout, switch/{b}, profile | Register by including business in login. Manage the cookie session and workspace |
| GET | dashboard, health, leads, tickets | Workspace snapshot, service health and business records |
| POST | customers, inbound, conversations/{c} | Create customer, process a turn, perform an operator action |
| GET | conversations/{c}, jobs/{i} | History and job status |
| POST | knowledge, upload, playground, rules, lab | Configuration and experiments |
| DELETE | knowledge/{i}, rules/{i} | Remove a workspace record |

Example inbound JSON after creating customer 13:

```json
{"customer":13,"key":"example-001","text":"What are your hours?"}
```

Run `.\verify.bat` from PowerShell for Pytest and an independent 1,000-session run using verification.db. This replaces benchmark.json with the new measurement. Keep the original report for comparison. For browser regression after npm ci, run `cmd /c "call environment.bat && .venv\Scripts\python.exe smoke.py"` with port 8765 free. The smoke test uses a temporary database.

### Recorded measurements

21 Pytest cases passed. TypeScript and Vite production builds passed. Chrome exercised login, FAQ insertion and testing, simulation, lead enquiry, takeover, resume, manual response, navigation, a 100-customer lab run and workspace switching. Vite warned that the main JavaScript chunk exceeds 500 kB before compression.

The included benchmark.json records a 1,000-customer run using three rounds and 12 peak active workers. All 3,000 accepted turns completed. All 1,000 sessions passed the checks. There were zero pending jobs, failures or request errors. Duration was 14.962 s and throughput was 200.51 completed turns/s including setup and duplicate requests. Mean persistence-to-completion latency was 1,557.95 ms. P50 was 1,396.19 ms, P95 3,550.29 ms and P99 3,980.06 ms. Mean queue wait was 1,524.80 ms and processing 33.15 ms.

Each first turn is replayed with the same key. The verifier checks one lead per customer, identity markers, outbound ownership, final reference recall, message order and counts. Success percentage measures completed turns. The Passed verdict additionally requires every session to verify. This HTTPX ASGI test excludes socket, TLS and WhatsApp delays. Peak workers counts occupied worker slots, including awaits. The 2,000-customer stress option was not validated.

## Boundaries and next steps

This is a local single-process prototype. Keep it on loopback with fictional data. Session cookies are HTTP-only and same-site strict. Passwords use salted scrypt. The demonstration password file and SQLite data remain readable by local users with filesystem access. No production identity management, encryption at rest, staff directory, malware scanning, external delivery receipts or scheduling integration is included. Extracted content is rendered as plain text. Use trusted demo files. The agent may match the wrong entry and cannot infer unsupported policies. Human handover is the fallback. Reports and synthetic rows remain on disk. Dashboard polling reads full contact lists. Large archives need pagination and retention policies.

For deployment, move relational storage to PostgreSQL with migrations and tenant policies, partition durable Redis streams by conversation, use distributed workers with leases and transactional outbox delivery, and add verified Meta webhooks, consent controls, HTTPS, observability and network load tests. A replacement engine can implement the local answer interface. No external AI or real WhatsApp provider is included.

## Portable verification

The extracted ZIP passed setup.bat and verify.bat in a separate folder on the same Windows host. The second report, portable-benchmark.json, verified 1,000 sessions and 3,000 completed turns with no pending or failed jobs. Duration was 16.141 s, throughput 185.87 turns/s and P95 3,670.76 ms. Allow extra time for extraction, first launch and antivirus checks. A second physical laptop and the optional 2,000-customer stress run have not been tested.
## MySQL edition and starter data

Double-click **start-mysql.bat** for http://127.0.0.1:8766. Requires MySQL Community Server 8.0 for Windows (tested with 8.0.44). The server binary is not redistributed. Set MYSQLD to its full path if outside the default Program Files directory. The app starts its own loopback MySQL instance on port 33316 with database convoscale. It does not change the system MySQL service. Press Ctrl+C in the launcher for shutdown.

On first setup it copies the local convo.db snapshot, excluding login sessions. Subsequent changes in SQLite and MySQL are independent. Keep mysql-local private. It contains data, logs, TLS material and generated credentials. Never send that folder or demo.txt. To inspect in Workbench use TCP 127.0.0.1 port 33316, user convoscale, SSL required and the password in mysql-local/app.secret while running. Use start.bat for SQLite without MySQL.

Choose Register a business, enter an email (including Gmail) and a unique ConvoScale password of 8+ characters. This is offline local authentication without email verification, Google OAuth or mailbox access. Do not use your Google password. Select a starter FAQ collection to load ten fictional entries into your new business. Edit them before use. The demo businesses each receive ten extra FAQs from demo-faq.csv once, in addition to the original three. The CSV is a four-column seed source, not a two-column manual FAQ upload.

MySQL verification used check_mysql.py with a temporary database on port 33316. Stop the MySQL edition before rerunning. The saved mysql-benchmark.json shows 1,000 verified sessions, 3,000 completed turns, 12 peak workers, zero failed or pending turns, 29.243 seconds and P95 of 6,993.09 ms. This is an HTTPX in-process test. Earlier reports refer to the SQLite version.

