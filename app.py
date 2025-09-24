#
# import os, io, csv
# from datetime import datetime, date, timedelta
#
# from flask import Flask, render_template, request, send_file
#
# # Psycopg v3 (no compiler needed)
# from psycopg.rows import dict_row
# from psycopg_pool import ConnectionPool
#
# # .env
# from dotenv import load_dotenv, find_dotenv
# ENV_PATH = find_dotenv()
# load_dotenv(ENV_PATH, override=False)
#
# app = Flask(__name__)
# print(f"[startup] .env found at: {ENV_PATH or '(not found)'}")
#
# # ── helpers ───────────────────────────────────────────────────────────────────
# def env(key: str, default=None):
#     v = os.getenv(key, default)
#     return v.strip() if isinstance(v, str) else v
#
# def _san(e: Exception) -> str:
#     return str(e).replace("\n", " ").replace("\r", " ")
#
# POOL_MIN = int(env("POOL_MIN", "1"))
# POOL_MAX = int(env("POOL_MAX", env("DB_MAX_CONN", "5")))
#
# _pool: ConnectionPool | None = None
#
# def _build_conninfo() -> str:
#     dsn = env("DATABASE_URL")
#     if dsn:
#         return dsn
#     if env("NEON_HOST"):
#         return (
#             f"postgresql://{env('NEON_USER')}:{env('NEON_PW')}"
#             f"@{env('NEON_HOST')}:{env('NEON_PORT','5432')}/{env('NEON_DB')}"
#             f"?sslmode=require"
#         )
#     host = env("PGHOST", "127.0.0.1")
#     db   = env("PGDATABASE", "jobsdb")
#     usr  = env("PGUSER", "postgres")
#     pw   = env("PGPASSWORD", "postgres")
#     port = env("PGPORT", "5432")
#     ssl  = env("PGSSLMODE", "prefer")
#     return f"host={host} dbname={db} user={usr} password={pw} port={port} sslmode={ssl}"
#
# def _make_pool() -> ConnectionPool:
#     global _pool
#     if _pool is not None:
#         return _pool
#     try:
#         _pool = ConnectionPool(
#             conninfo=_build_conninfo(),
#             min_size=POOL_MIN,
#             max_size=POOL_MAX,
#             kwargs={"row_factory": dict_row},
#         )
#         # quick probe so misconfig shows early
#         with _pool.connection() as conn, conn.cursor() as cur:
#             cur.execute("SELECT 1;")
#             _ = cur.fetchone()
#         return _pool
#     except Exception as e:
#         raise RuntimeError("DB connect failed: " + _san(e)) from e
#
# # ── UI constants (your dropdown items) ────────────────────────────────────────
# DEFAULT_LIMIT = 50
# ROLES = [
#     "Java developer",
#     "Python developer",
#     "Appian developer",
#     "DevOps engineer",
#     "Data engineer",
#     "Data Science",
#     "Ai/ML Engineer",
#     "Front end developer",
#     "Full stack developer",
# ]
#
# # ── filters → WHERE (all wildcards passed as params; no % in SQL text) ─────────
# def _ilike_clause(patterns: list[str]) -> tuple[str, list[str]]:
#     return "(" + " OR ".join(["title ILIKE %s"] * len(patterns)) + ")", patterns
#
# def build_where_for_role(selected_role: str):
#     if not selected_role or selected_role.lower() == "all":
#         return "", []
#
#     r = selected_role.strip().lower()
#
#     if r == "java developer":
#         return _ilike_clause([
#             "%java developer%", "%java dev%", "%java%developer%",
#             "%java engineer%", "%java%"
#         ])
#
#     if r == "python developer":
#         return _ilike_clause([
#             "%python developer%", "%python dev%", "%python%developer%",
#             "%python engineer%", "%python%"
#         ])
#
#     if r == "appian developer":
#         return _ilike_clause([
#             "%appian developer%", "%appian dev%", "%appian%developer%", "%appian%"
#         ])
#
#     if r == "devops engineer":
#         return _ilike_clause([
#             "%devops engineer%", "%devops%engineer%", "%devops%"
#         ])
#
#     if r == "data engineer":
#         return _ilike_clause([
#             "%data engineer%", "%data%engineer%"
#         ])
#
#     if r == "data science":
#         return _ilike_clause([
#             "%data scientist%", "%data science%", "%data science engineer%"
#         ])
#
#     if r == "ai/ml engineer":
#         return _ilike_clause([
#             "%ai/ml engineer%", "%ml engineer%", "%machine learning engineer%",
#             "%ai engineer%", "%ml%engineer%"
#         ])
#
#     if r == "front end developer":
#         return _ilike_clause([
#             "%front end developer%", "%frontend developer%", "%front-end developer%",
#             "%ui developer%"
#         ])
#
#     if r == "full stack developer":
#         return _ilike_clause([
#             "%full stack developer%", "%full-stack developer%", "%fullstack developer%",
#             "%full stack%developer%"
#         ])
#
#     # Fallback keyword search
#     return "title ILIKE %s", [f"%{selected_role}%"]
#
# def build_where_for_level(level: str):
#     """Parameterised experience filter to avoid psycopg placeholder errors."""
#     if not level:
#         return "", []
#
#     exp = "COALESCE(experience,'')"  # text column used by the regex
#
#     if level == "entry":
#         # years ~ 0–1  OR junior/fresher/graduate
#         sql = "(" + " OR ".join([
#             f"({exp} ~* %s)",
#             "title ILIKE %s",
#             "title ILIKE %s",
#             "title ILIKE %s",
#         ]) + ")"
#         params = [
#             r"\m(0|0\.0|0-1|1|1\.0)\s*\+?\s*year",
#             "%junior%",
#             "%fresher%",
#             "%graduate%",
#         ]
#         return sql, params
#
#     if level == "mid":
#         # years ~ 2–5  OR contains 'mid' or 'ii'
#         sql = "(" + " OR ".join([
#             f"({exp} ~* %s)",
#             "title ILIKE %s",
#             "title ILIKE %s",
#         ]) + ")"
#         params = [
#             r"\m(2|3|4|5)\s*\+?\s*year",
#             "%mid%",
#             "%ii%",
#         ]
#         return sql, params
#
#     if level == "senior":
#         # years >= 6  OR senior/lead/staff/principal
#         sql = "(" + " OR ".join([
#             f"({exp} ~* %s)",
#             "title ILIKE %s",
#             "title ILIKE %s",
#             "title ILIKE %s",
#             "title ILIKE %s",
#         ]) + ")"
#         params = [
#             r"(6|7|8|9|10|1[1-9]|[2-9][0-9])\s*\+?\s*year",
#             "%senior%",
#             "%lead%",
#             "%staff%",
#             "%principal%",
#         ]
#         return sql, params
#
#     return "", []
#
# # ── row normalization (adds Today/Yesterday flags) ────────────────────────────
# def _normalize_rows(rows: list[dict]) -> list[dict]:
#     today = date.today()
#     yesterday = today - timedelta(days=1)
#
#     out = []
#     for r in rows:
#         pd = r.get("postdate")
#         if isinstance(pd, datetime):
#             d = pd.date()
#         elif isinstance(pd, date):
#             d = pd
#         elif isinstance(pd, str) and pd:
#             try:
#                 d = date.fromisoformat(pd.split(" ")[0])
#             except Exception:
#                 d = None
#         else:
#             d = None
#
#         r["postdate_str"] = d.isoformat() if d else None
#         r["is_today"] = (d == today)
#         r["is_yesterday"] = (d == yesterday)
#
#         sa = r.get("scraped_at")
#         if isinstance(sa, datetime):
#             r["scraped_at_str"] = sa.isoformat(sep=" ")
#         else:
#             r["scraped_at_str"] = sa or None
#
#         out.append(r)
#     return out
#
# # ── query helper ───────────────────────────────────────────────────────────────
# def fetch_rows(selected_role: str, selected_level: str, limit: int):
#     where_parts, params = [], []
#
#     role_sql, role_params = build_where_for_role(selected_role)
#     if role_sql:
#         where_parts.append(role_sql); params += role_params
#
#     level_sql, level_params = build_where_for_level(selected_level)
#     if level_sql:
#         where_parts.append(level_sql); params += level_params
#
#     where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""
#
#     sql = f"""
#         SELECT title, company, location, postdate, source_name, experience,
#                scraped_at, joburl
#         FROM public.jobs
#         {where_clause}
#         ORDER BY
#           CASE
#             WHEN postdate = CURRENT_DATE THEN 1
#             WHEN postdate = CURRENT_DATE - INTERVAL '1 day' THEN 2
#             ELSE 3
#           END,
#           postdate DESC NULLS LAST,
#           scraped_at DESC
#         LIMIT %s
#     """
#     params.append(limit)
#
#     pool = _make_pool()
#     with pool.connection() as conn, conn.cursor() as cur:
#         cur.execute(sql, params)
#         rows = list(cur.fetchall())
#     return _normalize_rows(rows)
#
# # ── routes ────────────────────────────────────────────────────────────────────
# @app.route("/", methods=["GET"])
# def index():
#     selected_role = request.args.get("role", "")
#     selected_level = request.args.get("level", "")
#     try:
#         limit = int(request.args.get("limit", DEFAULT_LIMIT))
#     except ValueError:
#         limit = DEFAULT_LIMIT
#     limit = max(1, min(limit, 1000))
#
#     rows = fetch_rows(selected_role, selected_level, limit)
#
#     today = date.today()
#     yesterday = today - timedelta(days=1)
#
#     return render_template(
#         "AWSindex.html",
#         rows=rows,
#         roles=ROLES,
#         selected_role=selected_role or "All",
#         selected_level=selected_level,
#         limit=limit,
#         current_date=today.isoformat(),
#         yesterday_date=yesterday.isoformat(),
#     )
#
# @app.route("/download", methods=["GET"])
# def download_excel():
#     from openpyxl import Workbook
#     from openpyxl.utils import get_column_letter
#
#     selected_role = request.args.get("role", "")
#     selected_level = request.args.get("level", "")
#     try:
#         limit = int(request.args.get("limit", DEFAULT_LIMIT))
#     except ValueError:
#         limit = DEFAULT_LIMIT
#     limit = max(1, min(limit, 1000))
#
#     rows = fetch_rows(selected_role, selected_level, limit)
#
#     wb = Workbook(); ws = wb.active; ws.title = "Jobs"
#     headers = ["Title", "Company", "Location", "Post Date", "Source",
#                "Experience", "Scraped At", "Job URL"]
#     ws.append(headers)
#     for r in rows:
#         ws.append([
#             r.get("title"),
#             r.get("company"),
#             r.get("location"),
#             r.get("postdate_str"),
#             r.get("source_name"),
#             r.get("experience"),
#             r.get("scraped_at_str"),
#             r.get("joburl"),
#         ])
#     for i, w in enumerate([48,24,22,12,16,16,22,60], start=1):
#         ws.column_dimensions[get_column_letter(i)].width = w
#     buf = io.BytesIO(); wb.save(buf); buf.seek(0)
#     return send_file(
#         buf,
#         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#         as_attachment=True,
#         download_name=f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
#     )
#
# @app.route("/download.csv", methods=["GET"])
# def download_csv():
#     selected_role = request.args.get("role", "")
#     selected_level = request.args.get("level", "")
#     try:
#         limit = int(request.args.get("limit", DEFAULT_LIMIT))
#     except ValueError:
#         limit = DEFAULT_LIMIT
#     limit = max(1, min(limit, 1000))
#
#     rows = fetch_rows(selected_role, selected_level, limit)
#
#     headers = ["Title","Company","Location","Post Date","Source",
#                "Experience","Scraped At","Job URL"]
#     text_buf = io.StringIO()
#     writer = csv.writer(text_buf)
#     writer.writerow(headers)
#     for r in rows:
#         writer.writerow([
#             r.get("title") or "",
#             r.get("company") or "",
#             r.get("location") or "",
#             r.get("postdate_str") or "",
#             r.get("source_name") or "",
#             r.get("experience") or "",
#             r.get("scraped_at_str") or "",
#             r.get("joburl") or "",
#         ])
#     data = "\ufeff" + text_buf.getvalue()  # Windows/Excel-friendly
#     bin_buf = io.BytesIO(data.encode("utf-8-sig"))
#     return send_file(
#         bin_buf,
#         mimetype="text/csv; charset=utf-8",
#         as_attachment=True,
#         download_name=f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
#     )
#
# # ── debug ─────────────────────────────────────────────────────────────────────
# @app.get("/api/_env")
# def debug_env():
#     mode = "DATABASE_URL" if env("DATABASE_URL") else ("NEON_*" if env("NEON_HOST") else "PG_*")
#     return {
#         "mode": mode,
#         "DATABASE_URL_present": bool(env("DATABASE_URL")),
#         "PGHOST": env("PGHOST"),
#         "PGDATABASE": env("PGDATABASE"),
#         "PGUSER": env("PGUSER"),
#         "PGPORT": env("PGPORT"),
#         "PGSSLMODE": env("PGSSLMODE"),
#         "NEON_HOST": env("NEON_HOST"),
#         "NEON_DB": env("NEON_DB"),
#         "NEON_USER": env("NEON_USER"),
#         "NEON_PORT": env("NEON_PORT"),
#         "POOL_MIN": env("POOL_MIN"),
#         "POOL_MAX": env("POOL_MAX") or env("DB_MAX_CONN"),
#         "env_path": ENV_PATH or "(not found)",
#     }
#
# @app.get("/api/_db_probe")
# def db_probe():
#     try:
#         pool = _make_pool()
#         with pool.connection() as conn, conn.cursor() as cur:
#             cur.execute("SELECT 1;")
#             x = cur.fetchone()[0]
#         return {"ok": True, "select1": x}
#     except Exception as e:
#         return {"ok": False, "error": _san(e)}, 500
#
# if __name__ == "__main__":
#     app.run(debug=True)




