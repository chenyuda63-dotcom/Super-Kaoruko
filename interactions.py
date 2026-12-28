"""Daily interaction counter (local only, no telemetry)."""
import json
from datetime import date
from pathlib import Path

class Counts:
    def __init__(self,path):
        self.path=Path(path)
        self.data={}
        try: self.data=json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError,ValueError):pass
        if not isinstance(self.data,dict):self.data={}
    def today(self,day=None):
        d=(day or date.today()).isoformat()
        value=self.data.get(d,{})
        if not isinstance(value,dict):value={}
        return {k:(value.get(k) if type(value.get(k)) is int and value.get(k)>=0 else 0) for k in ("pat","tap")}
    def increment(self,kind,day=None):
        if kind not in ("pat","tap"):return
        day=day or date.today(); d=day.isoformat(); values=self.today(day);values[kind]+=1
        self.data[d]=values
        # Retain only 31 most recent dated entries.
        self.data={k:self.data[k] for k in sorted(self.data)[-31:]}
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            temp=self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding="utf-8")
            temp.replace(self.path)
        except OSError: pass
