"""Local, explicit quota entry. No network or credential access."""
import json
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("daily_tokens_used", "daily_token_limit", "five_hour_remaining", "weekly_remaining", "five_hour_reset", "weekly_reset")

def validate(raw):
    if not isinstance(raw,dict): raise ValueError("需要 JSON 对象")
    data = {k:raw.get(k) for k in FIELDS}
    for k in ("daily_tokens_used","daily_token_limit"):
        v=data[k]
        if v is not None and (type(v) is not int or v<0): raise ValueError(f"{k} 必须为非负整数")
    for k in ("five_hour_remaining","weekly_remaining"):
        v=data[k]
        if v is not None and (type(v) not in (int,float) or not 0<=v<=100): raise ValueError(f"{k} 必须为 0–100")
    for k in ("five_hour_reset","weekly_reset","recorded_at"):
        v=raw.get(k)
        if v:
            if not isinstance(v,str):raise ValueError(f"{k} 必须为带时区时间字符串")
            dt=datetime.fromisoformat(v)
            if dt.tzinfo is None: raise ValueError(f"{k} 必须包含时区")
        data[k]=v or None
    data["source"] = "Codex 官方本地接口快照" if raw.get("source") == "Codex 官方本地接口快照" else "手动输入/本地 JSON（非实时）"
    data["daily_bucket_date"] = raw.get("daily_bucket_date") if isinstance(raw.get("daily_bucket_date"), str) else None
    return data

def load(path):
    return validate(json.loads(Path(path).read_text(encoding="utf-8-sig")))

def save(path,data):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    data=validate(data)
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(p)

def age_status(data, now=None):
    if not data.get("recorded_at"): return "未知：没有记录时间"
    dt=datetime.fromisoformat(data["recorded_at"])
    now=now or datetime.now(timezone.utc)
    elapsed=(now-dt).total_seconds()
    if elapsed< -60: return "记录时间在未来，请检查"
    if elapsed>3600: return "可能已过时（超过一小时）"
    return "最新记录（非连续实时）"

def cake_stage(value):
    if value is None: return None
    if value==0: return 0
    if value==100: return 10
    # Eleven illustrated levels; reserve truly empty/full assets for exact endpoints.
    return min(9, max(1, int((value+5)//10)))


def daily_for_today(data, today=None):
    """Never label a cached previous-day token total as today's."""
    today=today or datetime.now().astimezone().date()
    bucket=data.get("daily_bucket_date")
    if bucket is None and data.get("recorded_at"):
        try:bucket=datetime.fromisoformat(data["recorded_at"]).astimezone().date().isoformat()
        except (ValueError,TypeError,OverflowError):pass
    if bucket!=today.isoformat():return None
    return data.get("daily_tokens_used")
