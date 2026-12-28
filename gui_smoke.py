"""GUI event handlers smoke check; run via Qt offscreen on Linux test environment."""
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt,QPoint,QPointF,QStandardPaths
from PySide6.QtTest import QTest
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from main import Pet,ASSETS,now
from assets_manifest import load_clips
from engine import Clip
from interactions import Counts
app=QApplication([])
app.setApplicationName("BerryBuddyDesktop-Test");app.setQuitOnLastWindowClosed(False)
QStandardPaths.setTestModeEnabled(True)
# The GUI test never starts a local Codex CLI, even if previous test settings exist.
import codex_usage
codex_usage.load_binding=lambda path: {"executable":None,"auto_refresh":False}

clips=load_clips(ASSETS)
required={"idle","idle-smile","nap","study","study-smile","clap","thinking","head-pat","head-rub","cake","wave","waiting","failed","step-left","step-right","peek-left","peek-right","peek-bottom","peek-top"}
assert required.issubset(clips),sorted(required-set(clips))
pet=Pet(clips)
with tempfile.TemporaryDirectory() as tmp:
    pet.counts=Counts(Path(tmp)/"counters.json")
    pet.show()
    QTest.qWait(80)
    QTest.mouseClick(pet,Qt.LeftButton,Qt.NoModifier,QPoint(110,80))
    assert pet.counts.today()=={"pat":1,"tap":0}
    assert pet.engine.state=="head-pat"
    QTest.mouseClick(pet,Qt.RightButton,Qt.NoModifier,QPoint(110,80))
    assert pet.counts.today()=={"pat":1,"tap":1}
    assert pet.engine.state=="head-rub"
    # Press and drag with explicit pressed buttons; verify release does not count.
    QTest.mousePress(pet,Qt.LeftButton,Qt.NoModifier,QPoint(110,80))
    old=pet.pos();p=QPointF(10,80);g=QPointF(old+QPoint(10,80))
    e=QMouseEvent(QMouseEvent.MouseMove,p,p,g,Qt.NoButton,Qt.LeftButton,Qt.NoModifier)
    QApplication.sendEvent(pet,e)
    QTest.mouseRelease(pet,Qt.LeftButton,Qt.NoModifier,QPoint(10,80))
    assert pet.counts.today()=={"pat":1,"tap":1}
    # Drag state/direction and frame progress, including reversal within the same drag.
    pet.engine.set_mode("study",now())
    screen=app.primaryScreen();a=screen.availableGeometry()
    pet.move(a.center()-QPoint(110,119))
    def send_mouse(kind,glob,button,buttons):
        local=QPointF(glob-pet.pos())
        QApplication.sendEvent(pet,QMouseEvent(kind,local,local,QPointF(glob),button,buttons,Qt.NoModifier))
    start=pet.pos()+QPoint(110,80)
    send_mouse(QMouseEvent.MouseButtonPress,start,Qt.LeftButton,Qt.LeftButton)
    cursor=start+QPoint(75,0)
    send_mouse(QMouseEvent.MouseMove,cursor,Qt.NoButton,Qt.LeftButton)
    assert pet.dragged and pet.drag_direction=="step-right"
    assert pet.pos()==pet.drag_origin+QPoint(75,0)
    initial=pet.frame_path
    pet.drag_step_started-=pet.clips["step-right"].durations[0]+1
    pet.update_animation(); assert pet.frame_path!=initial
    cursor=start+QPoint(55,0)
    send_mouse(QMouseEvent.MouseMove,cursor,Qt.NoButton,Qt.LeftButton)
    assert pet.drag_direction=="step-left"
    send_mouse(QMouseEvent.MouseButtonRelease,cursor,Qt.LeftButton,Qt.NoButton)
    assert pet.engine.mode=="study" and not pet.dragged
    assert pet.counts.today()=={"pat":1,"tap":1}
    # Simulate every edge, selecting by actual cursor target rather than prior clamp.
    for edge,target in (("peek-left",QPoint(a.left(),a.center().y())),
                        ("peek-right",QPoint(a.right(),a.center().y())),
                        ("peek-top",QPoint(a.center().x(),a.top())),
                        ("peek-bottom",QPoint(a.center().x(),a.bottom()))):
        pet.edge=None;pet.engine.set_mode("study",now());pet.move(a.center()-QPoint(110,119))
        start=pet.pos()+QPoint(110,80)
        send_mouse(QMouseEvent.MouseButtonPress,start,Qt.LeftButton,Qt.LeftButton)
        send_mouse(QMouseEvent.MouseMove,target,Qt.NoButton,Qt.LeftButton)
        send_mouse(QMouseEvent.MouseButtonRelease,target,Qt.LeftButton,Qt.NoButton)
        assert pet.edge==edge,(edge,pet.edge)
        assert pet.return_mode=="study"
        axis={"peek-left":(pet.x(),a.left()),"peek-right":(pet.x()+pet.width()-1,a.right()),
              "peek-top":(pet.y(),a.top()),"peek-bottom":(pet.y()+pet.height()-1,a.bottom())}[edge]
        assert axis[0]==axis[1],(edge,axis)
        pic=pet.pixmaps[pet.frame_path];r=pet.paint_target(pic)
        inset=pet.edge_inset(pic,edge)*min(pet.width()/pic.width(),pet.height()/pic.height())
        contact={"peek-left":r.left()+inset,"peek-right":r.right()-inset,
                 "peek-top":r.top()+inset,"peek-bottom":r.bottom()-inset}[edge]
        expected={"peek-left":0,"peek-right":pet.width(),"peek-top":0,"peek-bottom":pet.height()}[edge]
        assert abs(contact-expected)<0.01,(edge,contact,expected)
        assert pet.engine.mode==edge+"-hold"
        # After the first reveal, no position, frame or edge contact oscillation.
        pet.engine.started=now()-pet.clips[edge].total-20
        pet.update_animation()
        assert pet.engine.state==edge+"-hold"
        stable=pet.frame_path;position=pet.pos()
        pet.engine.started=now()-120000
        pet.update_animation()
        assert pet.frame_path==stable and pet.pos()==position
        # Both click actions stay attached, then return to the same open-eyed pose.
        for action in ("-pat","-tap"):
            pet.engine.play(edge+action,now());pet.update_animation()
            assert pet.engine.state==edge+action and pet.pos()==position
            pet.engine.started=now()-pet.clips[edge+action].total-20;pet.update_animation()
            assert pet.engine.state==edge+"-hold" and pet.frame_path==stable and pet.pos()==position

    pet.edge=None
    for mode in sorted(required):
        pet.engine.set_mode(mode,now());pet.update_animation()
        assert pet.frame_path in pet.pixmaps and not pet.pixmaps[pet.frame_path].isNull(),mode
    pet.engine.set_mode("idle",now());pet.last_interaction=now();pet.next_auto_study=now()-1;pet.update_animation()
    assert pet.engine.state=="study" and pet.auto_study_until is not None
    pet.auto_study_until=now()-1;pet.update_animation();assert pet.engine.state=="idle"
    pet.engine.set_mode("idle",now());pet.last_interaction=now()-721000;pet.update_animation()
    assert pet.engine.state=="nap"
    pet.wake();assert pet.engine.state=="idle"
    for action in ("study","thinking","waiting","cake"):
        pet.engine.set_mode("idle",now());pet.switch(action,True,manual=True)
        assert pet.engine.mode=="idle" and pet.engine.preview_loops==(3 if pet.clips[action].loop else 1)
        pet.engine.started=now()-pet.clips[action].total*pet.engine.preview_loops-1
        pet.update_animation();assert pet.engine.state=="idle"
    pet.start_focus(25);assert pet.engine.mode=="study"
    pet.switch("cake",True,manual=True)
    assert pet.engine.mode=="study" and pet.engine.state=="cake"
    pet.engine.started=now()-pet.clips["cake"].total*3-1
    pet.update_animation();assert pet.engine.state=="study" and pet.focus.remaining(now())>0
    pet.toggle_focus();assert pet.focus.paused_ms is not None
    pet.toggle_focus();assert pet.focus.paused_ms is None
    pet.focus.ends_at=now()-1;pet.update_animation();assert pet.engine.state=="clap"
    # At the exact end of a step, transition to idle must not reverse travel.
    from unittest.mock import patch
    pet.edge=None;pet.engine.set_mode("idle",now());pet.move(a.center()-QPoint(110,119))
    start_x=pet.x();pet.switch("step-right",False,manual=True)
    duration=pet.step_duration;begin=pet.step_started
    with patch("main.now",return_value=begin+int(duration)-1):
        pet.update_animation();almost=pet.x()
    with patch("main.now",return_value=begin+int(duration)+10):
        pet.update_animation()
    assert pet.x()>=almost and pet.x()==start_x+42 and pet.step is None
    pet.switch("step-left",False,manual=True);assert pet.step is not None
    pet.switch("thinking",False,manual=True);assert pet.step is None
    pet.switch("step-right",False,manual=True);pet.home();assert pet.step is None
    pet.resize_pet(280)
    assert pet.width()==280
    pet.show_quota()
    QTest.qWait(100)
    assert pet.quota_window.isVisible()
    q=pet.quota_window
    # No real worker or account read: verify UI exclusion and failure recovery.
    with patch("main.threading.Thread"):
        q.refresh(True)
        assert not q.refresh_button.isEnabled()
        assert all(not a.isEnabled() for a in q.edit_actions)
        called=[]
        q.edit_action(lambda:called.append(True));assert not called
    q.on_fetched(None,"mock failure")
    assert q.refresh_button.isEnabled() and all(a.isEnabled() for a in q.edit_actions)
    with patch("main.quota.save"):
        q.update_data({"daily_tokens_used":42,"daily_bucket_date":"1900-01-01"})
    assert q.refresh_error is None and q.berry_tally.used is None
    assert "Shift" in pet.toolTip()

    assert "开始专注" in pet.quota_window.focus_button.text()
    pet.start_focus(15);pet.quota_window.update_live_labels();assert "剩余" in pet.quota_window.focus_button.text()
    pet.cancel_focus();pet.quota_window.update_live_labels();assert "开始专注" in pet.quota_window.focus_button.text()
    pet.quota_window.close();QTest.qWait(150);assert pet.isVisible() and not pet.quota_window.isVisible()
    pet.show_quota();QTest.qWait(80);assert pet.quota_window.isVisible()
    pet.close()
print("GUI interaction smoke: passed")
