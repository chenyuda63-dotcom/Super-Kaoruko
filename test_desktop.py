import tempfile,unittest,os
from unittest.mock import patch
from pathlib import Path
from datetime import datetime, timezone,timedelta,date
from engine import Clip, Engine, FocusTimer, clamp, snap_edge
from quota import validate, age_status, cake_stage, load, save
from codex_usage import parse_limits, parse_daily, fetch
from interactions import Counts
class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.clips={name:Clip(("a","b"),(1000,1000),loop) for name,loop in (("idle",True),("idle-smile",False),("study",True),("study-smile",False),("head-rub",False),("clap",False),("thinking",True),("peek-left",True))}
    def test_frame_timing(self):
        clip=Clip(("a","b"),(1000,300),True)
        self.assertEqual([clip.frame(t) for t in (0,999,1000,1299,1300)],["a","a","b","b","a"])
    def test_study_smile_not_frequent(self):
        e=Engine(self.clips,0,42);e.set_mode("study",0)
        self.assertTrue(30000<=e.next_smile<=56000)
        time=e.next_smile;e.tick(time-1);self.assertEqual(e.state,"study")
        e.tick(time);self.assertEqual(e.state,"study-smile")
        e.tick(time+2001);self.assertEqual(e.state,"study")
        self.assertTrue(30000<=e.next_smile-time<=56000)
    def test_idle_variation_wait_and_return(self):
        clips=dict(self.clips)
        for alias in ("thinking-glance","cake-snack","waiting-glance","wave","step-left","step-right"):
            clips[alias]=Clip(("a","b"),(800,800),False)
        e=Engine(clips,0,42)
        at=e.next_idle;self.assertTrue(25000<=at<=55000)
        e.tick(at-1);self.assertEqual(e.state,"idle")
        e.tick(at);action=e.state;self.assertNotEqual(action,"idle")
        e.tick(at+2500);self.assertEqual(e.state,"idle")
        e.tick(e.next_idle);self.assertNotEqual(e.state,action)
    def test_one_shot_returns_to_previous_mode(self):
        e=Engine(self.clips,0,42);e.set_mode("thinking",0);e.play("head-rub",100)
        e.tick(2100);self.assertEqual(e.state,"thinking")
        e.play("clap",2200);e.tick(4200);self.assertEqual(e.state,"thinking")
    def test_edge_geometry(self):
        rect=(-100,-20,1000,800);w,h=220,238
        self.assertEqual(snap_edge(-100,100,w,h,rect),"peek-left")
        self.assertEqual(snap_edge(680,100,w,h,rect),"peek-right")
        self.assertEqual(snap_edge(100,542,w,h,rect),"peek-bottom")
        self.assertEqual(snap_edge(100,-20,w,h,rect),"peek-top")
        self.assertIsNone(snap_edge(100,100,w,h,rect))
        self.assertEqual(clamp(-400,900,w,h,rect),(-100,542))
    def test_cake_boundaries(self):
        self.assertEqual([cake_stage(x) for x in (None,0,1,10,20,30,40,50,60,70,80,90,99,100)],[None,0,1,1,2,3,4,5,6,7,8,9,9,10])
    def test_focus_pause_resume_and_finish(self):
        f=FocusTimer();f.start(1,1000);f.pause(31000)
        self.assertEqual(f.remaining(1_000_000),30000)
        f.resume(100000);self.assertFalse(f.tick(129999))
        self.assertTrue(f.tick(130000));self.assertIsNone(f.remaining(130000))
        f.start(25,0);f.cancel();self.assertFalse(f.tick(99999999))
    def test_daily_counts_and_rollover(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"interactions.json";c=Counts(p)
            d1=date(2026,12,28);d2=date(2026,12,29)
            c.increment("pat",d1);c.increment("pat",d1);c.increment("tap",d1)
            self.assertEqual(Counts(p).today(d1),{"pat":2,"tap":1})
            self.assertEqual(c.today(d2),{"pat":0,"tap":0})
            c.increment("tap",d2);self.assertEqual(Counts(p).today(d2),{"pat":0,"tap":1})
    def test_no_unknown_zero_inference(self):
        d=validate({});self.assertIsNone(d["five_hour_remaining"]);self.assertIn("未知",age_status(d))
        with self.assertRaises(ValueError):validate({"weekly_remaining":101})
        with self.assertRaises(ValueError):validate({"daily_tokens_used":-1})
        with self.assertRaises(ValueError):validate({"five_hour_reset":"2026-12-28T12:00:00"})
    def test_stale_and_roundtrip(self):
        d=validate({"five_hour_remaining":0,"weekly_remaining":50,"recorded_at":(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()})
        self.assertIn("过时",age_status(d))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"quota.json";save(p,d);self.assertEqual(load(p),d)
    def test_limits_windows_by_duration(self):
        data=parse_limits({"rateLimits":{"primary":{"usedPercent":25,"windowDurationMins":10080,"resetsAt":1800000000},"secondary":{"usedPercent":100,"windowDurationMins":300,"resetsAt":None}}})
        self.assertEqual(data["weekly_remaining"],75)
        self.assertEqual(data["five_hour_remaining"],0)
        self.assertIsNone(data["five_hour_reset"])
        self.assertEqual(parse_limits({"rateLimits":{"primary":{"usedPercent":10,"windowDurationMins":60}}}),{})
    def test_daily_only_explicit_today(self):
        today=datetime.now().astimezone().date().isoformat()
        self.assertEqual(parse_daily({"dailyUsageBuckets":[{"startDate":today,"tokens":123}]})["daily_tokens_used"],123)
        self.assertEqual(parse_daily({"dailyUsageBuckets":[]}),{})
    @unittest.skipIf(os.name=="nt","Fake child executable uses POSIX shebang")
    def test_read_only_official_rpc_mock(self):
        # Fake transport only: never starts real Codex or network.
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"codex"
            exe.write_text("""#!/usr/bin/env python3
import json, sys
for line in sys.stdin:
    m=json.loads(line)
    if m['method']=='initialize': r={}
    elif m['method']=='initialized': continue
    elif m['method']=='account/rateLimits/read':
        r={'rateLimits': {'primary':{'usedPercent':40,'windowDurationMins':300,'resetsAt':None}}}
    elif m['method']=='account/usage/read': r={}
    else: raise SystemExit(2)
    print(json.dumps({'id':m['id'],'result':r}),flush=True)
""")
            exe.chmod(0o700)
            with patch("codex_usage.shutil.which",return_value=str(exe)):
                d=fetch(timeout=2)
            self.assertEqual(d["five_hour_remaining"],60)
            self.assertIn("recorded_at",d)
if __name__=="__main__":unittest.main()


class DropGeometryTests(unittest.TestCase):
    def test_monitor_and_taskbar_target(self):
        from engine import choose_drop_edge,place_edge
        work=(0,0,1707,912);full=(0,0,1707,960)
        for cursor,edge,rect,expected in (
            ((0,400),"peek-left",work,(0,200)),
            ((1706,400),"peek-right",work,(1487,200)),
            ((800,0),"peek-top",work,(600,0)),
            ((800,911),"peek-bottom",work,(600,674)),
            ((800,959),"peek-bottom",full,(600,722)),
            ((800,400),None,work,(600,200))):
            self.assertEqual(choose_drop_edge(cursor,work,full),(edge,rect))
            self.assertEqual(place_edge(600,200,220,238,edge,rect),expected)


class PreviewLoopTests(unittest.TestCase):
    def setUp(self):
        self.clips={name:Clip(("a","b"),(100,100),loop) for name,loop in (("idle",True),("study",True),("thinking",True),("waiting",True),("cake",True),("wave",False))}
    def test_manual_loops_return_after_three_cycles(self):
        for action in ("study","thinking","waiting","cake"):
            e=Engine(self.clips,0,42);e.play_preview(action,0)
            for t in (199,200,399,400,599):
                e.tick(t);self.assertEqual(e.state,action)
            e.tick(600);self.assertEqual(e.state,"idle");self.assertIsNone(e.preview_loops)
    def test_preview_returns_to_focus_and_oneshot_only_once(self):
        e=Engine(self.clips,0,42);e.set_mode("study",0)
        e.play_preview("cake",0);e.tick(600);self.assertEqual(e.state,"study")
        e.play_preview("wave",1000);e.tick(1199);self.assertEqual(e.state,"wave")
        e.tick(1200);self.assertEqual(e.state,"study")
    def test_persistent_mode_and_interrupt_clear_preview(self):
        e=Engine(self.clips,0,42);e.set_mode("study",0);e.tick(1000)
        self.assertEqual(e.state,"study");self.assertIsNone(e.preview_loops)
        e.play_preview("thinking",0);e.play("wave",100);e.tick(300)
        self.assertEqual(e.state,"study");self.assertIsNone(e.preview_loops)


class AuditRegressionTests(unittest.TestCase):
    def test_daily_date_never_reuses_yesterday(self):
        from quota import daily_for_today
        d={"daily_tokens_used":12345,"daily_bucket_date":"2026-12-28"}
        self.assertEqual(daily_for_today(d,date(2026,12,28)),12345)
        self.assertIsNone(daily_for_today(d,date(2026,12,29)))
        d={"daily_tokens_used":12345,"recorded_at":datetime(2026,12,28,12).astimezone().isoformat()}
        self.assertEqual(daily_for_today(d,date(2026,12,28)),12345)
        self.assertIsNone(daily_for_today(d,date(2026,12,29)))
        self.assertIsNone(daily_for_today({"daily_tokens_used":12345},date(2026,12,29)))
    def test_binding_requires_literal_true_and_no_implicit_fallback(self):
        from codex_usage import load_binding,resolve_executable
        import json
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"binding.json"
            for value in ("false",1,False,None):
                path.write_text(json.dumps({"auto_refresh":value}),encoding="utf8")
                self.assertFalse(load_binding(path)["auto_refresh"])
            path.write_text('{"auto_refresh":true}',encoding="utf8")
            self.assertTrue(load_binding(path)["auto_refresh"])
            with patch("codex_usage.shutil.which",return_value="different-codex.exe") as lookup:
                self.assertIsNone(resolve_executable(str(Path(tmp)/"codex.exe")))
                lookup.assert_not_called()
                self.assertEqual(resolve_executable(),"different-codex.exe")
