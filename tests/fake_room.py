"""가짜 카카오톡 (방 창·메뉴·내보내기·서랍·저장). 카카오톡과 같은 Qt/QML 이고, 버튼 이름과 순서를 실제 화면에서 본 대로 흉내 냄.
동영상은 실제 화면을 본 적이 없어 여러 경우를 넣음: 이름이 있는 것, 이름이 끝까지 없는 것 둘(저장 파일 이름도 다름)"""
import sys, os, tempfile, json
from PySide6.QtCore import QObject, Slot, Signal, Property, QTimer, QUrl, qInstallMessageHandler
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QFileDialog
from PySide6.QtGui import QImage, QColor
LOG = open(os.path.join(os.environ['TEMP'], 'fake.log'), 'w', encoding='utf-8', buffering=1); qInstallMessageHandler(lambda t, c, m: LOG.write(m + '\n'))
RECV = os.path.join(os.environ['USERPROFILE'], 'Documents', '카카오톡 받은 파일'); os.makedirs(RECV, exist_ok=True)
A = json.load(open(sys.argv[1], encoding='utf-8'))       # {chat, items:[{day,label,cls,files,n}], room, tint}
ROOM = A.get('room', '시험방 하나')
class Api(QObject):
    exported = Signal()
    @Slot()
    def export(self): QTimer.singleShot(200, self._export)
    def _export(self):
        p, _ = QFileDialog.getSaveFileName(None, '다른 이름으로 저장', 'KakaoTalk_group.txt', 'Text Files (*.txt)')
        if p: open(p, 'w', encoding='utf-8-sig', newline='').write(A['chat'].replace('\n', '\r\n')); self.exported.emit()
    @Slot(int, result=int)
    def saveItem(self, i):
        it = A['items'][i]
        if it.get('hang'): LOG.write('hang %d\n' % i); return -1
        if it.get('nofile'): LOG.write('nofile %d\n' % i); return len(it['files'])      # 이미 받은 것이라 새 파일을 만들지 않음
        for j, f in enumerate(it['files']):
            b, e = os.path.splitext(f); p = os.path.join(RECV, f); k = 0
            while os.path.exists(p): k += 1; p = os.path.join(RECV, '%s (%d)%s' % (b, k, e))
            if e == '.mp4': open(p, 'wb').write(f.encode() * 5000)
            else: q = QImage(80, 60, QImage.Format_RGB32); q.fill(QColor((i * 50 + 20) % 255, j * 40 % 255, A.get('tint', 90))); q.save(p, 'JPG' if e == '.jpg' else None)
        LOG.write('saved %d\n' % i); return len(it['files'])
