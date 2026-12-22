# ConvoScale AI · placement guide

## Two-minute introduction

“Imagine a training centre getting hundreds of questions about fees, course times and certificates. A student sends a reference number, asks another question, then comes back to the reference. The system needs to keep that student's context separate while staff handle exceptions.

I built ConvoScale AI to demonstrate that workflow offline. It uses a React dashboard, FastAPI and SQLite. WhatsApp traffic is simulated. The same application supports a training centre, a shop and a repair service because each workspace owns its own business information, knowledge and customer history.

The assistant classifies common intents, extracts details such as reference numbers and ranks local FAQs using TF-IDF cosine similarity. It can save a lead, take an appointment request or escalate an unclear question. A staff member can take control and review the history.

My main engineering problem was ordering. Two turns from the same person must stay in order while other conversations progress independently. I persist each accepted message, maintain a FIFO lane for each customer and schedule work through a bounded pool. Duplicate delivery uses the original key. A failed transaction can be retried without committing a second business action.

To evaluate the design I ran 1,000 virtual customers through three rounds. The saved run completed 3,000 turns with 12 peak workers. I checked ownership, reference recall, ordering and duplicate handling. Most latency was waiting for workers. This is an in-process test on one laptop. The next step would be measuring real network traffic and moving durable coordination to shared infrastructure.”

## Five-minute demonstration

| Time | Action | Point to explain |
|---|---|---|
| 0:00–0:35 | Sign in, open Overview and show Demo contacts | Seed activity is labelled. Missing historical latency is left blank. |
| 0:35–1:15 | Ask “Where are you?” in the Knowledge Base playground. Switch businesses and repeat. Return to Fern Academy. | Tenant-specific information. Location comes from the profile. Try “Python course price” for a ranked FAQ. |
| 1:15–1:50 | Start Performance Lab with 1,000 customers, three turns, Mixed, 12 workers | Keep it running while presenting. Explain the difference between active conversations and workers. |
| 1:50–2:45 | In Simulator create Mira. Send “My name is Mira, interested in buying, reference X42”, “When are you open?” and “Repeat my reference”. | Follow-up context and capture of a sales lead. |
| 2:45–3:30 | Open Live Inbox, select Mira, take over and send a manual reply. Add a note and resume. | Human control and action history. |
| 3:30–4:05 | Change Mira's stage in Lead CRM. Show Local contacts on Overview. | CRM and operational figures come from stored records. |
| 4:05–5:00 | Inspect the lab report. Compare established and verified sessions, failures, P95 latency and queue time. Download JSON. | If still running, show the bundled benchmark.json and identify it as a previous run. |

## Technical explanation and interview practice

1. **Why use a modular monolith?** One process is easy to carry, start and inspect. Provider, engine, retrieval, queue and business actions have explicit boundaries.
2. **What does TF-IDF measure?** Term frequency increases the weight of a recurring term in a document. Inverse document frequency reduces the influence of terms found across the corpus.
3. **Why cosine similarity?** It measures directional overlap. With L2-normalized vectors the dot product gives cosine similarity.
4. **What is the confidence score?** A lexical similarity score. It is not a calibrated probability. Below the configured threshold the assistant may clarify or escalate.
5. **Where does intent come from?** Ordered regular expressions identify supported phrases. A strong unmatched FAQ can be treated as a product enquiry.
6. **How does context work?** Names, preferences, references and the last retrieved question are stored as conversation state. A follow-up can use the saved topic or return the stored reference.
7. **What happens if the knowledge base changes?** The workspace index is rebuilt on edits. Other businesses retain their own indexes.
8. **What does 1,000 concurrent mean?** One thousand independent virtual customers remain active across three synchronized rounds. Each has an outstanding request during a burst and waits before the next turn.
9. **Why use asyncio?** HTTP handlers can wait on queues and database futures without tying up a thread for each waiting customer.
10. **Does async make CPU work faster?** No. Retrieval and parsing are moved to threads to keep the event loop responsive. CPU-heavy workloads may need processes.
11. **What preserves order?** The writer accepts turns in sequence and only the head of a customer's deque is eligible for processing. Completion releases the next turn.
12. **How is isolation enforced?** Membership selects the business on the server. Queries check ownership and message rows reference a business/customer pair. Each customer has independent persisted state.
13. **What prevents duplicate leads?** The business and provider key are unique. Replays return the original job. Lead creation also requires an empty stage.
14. **What happens during overload?** A bounded admission count and a per-business rate limit return HTTP 429. A sender should back off and reuse its key.
15. **What happens after a crash?** Pending turns remain in SQLite. Startup requeues them. Completed jobs already committed their replies and actions.
16. **How are worker exceptions handled?** There are three attempts with increasing delays. The final failure is recorded without a successful action transaction.
17. **Why SQLite WAL?** Readers can make progress during writes. SQLite still has one writer, so short write transactions matter.
18. **What does P95 mean?** At least 95 percent of measured completed turns had latency at or below that value. Check long-tail delays alongside the mean.
19. **What did the benchmark exclude?** Real WhatsApp, socket setup, network delays, TLS and web delivery receipts. Timing starts for each accepted turn at message persistence.
20. **How would you detect leakage?** Give customers distinct markers and references. Verify each stored response recipient, marker and final reference independently of HTTP success.
21. **Why can a run with 100 percent completion still fail?** A wrong reference, missing lead or duplicate action violates correctness even when all jobs finish.
22. **How do rules avoid loops?** A seen set limits each rule to one execution per event chain. Outbound replies do not trigger fresh inbound events.
23. **How do you handle appointments?** An action records a request awaiting review. Confirmation would require a calendar and atomic slot reservation.
24. **What are the main accuracy limitations?** Lexical matching misses paraphrases, can overvalue shared keywords and does not reason about unseen policies. Review FAQs with representative examples.
25. **What would production scaling require?** PostgreSQL transactions, partitioned Redis streams, leased workers, idempotent provider delivery, stronger staff permissions, monitoring and real network benchmarks.
26. **How would real messaging change reliability?** A database transaction cannot atomically send to an external provider. Commit an outbox record with business state, then deliver, retry and reconcile provider acknowledgements.
