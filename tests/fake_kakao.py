"""카카오톡과 같은 Qt/QML 로 만든 가짜 채팅 목록. 방 80개, 시험방은 아래쪽에 있음. 빌드 서버 시험용"""
import sys, os
from PySide6.QtGui import QGuiApplication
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
      Accessible.role: Accessible.ListItem; Accessible.name: "팀채팅, " + nm + ", 41명, 사진을 보냈습니다"; Accessible.onPressAction: {}
      Text { text: nm }
      MouseArea { anchors.fill: parent; onPressed: console.log('press', index, mouseX, mouseY); onDoubleClicked: { console.log('double', index); main.room = nm; roomWin.show() } } } }
  Window { id: roomWin; transientParent: null; visible: false; width: 300; height: 300; x: 500; y: 40; title: main.room }
}'''
from PySide6.QtCore import qInstallMessageHandler
LOG = open(os.path.join(os.environ['TEMP'], 'fake.log'), 'w', encoding='utf-8', buffering=1); qInstallMessageHandler(lambda t, c, m: LOG.write(m + '\n'))
a = sys.argv[1:]; QML = QML.replace('TARGET', a[0]).replace('START_MIN', 'true' if 'min' in a else 'false').replace('START_ALL', 'false' if 'filter' in a else 'true')
g = QGuiApplication(sys.argv); e = QQmlApplicationEngine(); e.loadData(QML.encode())
sys.exit(1 if not e.rootObjects() else g.exec())
