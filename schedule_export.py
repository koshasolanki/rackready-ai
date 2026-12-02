"""
RackReady AI - schedule export for scheduling tools.

  * to_mspdi(): Microsoft Project XML (MSPDI), one task per phase plus the long-lead procurement chain.
  * to_xer():   XER exchange-format text file with the same tasks and logic.
Deliveries that land before energization are linked to it, so a late power-chain delivery moves the finish.

The app shows months from start only. A scheduling tool needs calendar dates, so the export asks for a start
date and converts months to days (1 month = 30.4375 days). Logic: each task is linked to the latest earlier task
that finishes on or before its start (finish-to-start with a lag), or else to the latest earlier task that started
before it (start-to-start with a lag), so the tool reproduces the same months. Procurement tasks carry a
start-no-earlier-than constraint at the RFQ month. Durations are calendar (elapsed) days.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

DAYS_PER_MONTH = 30.4375


def _day(months: float) -> int:
    return int(round(months * DAYS_PER_MONTH))


def _dt(start: date, day: int) -> datetime:
    return datetime(start.year, start.month, start.day, 8, 0) + timedelta(days=int(day))


def tasks(res) -> list[dict]:
    """Flat task list in whole days from start, with predecessor logic. uid starts at 1.

    Logic per task (first rule that applies):
      1. an earlier task finishes on its start day -> finish-to-start, no lag;
      2. earlier tasks are still running on its start day -> start-to-start from the latest-started one, lag =
         the difference in start days;
      3. otherwise finish-to-start from the latest-finishing earlier task, lag = the gap in days.
    """
    S = res["cx"]["schedule"]
    out = []
    for p in S["phases"]:
        ms = p["kind"] == "milestone"
        sd = _day(p["start"])
        fd = sd if ms else max(_day(p["end"]), sd + 1)
        out.append({"name": p["phase"], "sd": sd, "fd": fd, "milestone": ms, "group": "Schedule",
                    "note": p.get("note", ""), "track": p["track"]})
    for n, t in enumerate(out):
        t["uid"] = n + 1
        t["preds"] = []
        if t["sd"] <= 0:
            continue
        prev = out[:n]
        ntp = next((u for u in prev if u["name"].startswith("Notice to proceed")), None)
        if t["track"] == "Later phases" and ntp:
            t["preds"].append({"uid": ntp["uid"], "type": "FS", "lag": t["sd"] - ntp["fd"]})
            continue
        exact = [u for u in prev if u["fd"] == t["sd"]]
        running = [u for u in prev if not u["milestone"] and u["sd"] <= t["sd"] < u["fd"]]
        if exact:
            u = max(exact, key=lambda x: x["uid"])
            t["preds"].append({"uid": u["uid"], "type": "FS", "lag": 0})
        elif running:
            u = max(running, key=lambda x: (x["sd"], x["uid"]))
            t["preds"].append({"uid": u["uid"], "type": "SS", "lag": t["sd"] - u["sd"]})
        else:
            done = [u for u in prev if u["fd"] <= t["sd"]]
            if done:
                u = max(done, key=lambda x: (x["fd"], x["uid"]))
                t["preds"].append({"uid": u["uid"], "type": "FS", "lag": t["sd"] - u["fd"]})
    for x in S["items"]:
        sd = _day(max(x["rfq"], 0.0))
        out.append({"uid": len(out) + 1, "name": f"Procure: {x['item']} (RFQ to on site)", "sd": sd,
                    "fd": max(_day(x["need"]), sd + 1), "milestone": False, "group": "Long-lead procurement",
                    "note": f"{x['flag']}. Typical lead {x['lead_typ']} weeks.", "preds": [], "snet": sd})
    # deliveries feed energization: link each procurement task that lands before it (finish-to-start, no lag,
    # so the scheduling tool shows the remaining float on each delivery)
    en = next((u for u in out if u["name"].startswith("Energization")), None)
    if en:
        for u in out:
            if u["group"] == "Long-lead procurement" and u["fd"] <= en["sd"]:
                en["preds"].append({"uid": u["uid"], "type": "FS", "lag": 0})
    return out


# ------------------------------------------------------------------ MS Project XML
_LINK = {"FF": 0, "FS": 1, "SF": 2, "SS": 3}


def _dur(days: int) -> str:
    return f"PT{max(int(days), 0) * 24}H0M0S"


def to_mspdi(res, start: date) -> bytes:
    T = tasks(res)
    name = escape(str(res["inputs"].get("project_name") or "RackReady AI project"))
    fmt = "%Y-%m-%dT%H:%M:%S"
    end = max(_dt(start, t["fd"]) for t in T)
    x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
         '<Project xmlns="http://schemas.microsoft.com/project">', "<SaveVersion>14</SaveVersion>",
         f"<Name>{name}.xml</Name>", f"<Title>{name}</Title>", "<ScheduleFromStart>1</ScheduleFromStart>",
         f"<StartDate>{_dt(start, 0).strftime(fmt)}</StartDate>", f"<FinishDate>{end.strftime(fmt)}</FinishDate>",
         "<CalendarUID>1</CalendarUID>", "<MinutesPerDay>480</MinutesPerDay>", "<MinutesPerWeek>3360</MinutesPerWeek>",
         "<DaysPerMonth>30</DaysPerMonth>", "<DurationFormat>8</DurationFormat>",
         "<Calendars><Calendar><UID>1</UID><Name>Seven-day</Name><IsBaseCalendar>1</IsBaseCalendar><WeekDays>"]
    for d in range(1, 8):
        x.append(f"<WeekDay><DayType>{d}</DayType><DayWorking>1</DayWorking><WorkingTimes><WorkingTime>"
                 "<FromTime>08:00:00</FromTime><ToTime>16:00:00</ToTime></WorkingTime></WorkingTimes></WeekDay>")
    x.append("</WeekDays></Calendar></Calendars><Tasks>")
    x.append(f"<Task><UID>0</UID><ID>0</ID><Name>{name}</Name><OutlineLevel>0</OutlineLevel><OutlineNumber>0"
             f"</OutlineNumber><Summary>1</Summary><Start>{_dt(start, 0).strftime(fmt)}</Start>"
             f"<Finish>{end.strftime(fmt)}</Finish></Task>")
    tid, uid_map = 0, {}
    groups = []
    for t in T:
        if t["group"] not in groups:
            groups.append(t["group"])
    next_uid = len(T) + 1
    for g_n, g in enumerate(groups, 1):
        members = [t for t in T if t["group"] == g]
        tid += 1
        gs, gf = min(t["sd"] for t in members), max(t["fd"] for t in members)
        x.append(f"<Task><UID>{next_uid}</UID><ID>{tid}</ID><Name>{escape(g)}</Name><OutlineLevel>1</OutlineLevel>"
                 f"<OutlineNumber>{g_n}</OutlineNumber><Summary>1</Summary>"
                 f"<Start>{_dt(start, gs).strftime(fmt)}</Start><Finish>{_dt(start, gf).strftime(fmt)}</Finish></Task>")
        next_uid += 1
        for k, t in enumerate(members, 1):
            tid += 1
            uid_map[t["uid"]] = tid
            s, f = _dt(start, t["sd"]), _dt(start, t["fd"])
            days = 0 if t["milestone"] else t["fd"] - t["sd"]
            row = [f"<Task><UID>{t['uid']}</UID><ID>{tid}</ID><Name>{escape(t['name'])}</Name>",
                   "<Type>1</Type><Manual>0</Manual>",
                   f"<OutlineLevel>2</OutlineLevel><OutlineNumber>{g_n}.{k}</OutlineNumber>",
                   f"<Start>{s.strftime(fmt)}</Start><Finish>{(s if t['milestone'] else f).strftime(fmt)}</Finish>",
                   f"<Duration>{_dur(days)}</Duration><DurationFormat>8</DurationFormat>",
                   f"<Milestone>{1 if t['milestone'] else 0}</Milestone><Summary>0</Summary>"]
            if t.get("snet") is not None or not t["preds"]:
                row.append(f"<ConstraintType>4</ConstraintType><ConstraintDate>{s.strftime(fmt)}</ConstraintDate>")
            if t["note"]:
                row.append(f"<Notes>{escape(t['note'])}</Notes>")
            for p in t["preds"]:
                lag = int(p["lag"]) * 24 * 60 * 10   # tenths of a minute
                row.append(f"<PredecessorLink><PredecessorUID>{p['uid']}</PredecessorUID><Type>{_LINK[p['type']]}"
                           f"</Type><LinkLag>{lag}</LinkLag><LagFormat>8</LagFormat></PredecessorLink>")
            row.append("</Task>")
            x.append("".join(row))
    x.append("</Tasks></Project>")
    return "\n".join(x).encode("utf-8")


# ------------------------------------------------------------------ XER
def _clndr_data() -> str:
    days = "".join(f"(0||{d}()((0||0(s|08:00|f|16:00)())))" for d in range(1, 8))
    return f"(0||CalendarData()((0||DaysOfWeek()({days}))(0||VIEW(ShowTotal|Y)())(0||Exceptions()())))"


def _table(name: str, fields: list[str], rows: list[list]) -> list[str]:
    out = [f"%T\t{name}", "%F\t" + "\t".join(fields)]
    for r in rows:
        out.append("%R\t" + "\t".join("" if v is None else str(v).replace("\t", " ").replace("\n", " ") for v in r))
    return out


def to_xer(res, start: date) -> bytes:
    T = tasks(res)
    fmt = "%Y-%m-%d %H:%M"
    name = str(res["inputs"].get("project_name") or "RackReady AI project")
    short = "RR-" + "".join(ch for ch in name.upper() if ch.isalnum())[:16]
    proj, cal, wbs_root = 1001, 2001, 3001
    end = max(_dt(start, t["fd"]) for t in T)
    today = date.today().strftime("%Y-%m-%d")
    lines = ["\t".join(["ERMHDR", "19.12", today, "Project", "admin", "RackReady", "dbxDatabaseNoName",
                        "Project Management", "USD"])]
    lines += _table("CALENDAR", ["clndr_id", "default_flag", "clndr_name", "proj_id", "base_clndr_id",
                                 "last_chng_date", "clndr_type", "day_hr_cnt", "week_hr_cnt", "month_hr_cnt",
                                 "year_hr_cnt", "rsrc_private", "clndr_data"],
                    [[cal, "N", "Seven-day 8h", proj, "", today + " 00:00", "CA_Project", 8, 56, 243, 2920, "N",
                      _clndr_data()]])
    lines += _table("PROJECT", ["proj_id", "proj_short_name", "plan_start_date", "plan_end_date", "scd_end_date",
                                "clndr_id", "last_recalc_date", "def_duration_type", "task_code_base",
                                "task_code_step", "def_complete_pct_type", "sum_base_proj_id"],
                    [[proj, short, _dt(start, 0).strftime(fmt), end.strftime(fmt), end.strftime(fmt), cal,
                      _dt(start, 0).strftime(fmt), "DT_FixedDUR2", 1000, 10, "CP_Drtn", ""]])
    groups = []
    for t in T:
        if t["group"] not in groups:
            groups.append(t["group"])
    wbs_rows = [[wbs_root, proj, "", 1, "Y", short, name]]
    wbs_id = {}
    for n, g in enumerate(groups, 1):
        wbs_id[g] = wbs_root + n
        wbs_rows.append([wbs_root + n, proj, wbs_root, n, "N", f"{n}", g])
    lines += _table("PROJWBS", ["wbs_id", "proj_id", "parent_wbs_id", "seq_num", "proj_node_flag", "wbs_short_name",
                                "wbs_name"], wbs_rows)
    task_rows = []
    for t in T:
        s, f = _dt(start, t["sd"]), _dt(start, t["fd"])
        hrs = 0 if t["milestone"] else (t["fd"] - t["sd"]) * 8
        ttype = ("TT_FinMile" if t["name"].lower().startswith(("substantial", "full campus")) else "TT_Mile") \
            if t["milestone"] else "TT_Task"
        cstr = "CS_MSOA" if (t.get("snet") is not None or not t["preds"]) else ""
        task_rows.append([5000 + t["uid"], proj, wbs_id[t["group"]], cal, f"A{1000 + 10 * t['uid']}", t["name"],
                          ttype, "DT_FixedDUR2", "TK_NotStart", "CP_Drtn", s.strftime(fmt),
                          (s if t["milestone"] else f).strftime(fmt), s.strftime(fmt),
                          (s if t["milestone"] else f).strftime(fmt), hrs, hrs, cstr,
                          s.strftime(fmt) if cstr else ""])
    lines += _table("TASK", ["task_id", "proj_id", "wbs_id", "clndr_id", "task_code", "task_name", "task_type",
                             "duration_type", "status_code", "complete_pct_type", "target_start_date",
                             "target_end_date", "early_start_date", "early_end_date", "target_drtn_hr_cnt",
                             "remain_drtn_hr_cnt", "cstr_type", "cstr_date"], task_rows)
    pred_rows, k = [], 0
    for t in T:
        for p in t["preds"]:
            k += 1
            pred_rows.append([7000 + k, 5000 + t["uid"], 5000 + p["uid"], proj, proj, f"PR_{p['type']}",
                              int(p["lag"]) * 8])
    lines += _table("TASKPRED", ["task_pred_id", "task_id", "pred_task_id", "proj_id", "pred_proj_id", "pred_type",
                                 "lag_hr_cnt"], pred_rows)
    lines.append("%E")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")