#-----------------------------------------------------------------------------------------------------------------------
import os, io, csv
from datetime import datetime, date, timedelta

from flask import Flask, render_template, request, send_file

# Psycopg v3 (binary wheels)
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# .env
from dotenv import load_dotenv, find_dotenv
ENV_PATH = find_dotenv()
load_dotenv(ENV_PATH, override=False)

app = Flask(__name__)
print(f"[startup] .env found at: {ENV_PATH or '(not found)'}")

# ── helpers ───────────────────────────────────────────────────────────────────
def env(key: str, default=None):
    v = os.getenv(key, default)
    return v.strip() if isinstance(v, str) else v

def _san(e: Exception) -> str:
    return str(e).replace("\n", " ").replace("\r", " ")

POOL_MIN = int(env("POOL_MIN", "1"))
POOL_MAX = int(env("POOL_MAX", env("DB_MAX_CONN", "5")))

_pool: ConnectionPool | None = None

def _build_conninfo() -> str:
    dsn = env("DATABASE_URL")
    if dsn:
        return dsn
    if env("NEON_HOST"):
        return (
            f"postgresql://{env('NEON_USER')}:{env('NEON_PW')}"
            f"@{env('NEON_HOST')}:{env('NEON_PORT','5432')}/{env('NEON_DB')}"
            f"?sslmode=require"
        )
    host = env("PGHOST", "127.0.0.1")
    db   = env("PGDATABASE", "jobsdb")
    usr  = env("PGUSER", "postgres")
    pw   = env("PGPASSWORD", "postgres")
    port = env("PGPORT", "5432")
    ssl  = env("PGSSLMODE", "prefer")
    return f"host={host} dbname={db} user={usr} password={pw} port={port} sslmode={ssl}"

