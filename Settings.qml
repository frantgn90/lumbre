import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

Scope {
    id: app
    readonly property string cli: Quickshell.env("HOME") + "/.config/omarchy/plugins/lumbre.assistant/lumbre"
    property bool ready: false
    property bool first: true
    property bool spanish: Qt.locale().name.startsWith("es")
    property var theme: ({})
    property var installed: []
    property bool dictation: true
    property string message: ""
    property color bg: theme.background || "#151e26"
    property color fg: theme.foreground || "#ece5d8"
    property color accent: theme.accent || "#f3b77b"
    property color surface: theme.lighter_background || Qt.tint(bg, Qt.alpha(fg, .07))
    function tr(es, en) { return spanish ? es : en }
    function load(raw) {
        try {
            const info = JSON.parse(raw)
            if (info.error) { message = info.error; return }
            const v = info.values
            first = info.first
            theme = info.colors
            installed = info.installed
            dictation = info.voxtype
            person.text = v.name
            phrase.text = v.wake_phrase
            language.currentIndex = v.language === "en" ? 1 : 0
            provider.currentIndex = Math.max(0, provider.model.indexOf(v.provider))
            modelField.text = v.model
            one.text = v.shortcut
            chat.text = v.chat_shortcut
            ready = true
        } catch (e) { message = String(e) }
    }
    Process {
        running: true
        command: [app.cli, "info"]
        stdout: StdioCollector { onStreamFinished: app.load(text) }
    }
    Process {
        id: save
        command: [app.cli, "save"]
        stdinEnabled: true
        onStarted: {
            write(JSON.stringify({name:person.text, wake_phrase:phrase.text, language:language.currentIndex ? "en":"es",
                provider:provider.currentText, model:modelField.text, shortcut:one.text, chat_shortcut:chat.text})+"\n")
        }
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const result = JSON.parse(text)
                    if (result.ok) { Qt.quit(); return }
                    app.message = result.error
                } catch (e) { app.message = app.tr("No se pudo guardar.", "Could not save.") }
            }
        }
    }
    component Caption: Text {
        color: app.fg
        textFormat: Text.PlainText
        font.pixelSize: 14
        font.weight: Font.Medium
        Layout.fillWidth: true
        wrapMode: Text.Wrap
    }
    component Field: TextField {
        color: app.fg
        placeholderTextColor: Qt.alpha(app.fg,.6)
        selectionColor: app.accent
        selectedTextColor: app.bg
        font.pixelSize: 15
        padding: 11
        maximumLength: 100
        Layout.fillWidth: true
        Layout.preferredWidth: 220
        background: Rectangle {
            radius: 9
            color: app.surface
            border.color: parent.activeFocus ? app.accent : Qt.alpha(app.fg,.12)
        }
    }
    component Choice: ComboBox {
        Layout.fillWidth: true
        Layout.preferredWidth: 220
        implicitHeight: 42
        font.pixelSize: 15
        palette.buttonText: app.fg
        indicator: Text { text: "⌄"; color: app.accent; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 18; textFormat: Text.PlainText }
        palette.text: app.fg
        palette.windowText: app.fg
        palette.base: app.surface
        palette.window: app.surface
        palette.highlight: app.accent
        palette.highlightedText: app.bg
        background: Rectangle { radius: 9; color: app.surface; border.color: parent.activeFocus ? app.accent : Qt.alpha(app.fg,.12) }
    }
    component Action: Button {
        property bool primary: false
        padding: 12
        horizontalPadding: 20
        opacity: enabled ? 1 : .55
        contentItem: Text {
            text: parent.text
            textFormat: Text.PlainText
            color: parent.primary ? app.bg : app.fg
            font.pixelSize: 14
            font.bold: true
            horizontalAlignment: Text.AlignHCenter
        }
        background: Rectangle { radius: 10; color: parent.primary ? app.accent : app.surface; opacity: parent.down ? .7 : 1 }
    }
    ApplicationWindow {
        id: win
        visible: true
        title: "Lumbre"
        color: app.bg
        width: 580
        height: 560
        minimumWidth: 420
        minimumHeight: 400
        onClosing: Qt.quit()
        Shortcut { sequence: "Escape"; enabled: !save.running; onActivated: Qt.quit() }
        ScrollView {
            id: content
            anchors.fill: parent
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: parent.width
                spacing: 16
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.margins: 25
                    spacing: 13
                    RowLayout {
                        spacing: 10
                        Image { source: Qt.resolvedUrl("lumbre.svg"); sourceSize.width: 32; sourceSize.height: 32 }
                        Caption { text: "Lumbre"; font.pixelSize: 25; font.bold: true }
                        Caption {
                            text: app.first ? app.tr("BIENVENIDA","WELCOME") : app.tr("AJUSTES","SETTINGS")
                            horizontalAlignment: Text.AlignRight
                            color: app.accent
                            font.pixelSize: 12
                            font.letterSpacing: 1.5
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: Qt.alpha(app.fg,.13) }
                    GridLayout {
                        columns: 2
                        columnSpacing: 14
                        rowSpacing: 10
                        Layout.fillWidth: true
                        enabled: app.ready && !save.running
                        Caption { text: app.tr("Nombre","Assistant name") }
                        Caption { text: app.tr("Idioma de activación y respuesta","Wake and reply language") }
                        Field { id: person; maximumLength: 30 }
                        Choice {
                            id: language
                            model: ["Español","English"]
                            onActivated: {
                                if (["Oye, {name}", "Hey, {name}"].indexOf(phrase.text)>=0)
                                    phrase.text = currentIndex ? "Hey, {name}" : "Oye, {name}"
                            }
                        }
                        Caption { text: app.tr("Frase de activación","Wake phrase") }
                        Caption { text: app.tr("Así me llamarás","Say this"); color: app.accent }
                        Field { id: phrase }
                        Caption { text: "«"+phrase.text.split("{name}").join(person.text)+"»"; font.pixelSize: 17 }
                        Caption { text: app.tr("Proveedor de IA","AI provider") }
                        Caption { text: app.tr("Modelo opcional","Optional model") }
                        Choice { id: provider; model:["codex","claude","gemini"]; onActivated: modelField.text = "" }
                        Field { id: modelField; placeholderText: app.tr("Predeterminado","Default") }
                        Caption { text: app.tr("Consulta individual","Single request") }
                        Caption { text: app.tr("Conversación continua","Conversation") }
                        Field { id: one }
                        Field { id: chat }
                    }
                    Caption {
                        color: app.accent
                        text: !app.dictation ? app.tr("Instala Voxtype desde Omarchy.","Install Voxtype in Omarchy.") :
                            app.installed.indexOf(provider.currentText)<0 ? app.tr("Falta la CLI de ","Missing CLI for ")+provider.currentText :
                            app.tr("Usa tu sesión de ","Uses your ")+provider.currentText+app.tr(". El dictado conserva el idioma de Voxtype."," session. Dictation uses the Voxtype language.")
                    }
                    Caption {
                        font.pixelSize: 13
                        opacity: .8
                        text: app.tr("Al guardar se configuran los atajos y la escucha local con Vosk. Si falta el modelo, se descargará. El proveedor recibe tus consultas, el contexto y las imágenes que selecciones. Pulsa la llama para pausar.",
                        "Saving sets up shortcuts and local listening with Vosk. Missing models will be downloaded. Your provider receives requests, context and selected images. Click the flame to pause.")
                    }
                    Caption {
                        color: app.accent
                        visible: save.running || app.message.length > 0
                        text: save.running ? app.tr("Preparando Lumbre…","Setting up Lumbre…") : app.message
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        Action { text: app.tr("Cancelar","Cancel"); enabled: !save.running; onClicked: Qt.quit() }
                        Action {
                            text: app.first ? app.tr("Activar Lumbre","Enable Lumbre") : app.tr("Guardar","Save")
                            primary: true
                            enabled: app.ready && !save.running && !!person.text.trim() && !!phrase.text.trim()
                            onClicked: { app.message=""; save.running=true }
                        }
                    }
                }
            }
        }
    }
}
