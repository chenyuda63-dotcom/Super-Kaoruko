"""Deterministic animation state and geometry; no GUI dependencies."""
from dataclasses import dataclass
from random import Random

@dataclass(frozen=True)
class Clip:
    frames: tuple[str, ...]
    durations: tuple[int, ...]
    loop: bool = False

    @property
    def total(self): return sum(self.durations)

    def frame(self, elapsed):
        if self.loop:
            elapsed %= self.total
        for f, ms in zip(self.frames, self.durations):
            if elapsed < ms: return f
            elapsed -= ms
        return self.frames[-1]

class Engine:
    def __init__(self, clips, now=0, seed=None):
        self.clips, self.rng = clips, Random(seed)
        self.mode = self.state = "idle"
        self.started = now
        self.next_smile = now + self.rng.randint(30000,56000)
        self.next_idle = now + self.rng.randint(25000,55000)
        self.speed = 1.0
        self.idle_variations = True
        self.previous_idle = None
        self.preview_loops = None

    def play(self, name, now):
        if name not in self.clips: return False
        self.preview_loops = None
        self.state, self.started = name, now
        return True

    def play_preview(self, name, now, loops=3):
        """Temporary action clip; preserve the persistent background mode."""
        if not self.play(name, now):return False
        self.preview_loops=max(1,min(3,int(loops))) if self.clips[name].loop else 1
        return True

    def set_mode(self, name, now):
        if name not in self.clips: return False
        self.mode = name
        self.next_smile = now + self.rng.randint(30000,56000)
        self.next_idle = now + self.rng.randint(25000,55000)
        return self.play(name, now)

    def tick(self, now):
        clip = self.clips[self.state]
        if self.preview_loops is not None:
            if (now-self.started)*self.speed >= clip.total*self.preview_loops:
                self.play(self.mode, now)
            return self.clips[self.state].frame(int((now-self.started)*self.speed))
        if self.state != self.mode and not clip.loop and (now-self.started)*self.speed >= clip.total:
            self.play(self.mode, now)
        elif self.state == self.mode == "study" and now >= self.next_smile:
            self.next_smile = now + self.rng.randint(30000,56000)
            self.play("study-smile", now)
        elif self.state == self.mode == "idle" and now >= self.next_idle:
            self.next_idle = now + self.rng.randint(25000,55000)
            choices=[("idle-smile",8),("thinking-glance",3),("waiting-glance",2),("cake-snack",2),("wave",1),("step-left",1),("step-right",1)]
            available=[(name,weight) for name,weight in choices if name in self.clips and (self.idle_variations or name=="idle-smile")]
            alt=[(name,weight) for name,weight in available if name!=self.previous_idle]
            if alt:available=alt
            if available:
                name=self.rng.choices([x[0] for x in available],weights=[x[1] for x in available],k=1)[0]
                self.previous_idle=name; self.play(name, now)
        return self.clips[self.state].frame(int((now-self.started)*self.speed))

def snap_edge(x, y, w, h, rect, threshold=30):
    """Geometry in logical pixels; rect=(x,y,w,h), including taskbar exclusion."""
    rx, ry, rw, rh = rect
    left, right, bottom, top = abs(x-rx), abs(x+w-(rx+rw)), abs(y+h-(ry+rh)), abs(y-ry)
    edge, near = min((("peek-left", left), ("peek-right", right), ("peek-bottom", bottom), ("peek-top", top)), key=lambda p:p[1])
    return edge if near <= threshold else None

def clamp(x,y,w,h,rect):
    rx, ry, rw, rh = rect
    return min(max(x, rx),max(rx,rx+rw-w)), min(max(y,ry),max(ry,ry+rh-h))

class FocusTimer:
    def __init__(self):
        self.ends_at=None
        self.paused_ms=None
    def start(self,minutes,now):
        self.ends_at=now+minutes*60_000
        self.paused_ms=None
    def remaining(self,now):
        if self.paused_ms is not None:return self.paused_ms
        if self.ends_at is None:return None
        return max(0,self.ends_at-now)
    def pause(self,now):
        if self.ends_at is not None:
            self.paused_ms=self.remaining(now);self.ends_at=None
    def resume(self,now):
        if self.paused_ms is not None:
            self.ends_at=now+self.paused_ms;self.paused_ms=None
    def cancel(self):
        self.ends_at=None;self.paused_ms=None
    def tick(self,now):
        if self.ends_at is not None and now>=self.ends_at:
            self.cancel();return True
        return False


def choose_drop_edge(cursor, work_rect, full_rect, threshold=55):
    """Select the actual target from cursor proximity, including taskbar boundary.
    Rects use logical x/y/w/h. A taskbar edge is distinct from the physical edge.
    """
    cx,cy=cursor
    possibilities=[]
    for order,rect in enumerate((work_rect,full_rect)):
        x,y,w,h=rect
        for edge,distance in (("peek-left",abs(cx-x)),("peek-right",abs(cx-(x+w-1))),
                              ("peek-top",abs(cy-y)),("peek-bottom",abs(cy-(y+h-1)))):
            possibilities.append((distance,order,edge,rect))
    distance,_,edge,rect=min(possibilities)
    return (edge,rect) if distance<=threshold else (None,work_rect)

def place_edge(x,y,w,h,edge,rect):
    """Flush logical window position, preserving the along-edge location."""
    rx,ry,rw,rh=rect
    x,y=clamp(x,y,w,h,rect)
    if edge=="peek-left": x=rx
    elif edge=="peek-right": x=rx+rw-w
    elif edge=="peek-top": y=ry
    elif edge=="peek-bottom": y=ry+rh-h
    return x,y