def _make_pool() -> ConnectionPool:
    global _pool
    if _pool is not None:
        return _pool
    try:
        _pool = ConnectionPool(
            conninfo=_build_conninfo(),
            min_size=POOL_MIN,
            max_size=POOL_MAX,
            kwargs={"row_factory": dict_row},
        )
        # quick probe so misconfig shows early
        with _pool.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1;")
            _ = cur.fetchone()
        return _pool
    except Exception as e:
        raise RuntimeError("DB connect failed: " + _san(e)) from e

# ── UI constants (your dropdown items) ────────────────────────────────────────
DEFAULT_LIMIT = 50
ROLES = [
    "Java developer",
    "Python developer",
    "Appian developer",
    "DevOps engineer",
    "Data engineer",
    "Data Science",
    "Ai/ML Engineer",
    "Front end developer",
    "Full stack developer",
    "Cyber security",            # added
]

# ── filters → WHERE (all wildcards passed as params; no % in SQL text) ─────────
def _ilike_clause(patterns: list[str]) -> tuple[str, list[str]]:
    return "(" + " OR ".join(["title ILIKE %s"] * len(patterns)) + ")", patterns

def build_where_for_role(selected_role: str):
    if not selected_role or selected_role.lower() == "all":
        return "", []

    r = selected_role.strip().lower()

    if r == "java developer":
        return _ilike_clause([
            "%java developer%", "%java dev%", "%java%developer%",
            "%java engineer%", "%java%"
        ])

    if r == "python developer":
        return _ilike_clause([
            "%python developer%", "%python dev%", "%python%developer%",
            "%python engineer%", "%python%"
        ])

    if r == "appian developer":
        return _ilike_clause([
            "%appian developer%", "%appian dev%", "%appian%developer%", "%appian%"
        ])

    if r == "devops engineer":
        return _ilike_clause([
            "%devops engineer%", "%devops%engineer%", "%devops%"
        ])

    if r == "data engineer":
        return _ilike_clause([
            "%data engineer%", "%data%engineer%"
        ])

    if r == "data science":
        return _ilike_clause([
            "%data scientist%", "%data science%", "%data science engineer%"
        ])

    if r == "ai/ml engineer":
        return _ilike_clause([
            "%ai/ml engineer%", "%ml engineer%", "%machine learning engineer%",
            "%ai engineer%", "%ml%engineer%"
        ])

    if r == "front end developer":
        return _ilike_clause([
            "%front end developer%", "%frontend developer%", "%front-end developer%",
            "%ui developer%"
        ])

    if r == "full stack developer":
        return _ilike_clause([
            "%full stack developer%", "%full-stack developer%", "%fullstack developer%",
            "%full stack%developer%"
        ])

    if r == "cyber security":
        return _ilike_clause([
            "%cyber security%", "%cyber-security%", "%cybersecurity%",
            "%information security%", "%infosec%",
            "%security analyst%", "%security engineer%"
        ])

    # Fallback keyword search
    return "title ILIKE %s", [f"%{selected_role}%"]