F = {
'ControlButton.qml': '''import QtQuick
Rectangle { signal act; width: 32; height: 26; border.width: 1; Accessible.role: Accessible.Button; Accessible.name: "닫기"; Accessible.onPressAction: act() }''',
'Btn.qml': '''import QtQuick
Rectangle { property string t; signal act; width: 60; height: 28; border.width: 1; Accessible.role: Accessible.Button; Accessible.name: t; Accessible.onPressAction: act(); Text { text: parent.t } }''',
'Lbl.qml': '''import QtQuick
Text { Accessible.role: Accessible.StaticText; Accessible.name: text }''',
'Mi.qml': '''import QtQuick
Rectangle { property string t; signal act; signal tap; width: 180; height: 26; border.width: 1; Accessible.role: Accessible.MenuItem; Accessible.name: t; Accessible.onPressAction: act(); Text { text: parent.t } MouseArea { anchors.fill: parent; onClicked: parent.tap() } }''',
'ChatroomDrawerContentsPhotoDelegate.qml': 'import QtQuick\nCell {}', 'ChatroomDrawerContentsImagesDelegate.qml': 'import QtQuick\nCell {}', 'ChatroomDrawerContentsVideoDelegate.qml': 'import QtQuick\nCell {}',
'Cell.qml': '''import QtQuick
Rectangle { id: c; property var it; property int idx; property bool sel: drawer.sel === idx; property string shown: it.label === "late" ? (drawer.saved.indexOf(idx) >= 0 ? it.after : "") : it.label
  width: 122; height: 122; color: sel ? "yellow" : "lightgray"; border.width: 1; Accessible.role: Accessible.ListItem; Accessible.name: shown; Accessible.onPressAction: {}
  Text { text: c.shown; width: 120; wrapMode: Text.Wrap }
  Rectangle { x: 5; y: 5; width: 24; height: 24; radius: 12; border.width: 1; MouseArea { anchors.fill: parent; onClicked: { console.log("select", c.idx); drawer.sel = c.idx } } } }''',
'main.qml': '''import QtQuick
import QtQuick.Window
Window { id: main; visible: true; width: 400; height: 640; x: 10; y: 30; title: "카카오톡"
  Rectangle { x: 60; width: 60; height: 36; border.width: 1; Accessible.role: Accessible.PageTab; Accessible.name: "채팅"; Accessible.onPressAction: {} }
  ListView { x: 60; y: 90; width: 330; height: 450; clip: true; model: 20
    delegate: Rectangle { width: 330; height: 70; border.width: 1; Accessible.role: Accessible.ListItem; Accessible.name: "팀채팅, " + (index == 3 ? "시험방 하나" : "다른 방 " + index) + ", 41명"; Accessible.onPressAction: {}
      MouseArea { anchors.fill: parent; onDoubleClicked: if (index == 3) room.show() } } }
  Window { id: room; transientParent: null; visible: false; width: 380; height: 640; x: 420; y: 30; title: "시험방 하나"
    ControlButton { x: 340; onAct: room.close() }
    Btn { x: 300; y: 40; t: "더보기"; onAct: { sub.close(); menu.show() } }
    Btn { x: 300; y: 600; t: "전송"; onAct: console.log("FORBIDDEN 전송") }
    Window { id: exp; visible: false; width: 200; height: 120; title: "대화 내보내기"; ControlButton { x: 160; onAct: exp.close() } } }
  Window { id: menu; transientParent: null; visible: false; width: 190; height: 160; x: 700; y: 100; title: "컨텍스트 메뉴"; flags: Qt.Window | Qt.FramelessWindowHint
    Column { Mi { t: "채팅방 서랍, 하위 메뉴 있음"; onAct: menu.close(); onTap: { sub.kind = 1; sub.show() } } Mi { t: "대화 내용, 하위 메뉴 있음"; onAct: menu.close(); onTap: { sub.kind = 2; sub.show() } } Mi { t: "채팅방 삭제 및 나가기"; onAct: console.log("FORBIDDEN 나가기"); onTap: console.log("FORBIDDEN 나가기") } } }
  Window { id: sub; property int kind: 1; transientParent: null; visible: false; width: 190; height: 120; x: 900; y: 100; title: "컨텍스트 메뉴"; flags: Qt.Window | Qt.FramelessWindowHint
    Column { visible: sub.kind == 1; Mi { t: "사진/동영상"; onAct: { sub.close(); menu.close(); drawer.sel = -1; drawer.show() } } Mi { t: "파일, Ctrl+J" } }
    Column { visible: sub.kind == 2; Mi { t: "대화 내보내기, Ctrl+S"; onAct: { sub.close(); menu.close(); api.export() } } Mi { t: "대화 내용 모두 삭제"; onAct: console.log("FORBIDDEN 삭제") } } }
  Connections { target: api; function onExported() { exp.show() } }
  Window { id: drawer; property int sel: -1; property var saved: []; property string result: ""; transientParent: null; visible: false; width: 800; height: 640; x: 100; y: 40; title: "채팅방 서랍"
    ControlButton { x: 768; onAct: drawer.close() }
    Lbl { x: 290; y: 136; text: "팀채팅, 시험방 하나" }
    Flickable { x: 262; y: 200; width: 530; height: 440; clip: true; contentHeight: col.height + 20
      Column { id: col; Repeater { model: days; delegate: Column { property string day: modelData.day; property var list: modelData.items
        Item { width: 100; height: 38; Lbl { y: 16; text: parent.parent.day } }
        Grid { columns: 3; spacing: 10; Repeater { model: parent.parent.list; delegate: Loader { required property var modelData; Component.onCompleted: setSource(modelData.cls + ".qml", { it: modelData, idx: modelData.i }) } } } } } } }
    Item { visible: drawer.sel >= 0; y: 596; x: 240; width: 560; height: 44; Btn { t: "선택 취소"; onAct: drawer.sel = -1 } Lbl { x: 80; text: "1개 선택" } Btn { x: 400; t: "공유"; onAct: console.log("FORBIDDEN 공유") } Btn { x: 480; t: "저장"; onAct: tm.start() } }
    Timer { id: tm; interval: 700; onTriggered: { var n = api.saveItem(drawer.sel); drawer.saved = drawer.saved.concat([drawer.sel]); if (n < 0) return; drawer.result = "저장 완료: " + n + "개 / 실패: 0개"; res.show() } }
    Window { id: res; visible: false; width: 300; height: 200; title: "저장 결과"; ControlButton { x: 268; onAct: res.close() } Lbl { y: 60; text: drawer.result } } } }'''}
d = tempfile.mkdtemp()
for n, t in F.items(): open(os.path.join(d, n), 'w', encoding='utf-8').write(t.replace('시험방 하나', ROOM))
g = QApplication(sys.argv); g.setQuitOnLastWindowClosed(False); e = QQmlApplicationEngine(); api = Api(); days = []
for i, it in enumerate(A['items']):
    it['i'] = i
    if not days or days[-1]['day'] != it['day']: days.append(dict(day=it['day'], items=[]))
    days[-1]['items'].append(it)
e.rootContext().setContextProperty('api', api); e.rootContext().setContextProperty('days', days); e.load(QUrl.fromLocalFile(os.path.join(d, 'main.qml')))
sys.exit(1 if not e.rootObjects() else g.exec())
