"""Super Kaoruko: 24 playback frames per clip; time-weighted key poses."""
from pathlib import Path
from engine import Clip

def split_durations(key_ms):
    # All clips use 24 stored frames. Long poses retain an intentional hold;
    # short blinks get brief steps and never linger with small eyes.
    stride=24//len(key_ms)
    out=[]
    for ms in key_ms:
        if stride==2:
            first=round(ms*.62)
            out.extend((max(1,first),max(1,ms-first)))
        else:
            base,remainder=divmod(ms,stride)
            out.extend(base+(1 if k<remainder else 0) for k in range(stride))
    assert len(out)==24
    return tuple(out)

def load_clips(base):
    base=Path(base)
    specs={
        "idle": ("idle",[2900,220,80,110,80,2700],True),
        "idle-smile": ("idle-smile",[200,160,65,125,160,200,280,120,65,65,180,430],False),
        "wave": ("waving",[100,100,110,130,160,130,130,150,130,120,110,300],False),
        "head-pat": ("head-pat",[120,140,120,120,160,180,250,180,80,120,140,220],False),
        "head-rub": ("head-rub",[120,120,140,140,170,180,230,300,130,130,140,250],False),
        "clap": ("clap",[140,95,95,90,90,140,85,95,130,130,130,300],False),
        "cake": ("cake",[360,240,240,240,270,300,270,480,450,270,240,350],True),
        "study": ("study",[400,350,400,350,400,350,400,350,400,350,400,350],True),
        "study-smile": ("study-smile",[350,200,200,180,250,250,400,500,200,200,220,300],False),
        "thinking": ("thinking",[600,400,350,80,110,80,400,350,400,350,350,600],True),
        "waiting": ("waiting",[450,220,180,250,450,200,220,120,120,80,220,400],True),
        "nap": ("nap",[650]*12,True),
        "failed": ("failed",[420,400,700,900,900,500,400,400],False),
        "peek-left": ("peek-left",[600,150,130,150,180,350,650,80,240,450,160,120],True),
        "peek-right": ("peek-right",[600,150,130,150,180,350,650,80,240,450,160,120],True),
        "peek-bottom": ("peek-bottom",[500,120,120,120,150,240,400,150,80,250,160,140],True),
        "peek-top": ("peek-top",[400,200,75,70,180,180,300,80,180,250,250,200],True),
        "step-left": ("running-left",[110]*12,False),
        "step-right": ("running-right",[110]*12,False),
    }
    clips={}
    for name,(folder,key_ms,loop) in specs.items():
        files=tuple(str(p) for p in sorted((base/folder).glob("*.png")))
        if not files:continue
        if name=="idle-smile" and len(files)==24:
            files=files[:16]+(files[20],)*4+files[20:]
        lengths=split_durations(key_ms) if len(files)==24 else tuple(max(40,round(sum(key_ms)/len(files))) for _ in files)
        if name=="thinking" and len(files)==24:
            # Keep the same front-facing chin-resting pose. One gentle head tilt,
            # hold, then reverse the exact frames: no abrupt turn or half-open eyes.
            order=(0,1,2,3,4)+(4,)*12+(3,2,1,0)+(0,)*3
            timing=(120,90,90,90,120)+(130,)*12+(90,)*4+(100,)*3
            assert len(order)==len(timing)==24
            clips[name]=Clip(tuple(files[i] for i in order),timing,False)
        elif name.startswith("peek-") and len(files)==24:
            # Entry happens once, using only wide-open-eyed reveal poses.
            # The rest mode is an immutable open-eyed frame, not a repeated reveal.
            stable=22 if name=="peek-top" else 10
            smile=10 if name=="peek-top" else 12 if name=="peek-bottom" else 16
            enter=tuple(files[i] for i in ([0,1,2,stable] if name=="peek-top" else list(range(11))))
            entry=enter+(files[stable],)*(24-len(enter))
            entry_lengths=(120,)*len(enter)+(100,)*(24-len(enter))
            clips[name]=Clip(entry,entry_lengths,False)
            clips[name+"-hold"]=Clip((files[stable],),(1000,),False)
            # Click reactions keep the exact edge pose: two fully closed eyes
            # briefly, then return to the same big-eyed frame without re-entering.
            clips[name+"-pat"]=Clip((files[stable],files[smile],files[stable]),(100,550,180),False)
            clips[name+"-tap"]=Clip((files[stable],files[smile],files[stable]),(80,150,150),False)
        else:
            clips[name]=Clip(files,lengths,loop)
    for alias,origin in (("cake-snack","cake"),("thinking-glance","thinking"),("waiting-glance","waiting")):
        if origin in clips:
            c=clips[origin];clips[alias]=Clip(c.frames,c.durations,False)
    return clips