def build_where_for_level(level: str):
    """
    Strict rules with decimal-aware year matching and short 'Sr.' cue handling.

    Entry:  ≤1 year OR entry-cue in title, while blocking 2–5, 6+, Mid/Senior cues.
    Mid:    2–5 years OR mid/II in title, while blocking ≤1, 6+, Entry/Senior cues.
    Senior: 6+ years OR Senior/Lead/Staff/Principal/Manager in title, blocking ≤5 & entry/mid cues.
    """
    if not level:
        return "", []

    exp = "COALESCE(experience,'')"  # text column used by regex

    # ---- Decimal-aware patterns (Postgres regex with word boundaries \m \M) ----
    entry_years  = r"\m(?:0(?:\.\d+)?|0-1|0\s*to\s*1|1(?:\.\d+)?)\s*\+?\s*(?:year|years|yr|yrs)\M"
    mid_years    = r"\m(?:2|3|4|5)(?:\.\d+)?\s*\+?\s*(?:year|years|yr|yrs)\M"
    mid_range    = r"\m2(?:\.\d+)?\s*[-to]+\s*5(?:\.\d+)?\s*(?:year|years|yr|yrs)\M"
    senior_years = r"\m(?:6|7|8|9|10|1[1-9]|[2-9][0-9])(?:\.\d+)?\s*\+?\s*(?:year|years|yr|yrs)\M"

    # short senior cue (word-bounded 'sr' or 'sr.')
    sr_short = r"\m(?:sr|sr\.)\M"

    if level == "entry":
        # MUST: <=1 year OR entry cues
        must = "(" + " OR ".join([
            f"({exp} ~* %s)",
            "title ILIKE %s", "title ILIKE %s", "title ILIKE %s"
        ]) + ")"
        must_params = [entry_years, "%junior%", "%fresher%", "%graduate%"]

        # BLOCK: 2–5, 6+, mid & senior cues
        block = "NOT (" + " OR ".join([
            f"{exp} ~* %s",      # 2–5
            f"{exp} ~* %s",      # 2 to 5 / 2-5
            f"{exp} ~* %s",      # 6+
            "title ILIKE %s",    # mid
            "title ILIKE %s",    # senior
            "title ILIKE %s",    # lead
            "title ILIKE %s",    # staff
            "title ILIKE %s",    # principal
            "title ILIKE %s",    # manager
            "title ~* %s"        # sr / sr.
        ]) + ")"
        block_params = [mid_years, mid_range, senior_years,
                        "%mid%", "%senior%", "%lead%", "%staff%", "%principal%", "%manager%",
                        sr_short]
        return f"({must} AND {block})", must_params + block_params

    if level == "mid":
        # MUST: 2–5 (or 2-5 range) OR mid/II
        must = "(" + " OR ".join([
            f"({exp} ~* %s)",    # 2–5
            f"({exp} ~* %s)",    # 2 to 5 / 2-5
            "title ILIKE %s",    # mid
            "title ILIKE %s"     # ii
        ]) + ")"
        must_params = [mid_years, mid_range, "%mid%", "%ii%"]

        # BLOCK: ≤1, 6+, entry cues, senior cues
        block = "NOT (" + " OR ".join([
            f"{exp} ~* %s",      # <=1
            f"{exp} ~* %s",      # 6+
            "title ILIKE %s",    # entry
            "title ILIKE %s",    # junior
            "title ILIKE %s",    # fresher
            "title ILIKE %s",    # senior
            "title ILIKE %s",    # lead
            "title ILIKE %s",    # staff
            "title ILIKE %s",    # principal
            "title ILIKE %s",    # manager
            "title ~* %s"        # sr
        ]) + ")"
        block_params = [entry_years, senior_years,
                        "%entry%", "%junior%", "%fresher%",
                        "%senior%", "%lead%", "%staff%", "%principal%", "%manager%",
                        sr_short]
        return f"({must} AND {block})", must_params + block_params

    if level == "senior":
        # MUST: 6+ OR senior/lead/staff/principal/manager/sr
        must = "(" + " OR ".join([
            f"({exp} ~* %s)",
            "title ILIKE %s", "title ILIKE %s", "title ILIKE %s",
            "title ILIKE %s", "title ILIKE %s",
            "title ~* %s"
        ]) + ")"
        must_params = [senior_years, "%senior%", "%lead%", "%staff%", "%principal%", "%manager%", sr_short]

        # BLOCK: ≤1, 2–5 (including ranges), entry/mid cues
        block = "NOT (" + " OR ".join([
            f"{exp} ~* %s",      # <=1
            f"{exp} ~* %s",      # 2–5
            f"{exp} ~* %s",      # 2 to 5 / 2-5
            "title ILIKE %s",    # entry
            "title ILIKE %s",    # junior
            "title ILIKE %s",    # fresher
            "title ILIKE %s"     # mid
        ]) + ")"
        block_params = [entry_years, mid_years, mid_range, "%entry%", "%junior%", "%fresher%", "%mid%"]
        return f"({must} AND {block})", must_params + block_params

    return "", []

