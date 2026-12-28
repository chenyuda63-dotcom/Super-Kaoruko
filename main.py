"""Standalone Windows desktop companion; avoids modifications to ChatGPT or system settings."""
import sys,time,math,threading,argparse,json,hashlib
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QPoint,QRect,QRectF,Signal,QStandardPaths,QEvent,QLockFile
from PySide6.QtGui import QPainter,QPixmap,QImage,QCursor,QColor,QPen,QBrush,QIcon
from PySide6.QtWidgets import QApplication,QWidget,QMenu,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QInputDialog,QMessageBox,QSystemTrayIcon,QCheckBox
from PySide6.QtNetwork import QLocalServer,QLocalSocket
from engine import Engine, FocusTimer, clamp, choose_drop_edge, place_edge
from assets_manifest import load_clips
import quota
from interactions import Counts

ROOT=Path(__file__).parent
ASSETS=ROOT/"assets"
def now(): return int(time.monotonic()*1000)
def formatted(t):
    return datetime.fromisoformat(t).astimezone().strftime("%m-%d %H:%M") if t else "未知"

class CakeGauge(QWidget):
    """Single segmented quota ring. Dark pink is remaining; sakura pink is used."""
    def __init__(self,data,parent=None):
        super().__init__(parent)
        self.data=data
        self.setFixedSize(156,156)
        def detail(label,key):
            value=data.get(key+"_remaining")
            return f"{label}：{'未知' if value is None else f'{value:g}% 剩余'}\n重置：{formatted(data.get(key+'_reset'))}"
        self.setToolTip(detail("五小时","five_hour")+"\n\n"+detail("每周","weekly")+"\n\n浅粉：已用 · 深粉：剩余\n虚线：未知；蛋糕按较少的剩余额度")
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("五小时及每周剩余额度，鼠标悬停查看详情")
        # A dedicated non-activating hover card, independent of native tooltip delay.
        self.setMouseTracking(True)
        self._hovered=False
        self.hover_card=QLabel(self,Qt.ToolTip|Qt.FramelessWindowHint)
        self.hover_card.setAttribute(Qt.WA_ShowWithoutActivating)
        self.hover_card.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hover_card.setTextFormat(Qt.RichText)
        self.hover_card.setStyleSheet("QLabel{background:#fff5f8;color:#75465c;border:1px solid #e9b8cf;border-radius:10px;padding:10px;font-size:13px;}")
        self.hover_card.hide()
        self.hover_timer=QTimer(self);self.hover_timer.setSingleShot(True);self.hover_timer.setInterval(120)
        self.hover_timer.timeout.connect(self.show_hover_card)
    def refresh_data(self,data):
        self.data=data
        def detail(label,key):
            value=data.get(key+"_remaining")
            return f"{label}: "+("未知" if value is None else f"{value:g}%")+"\n重置: "+formatted(data.get(key+"_reset"))
        self.base_tooltip=detail("五小时","five_hour")+"\n"+detail("每周","weekly")
        self.update()
        if self._hovered:self.show_hover_card()
    def hover_html(self):
        def line(label,key):
            val=self.data.get(key+"_remaining")
            value="未知" if val is None else f"{val:g}%"
            reset=formatted(self.data.get(key+"_reset"))
            return f"<b>{label} &nbsp; <span style='color:#c16a98'>{value}</span></b><br><span style='font-size:11px;color:#9b7989'>重置 {reset}</span>"
        body=line("五小时","five_hour")+"<br><br>"+line("每周","weekly")
        status=quota.age_status(self.data)
        if "过时" in status or "未知" in status:
            body+="<br><span style='font-size:10px;color:#9b7989'>"+status+"</span>"
        return body
    def show_hover_card(self):
        if not self._hovered or not self.isVisible():return
        self.hover_card.setText(self.hover_html());self.hover_card.adjustSize()
        r=self.mapToGlobal(QPoint(self.width()+8,12))
        screen=QApplication.screenAt(self.mapToGlobal(self.rect().center())) or QApplication.primaryScreen()
        area=screen.availableGeometry()
        if r.x()+self.hover_card.width()>area.right():
            r=self.mapToGlobal(QPoint(-self.hover_card.width()-8,12))
        x=max(area.left(),min(r.x(),area.right()-self.hover_card.width()+1))
        y=max(area.top(),min(r.y(),area.bottom()-self.hover_card.height()+1))
        self.hover_card.move(x,y);self.hover_card.show();self.hover_card.raise_()
    def enterEvent(self,event):
        self._hovered=True;self.hover_timer.start();super().enterEvent(event)
    def leaveEvent(self,event):
        self._hovered=False;self.hover_timer.stop();self.hover_card.hide();super().leaveEvent(event)
    def hideEvent(self,event):
        self._hovered=False;self.hover_timer.stop();self.hover_card.hide();super().hideEvent(event)
    def event(self,event):
        if event.type()==QEvent.ToolTip and hasattr(self,"hover_card"):
            if self._hovered:self.show_hover_card()
            return True
        return super().event(event)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.scale(self.width()/202,self.height()/202)
        values=[self.data.get("five_hour_remaining"),self.data.get("weekly_remaining")]
        rect=QRect(12,12,178,178)
        # The short arc is centered at the top and the long arc at the bottom.
        # The 13-degree open spaces on each side remain visibly separate even
        # with round caps. Neither progress stroke crosses its own segment.
        for start,span,value in ((146,112,values[0]),(21,222,values[1])):
            pen=QPen(QColor("#f7dce4"),10)
            pen.setCapStyle(Qt.RoundCap)
            if value is None:pen.setStyle(Qt.DotLine)
            p.setPen(pen);p.setBrush(Qt.NoBrush)
            p.drawArc(rect,start*16,-span*16)
            if value is not None and value>0:
                pen=QPen(QColor("#e49eb5"),10);pen.setCapStyle(Qt.RoundCap);p.setPen(pen)
                p.drawArc(rect,start*16,-round(span*16*value/100))
        # The cake encodes the scarcer of both known windows; an unknown window is not zero.
        value=min(values) if all(v is not None for v in values) else None
        stage=quota.cake_stage(value)
        if not hasattr(self,"_art_stage") or self._art_stage!=stage:
            self._art_stage=stage
            self._art=QPixmap(str(ASSETS/"cake-gauge"/f"{stage:02d}.png")) if stage is not None else QPixmap()
        art=self._art
        if not art.isNull():
            p.drawPixmap(QRect(39,52,124,98),art,QRect(0,56,384,304) if art.width()==384 and art.height()==416 else art.rect())
        else:
            p.setPen(QColor("#a4979f"));p.drawText(QRect(50,56,102,83),Qt.AlignCenter,"—")

