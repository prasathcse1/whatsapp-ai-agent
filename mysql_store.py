from pathlib import Path
import re, sqlite3, pymysql
from sqlalchemy import create_engine, URL

root = Path("mysql-local").resolve()
port = 33316


def engine():
    return create_engine(
        URL.create(
            "mysql+pymysql",
            username="convoscale",
            password=(root / "app.secret").read_text().strip(),
            host="127.0.0.1",
            port=port,
            database="convoscale",
        ),
        pool_pre_ping=True,
        connect_args={
            "charset": "utf8mb4",
            "ssl": {"ca": str(root / "data/ca.pem"), "check_hostname": False},
            "connect_timeout": 4,
        },
    )


class Store:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql, args=()):
        cur = self.conn.cursor(pymysql.cursors.DictCursor)
        sql = sql.replace(
            "trim(tags||', '||?,', ')", "concat_ws(', ',nullif(tags,''),?)"
        )
        sql = sql.replace(
            "json_extract(profile,'$.business')",
            "json_unquote(json_extract(profile,'$.business'))",
        )
        sql = re.sub(
            r"\b(key|condition|trigger)\b", r"\x60\1\x60".replace(r"\x60", chr(96)), sql
        )
        cur.execute(sql.replace("%", "%%").replace("?", "%s"), args)
        return cur

    def setup(self):
        cur = self.conn.cursor()
        for sql in Path("mysql.sql").read_text().split(";"):
            if sql.strip():
                cur.execute(sql)
        if not Path("convo.db").exists():
            return
        cur.execute("SELECT count(*) FROM users")
        if cur.fetchone()[0]:
            return
        src = sqlite3.connect("file:convo.db?mode=ro", uri=True)
        try:
            src.execute("BEGIN")
            for table in "users businesses memberships knowledge customers conversations messages jobs actions rules runs dataset_versions".split():
                if not src.execute(
                    "select 1 from sqlite_master where type='table' and name=?",
                    (table,),
                ).fetchone():
                    continue
                rows = src.execute("SELECT * FROM " + table)
                names = ",".join(chr(96) + x[0] + chr(96) for x in rows.description)
                stmt = (
                    f"INSERT INTO {table} ({names}) VALUES ("
                    + ",".join(["%s"] * len(rows.description))
                    + ")"
                )
                while batch := rows.fetchmany(300):
                    cur.executemany(stmt, batch)
        finally:
            src.close()