# ── row normalization (adds Today/Yesterday flags) ────────────────────────────
def _normalize_rows(rows: list[dict]) -> list[dict]:
    today = date.today()
    yesterday = today - timedelta(days=1)

    out = []
    for r in rows:
        pd = r.get("postdate")
        if isinstance(pd, datetime):
            d = pd.date()
        elif isinstance(pd, date):
            d = pd
        elif isinstance(pd, str) and pd:
            try:
                d = date.fromisoformat(pd.split(" ")[0])
            except Exception:
                d = None
        else:
            d = None

        r["postdate_str"] = d.isoformat() if d else None
        r["is_today"] = (d == today)
        r["is_yesterday"] = (d == yesterday)

        sa = r.get("scraped_at")
        if isinstance(sa, datetime):
            r["scraped_at_str"] = sa.isoformat(sep=" ")
        else:
            r["scraped_at_str"] = sa or None

        out.append(r)
    return out

# ── query helper ───────────────────────────────────────────────────────────────
def fetch_rows(selected_role: str, selected_level: str, limit: int):
    where_parts, params = [], []

    role_sql, role_params = build_where_for_role(selected_role)
    if role_sql:
        where_parts.append(role_sql); params += role_params

    level_sql, level_params = build_where_for_level(selected_level)
    if level_sql:
        where_parts.append(level_sql); params += level_params

    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    sql = f"""
        SELECT title, company, location, postdate, source_name, experience,
               scraped_at, joburl
        FROM public.jobs
        {where_clause}
        ORDER BY
          CASE
            WHEN postdate = CURRENT_DATE THEN 1
            WHEN postdate = CURRENT_DATE - INTERVAL '1 day' THEN 2
            ELSE 3
          END,
          postdate DESC NULLS LAST,
          scraped_at DESC
        LIMIT %s
    """
    params.append(limit)

    pool = _make_pool()
    with pool.connection() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = list(cur.fetchall())
    return _normalize_rows(rows)

