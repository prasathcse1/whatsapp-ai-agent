import React, { useState as state, useEffect as effect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Inbox,
  Bot,
  Library,
  Users,
  Columns3,
  Workflow,
  MessagesSquare,
  Activity,
  Settings,
  LogOut,
  MessageCircleMore,
  ArrowUpRight,
  Radio,
  Send,
  Plus,
  Clock,
  CheckCircle2,
  Trash2,
  ChevronRight,
  MessageSquareText,
  ArrowUp,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";
import "./style.css";
const pages = [
  "Overview",
  "Live Inbox",
  "AI Agent",
  "Knowledge Base",
  "Contacts",
  "Lead CRM",
  "Automations",
  "Simulator",
  "Performance Lab",
  "Settings",
  "Company Chat",
];
const icons = [
  LayoutDashboard,
  Inbox,
  Bot,
  Library,
  Users,
  Columns3,
  Workflow,
  MessagesSquare,
  Activity,
  Settings,
  MessageSquareText,
];
const stages = [
  "New",
  "Contacted",
  "Qualified",
  "Interested",
  "Converted",
  "Lost",
];
const intents = [
  "greeting",
  "product",
  "pricing",
  "availability",
  "hours",
  "location",
  "appointment",
  "lead",
  "complaint",
  "follow-up",
  "human",
  "farewell",
  "unknown",
];
const stamp = (t) =>
  new Date(t * 1000).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
const label = (k) =>
  k.replace(/([A-Z])/g, " $1").replace(/^./, (a) => a.toUpperCase());
const initials = (n) =>
  n
    .split(" ")
    .map((a) => a[0])
    .join("")
    .slice(0, 2);
const download = (name, s) => {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([s]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
let notify, expire;
async function api(path, data?, method?) {
  let upload = data instanceof FormData;
  let res = await fetch("/api/" + path, {
    method: method || (data ? "POST" : "GET"),
    headers: upload ? {} : { "Content-Type": "application/json" },
    body: upload ? data : JSON.stringify(data),
  });
  let result = await res.json();
  if (!res.ok) {
    if (res.status === 401) expire();
    throw Error(
      Array.isArray(result.detail)
        ? result.detail.map((i) => i.msg).join(", ")
        : result.detail || "Request failed",
    );
  }
  return result;
}
window.onunhandledrejection = (e) => notify(e.reason.message);
function Form({
  fields,
  initial = {},
  submit,
  button = "Save changes",
  inline = false,
}: any) {
  let [busy, B] = state(false);
  return (
    <form
      className={inline ? "row" : "fields"}
      onSubmit={async (e) => {
        e.preventDefault();
        let f = e.currentTarget,
          obj = Object.fromEntries(new FormData(f));
        B(true);
        try {
          await submit(obj);
          if (
            !Object.keys(initial).length ||
            ("category" in initial && !initial.id)
          )
            f.reset();
        } catch (e) {
          notify(e.message);
        } finally {
          B(false);
        }
      }}
    >
      {Object.entries(fields).map(([k, v]: any) => (
        <label key={k}>
          {inline
            ? null
            : k === "password"
              ? "ConvoScale password"
              : k === "dataset"
                ? "Starter FAQs · fictional data"
                : label(k)}
          {Array.isArray(v) ? (
            <select name={k} aria-label={k} defaultValue={initial[k]}>
              {v.map((a) => (
                <option key={a} value={a}>
                  {a || "Any intent"}
                </option>
              ))}
            </select>
          ) : v === "area" ? (
            <textarea name={k} defaultValue={initial[k]} rows={3} />
          ) : (
            <input
              type={v === "password" || v === "email" ? v : "text"}
              required={!["phone", "value"].includes(k) && !(k in initial)}
              aria-label={k}
              placeholder={
                k === "email"
                  ? "you@gmail.com"
                  : k === "password"
                    ? "At least 8 characters"
                    : v || label(k)
              }
              minLength={k === "password" ? 8 : undefined}
              name={k}
              defaultValue={initial[k]}
            />
          )}
        </label>
      ))}
      <button disabled={busy}>{busy ? "Working…" : button}</button>
    </form>
  );
}
function Login({ load }) {
  let [reg, R] = state(false);
  return (
    <div className="login">
      <section>
        <div className="brand">
          <MessageCircleMore /> ConvoScale AI
        </div>
        <h1>{reg ? "Create workspace" : "Welcome back"}</h1>
        <p>
          {reg
            ? "Use your Gmail or another email address. Create a separate ConvoScale password. Never enter your Google password."
            : "Offline workspace · Simulated WhatsApp"}
        </p>
        <Form
          key={String(reg)}
          fields={{
            email: "email",
            password: "password",
            ...(reg
              ? {
                  business: "Business name",
                  dataset: ["Empty", "Education", "Retail", "Bicycle service"],
                }
              : {}),
          }}
          initial={reg ? {} : { email: "demo@convo.local" }}
          submit={async (x) => {
            await api("login", x);
            await load();
          }}
          button={reg ? "Register" : "Sign in"}
        />
        <button className="link" onClick={() => R(!reg)}>
          {reg ? "Return to sign in" : "Register a business"}
        </button>
        <p>
          {reg
            ? "Local account only. No Google connection or email verification."
            : "Your local demo password is in demo.txt beside start.bat."}
        </p>
      </section>
    </div>
  );
}
function Chart({ title, items, area = false }: any) {
  let ChartType = area ? AreaChart : BarChart;
  return (
    <section>
      <h3>{title}</h3>
      {items.length ? (
        <ResponsiveContainer width="100%" height={175}>
          <ChartType data={items} margin={{ left: -23, right: 10, top: 10 }}>
            <CartesianGrid vertical={false} stroke="#edf1ee" />
            <XAxis
              dataKey="name"
              tickLine={false}
              axisLine={false}
              fontSize={11}
            />
            <YAxis
              allowDecimals={false}
              axisLine={false}
              tickLine={false}
              fontSize={11}
            />
            <Tooltip />
            {area ? (
              <Area
                type="monotone"
                dataKey="value"
                stroke="#00886c"
                fill="#c6ede0"
                strokeWidth={3}
              />
            ) : (
              <Bar
                dataKey="value"
                fill="#168773"
                maxBarSize={40}
                radius={[5, 5, 0, 0]}
              />
            )}
          </ChartType>
        </ResponsiveContainer>
      ) : (
        <p>No activity yet</p>
      )}
    </section>
  );
}
function Numbers({ obj }) {
  return (
    <div className="numbers">
      {Object.entries(obj).map(([k, v]) => (
        <div key={k}>
          <small>{label(k)}</small>
          <strong>{String(v ?? "—")}</strong>
        </div>
      ))}
    </div>
  );
}
function Overview({ d, seed, go }) {
  let m = d.metrics,
    cs = d.clients.filter((c) => (c.source === "Seed") === seed);
  function counts(list) {
    let map = {};
    list.forEach(
      (k) => (map[k || "Unclassified"] = (map[k || "Unclassified"] || 0) + 1),
    );
    return Object.keys(map).map((name) => ({ name, value: map[name] }));
  }
  const end = Math.floor(Date.now() / 300000) * 300;
  let time = d.series.length
    ? Array.from({ length: 12 }, (_, i) => {
        let t = end - (11 - i) * 300;
        return {
          name: new Date(t * 1000).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          }),
          value: d.series.filter((x) => x[0] >= t && x[0] < t + 300).length,
        };
      })
    : [];
  return (
    <>
      <div className="cards">
        {[
          ["Customers", m.customers, Users],
          ["Active sessions", m.active, Radio],
          ["Messages", m.incoming + m.outgoing, MessagesSquare],
          ["Sales leads", m.leads, Columns3],
        ].map(([name, n, I]: any, i) => (
          <section key={name}>
            <div className="between">
              <small>{name}</small>
              <i className={"tone" + i}>
                <I />
              </i>
            </div>
            <b className="big">{n}</b>
          </section>
        ))}
      </div>
      <div className="split">
        <Chart title="Message volume · 5-minute intervals" area items={time} />
        <Chart
          title="Latest customer intents"
          items={counts(cs.map((x) => x.intent))}
        />
      </div>
      <div className="split">
        <section>
          <div className="between">
            <h3>Recent conversations</h3>
            <button className="link" onClick={() => go(1)}>
              Open inbox <ArrowUpRight />
            </button>
          </div>
          {cs.slice(0, 5).map((x) => (
            <button className="person" key={x.id} onClick={() => go(1, x.id)}>
              <i>{initials(x.name)}</i>
              <strong>{x.name}</strong>
              <span className="pill">{x.intent || x.source}</span>
              <small>{stamp(x.last)}</small>
              <ChevronRight />
            </button>
          ))}
          {!cs.length && <p>Send a message from Simulator to start.</p>}
        </section>
        <section>
          <h3>Business activity</h3>
          {d.actions
            .filter((a) => cs.some((c) => a.c === c.id))
            .slice(0, 6)
            .map((a) => (
              <div key={a.id} className="event">
                <CheckCircle2 />
                <div>
                  <strong>
                    {a.name} · {a.kind}
                  </strong>
                  <p>{a.value || stamp(a.ts)}</p>
                </div>
              </div>
            ))}
        </section>
      </div>
      <h2>Operations</h2>
      <Numbers obj={m} />
      <div className="pair">
        <Chart
          title="Sessions"
          items={[
            { name: "Active", value: m.active },
            { name: "Inactive", value: m.customers - m.active },
          ]}
        />
        <Chart
          title="Lead pipeline"
          items={counts(cs.map((x) => x.stage).filter(Boolean))}
        />
        <Chart
          title="Response latency · ms"
          area
          items={d.series
            .filter((x) => x[2] != null)
            .slice(-50)
            .map((x, i) => ({ name: i + 1, value: x[2] }))}
        />
        <Chart
          title="Queue outcomes"
          items={counts(d.series.map((a) => a[3]).filter(Boolean))}
        />
      </div>
      <p>
        Series show up to 2,000 recent messages. Lab traffic is excluded. Seed
        includes later interactions with sample contacts.
      </p>
    </>
  );
}
function CompanyChat({ d }) {
  const [turns, setTurns] = state<{question: string; reply?: string; source?: string}[]>([]);
  const [draft, setDraft] = state("");
  const [pending, setPending] = state(false);
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const faqs = d.knowledge.filter(x => x.enabled);
  const appliances = faqs.some(x => x.category === "Appliances");
  const starters = appliances ? ["How do I choose a fridge?", "Front load vs top load?", "What about delivery?"]
    : faqs.length ? faqs.slice(0, 3).map(f => f.question.slice(0, 120))
    : ["What products do you offer?", "What are your opening hours?", "How can I contact you?"];
  effect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [turns]);
  async function ask(value: string) {
    const question = value.trim();
    if (!question || pending) return;
    const history = turns.slice(-49);
    setPending(true);
    setDraft("");
    setTurns([...history, {question}]);
    try {
      const {reply, source} = await api("company-chat", {
        workspace: d.b, text: question,
        history: history.filter(t => t.reply && t.source !== "Request failed").slice(-3)
          .map(t => ({question: t.question.slice(0,600), reply: t.reply!.slice(0,900)}))
      });
      setTurns([...history, {question, reply, source}]);
    } catch (error) {
      setTurns([...history, {question, reply: error.message, source: "Request failed"}]);
      setDraft(question);
    } finally {
      setPending(false);
      input.current?.focus();
    }
  }
  return <section className="company-chat">
    <div className="cc-bar">
      <div className="cc-icon"><Bot /></div>
      <div><strong>{d.profile.business}</strong><small>{appliances ? "Electrical appliances" : d.profile.industry || "Company assistant"} · {faqs.length} active FAQs</small></div>
      <button className="light" disabled={pending} onClick={() => {setTurns([]);setDraft("");input.current?.focus()}}><Plus/>New chat</button>
    </div>
    <div ref={log} role="log" aria-label="Company conversation" className="cc-log">
      {!turns.length && <div className="cc-welcome">
        <div className="cc-icon"><MessageSquareText /></div>
        <h2>What would you like to know?</h2>
        <p>Ask about {appliances ? "appliances, features or store policies" : d.profile.business}. General advice is labelled separately.</p>
        {starters.map((q,i) => <button key={i} onClick={() => ask(q)}>{q}<ArrowUpRight /></button>)}
      </div>}
      {turns.map((turn,i) => <div key={i} className="cc-turn">
        <div>{turn.question}</div>
        <div>{turn.reply ? turn.reply.split(/(\*\*[^*\n]+\*\*)/g).map((part,j) =>
          j % 2 ? <strong key={j}>{part.slice(2,-2)}</strong> : part)
          : "Thinking…"}{turn.source && <small>{turn.source}</small>}</div>
      </div>)}
    </div>
    <form onSubmit={e => {e.preventDefault();ask(draft)}}>
      <textarea ref={input} aria-label="Ask a question" placeholder="Ask a question…" rows={2} maxLength={3000}
        value={draft} onChange={e => setDraft(e.target.value)}
        onKeyDown={e => {if (e.key==="Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {e.preventDefault();ask(draft)}}}/>
      <button aria-label="Send question" disabled={pending || !draft.trim()}><ArrowUp /></button>
    </form>
    <small>Private preview · No messages sent to customers. Leaving this page clears the chat.</small>
  </section>;
}

function App() {
  let [d, D] = state<any>(),
    [page, P] = state(0),
    [seed, S] = state(true),
    [id, I] = state(0),
    [h, H] = state<any>(),
    [query, Q] = state(""),
    [filter, F] = state(""),
    [toast, T] = state(""),
    [edit, E] = state<any>(),
    [result, R] = state<any>(),
    [busy, B] = state(false);
  let serial = useRef(0),
    bottom = useRef(null);
  notify = T;
  expire = () => D(null);
  async function load() {
    let n = ++serial.current;
    try {
      let data = await api("dashboard?source=" + (seed ? "Seed" : "Local"));
      if (n !== serial.current) return;
      D(data);
      if (id && [1, 7, 4].includes(page)) {
        let detail = await api("conversations/" + id);
        if (n === serial.current) H(detail);
      }
    } catch (e) {
      if (e.message !== "Sign in again") T(e.message);
    }
  }
  effect(() => {
    load();
    let timer = setInterval(() => {
      if (!document.hidden && d !== null) load();
    }, 3000);
    return () => clearInterval(timer);
  }, [id, page, seed, d === null]);
  effect(() => {
    if (toast) {
      let t = setTimeout(() => T(""), 3700);
      return () => clearTimeout(t);
    }
  }, [toast]);
  effect(() => {
    if (bottom.current) bottom.current.scrollTop = bottom.current.scrollHeight;
  }, [h?.messages.length, id, page]);
  let alert = toast && (
    <div role="status" className="toast">
      {toast}
    </div>
  );
  if (!d)
    return (
      <>
        {alert}
        {d === null ? (
          <Login load={load} />
        ) : (
          <p className="p-12">Opening local workspace…</p>
        )}
      </>
    );
  function go(p, c = 0) {
    P(p);
    I(c);
    H(null);
    Q("");
    F("");
    E(null);
    R(null);
    window.scrollTo(0, 0);
  }
  async function save(url, x, msg = "Saved") {
    let a = await api(url, x);
    await load();
    T(msg);
    return a;
  }
  async function remove(url) {
    if (confirm("Delete this entry?")) {
      await api(url, undefined, "DELETE");
      E(null);
      await load();
      T("Deleted");
    }
  }
  let sim = page === 7,
    p = d.profile,
    c = h?.customer?.id === id ? h.customer : null;
  let change = (kind, value = "", who = id) =>
    save("conversations/" + who, { kind, value });
  let match = (s) => s.toLowerCase().includes(query.toLowerCase());
  let clients = d.clients.filter(
    (x) =>
      match([x.name, x.phone, x.tags, x.intent, x.owner, x.source].join(" ")) &&
      (!filter ||
        (filter === "Unread"
          ? x.unread
          : filter === "Priority"
            ? x.intent === "complaint" || x.status === "Human"
            : [x.status, x.stage].includes(filter))),
  );
  let search = (
    <div className="row">
      <input
        type="search"
        aria-label="Search"
        placeholder="Search…"
        value={query}
        onChange={(e) => Q(e.target.value)}
      />
      {page !== 3 && (
        <select
          aria-label="Filter"
          value={filter}
          onChange={(e) => F(e.target.value)}
        >
          <option value="">All</option>
          {["Unread", "Priority", "Open", "Human", "Resolved", ...stages].map(
            (s) => (
              <option key={s}>{s}</option>
            ),
          )}
        </select>
      )}
    </div>
  );
  let upload = (contacts = false) => (
    <label className="upload">
      Import {contacts ? "CSV" : "TXT, CSV or PDF"}
      <input
        type="file"
        accept={contacts ? ".csv" : ".txt,.pdf,.csv"}
        onChange={async (e) => {
          let f = e.target.files[0];
          if (f) {
            let form = new FormData();
            form.append("file", f);
            e.target.value = "";
            await save("upload?contacts=" + contacts, form, "Imported");
          }
        }}
      />
    </label>
  );
  let add = (
    <Form
      inline
      fields={{ name: "Customer name", phone: "Phone (optional)" }}
      button="+ Add customer"
      submit={async (x) => {
        let a = await save("customers", {
          ...x,
          source: sim ? "Simulator" : "Manual",
        });
        go(page, a);
      }}
    />
  );
  let history = (
    <div className="history" ref={bottom}>
      {h?.messages.map((m) => (
        <div className={m.role === "Customer" ? "in" : "out"} key={m.id}>
          <small>
            {m.role === "Agent" ? p.agent + " · Local AI" : m.role} ·{" "}
            {stamp(m.ts)}
          </small>
          <div>{m.body}</div>
          <small>
            {m.role === "Customer"
              ? m.processing || "Received"
              : "Delivered · simulation"}
          </small>
        </div>
      ))}
      {!h?.messages.length && <p>Start this conversation below.</p>}
      {busy && <p>Processing…</p>}
    </div>
  );
  let detail = c && (
    <section className="detail">
      <i>{initials(c.name)}</i>
      <h2>{c.name}</h2>
      <p>
        {c.phone || "No phone"} · {c.source}
      </p>
      <p>{c.tags || "No tags"}</p>
      <strong>
        {c.intent || "No intent"} · {c.stage || "No lead"}
      </strong>
      {Object.entries(c.state).map(([k, v]) => (
        <p key={k}>
          {k} · {String(v)}
        </p>
      ))}
      <div className="row">
        <button
          onClick={() => change(c.status === "Human" ? "resume" : "escalate")}
        >
          {c.status === "Human" ? "Resume" : "Take over"}
        </button>
        <button
          className="light"
          onClick={() => change(c.status === "Resolved" ? "resume" : "resolve")}
        >
          {c.status === "Resolved" ? "Reopen" : "Resolve"}
        </button>
      </div>
      <p>Assigned to {c.owner || "nobody"}</p>
      <Form
        inline
        fields={{
          kind: ["note", "assign", "tag", "task", "ticket", "lead"],
          value: "Details",
        }}
        button="Add"
        submit={(x) => change(x.kind, x.value)}
      />
      <h3>Activity & notes</h3>
      {h.actions.map((a) => (
        <p key={a.id}>
          <b>{a.kind}</b> · {a.value} <br />
          {stamp(a.ts)}
        </p>
      ))}
    </section>
  );

  let chat = (
    <>
      {sim && (
        <section className="between">
          {add}
          <button
            className="light"
            disabled={busy}
            onClick={async () => {
              B(true);
              try {
                await Promise.all(
                  ["Hello", "When are you open?", "I am interested"].map(
                    async (text, i) => {
                      let customer = await api("customers", {
                        name: "Visitor " + Date.now().toString().slice(-5) + i,
                        source: "Simulator",
                      });
                      await api("inbound", { customer, text });
                    },
                  ),
                );
                await load();
                T("Three enquiries processed");
              } finally {
                B(false);
              }
            }}
          >
            Simulate 3 customers
          </button>
        </section>
      )}
      <div className="inbox">
        <section>
          {search}
          {clients.map((x) => (
            <button
              key={x.id}
              className={"person " + (id === x.id ? "selected" : "")}
              onClick={() => {
                I(x.id);
                H(null);
                if (!sim) api("conversations/" + x.id, { kind: "read" });
              }}
            >
              <i>{initials(x.name)}</i>
              <div>
                <strong>{x.name}</strong>
                <p>
                  {x.status} · {x.intent || x.source}
                </p>
              </div>
              {!!x.unread && <b className="dot" />}
            </button>
          ))}
          {!clients.length && <p>No matches</p>}
        </section>
        {c ? (
          <>
            <section className="thread" key={id}>
              <div className="between">
                <h3>{c.name}</h3>
                <span className="pill">{c.status}</span>
              </div>
              {history}
              <Form
                inline
                fields={{
                  text: sim ? "Send as customer…" : "Reply as teammate…",
                }}
                button={<Send aria-label="Send" />}
                submit={async (x) => {
                  if (!sim) return change("manual", x.text);
                  B(true);
                  try {
                    let r = await api("inbound", {
                      customer: id,
                      text: x.text,
                    });
                    T(r.status);
                    await load();
                  } finally {
                    B(false);
                  }
                }}
              />
            </section>
            {detail}
          </>
        ) : (
          <section className="empty">
            <MessagesSquare size={36} />
            <h2>{id ? "Loading…" : "Select a conversation"}</h2>
            <p>
              {sim
                ? "Choose or create a virtual customer."
                : "Select a contact to see messages and handover controls."}
            </p>
          </section>
        )}
      </div>
    </>
  );
  let profile =
    page === 2
      ? {
          agent: "Name",
          style: ["Warm", "Formal", "Direct"],
          welcome: "area",
          fallback: "area",
          languages: "Languages",
          threshold: "0.01 to 1",
        }
      : {
          business: "Business name",
          industry: "Industry",
          description: "area",
          products: "area",
          hours: "Hours",
          location: "Location",
          contact: "Contact",
        };
  return (
    <div className="shell">
      {alert}
      <aside>
        <div className="brand">
          <MessageCircleMore />
          ConvoScale <em>AI</em>
        </div>
        <select
          aria-label="Workspace"
          value={d.b}
          onChange={async (e) => {
            await api("switch/" + e.target.value, {});
            if (page === 10) {
              await load();
              return;
            }
            location.reload();
          }}
        >
          {d.businesses.map((x) => (
            <option key={x.b} value={x.b}>
              {x.name}
            </option>
          ))}
        </select>
        <small>WORKSPACE</small>
        {[0, 10, 1, 2, 3, 4, 5, 6, 7, 8, 9].map(i => {
          const a = pages[i];
          let Icon = icons[i];
          return (
            <button
              key={a}
              className={page === i ? "active" : ""}
              onClick={() => go(i)}
            >
              <Icon />
              {a}
              {i === 1 && !!d.clients.some((x) => x.unread) && (
                <b className="dot" />
              )}
            </button>
          );
        })}
        <div className="mt-auto">
          <button
            onClick={async () => {
              await api("logout", {});
              location.reload();
            }}
          >
            <LogOut />
            Sign out
          </button>
        </div>
      </aside>
      <main>
        <header className="between">
          <div className="row">
            <span>{p.business}</span>
            <ChevronRight />
            {pages[page]}
          </div>
          <span className="pill">
            ● &nbsp; {d.database || "SQLite"} · Local AI &nbsp; / &nbsp;
            WhatsApp simulation
          </span>
        </header>
        <article>
          <div className="between">
            <div>
              <h1>{pages[page]}</h1>
              <p>
                {
                  [
                    "Customer engagement and message performance",
                    "Manage conversations and human handovers",
                    "Configure the local retrieval assistant",
                    "Manage sources and inspect matches",
                    "Customer directory and activity",
                    "Move leads between sales stages",
                    "Run actions when workspace events occur",
                    "Test WhatsApp messages locally",
                    "Measure active sessions through the inbound API",
                    "Business details and developer settings",
                    "Ask your company's local assistant",
                  ][page]
                }
              </p>
            </div>
            {page === 0 && (
              <div className="row">
                <select
                  aria-label="Analytics source"
                  value={seed ? "Seed" : "Local"}
                  onChange={(e) => S(e.target.value === "Seed")}
                >
                  <option value="Seed">Demo contacts</option>
                  <option value="Local">Local contacts</option>
                </select>
                <button onClick={() => go(7)}>
                  <Plus />
                  New simulation
                </button>
              </div>
            )}
          </div>
          {page === 0 && <Overview d={d} seed={seed} go={go} />}
          {page === 10 && <CompanyChat key={d.b} d={d} />}
          {[1, 7].includes(page) && chat}
          {[2, 9].includes(page) && (
            <div className="pair">
              <section>
                <h3>
                  {page === 2 ? "Agent preferences" : "Workspace profile"}
                </h3>
                <Form
                  fields={profile}
                  initial={p}
                  submit={(x) => save("profile", { ...p, ...x })}
                />
              </section>
              <section>
                {page === 2 ? (
                  <>
                    <Bot />
                    <h2>{p.agent}</h2>
                    <p>
                      Local TF-IDF retrieval with intent rules and response
                      templates. Lower thresholds accept weaker matches. Tamil
                      and Hindi support is limited to greetings and price
                      keywords.
                    </p>
                    <button onClick={() => go(3)}>Test knowledge</button>
                  </>
                ) : (
                  <>
                    <h3>Create another workspace</h3>
                    <Form
                      fields={{ business: "Business name" }}
                      submit={async (x) => {
                        await api("profile?create=true", x);
                        location.reload();
                      }}
                      button="Create"
                    />
                    <h2>Developer settings</h2>
                    <p>
                      Simulated provider · Local {d.database || "SQLite"} ·{" "}
                      {d.workers} workers
                    </p>
                    <p>
                      For a future WhatsApp Cloud API deployment, verify signed
                      webhooks on HTTPS, map the business number and sender to
                      authorized records, and pass the provider message ID as
                      the inbound key. Replace Simulated.send with a durable
                      outbound adapter. No credentials are configured here.
                    </p>
                    <a href="/docs" target="_blank">
                      Swagger API ↗
                    </a>
                  </>
                )}
              </section>
            </div>
          )}
          {page === 3 && (
            <>
              <div className="pair">
                <section>
                  <h3>{edit ? "Edit entry" : "New FAQ"}</h3>
                  <Form
                    key={edit?.id || 0}
                    fields={{
                      question: "Customer question",
                      answer: "area",
                      category: "Category",
                    }}
                    initial={edit || { category: "General" }}
                    submit={async (x) => {
                      await save("knowledge", { ...edit, ...x });
                      E(null);
                    }}
                  />
                  {edit && (
                    <button className="link" onClick={() => E(null)}>
                      Cancel
                    </button>
                  )}
                </section>
                <section>
                  <h3>Retrieval playground</h3>
                  <Form
                    inline
                    fields={{ text: "Ask a question" }}
                    button="Test"
                    submit={async (x) => R(await api("playground", x))}
                  />
                  {result && (
                    <>
                      <h2>
                        {result.intent} · {result.score}
                      </h2>
                      <p>
                        {result.retrieved?.question || "No accepted match"} ·{" "}
                        {result.ms} ms
                      </p>
                      <strong>{result.reply}</strong>
                      <p>Proposed action · {result.action || "None"}</p>
                    </>
                  )}
                </section>
              </div>
              <section>
                <div className="between">
                  {search}
                  {upload()}
                </div>
                {d.knowledge
                  .filter((k) => match(k.question + k.answer + k.category))
                  .map((k) => (
                    <div key={k.id} className="item">
                      <div>
                        <small>{k.category}</small>
                        <h4>{k.question}</h4>
                        <p>{k.answer}</p>
                      </div>
                      <button
                        className="light"
                        onClick={() =>
                          save("knowledge", { ...k, enabled: !k.enabled })
                        }
                      >
                        {k.enabled ? "Disable" : "Enable"}
                      </button>
                      <button
                        onClick={() => {
                          E(k);
                          window.scrollTo(0, 0);
                        }}
                      >
                        Edit
                      </button>
                      <button
                        aria-label="Delete"
                        className="light"
                        onClick={() => remove("knowledge/" + k.id)}
                      >
                        <Trash2 />
                      </button>
                    </div>
                  ))}
              </section>
            </>
          )}
          {page === 4 && (
            <>
              <section className="between">
                {add}
                {upload(true)}
                <button
                  className="light"
                  onClick={() =>
                    download(
                      "contacts.csv",
                      "name,phone\n" +
                        clients
                          .map((c) =>
                            [c.name, c.phone]
                              .map(
                                (s) =>
                                  '"' +
                                  s
                                    .replace(/^([=+@-])/, "'$1")
                                    .replaceAll('"', '""') +
                                  '"',
                              )
                              .join(","),
                          )
                          .join("\n"),
                    )
                  }
                >
                  Export CSV
                </button>
              </section>
              <section>
                {search}
                <div className="overflow-auto">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Customer",
                          "Phone",
                          "Source",
                          "Tags",
                          "Stage",
                          "Last interaction",
                          "",
                        ].map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {clients.map((a) => (
                        <tr key={a.id}>
                          <td>
                            <button
                              className="link"
                              onClick={() => go(1, a.id)}
                            >
                              {a.name}
                            </button>
                          </td>
                          <td>{a.phone}</td>
                          <td>{a.source}</td>
                          <td>{a.tags}</td>
                          <td>{a.stage || "—"}</td>
                          <td>{stamp(a.last)}</td>
                          <td>
                            {!a.stage && (
                              <button
                                className="light"
                                onClick={() => change("lead", "Manual", a.id)}
                              >
                                Create lead
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!clients.length && <p>No matching contacts</p>}
                </div>
              </section>
            </>
          )}
          {page === 5 && (
            <div className="board">
              {stages.map((s) => (
                <div key={s}>
                  <h3>
                    {s} · {clients.filter((x) => x.stage === s).length}
                  </h3>
                  {clients
                    .filter((x) => x.stage === s)
                    .map((x) => (
                      <section key={x.id}>
                        <button className="link" onClick={() => go(1, x.id)}>
                          {x.name}
                        </button>
                        <p>{x.source}</p>
                        <select
                          aria-label="Stage"
                          value={s}
                          onChange={(e) =>
                            change("stage", e.target.value, x.id)
                          }
                        >
                          {stages.map((a) => (
                            <option key={a}>{a}</option>
                          ))}
                        </select>
                      </section>
                    ))}
                </div>
              ))}
            </div>
          )}
          {page === 6 && (
            <>
              <section>
                <Form
                  fields={{
                    trigger: [
                      "Inbound",
                      "New customer",
                      "Intent",
                      "Lead created",
                      "Complaint",
                      "Resolved",
                    ],
                    condition: ["", ...intents],
                    action: [
                      "reply",
                      "tag",
                      "lead",
                      "stage",
                      "ticket",
                      "escalate",
                      "task",
                    ],
                    value: "Message, tag, task or stage",
                  }}
                  inline
                  button="Add rule"
                  submit={(x) => save("rules", x)}
                />
                <p>
                  Conditions match the detected intent. Stage values are{" "}
                  {stages.join(", ")}.
                </p>
              </section>
              <section>
                {!d.rules.length && <p>No rules configured.</p>}
                {d.rules.map((r) => (
                  <div className="item" key={r.id}>
                    <strong>
                      {r.trigger} · {r.condition || "Always"} → {r.action}{" "}
                      {r.value}
                    </strong>
                    <button
                      className="light"
                      onClick={() => remove("rules/" + r.id)}
                    >
                      Delete
                    </button>
                  </div>
                ))}
              </section>
            </>
          )}
          {page === 8 && (
            <>
              <section>
                <h3>Multi-turn session test</h3>
                <p>
                  Runs synthetic customers through HTTPX in-process. Use a quiet
                  workspace with no custom rules. Workers are shared across
                  sessions.
                </p>
                <Form
                  fields={{
                    customers: [100, 250, 500, 1000, 2000],
                    turns: "3–10",
                    workers: Array.from({ length: d.workers }, (_, i) => i + 1),
                    interval: "Milliseconds",
                    scenario: ["Mixed", "Context"],
                  }}
                  initial={{
                    customers: 1000,
                    turns: 3,
                    workers: d.workers,
                    interval: 0,
                  }}
                  button="Run benchmark"
                  submit={(x) =>
                    save(
                      "lab",
                      { ...x, customers: +x.customers },
                      "Benchmark started",
                    )
                  }
                />
              </section>
              {!d.runs.length && (
                <section>No tests in this workspace yet.</section>
              )}
              {d.runs.map(({ id, started, status, ...r }) => (
                <section key={id}>
                  <div className="between">
                    <h3>
                      {status} · {stamp(started)}
                    </h3>
                    <button
                      className="light"
                      onClick={() =>
                        download(
                          "report.json",
                          JSON.stringify(
                            { id, started, status, ...r },
                            null,
                            2,
                          ),
                        )
                      }
                    >
                      Download JSON
                    </button>
                  </div>
                  <Numbers obj={r} />
                </section>
              ))}
            </>
          )}
        </article>
      </main>
    </div>
  );
}
createRoot(document.querySelector("#root")).render(<App />);
