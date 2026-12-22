// Run from the app directory with Node 22.13+ while the dashboard is stopped.
const { DatabaseSync } = require("node:sqlite");
const rows = require("./india_catalog.json");
const db = new DatabaseSync("electronics.db");
db.exec("PRAGMA busy_timeout=5000; BEGIN IMMEDIATE");
try {
  const matches = db.prepare("SELECT id FROM businesses WHERE lower(json_extract(profile,'$.business'))='electronic'").all();
  if (matches.length !== 1) throw Error("Expected one electronic workspace");
  const b = matches[0].id;
  const add = db.prepare("INSERT INTO knowledge(b,question,answer,category,enabled) SELECT ?,?,?,?,1 WHERE NOT EXISTS (SELECT 1 FROM knowledge WHERE b=? AND question=?)");
  let added = 0;
  for (const {question, answer, category} of rows) {
    added += add.run(b,question,answer,category,b,question).changes;
  }
  console.log("Added",added,"Active",db.prepare("SELECT count(*) AS n FROM knowledge WHERE b=? AND enabled=1").get(b).n);
  db.exec("COMMIT");
} finally { db.close(); }