# ── routes ────────────────────────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def index():
    selected_role = request.args.get("role", "")
    selected_level = request.args.get("level", "")
    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
    except ValueError:
        limit = DEFAULT_LIMIT
    limit = max(1, min(limit, 1000))

    rows = fetch_rows(selected_role, selected_level, limit)

    today = date.today()
    yesterday = today - timedelta(days=1)

    return render_template(
        "AWSindex.html",
        rows=rows,
        roles=ROLES,
        selected_role=selected_role or "All",
        selected_level=selected_level,
        limit=limit,
        current_date=today.isoformat(),
        yesterday_date=yesterday.isoformat(),
    )

@app.route("/download", methods=["GET"])
def download_excel():
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter

    selected_role = request.args.get("role", "")
    selected_level = request.args.get("level", "")
    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
    except ValueError:
        limit = DEFAULT_LIMIT
    limit = max(1, min(limit, 1000))

    rows = fetch_rows(selected_role, selected_level, limit)

    wb = Workbook(); ws = wb.active; ws.title = "Jobs"
    headers = ["Title", "Company", "Location", "Post Date", "Source",
               "Experience", "Scraped At", "Job URL"]
    ws.append(headers)
    for r in rows:
        ws.append([
            r.get("title"),
            r.get("company"),
            r.get("location"),
            r.get("postdate_str"),
            r.get("source_name"),
            r.get("experience"),
            r.get("scraped_at_str"),
            r.get("joburl"),
        ])
    for i, w in enumerate([48,24,22,12,16,16,22,60], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
    )

