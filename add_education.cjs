// Local SQLite setup. Never attach an existing unrelated workspace.
const {DatabaseSync} = require("node:sqlite");
const db = new DatabaseSync("electronics.db");
const entries = require("./education.json");
db.exec("PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000; BEGIN IMMEDIATE");
try {
  const owners = db.prepare("SELECT u FROM memberships JOIN businesses ON id=b WHERE lower(json_extract(profile,'$.business'))='electronic'").all();
  if (owners.length !== 1) throw Error("Expected exactly one owner for electronic");
  const {u} = owners[0];
  const find = db.prepare("SELECT b FROM businesses JOIN memberships ON b=id WHERE u=? AND lower(json_extract(profile,'$.business'))='education'");
  let id = find.get(u)?.b;
  if (!id) {
    const profile = {business:"Education", industry:"Education", agent:"Education",
      description:"Study guidance, course enquiries and student support.",
      products:"Admissions, courses, class schedules, fees, exams, scholarships and career guidance",
      hours:"Please confirm office hours with the admissions team.",
      location:"Please confirm the campus address with admissions.", contact:"",
      style:"Warm", languages:"English", threshold:0.22,
      welcome:"Welcome to Education! Ask about courses, admissions, exams or careers.",
      fallback:"I couldn't verify that in the education FAQs. Please check with the academic office."};
    id = db.prepare("INSERT INTO businesses(profile) VALUES(?)").run(JSON.stringify(profile)).lastInsertRowid;
    db.prepare("INSERT INTO memberships(u,b) VALUES(?,?)").run(u,id);
  }
  const insert=db.prepare("INSERT INTO knowledge(b,question,answer,category,enabled) SELECT ?,?,?,?,1 WHERE NOT EXISTS(SELECT 1 FROM knowledge WHERE b=? AND question=?)");
  let added=0;
  for (const row of entries) added+=insert.run(id,row.question,row.answer,row.category,id,row.question).changes;
  console.log("New FAQs:",added,db.prepare("SELECT json_extract(profile,'$.business') AS workspace, (SELECT count(*) FROM knowledge k WHERE k.b=businesses.id AND enabled=1) AS active FROM businesses JOIN memberships ON id=b WHERE u=?").all(u));
  db.exec("COMMIT");
} finally {db.close()}
