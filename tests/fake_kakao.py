"""카카오톡과 같은 Qt/QML 로 만든 가짜 채팅 목록. 방 80개, 시험방은 아래쪽에 있음. 빌드 서버 시험용
방을 여는 방법을 하나만 되게 할 수 있음: way=post(보통) invoke(항목 실행) menu(오른쪽 단추 메뉴) real(실제 마우스) none(안 열림). self=N 이면 N초 뒤 스스로 열림, title 이면 창 이름이 방 이름과 다름"""
import sys, os
from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QGuiApplication, QCursor
from PySide6.QtQml import QQmlApplicationEngine
QML = r'''
import QtQuick
import QtQuick.Window
Window {
  id: main; visible: true; width: 400; height: 640; x: 40; y: 40; title: "카카오톡"
  visibility: START_MIN ? Window.Minimized : Window.Windowed
  property string room: ""; property bool all: START_ALL
  Row { height: 40; x: 60
    Repeater { model: ["친구", "채팅"]; delegate: Rectangle { width: 60; height: 36; border.width: 1
      Accessible.role: Accessible.PageTab; Accessible.name: modelData; Accessible.onPressAction: {}
      Text { text: modelData } } } }
  Row { y: 44; height: 32; x: 60
    Repeater { model: ["전체", "안읽음"]; delegate: Rectangle { width: 60; height: 28; border.width: 1
      Accessible.role: Accessible.PageTab; Accessible.name: modelData; Accessible.onPressAction: main.all = (index == 0)
      Text { text: modelData } } } }
  ListView { x: 60; y: 90; width: 330; height: 450; clip: true; model: main.all ? 80 : 3
    Accessible.role: Accessible.List
    delegate: Rectangle { width: 330; height: 70; border.width: 1; property string nm: index == TARGET ? "시험방 하나" : index == TARGET + 9 ? "시험방 하나 뒤풀이" : "다른 방 " + index
      Accessible.role: Accessible.ListItem; Accessible.name: "팀채팅, " + nm + ", 41명, 사진을 보냈습니다"; Accessible.onPressAction: if (WAY == "invoke") main.open(nm)
      Text { text: nm }
      MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton; onClicked: (m) => { if (m.button == Qt.RightButton && WAY == "menu") { main.pick = nm; ctx.show() } } onPressed: console.log('press', index, mouseX, mouseY); onDoubleClicked: (m) => { console.log('double', index); var g = mapToGlobal(m.x, m.y); if (WAY == "post" || (WAY == "real" && m.button == Qt.LeftButton && cur.near(g.x, g.y))) main.open(nm) } } } }
  property string pick: ""; function open(n) { main.room = n; roomWin.show() }
  Timer { interval: SELF * 1000; running: SELF > 0; onTriggered: main.open("시험방 하나") }
  Window { id: ctx; transientParent: null; visible: false; width: 160; height: 60; x: 500; y: 400; title: "컨텍스트 메뉴"; flags: Qt.Window | Qt.FramelessWindowHint
    Repeater { model: ["채팅방 열기", "채팅방 나가기"]; delegate: Rectangle { y: index * 28; width: 160; height: 26; Accessible.role: Accessible.MenuItem; Accessible.name: modelData; Accessible.onPressAction: { ctx.close(); if (index == 0) main.open(main.pick); else console.log("FORBIDDEN 나가기") }
      Text { text: modelData } } } }
  Window { id: roomWin; transientParent: null; visible: false; width: 300; height: 300; x: 500; y: 40; title: TITLED ? "대화" : main.room
    Text { text: "팀채팅, " + main.room; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Rectangle { y: 40; width: 60; height: 26; Accessible.role: Accessible.Button; Accessible.name: "더보기"; Accessible.onPressAction: {} } }
}'''
from PySide6.QtCore import qInstallMessageHandler
LOG = open(os.path.join(os.environ['TEMP'], 'fake.log'), 'w', encoding='utf-8', buffering=1); qInstallMessageHandler(lambda t, c, m: LOG.write(m + '\n'))
a = sys.argv[1:]; o = dict(x.split('=') for x in a if '=' in x)
QML = QML.replace('TARGET', a[0]).replace('WAY', '"%s"' % o.get('way', 'post')).replace('SELF', o.get('self', '0')).replace('TITLED', 'true' if 'title' in a else 'false').replace('START_MIN', 'true' if 'min' in a else 'false').replace('START_ALL', 'false' if 'filter' in a else 'true')
g = QGuiApplication(sys.argv); e = QQmlApplicationEngine()
class Cur(QObject):
    @Slot(float, float, result=bool)
    def near(self, x, y): p = QCursor.pos(); LOG.write('cursor %d %d at %d %d\n' % (p.x(), p.y(), x, y)); return abs(p.x() - x) < 6 and abs(p.y() - y) < 6
cur = Cur(); e.rootContext().setContextProperty('cur', cur)
e.loadData(QML.encode())
sys.exit(1 if not e.rootObjects() else g.exec())