@app.route("/download.csv", methods=["GET"])
def download_csv():
    selected_role = request.args.get("role", "")
    selected_level = request.args.get("level", "")
    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
    except ValueError:
        limit = DEFAULT_LIMIT
    limit = max(1, min(limit, 1000))

    rows = fetch_rows(selected_role, selected_level, limit)

    headers = ["Title","Company","Location","Post Date","Source",
               "Experience","Scraped At","Job URL"]
    text_buf = io.StringIO()
    writer = csv.writer(text_buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([
            r.get("title") or "",
            r.get("company") or "",
            r.get("location") or "",
            r.get("postdate_str") or "",
            r.get("source_name") or "",
            r.get("experience") or "",
            r.get("scraped_at_str") or "",
            r.get("joburl") or "",
        ])
    data = "\ufeff" + text_buf.getvalue()  # Windows/Excel-friendly
    bin_buf = io.BytesIO(data.encode("utf-8-sig"))
    return send_file(
        bin_buf,
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name=f"jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
    )

# ── debug ─────────────────────────────────────────────────────────────────────
@app.get("/api/_env")
def debug_env():
    mode = "DATABASE_URL" if env("DATABASE_URL") else ("NEON_*" if env("NEON_HOST") else "PG_*")
    return {
        "mode": mode,
        "DATABASE_URL_present": bool(env("DATABASE_URL")),
        "PGHOST": env("PGHOST"),
        "PGDATABASE": env("PGDATABASE"),
        "PGUSER": env("PGUSER"),
        "PGPORT": env("PGPORT"),
        "PGSSLMODE": env("PGSSLMODE"),
        "NEON_HOST": env("NEON_HOST"),
        "NEON_DB": env("NEON_DB"),
        "NEON_USER": env("NEON_USER"),
        "NEON_PORT": env("NEON_PORT"),
        "POOL_MIN": env("POOL_MIN"),
        "POOL_MAX": env("POOL_MAX") or env("DB_MAX_CONN"),
        "env_path": ENV_PATH or "(not found)",
    }

@app.get("/api/_db_probe")
def db_probe():
    try:
        pool = _make_pool()
        with pool.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1;")
            x = cur.fetchone()[0]
        return {"ok": True, "select1": x}
    except Exception as e:
        return {"ok": False, "error": _san(e)}, 500

if __name__ == "__main__":
    app.run(debug=True)
