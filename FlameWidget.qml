import QtQuick
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "lumbre.assistant"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  readonly property string controller: Quickshell.env("HOME") + "/.config/omarchy/plugins/lumbre.assistant/lumbre"
  property string mode: "offline"
  property double queryStarted: 0
  // Voxtype is shared. Only change the flame for a recording we started.
  readonly property string iconMode: displayMode(mode, queryStarted, nowSeconds)
  property double nowSeconds: Date.now() / 1000
  function displayMode(state, started, now) {
    if (state !== "busy") return state
    return started > 0 && now >= started && now - started < 61 ? "query" : "listening"
  }
  FileView {
    id: queryFile
    path: Quickshell.env("XDG_RUNTIME_DIR") + "/astra/active"
    printErrors: false
    watchChanges: true
    onFileChanged: reload()
    onLoaded: root.queryStarted = Number(queryFile.text().trim()) || 0
    onLoadFailed: root.queryStarted = 0
  }
  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }
  FileView {
    id: statusFile
    path: Quickshell.env("XDG_RUNTIME_DIR") + "/astra/wake.status"
    printErrors: false
    watchChanges: true
    onFileChanged: reload()
    onLoaded: {
      root.refresh()
      if (root.mode === "busy") queryFile.reload()
    }
    // A transient file replacement must not flash the offline icon.
  }
  function refresh() {
    nowSeconds = Date.now() / 1000
    const parts = statusFile.text().trim().split(" ")
    const valid = ["chat","listening","paused","locked","busy","waiting","legacy","error"]
    mode = valid.indexOf(parts[0]) >= 0 && Date.now()/1000 - Number(parts[1]) < 6 ? parts[0] : "offline"
  }
  Timer {
    interval: 2000
    running: true
    repeat: true
    onTriggered: {
      root.refresh()
      if (root.mode === "offline") statusFile.reload()
    }
  }
  Process { id: control; command: [root.controller, "bootstrap"] }
  Component.onCompleted: { console.log("Lumbre plugin 0.3.0 ready"); control.running = true }
  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Lumbre"
    labelVisible: false
    fixedWidth: vertical ? barSize : Commons.Style.bar.iconSlot
    fixedHeight: vertical ? Commons.Style.bar.iconSlot : barSize
    readonly property bool warning: ["legacy","error","offline"].indexOf(root.mode) >= 0
    dimmed: ["paused","locked","waiting"].indexOf(root.mode) >= 0
    Shape {
      anchors.centerIn: parent
      width: 24
      height: 24
      scale: Math.min(button.width, button.height, Commons.Style.bar.iconCanvas + 2) / 24 * button.pressScale
      ShapePath {
        strokeWidth: -1
        fillRule: ShapePath.OddEvenFill
        fillColor: button.warning ? Commons.Color.urgent : root.iconMode === "listening" ? Commons.Color.accent : button.foreground
        PathSvg {
          path: "M 11 1 C 16 3 19 8 18 11 C 19 11 20 9 20 8 C 24 15 21 23 12 23 C 4 23 0 16 5 9 C 5 11 6 12 7 12 C 6 7 12 6 11 1 Z " + (button.warning ? "M 11 10 H 13 V 16 H 11 Z M 11 17.5 H 13 V 19.5 H 11 Z" : button.dimmed ? "M 9 12 H 11 V 19 H 9 Z M 13 12 H 15 V 19 H 13 Z" : "M 7 14 A 1 1 0 0 1 9 14 V 16 A 1 1 0 0 1 7 16 Z M 11 11 A 1 1 0 0 1 13 11 V 19 A 1 1 0 0 1 11 19 Z M 15 13 A 1 1 0 0 1 17 13 V 17 A 1 1 0 0 1 15 17 Z")
        }
      }
    }
    tooltipText: strings.t(root.iconMode === "query" ? "query" : root.mode)
    onPressed: function(code) {
      if (code === Qt.RightButton) {
        Quickshell.execDetached([root.controller, "settings"])
        return
      }
      if (code !== Qt.LeftButton || control.running || root.mode === "legacy") return
      control.command = [root.controller, root.mode === "offline" ? "bootstrap" : "toggle"]
      control.running = true
    }
  }
}
