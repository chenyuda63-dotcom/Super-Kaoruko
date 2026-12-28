"""Optional read-only official Codex App Server stdio API. No direct credential reads."""
import json, os, shutil, subprocess, threading, queue, time, math
from datetime import datetime, timezone
from pathlib import Path

def parse_limits(result):
    limits=result.get("rateLimits",{})
    if not isinstance(limits,dict):return {}
    output={}
    for window in (limits.get("primary"),limits.get("secondary")):
        if not isinstance(window,dict): continue
        mins=window.get("windowDurationMins")
        key={300:"five_hour",10080:"weekly"}.get(mins)
        if not key: continue
        used=window.get("usedPercent")
        if type(used) not in (int,float) or not math.isfinite(used): continue
        output[key+"_remaining"]=min(100,max(0,100-used))
        timestamp=window.get("resetsAt")
        try: output[key+"_reset"]=datetime.fromtimestamp(timestamp,timezone.utc).isoformat() if type(timestamp) in (int,float) else None
        except (ValueError,OverflowError,OSError):output[key+"_reset"]=None
    return output

def parse_daily(result):
    buckets=result.get("dailyUsageBuckets")
    if not isinstance(buckets,list): return {}
    daily={}
    for b in buckets:
        if isinstance(b,dict) and isinstance(b.get("startDate"),str) and type(b.get("tokens")) is int and b["tokens"]>=0:
            daily[b["startDate"]]=b["tokens"]
    today=datetime.now().astimezone().date().isoformat()
    if today not in daily: return {}
    return {"daily_tokens_used":daily[today],"daily_bucket_date":today}

def resolve_executable(executable=None):
    """Reuse the user's official Codex application executable; never read credentials."""
    if executable:
        p=Path(executable)
        if p.name.lower()=="codex.exe" and p.is_file(): return str(p)
        # Codex desktop updates are installed under versioned Microsoft Store paths.
        if os.name=="nt" and p.name.lower()=="codex.exe":
            try:
                package=p.parents[2]
                if package.name.startswith("OpenAI.Codex_") and package.name.endswith("_2p2nqsd0c76g0"):
                    candidates=[x/"app"/"resources"/"codex.exe" for x in package.parent.glob("OpenAI.Codex_*_x64__2p2nqsd0c76g0")]
                    candidates=[x for x in candidates if x.is_file()]
                    if candidates:return str(max(candidates,key=lambda x:tuple(int(n) for n in x.parents[2].name.split("_")[1].split("."))))
            except (OSError,ValueError,IndexError): pass
        return None  # Explicit binding missing: require a rebind, not a different account.
    return shutil.which("codex.exe" if os.name=="nt" else "codex")

def load_binding(path):
    try:
        d=json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(d,dict):
            exe=d.get("executable")
            return {"executable":exe if isinstance(exe,str) else None,"auto_refresh":d.get("auto_refresh") is True}
    except (OSError,ValueError,TypeError): pass
    return {"executable":None,"auto_refresh":False}

def save_binding(path,executable,auto_refresh):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"executable":executable,"auto_refresh":bool(auto_refresh)},ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(p)

def fetch(timeout=18, executable=None):
    # Only the installed official executable from PATH; never run cmd wrappers or shell.
    exe=resolve_executable(executable)
    if not exe: raise RuntimeError("未找到本机 Codex CLI。可选择官方 codex.exe，或手动输入额度。")
    if executable and os.name=="nt" and (Path(exe).name.lower()!="codex.exe" or not Path(exe).is_file()):raise RuntimeError("请选择本机官方 codex.exe")
    p=subprocess.Popen([str(Path(exe).resolve()),"app-server","--listen","stdio://"], stdin=subprocess.PIPE,stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,text=True,encoding="utf-8",errors="replace",bufsize=1,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    replies=queue.Queue()
    def reader():
        for line in p.stdout:
            try: replies.put(json.loads(line))
            except ValueError: pass
        replies.put(None)
    threading.Thread(target=reader,daemon=True).start()
    def send(msg):
        p.stdin.write(json.dumps(msg,separators=(",",":"))+"\n"); p.stdin.flush()
    def receive(i):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try: msg=replies.get(timeout=max(.01,deadline-time.monotonic()))
            except queue.Empty: break
            if msg is None: raise RuntimeError("Codex 本地服务已结束")
            if not isinstance(msg,dict) or msg.get("id")!=i or "method" in msg: continue
            if "error" in msg: raise RuntimeError("Codex 不提供此读取数据（版本、登录或配额不支持）")
            return msg.get("result",{})
        raise TimeoutError("Codex 读取超时")
    try:
        send({"id":1,"method":"initialize","params":{"clientInfo":{"name":"berry_buddy_desktop","title":"Berry Buddy desktop companion","version":"1.0.0"}}})
        receive(1)
        send({"method":"initialized"})
        send({"id":2,"method":"account/rateLimits/read","params":{}})
        limits=parse_limits(receive(2))
        daily={}
        try:
            send({"id":3,"method":"account/usage/read","params":{}})
            daily=parse_daily(receive(3))
        except (RuntimeError,TimeoutError): pass
        if not limits and not daily: raise RuntimeError("Codex 未返回支持的额度或每日数据")
        return {**limits,**daily,"recorded_at":datetime.now(timezone.utc).isoformat(),"source":"Codex 官方本地接口快照"}
    finally:
        try: p.stdin.close()
        except OSError: pass
        try: p.wait(timeout=1)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill();p.wait(timeout=2)
        try:p.stdout.close()
        except OSError:pass