class BerryTally(QWidget):
    """One strawberry per 10k used tokens; no assumed daily cap."""
    def __init__(self,data,parent=None):
        super().__init__(parent)
        self.setFixedSize(268,57)
        self.berry=QPixmap(str(ASSETS/"strawberry-token.png"))
        self.refresh_data(data)
    def refresh_data(self,data):
        self.used=quota.daily_for_today(data);self.limit=data.get("daily_token_limit")
        value="未知" if self.used is None else f"{self.used:,} Token"
        detail="今日 Codex Token: "+value+"\n每颗草莓代表 10,000 Token; 不表示每日上限."
        if self.limit is not None:detail+=f"\n每日上限: {self.limit:,}"
        if data.get("daily_bucket_date"):detail+="\n数据日期: "+data["daily_bucket_date"]
        if self.toolTip()!=detail:self.setToolTip(detail)
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setPen(QColor("#694957"));font=p.font();font.setPixelSize(14);font.setBold(True);p.setFont(font)
        p.drawText(QRect(0,0,self.width(),23),Qt.AlignCenter,"今日 Token  "+("—" if self.used is None else f"{self.used:,}"))
        def berry_at(x,y,fraction=1):
            rect=QRect(x,y,22,26)
            if self.berry.isNull():
                p.setPen(Qt.NoPen);p.setBrush(QColor("#efa3b4"));p.drawEllipse(rect);return
            p.save();p.setOpacity(.18);p.drawPixmap(rect,self.berry,self.berry.rect());p.restore()
            if fraction>0:
                p.save();p.setClipRect(QRect(x,y+round(26*(1-fraction)),22,max(1,round(26*fraction))));p.drawPixmap(rect,self.berry,self.berry.rect());p.restore()
        if self.used is None or self.used==0:berry_at((self.width()-22)//2,27,0);return
        count,rem=divmod(self.used,10000);part=rem/10000
        if count<=4:
            n=count+(part>0);x=(self.width()-n*27+5)//2
            for i in range(count):berry_at(x+i*27,27)
            if part:berry_at(x+count*27,27,part)
        else:
            label=f"× {count:,}";font.setBold(False);font.setPixelSize(12);p.setFont(font);p.setPen(QColor("#aa7389"))
            width=p.fontMetrics().horizontalAdvance(label)
            total=22+5+width+(28 if part else 0);x=(self.width()-total)//2
            berry_at(x,27);p.drawText(QRect(x+27,27,width+3,26),Qt.AlignVCenter,label)
            if part:berry_at(x+27+width+6,27,part)

class QuotaWindow(QDialog):
    fetched=Signal(object,object)
    def __init__(self,pet,path):
        super().__init__(pet); self.setWindowTitle("莓莓桌宠 · 蛋糕能量"); self.path=path;self.pet=pet
        self.setWindowFlags(self.windowFlags()|Qt.WindowStaysOnTopHint)
        self.setStyleSheet("""
          QDialog {background:#fff9f5;color:#694957;}
          QLabel {color:#694957;}
          QPushButton {background:#f8e5eb;border:1px solid #f1d5df;border-radius:10px;padding:6px 12px;color:#86546c;}
          QPushButton:hover {background:#f5dce5;} QPushButton:pressed {background:#efc8d7;}
          QPushButton::menu-indicator {image:none;}
          QToolTip {background:#fff9f5;color:#694957;border:1px solid #e7c8d3;padding:7px;}
        """)
        self.data=quota.validate({})
        if path.exists():
            try:self.data=quota.load(path)
            except (ValueError,OSError): pass
        self.setMinimumWidth(302)
        self.box=QVBoxLayout(self);self.box.setContentsMargins(16,12,16,14);self.box.setSpacing(5)
        header=QHBoxLayout()
        title=QLabel("蛋糕能量");title.setStyleSheet("font-size:18px;font-weight:600;")
        header.addWidget(title);header.addStretch()
        self.refresh_button=QPushButton("刷新");self.refresh_button.setToolTip("读取本机 Codex 额度");self.refresh_button.clicked.connect(lambda:self.refresh(False))
        header.addWidget(self.refresh_button)
        self.more_button=QPushButton("···");self.more_button.setToolTip("更多设置");self.more_button.setFixedWidth(39);header.addWidget(self.more_button)
        self.more_menu=QMenu(self.more_button);self.edit_actions=[];self.editing=False
        for title,fn in (("手动记录",self.manual),("导入 JSON",self.import_json),("选择本机 Codex.exe",self.select_cli)):
            action=self.more_menu.addAction(title);self.edit_actions.append(action)
            action.triggered.connect(lambda checked=False,f=fn:self.edit_action(f))
        self.more_menu.addSeparator()
        self.auto_check=self.more_menu.addAction("每 5 分钟自动刷新");self.auto_check.setCheckable(True)
        self.more_button.setMenu(self.more_menu)
        self.box.addLayout(header)
        self.body=QVBoxLayout();self.body.setSpacing(8);self.box.addLayout(self.body)
        self.fetched.connect(self.on_fetched)
        self.auto_timer=QTimer(self);self.auto_timer.setInterval(300_000);self.auto_timer.timeout.connect(lambda:self.refresh(True))
        self.auto_check.toggled.connect(self.auto_toggle)
        self.refresh_error=None;self.auto_request=False
        from codex_usage import load_binding
        self.binding_path=self.path.with_name("codex-binding.json")
        binding=load_binding(self.binding_path);self.codex_exe=binding["executable"]
        self.auto_check.blockSignals(True);self.auto_check.setChecked(binding["auto_refresh"]);self.auto_check.blockSignals(False)
        self.status_timer=QTimer(self);self.status_timer.timeout.connect(self.update_live_labels);self.status_timer.start(1000)
        self.render()
        if self.auto_check.isChecked():
            self.auto_timer.start();QTimer.singleShot(200,lambda:self.refresh(True))
    def render(self):
        d=self.data
        if hasattr(self,"ring"):
            self.ring.refresh_data(d);self.berry_tally.refresh_data(d)
            self.berry_date=datetime.now().astimezone().date()
            self.update_live_labels()
            return
        ring=CakeGauge(d);self.body.addWidget(ring,alignment=Qt.AlignHCenter)
        self.ring=ring
        self.berry_tally=BerryTally(d);self.body.addWidget(self.berry_tally,alignment=Qt.AlignHCenter)
        self.berry_date=datetime.now().astimezone().date()
        self.counts_label=QLabel();self.counts_label.setAlignment(Qt.AlignCenter)
        self.counts_label.setStyleSheet("background:#f9e9ee;border-radius:10px;padding:8px;font-size:13px;color:#8b5d72;")
        self.body.addWidget(self.counts_label)
        self.focus_button=QPushButton("开始专注  ▾");self.focus_button.setMinimumHeight(42)
        self.focus_button.setStyleSheet("QPushButton{background:#edc1d0;color:#75445c;border:0;border-radius:12px;font-size:14px;font-weight:600;padding:9px;} QPushButton:hover{background:#eab3c5;}")
        self.focus_button.clicked.connect(self.open_focus_menu);self.body.addWidget(self.focus_button)
        self.update_live_labels()
    def open_focus_menu(self):
        menu=QMenu(self.focus_button)
        active=self.pet.focus.remaining(now()) is not None
        if active:
            menu.addAction("继续" if self.pet.focus.paused_ms is not None else "暂停").triggered.connect(self.pet.toggle_focus)
            menu.addAction("结束专注").triggered.connect(self.pet.cancel_focus)
            menu.addSeparator()
        for minutes in (15,25,45,60):
            menu.addAction(f"{minutes} 分钟").triggered.connect(lambda checked=False,m=minutes:self.pet.start_focus(m))
        menu.addAction("自定义时长…").triggered.connect(self.custom_focus)
        menu.exec(self.focus_button.mapToGlobal(QPoint(0,self.focus_button.height())))
    def custom_focus(self):
        minutes,ok=QInputDialog.getInt(self,"专注时长","多少分钟？",25,1,240,1)
        if ok:self.pet.start_focus(minutes)
    def update_live_labels(self):
        if not hasattr(self,"ring"):return
        d=self.data
        today=datetime.now().astimezone().date()
        if today!=self.berry_date:
            self.berry_date=today
            self.berry_tally.refresh_data(d)
        detail=f"{d['source']}\n记录时间：{formatted(d.get('recorded_at'))}\n{quota.age_status(d)}"+("\n最近刷新失败："+str(self.refresh_error) if self.refresh_error else "")
        self.refresh_button.setToolTip("读取本机 Codex 额度\n"+detail)
        if not hasattr(self.ring,"base_tooltip"):self.ring.base_tooltip=self.ring.toolTip()
        ring_tooltip=self.ring.base_tooltip+"\n\n"+detail
        if self.ring.toolTip()!=ring_tooltip:self.ring.setToolTip(ring_tooltip)
        def value(key):
            v=d.get(key+"_remaining")
            return "未知" if v is None else f"{v:g}%"
        pet_tip=f"Codex 剩余\n五小时 {value('five_hour')}  ·  每周 {value('weekly')}\n双击查看蛋糕看板"
        pet_tip+="\nShift + \u53f3\u952e / \u4e2d\u952e: \u8bbe\u7f6e"
        if self.pet.toolTip()!=pet_tip:self.pet.setToolTip(pet_tip)
        if self.pet.tray and self.pet.tray.toolTip()!=pet_tip:self.pet.tray.setToolTip(pet_tip)
        if self.refresh_error and self.refresh_button.isEnabled():self.refresh_button.setText("重试")
        counts=self.pet.counts.today()
        self.counts_label.setText(f"摸头  {counts['pat']}       ·       敲头  {counts['tap']}")
        remaining=self.pet.focus.remaining(now())
        self.focus_button.setText("开始专注  ▾" if remaining is None else self.pet.focus_label()+"  ▾")
    def save_codex_binding(self):
        try:
            from codex_usage import save_binding
            save_binding(self.binding_path,self.codex_exe,self.auto_check.isChecked())
        except OSError:pass
    def auto_toggle(self,on):
        self.save_codex_binding()
        if on:
            self.auto_timer.start();self.refresh(True)
        else:self.auto_timer.stop()
    def update_data(self,d):
        self.data=quota.validate(d);self.refresh_error=None
        if self.refresh_button.isEnabled():self.refresh_button.setText("\u5237\u65b0")
        try:quota.save(self.path,self.data)
        except OSError: QMessageBox.warning(self,"保存失败","本次记录仅在当前界面显示。")
        self.render()
    def edit_action(self,fn):
        if not self.refresh_button.isEnabled() or self.editing:return
        self.editing=True
        try:fn()
        finally:self.editing=False
    def manual(self):
        raw={}
        for k,title in quota_titles:
            val=self.data.get(k)
            s,ok=QInputDialog.getText(self,"手动记录",title+"（留空=未知）",text="" if val is None else str(val))
            if not ok:return
            try: raw[k]=(int(s) if k.startswith("daily_") else float(s) if k.endswith("remaining") else s) if s.strip() else None
            except ValueError:QMessageBox.warning(self,"格式错误","请输入有效数字。");return
        raw["recorded_at"]=datetime.now(timezone.utc).isoformat()
        try:self.update_data(raw)
        except ValueError as e:QMessageBox.warning(self,"格式错误",str(e))
    def import_json(self):
        f,_=QFileDialog.getOpenFileName(self,"选择配额 JSON","","JSON (*.json)")
        if not f:return
        try:
            d=quota.load(f);d["source"]="手动输入/本地 JSON（非实时）";self.update_data(d)
        except (ValueError,OSError) as e:QMessageBox.warning(self,"导入失败",str(e))
    def select_cli(self):
        f,_=QFileDialog.getOpenFileName(self,"选择本机官方 Codex CLI","","Codex (codex.exe)")
        if not f:return
        if Path(f).name.lower()!="codex.exe":
            QMessageBox.warning(self,"文件不符合要求","请选择已安装的官方 codex.exe。");return
        self.codex_exe=f;self.save_codex_binding();self.refresh(False)
    def refresh(self,automatic=False):
        if not self.refresh_button.isEnabled() or (automatic and self.editing):return
        for action in self.edit_actions:action.setEnabled(False)
        self.auto_request=automatic;self.refresh_button.setEnabled(False);self.refresh_button.setText("读取中…");exe=self.codex_exe
        def worker():
            try:
                from codex_usage import fetch
                self.fetched.emit(fetch(executable=exe),None)
            except Exception as e:self.fetched.emit(None,str(e))
        threading.Thread(target=worker,daemon=True).start()
    def on_fetched(self,data,error):
        for action in self.edit_actions:action.setEnabled(True)
        self.refresh_button.setEnabled(True);self.refresh_button.setText("刷新")
        if error:
            self.refresh_error=error;self.update_live_labels()
            if not self.auto_request:QMessageBox.warning(self,"无法读取额度",error)
            return
        self.refresh_error=None;self.update_data(data)

quota_titles=[
("five_hour_remaining","5 小时剩余%"),("weekly_remaining","每周剩余%"),
("daily_tokens_used","今日已使用 Token"),("daily_token_limit","每日 Token 上限"),
("five_hour_reset","5 小时重置时间，例如 2026-12-28T23:00:00+08:00"),
("weekly_reset","每周重置时间，例如 2026-12-29T10:00:00+08:00")]

class Pet(QWidget):
    def __init__(self,clips):
        super().__init__(); self.clips=clips; self.engine=Engine(clips,now());self.pixmaps=OrderedDict();self.pixmap_limit=72;self.frame_path=None
        self.setWindowTitle("莓莓桌宠");self.setWindowFlags(Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground);self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(220,238);self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("\u53cc\u51fb\uff1a\u86cb\u7cd5\u989d\u5ea6 / Shift+\u53f3\u952e\uff08\u6216\u4e2d\u952e\uff09\uff1a\u8bbe\u7f6e / \u5de6\u952e\u6478\u5934\u3001\u53f3\u952e\u6572\u5934")
        screen=QApplication.primaryScreen().availableGeometry();self.move(screen.right()-self.width()-24,screen.bottom()-self.height()-24)
        self.drag_origin=None;self.pressed_at=None;self.dragged=False;self.edge=None;self.step=None;self.step_started=0;self.step_duration=1
        self.drag_last=None;self.drag_direction="step-right";self.drag_step_started=0;self.drag_mode=None;self.edge_insets={}
        self.quota_window=None; self.return_mode="idle";self.right_press=None;self.edge_rect=None
        self.focus=FocusTimer();self.last_interaction=now();self.nap_enabled=True
        self.auto_study_enabled=True;self.auto_study_until=None;self.next_auto_study=now()+self.engine.rng.randint(90000,180000)
        folder=QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
        self.data_dir=Path(folder);self.counts=Counts(self.data_dir/"interactions.json")
        self.settings_path=self.data_dir/"pet-settings.json"
        self.settings_enabled=not QStandardPaths.isTestModeEnabled()
        if self.settings_enabled:self.restore_settings()
        self.tray=None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray=QSystemTrayIcon(QIcon(str(ASSETS/"berry-buddy.ico")),self)
            self.tray.setToolTip("\u8393\u8393 | \u5de6\u952e\u989d\u5ea6\uff0c\u53f3\u952e\u8bbe\u7f6e")
            self.tray.setToolTip("莓莓桌宠 · 中键或 Shift + 右键打开菜单")
            self.tray_menu=self.build_menu();self.tray_menu.aboutToShow.connect(self.rebuild_tray_menu);self.tray.setContextMenu(self.tray_menu);self.tray.show()
            self.tray.activated.connect(lambda reason:self.show_quota() if reason==QSystemTrayIcon.Trigger else None)
        self.timer=QTimer(self);self.timer.timeout.connect(self.update_animation);self.timer.start(40)
        self.update_animation()
    def restore_settings(self):
        try:
            d=json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(d,dict):return
        except (OSError,ValueError):return
        width=d.get("size",220)
        if type(width) is not int or width not in (180,220,280,360):width=220
        speed=d.get("speed",1.0)
        if type(speed) in (int,float) and speed in (.8,1.,1.2):self.engine.speed=float(speed)
        for attr in ("nap_enabled","auto_study_enabled"):
            if type(d.get(attr)) is bool:setattr(self,attr,d[attr])
        if type(d.get("idle_variations")) is bool:self.engine.idle_variations=d["idle_variations"]
        self.setFixedSize(width,round(width*208/192))
        pos=d.get("position")
        screen=QApplication.primaryScreen()
        if isinstance(pos,list) and len(pos)==2 and all(type(i) is int and abs(i)<100000 for i in pos):
            x,y=pos
            candidate=QApplication.screenAt(QPoint(x+self.width()//2,y+self.height()//2))
            if candidate:screen=candidate
            else:
                a=screen.availableGeometry();x,y=a.right()-self.width()-24,a.bottom()-self.height()-24
        else:
            a=screen.availableGeometry();x,y=a.right()-self.width()-24,a.bottom()-self.height()-24
        work=screen.availableGeometry().getRect();full=screen.geometry().getRect()
        edge=d.get("edge")
        if edge in ("peek-left","peek-right","peek-top","peek-bottom") and edge+"-hold" in self.clips:
            self.edge=edge;self.edge_rect=full if d.get("edge_rect")==list(full) else work
            self.return_mode="idle";self.engine.set_mode(edge+"-hold",now())
            self.move(*place_edge(x,y,self.width(),self.height(),edge,self.edge_rect))
        else:self.move(*clamp(x,y,self.width(),self.height(),work))
    def save_settings(self):
        if not self.settings_enabled:return
        data={"size":self.width(),"speed":self.engine.speed,"nap_enabled":self.nap_enabled,
              "auto_study_enabled":self.auto_study_enabled,"idle_variations":self.engine.idle_variations,
              "position":[self.x(),self.y()],"edge":self.edge,"edge_rect":list(self.edge_rect) if self.edge_rect else None}
        try:
            self.settings_path.parent.mkdir(parents=True,exist_ok=True)
            temp=self.settings_path.with_suffix(".tmp");temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(self.settings_path)
        except OSError:pass
    def set_preference(self,name,value):
        if name=="idle_variations":self.engine.idle_variations=bool(value)
        else:setattr(self,name,bool(value))
        if name=="nap_enabled" and not value and self.engine.mode=="nap":self.wake()
        if name=="auto_study_enabled" and not value and self.auto_study_until is not None:self.wake()
        self.save_settings()
    def set_speed(self,factor):
        if factor not in (.8,1.,1.2):return
        t=now();old=self.engine.speed
        self.engine.started=t-round((t-self.engine.started)*old/factor)
        if self.dragged:self.drag_step_started=t-round((t-self.drag_step_started)*old/factor)
        if self.step:
            progress=min(1.,(t-self.step_started)/self.step_duration)
            self.step_duration=self.step_duration*old/factor
            self.step_started=t-round(progress*self.step_duration)
        self.engine.speed=factor;self.save_settings()
    def elapsed_state(self):return now()-self.engine.started
    def update_animation(self):
        t=now()
        if self.dragged:
            clip=self.clips.get(self.drag_direction)
            if clip:
                self.display_frame(clip.frame(int((t-self.drag_step_started)*self.engine.speed)%clip.total))
            return
        if self.focus.tick(t):
            if self.edge:
                self.return_mode="idle"
                self.engine.play(self.edge+"-pat",t)
            else:
                self.switch("idle",True)
                if not self.engine.play("clap",t):self.engine.play("wave",t)
            self.refresh_counts()
        if self.focus.remaining(t) is None:
            if self.auto_study_until is not None and t>=self.auto_study_until:
                self.auto_study_until=None;self.next_auto_study=t+self.engine.rng.randint(120000,240000)
                if self.engine.mode=="study":self.engine.set_mode("idle",t)
            elif self.auto_study_enabled and self.auto_study_until is None and self.engine.mode==self.engine.state=="idle" and t>=self.next_auto_study and t-self.last_interaction<720000 and "study" in self.clips:
                self.auto_study_until=t+self.engine.rng.randint(90000,180000)
                self.engine.set_mode("study",t)
        if self.nap_enabled and self.engine.mode=="idle" and self.engine.state=="idle" and self.focus.remaining(t) is None and t-self.last_interaction>720000 and "nap" in self.clips:
            self.engine.set_mode("nap",t)
        old_state=self.engine.state
        path=self.engine.tick(t)
        if self.engine.state!=old_state and self.engine.state in ("step-left","step-right") and not self.edge and self.step is None:
            self.begin_step(self.engine.state,t)
        self.display_frame(path)
        if self.step:
            dx,origin=self.step
            fraction=min(1,(t-self.step_started)/self.step_duration)
            eased=(1-math.cos(math.pi*fraction))/2
            self.move_in_screen(origin.x()+round(dx*42*eased),origin.y())
            if fraction==1:self.step=None
    def begin_step(self,name,t):
        self.step=(-1 if name=="step-left" else 1,self.pos())
        self.step_started=t
        self.step_duration=self.clips[name].total/self.engine.speed
    def display_frame(self,path):
        if path!=self.frame_path:
            self.frame_path=path
            if path not in self.pixmaps:self.pixmaps[path]=QPixmap(path)
            self.pixmaps.move_to_end(path)
            while len(self.pixmaps)>self.pixmap_limit:self.pixmaps.popitem(last=False)
            self.update()
    def edge_inset(self,pic,edge):
        key=(self.frame_path,edge)
        if key in self.edge_insets:return self.edge_insets[key]
        im=pic.toImage();w,h=im.width(),im.height()
        vertical=edge in ("peek-left","peek-right")
        extent=w if vertical else h;cross=h if vertical else w
        reverse=edge in ("peek-right","peek-bottom")
        result=0
        # Scan only the border band. Align visible body rather than padded canvas.
        for offset in range(min(48,extent)):
            a=extent-1-offset if reverse else offset
            if any(im.pixelColor(a,b).alpha()>=32 if vertical else im.pixelColor(b,a).alpha()>=32 for b in range(cross)):
                result=offset;break
        self.edge_insets[key]=result
        return result
    def paint_target(self,pic):
        scale=min(self.width()/pic.width(),self.height()/pic.height())
        w,h=pic.width()*scale,pic.height()*scale
        x,y=(self.width()-w)/2,(self.height()-h)/2
        edge=self.edge if not self.dragged and self.edge and (self.engine.state==self.edge or self.engine.state.startswith(self.edge+"-")) else None
        if edge:
            inset=self.edge_inset(pic,edge)*scale
            if edge=="peek-left":x=-inset
            elif edge=="peek-right":x=self.width()-w+inset
            elif edge=="peek-top":y=-inset
            elif edge=="peek-bottom":y=self.height()-h+inset
        return QRectF(x,y,w,h)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.SmoothPixmapTransform)
        pic=self.pixmaps.get(self.frame_path)
        if pic and not pic.isNull():p.drawPixmap(self.paint_target(pic),pic,QRectF(pic.rect()))
    def move_in_screen(self,x,y,screen=None):
        screen=screen or QApplication.screenAt(QPoint(round(x+self.width()/2),round(y+self.height()/2))) or QApplication.primaryScreen()
        a=screen.availableGeometry()
        nx,ny=clamp(round(x),round(y),self.width(),self.height(),(a.x(),a.y(),a.width(),a.height()))
        self.move(nx,ny)
    def mousePressEvent(self,event):
        self.step=None;self.wake()
        if event.button()==Qt.LeftButton:
            self.pressed_at=event.globalPosition().toPoint();self.drag_origin=self.pos();self.dragged=False;self.step=None
            self.drag_last=self.pressed_at;self.drag_mode=self.return_mode if self.edge else self.engine.mode
            self.setCursor(Qt.ClosedHandCursor);event.accept()
        elif event.button()==Qt.RightButton:self.right_press=event.globalPosition().toPoint()
    def mouseMoveEvent(self,event):
        if self.pressed_at is not None and event.buttons()&Qt.LeftButton:
            cursor=event.globalPosition().toPoint()
            delta=cursor-self.pressed_at
            horizontal=cursor.x()-self.drag_last.x()
            direction=("step-right" if horizontal>0 else "step-left") if horizontal else self.drag_direction
            self.drag_last=cursor
            if self.dragged or delta.manhattanLength()>=5:
                t=now()
                if not self.dragged:
                    self.dragged=True;self.edge=None;self.drag_step_started=t
                elif direction!=self.drag_direction:self.drag_step_started=t
                self.drag_direction=direction
                self.move(self.drag_origin+delta)
                self.update_animation()
    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MiddleButton:
            self.open_menu(event.globalPosition().toPoint());return
        if event.button()==Qt.RightButton:
            if self.right_press is not None and (event.globalPosition().toPoint()-self.right_press).manhattanLength()<5:
                if event.modifiers()&Qt.ShiftModifier:self.open_menu(event.globalPosition().toPoint())
                else:
                    self.counts.increment("tap")
                    if self.edge:self.engine.play(self.edge+"-tap",now())
                    else:self.engine.play("head-rub",now())
                    self.refresh_counts()
            self.right_press=None;return
        if event.button()!=Qt.LeftButton or self.pressed_at is None:return
        self.setCursor(Qt.OpenHandCursor)
        was_dragged=self.dragged
        cursor=event.globalPosition().toPoint()
        screen=QApplication.screenAt(cursor) or self.screen() or QApplication.primaryScreen()
        if self.dragged:
            self.dragged=False
            self.engine.set_mode(self.drag_mode or "idle",now())
            work=screen.availableGeometry().getRect();full=screen.geometry().getRect()
            edge,rect=choose_drop_edge((cursor.x(),cursor.y()),work,full)
            if edge in self.clips:
                self.return_mode=self.engine.mode;self.edge=edge;self.edge_rect=rect
                self.engine.set_mode(edge+"-hold",now());self.engine.play(edge,now())
                self.move(*place_edge(self.x(),self.y(),self.width(),self.height(),edge,rect))
            else:
                self.edge=None;self.move_in_screen(self.x(),self.y(),screen)
            self.update_animation()
        else:
            self.counts.increment("pat")
            if self.edge:self.engine.play(self.edge+"-pat",now())
            elif not self.engine.play("head-pat",now()):self.engine.play("wave",now())
            self.refresh_counts()
        self.pressed_at=None;self.dragged=False;self.drag_origin=None;self.drag_last=None;self.drag_mode=None
        if was_dragged:self.save_settings()
    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.LeftButton:self.show_quota()
    def switch(self,name,mode=False,manual=False):
        self.step=None;self.wake()
        if self.edge:
            self.edge=None;self.move_in_screen(self.x(),self.y());self.engine.set_mode(self.return_mode,now())
        if manual and name!="idle":
            if self.focus.ends_at is not None and self.engine.mode!="study":
                self.engine.set_mode("study",now())
            self.engine.play_preview(name,now())
        elif manual and name=="idle" and self.focus.ends_at is not None:
            self.engine.set_mode("study",now())
        elif mode:self.engine.set_mode(name,now())
        else:self.engine.play(name,now())
        if name in ("step-left","step-right"):
            self.begin_step(name,now())
    def contextMenuEvent(self,event):
        event.accept()  # plain right-click is a head tap, not the menu
    def open_menu(self,pos):
        self.wake();self.build_menu().exec(pos)
    def refresh_counts(self):
        if self.quota_window and self.quota_window.isVisible():self.quota_window.update_live_labels()
    def focus_label(self):
        ms=self.focus.remaining(now())
        if ms is None:return "未开始"
        sec=(ms+999)//1000
        return ("已暂停 · " if self.focus.paused_ms is not None else "剩余 ")+f"{sec//60:02d}:{sec%60:02d}"
    def wake(self):
        self.last_interaction=now()
        self.next_auto_study=self.last_interaction+self.engine.rng.randint(90000,180000)
        if self.auto_study_until is not None:
            self.auto_study_until=None
            if self.engine.mode=="study":self.engine.set_mode("idle",self.last_interaction)
        if self.engine.mode=="nap":self.engine.set_mode("idle",now())
    def start_focus(self,minutes):
        self.focus.start(minutes,now());self.switch("study",True);self.refresh_counts()
    def toggle_focus(self):
        if self.focus.paused_ms is not None:
            self.focus.resume(now());self.switch("study",True)
        else:
            self.focus.pause(now());self.switch("idle",True)
        self.refresh_counts()
    def cancel_focus(self):
        self.focus.cancel();self.switch("idle",True);self.refresh_counts()
    def rebuild_tray_menu(self):
        # Re-populate existing system tray menu so timer labels remain current.
        self.tray_menu.clear()
        self.build_menu(self.tray_menu)
    def build_menu(self,menu=None):
        if menu is None:menu=QMenu(self)
        for label,clip,mode in (("陪伴待机","idle",True),("认真写作业","study",True),("独立思考","thinking",True),("歪头探看","waiting",True),("蹲下失落","failed",False),("打个招呼","wave",False),("摸摸脑袋","head-pat",False),("敲一下脑袋","head-rub",False),("庆祝击掌","clap",False),("吃蛋糕","cake",True),("向左轻走","step-left",False),("向右轻走","step-right",False)):
            a=menu.addAction(label);a.setEnabled(clip in self.clips);a.triggered.connect(lambda checked=False,c=clip,m=mode:self.switch(c,m,manual=True))
        menu.addSeparator()
        focus_menu=menu.addMenu("专注 · "+self.focus_label())
        for minutes in (25,45):
            a=focus_menu.addAction(f"开始 {minutes} 分钟")
            a.setEnabled("study" in self.clips)
            a.triggered.connect(lambda checked=False,m=minutes:self.start_focus(m))
        a=focus_menu.addAction("继续" if self.focus.paused_ms is not None else "暂停")
        a.setEnabled(self.focus.remaining(now()) is not None);a.triggered.connect(self.toggle_focus)
        a=focus_menu.addAction("取消专注");a.setEnabled(self.focus.remaining(now()) is not None);a.triggered.connect(self.cancel_focus)
        a=menu.addAction("无互动 12 分钟后小睡");a.setCheckable(True);a.setChecked(self.nap_enabled);a.setEnabled("nap" in self.clips)
        a.toggled.connect(lambda on:self.set_preference("nap_enabled",on))
        a=menu.addAction("空闲时自动陪学");a.setCheckable(True);a.setChecked(self.auto_study_enabled);a.toggled.connect(lambda on:self.set_preference("auto_study_enabled",on))
        a=menu.addAction("随机待机小动作");a.setCheckable(True);a.setChecked(self.engine.idle_variations);a.toggled.connect(lambda on:self.set_preference("idle_variations",on))
        size_menu=menu.addMenu("大小")
        for name,size in (("小",180),("中",220),("大",280),("特大",360)):
            a=size_menu.addAction(name);a.setCheckable(True);a.setChecked(self.width()==size)
            a.triggered.connect(lambda checked=False,n=size:self.resize_pet(n))
        speed_menu=menu.addMenu("动作速度")
        for label,factor in (("舒缓",.8),("自然",1.0),("稍快",1.2)):
            a=speed_menu.addAction(label);a.setCheckable(True);a.setChecked(self.engine.speed==factor)
            a.triggered.connect(lambda checked=False,f=factor:self.set_speed(f))
        menu.addAction("蛋糕额度看板").triggered.connect(self.show_quota)
        menu.addAction("回到右下角").triggered.connect(self.home)
        menu.addAction("退出莓莓桌宠").triggered.connect(QApplication.instance().quit)
        return menu
    def resize_pet(self,w):
        self.step=None
        bottom=self.y()+self.height();cx=self.x()+self.width()//2
        self.setFixedSize(w,round(w*208/192))
        x,y=cx-self.width()//2,bottom-self.height()
        if self.edge and self.edge_rect:
            self.move(*place_edge(x,y,self.width(),self.height(),self.edge,self.edge_rect))
        else:self.move_in_screen(x,y)
        self.update();self.save_settings()
    def home(self):
        self.step=None;self.edge=None;self.edge_rect=None;self.engine.set_mode("study" if self.focus.ends_at is not None else "idle",now());a=QApplication.primaryScreen().availableGeometry();self.move(a.right()-self.width()-24,a.bottom()-self.height()-24)
        self.save_settings()
    def show_quota(self):
        if self.quota_window is None:
            self.quota_window=QuotaWindow(self,self.data_dir/"quota.json")
        self.quota_window.render();self.quota_window.show();self.quota_window.raise_();self.quota_window.activateWindow()

def main():
    if "--smoke-test" in sys.argv:
        # Smoke tests use test storage and never launch the real Codex CLI.
        QStandardPaths.setTestModeEnabled(True)
        import codex_usage
        codex_usage.load_binding=lambda path: {"executable":None,"auto_refresh":False}
    app=QApplication(sys.argv);app.setApplicationName("BerryBuddyDesktop");app.setApplicationDisplayName("莓莓桌宠");app.setWindowIcon(QIcon(str(ASSETS/"berry-buddy.ico")))
    app.setQuitOnLastWindowClosed(False)
    testing="--smoke-test" in sys.argv
    if testing:QStandardPaths.setTestModeEnabled(True)
    lock=None;server=None
    if not testing:
        data_dir=Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        data_dir.mkdir(parents=True,exist_ok=True)
        ipc="BerryBuddy-"+hashlib.sha256(str(data_dir).encode("utf-8")).hexdigest()[:16]
        lock=QLockFile(str(data_dir/"pet-instance.lock"));lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            socket=QLocalSocket();socket.connectToServer(ipc)
            if socket.waitForConnected(600):
                socket.write(b"show-quota" if "--show-quota" in sys.argv else b"show-pet")
                socket.flush();socket.waitForBytesWritten(500);socket.disconnectFromServer()
            return 0
        server=QLocalServer(app);server.setSocketOptions(QLocalServer.UserAccessOption)
        QLocalServer.removeServer(ipc);server.listen(ipc)
    clips=load_clips(ASSETS)
    if "idle" not in clips:raise SystemExit("缺少 idle 资源")
    pet=Pet(clips);pet.show()
    app.aboutToQuit.connect(pet.save_settings)
    if server:
        def connection():
            while server.hasPendingConnections():
                sock=server.nextPendingConnection()
                def dispatch(sock=sock):
                    if not sock.bytesAvailable():return
                    message=bytes(sock.readAll()).decode("ascii",errors="ignore")
                    pet.show();pet.raise_()
                    if message=="show-quota":pet.show_quota()
                    sock.disconnectFromServer()
                sock.readyRead.connect(dispatch);sock.disconnected.connect(sock.deleteLater);dispatch()
        server.newConnection.connect(connection)
    # A persisted, explicitly enabled binding refreshes even when the dashboard is hidden.
    if "--smoke-test" not in sys.argv:
        from codex_usage import load_binding
        if load_binding(pet.data_dir/"codex-binding.json").get("auto_refresh"):
            pet.quota_window=QuotaWindow(pet,pet.data_dir/"quota.json")
    if "--show-quota" in sys.argv:QTimer.singleShot(250,pet.show_quota)
    if "--smoke-test" in sys.argv:
        QTimer.singleShot(200,pet.show_quota);QTimer.singleShot(480,lambda:pet.quota_window.close());QTimer.singleShot(900,app.quit)
    try:return app.exec()
    finally:
        if server:server.close()
        if lock:lock.unlock()
if __name__=="__main__":raise SystemExit(main())
