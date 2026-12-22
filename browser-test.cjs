const { chromium } = require("playwright-core"),
  fs = require("fs");
(async () => {
  const b = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
    p.setDefaultTimeout(7000);
    p.on("pageerror", (e) => console.log(e.message));
    const click = (name) =>
      p.getByRole("button", { name, exact: true }).click();
    await p.goto("http://127.0.0.1:8765");
    await p
      .locator("[name=password]")
      .fill(fs.readFileSync(process.env.PASSFILE || "demo.txt", "utf8"));
    await click("Sign in");
    await click("Knowledge Base");
    await p.locator("[name=question]").fill("Parking permit");
    await p.locator("[name=answer]").fill("Use gate seven");
    await click("Save changes");
    await p.locator("[name=text]").fill("Parking permit");
    await click("Test");
    await p.locator("strong").filter({ hasText: "Use gate seven" }).waitFor();
    await click("Simulator");
    await p.locator("[name=name]").fill("Mira");
    await click("+ Add customer");
    const send = async (text) => {
      await p.locator("[name=text]").fill(text);
      await click("Send");
    };
    await send("Hello");
    await p.getByText(/Welcome to Fern/).waitFor();
    await send("I'm interested in Python");
    await p.getByText(/saved your enquiry/).waitFor();
    await click("Take over");
    await click("Resume");
    await click("Live Inbox");
    await p.locator(".person").filter({ hasText: "Mira" }).first().click();
    await p.locator("[name=text]").fill("Hello from the desk");
    await click("Send");
    await p.getByText("Hello from the desk", { exact: true }).first().waitFor();
    for (const page of [
      "AI Agent",
      "Knowledge Base",
      "Contacts",
      "Lead CRM",
      "Automations",
      "Performance Lab",
      "Settings",
      "Overview",
    ])
      await click(page);
    await click("Performance Lab");
    await p.locator("[name=customers]").selectOption("100");
    await click("Run benchmark");
    await p.getByText(/Passed ·/).waitFor({ timeout: 30000 });
    await p.locator("aside select").selectOption("2");
    await p.getByText("Loom & Leaf", { exact: true }).last().waitFor();
    console.log("Browser flow passed");
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
