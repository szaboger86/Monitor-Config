import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2

import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as Plasma5Support

PlasmoidItem {
    id: root

    readonly property string serviceName: "edp-blank.service"

    property bool serviceActive: false
    property string backlightState: i18n("N/A")
    property string hdmiState: i18n("N/A")
    property string soundbarState: i18n("N/A")
    property string soundbarSinkName: ""
    // sink neve -> emberi név (a HDMI-porton ténylegesen csatlakoztatott eszköz)
    property var sinkLabels: ({})
    property string defaultSink: ""
    readonly property bool soundbarIsDefault: soundbarSinkName !== "" && soundbarSinkName === defaultSink

    readonly property string cmdStatus: "systemctl --user is-active " + serviceName
    readonly property string cmdStart: "systemctl --user start " + serviceName
    readonly property string cmdStop: "systemctl --user stop " + serviceName
    readonly property string cmdBacklight: "bash -c \"cat /sys/class/backlight/*/brightness 2>/dev/null | head -n1\""
    // Wayland alatt nincs xrandr-kép a kimenetekről — a KScreen állapotát kérdezzük le.
    readonly property string cmdHdmi: "kscreen-doctor -o"
    // LC_ALL=C: a mezőnevek (Name/Description/State) ne legyenek lokalizálva.
    // A kártyák portjairól derül ki, mi van ténylegesen a HDMI-n (ELD-név,
    // pl. "LG TV SSCR2") — a sink felirata csak a GPU csatlakozóját jelöli.
    readonly property string cmdSoundbar: "bash -c \"export LC_ALL=C; pactl list sinks; echo @@CARDS@@; pactl list cards\""
    // A Laptop mód nem vált hangkimenetet, ezért azt is mutatjuk, hogy a
    // Soundbar-e az alapértelmezett kimenet (hová megy ténylegesen a hang).
    readonly property string cmdDefaultSink: "pactl get-default-sink"

    // Ugyanazok a kulcsszavak, mint az audio_switch.py SOUNDBAR_DEVICE_KEYWORDS-ében —
    // a port eszköznevére illesztve (ha az nincs, a sink feliratára), kisbetűsítve.
    readonly property var soundbarKeywords: ["harman", "citation", "soundbar"]

    // A tényleges kijelző-profilváltást a telepített monitor-config végzi,
    // a widget csak meghívja azt --apply-jal — a kapcsolási logika ott marad egy helyen.
    readonly property string monitorConfig: "/usr/bin/monitor-config"
    readonly property string cmdApplyPrefix: monitorConfig + " --apply "
    readonly property string cmdCurrentProfile: monitorConfig + " --status"
    readonly property string cmdVersion: monitorConfig + " --version"
    readonly property string cmdRestartShell: monitorConfig + " --restart-shell"
    // setsid -f: a főablak leválik a widgetről, a DataSource azonnal visszakapja a vezérlést.
    readonly property string cmdOpenMainWindow: "setsid -f " + monitorConfig + " >/dev/null 2>&1"
    readonly property string cmdOpenSettings: "setsid -f " + monitorConfig + " --settings >/dev/null 2>&1"

    // name: a belső profilnév (--apply ezt kapja); label: a GUI-val / cli.py
    // DISPLAY_NAMES-szel egyező megjelenített név.
    readonly property var profileButtons: [
        { name: "Laptop (csak)", label: i18n("💻  Laptop mód"),
          hint: i18n("Beépített kijelző, a Soundbar kimenete készenlétben bekapcsolva marad. A hangkimenetet nem váltja: az marad, ami a hangerőszabályzóban be van állítva.") },
        { name: "Laptop + Soundbar", label: i18n("💻 🔊  Laptop mód + Zene"), inactive: true,
          hint: i18n("Jelenleg inaktív: a Laptop mód a Soundbar kimenetét is bekapcsolva tartja, a hangkimenet a hangerőszabályzóban választható.") },
        { name: "Laptop + TV + Soundbar", label: i18n("💻 📺 🔊  Film / sorozat mód"),
          hint: i18n("Beépített kijelző + TV + Soundbar, a hang automatikusan a Soundbarra vált.") }
    ]

    function applyProfileCommand(profileName) {
        return cmdApplyPrefix + "\"" + profileName + "\"";
    }

    property string currentProfileName: i18n("Lekérdezés…")
    property string appVersion: ""
    property bool profileBusy: false
    property bool shellBusy: false

    Plasmoid.icon: "video-display"
    Plasmoid.status: serviceActive ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.PassiveStatus

    toolTipMainText: currentProfileName
    toolTipSubText: i18n("eDP elsötétítés: %1\neDP: %2  ·  HDMI: %3  ·  Soundbar: %4%5",
        serviceActive ? i18n("AKTÍV") : i18n("INAKTÍV"), backlightState, hdmiState, soundbarState,
        soundbarIsDefault ? i18n(" (hangkimenet)") : "")

    switchWidth: Kirigami.Units.gridUnit * 14
    switchHeight: Kirigami.Units.gridUnit * 14

    function parseHdmiState(text) {
        // A kscreen-doctor akkor is színkódol, ha nem terminálba ír.
        const clean = text.replace(/\x1b\[[0-9;]*m/g, "");
        const blocks = clean.split(/^Output:/m).slice(1);
        let found = false;
        let connected = false;
        let enabled = false;

        for (const block of blocks) {
            const lines = block.split("\n").map(l => l.trim());
            // Első sor: "<id> <név>", pl. "526 HDMI-1-0"
            const name = (lines[0].split(/\s+/)[1] || "");
            if (name.toUpperCase().indexOf("HDMI") === -1)
                continue;
            found = true;
            const isConnected = lines.indexOf("connected") !== -1;
            connected = connected || isConnected;
            enabled = enabled || (isConnected && lines.indexOf("enabled") !== -1);
        }

        if (!found)
            return i18n("Nincs HDMI kimenet");
        if (enabled)
            return i18n("Aktív");
        if (connected)
            return i18n("Csatlakoztatva, kikapcsolva");
        return i18n("Lecsatlakoztatva");
    }

    // {"<bus_path>|<port>": "<eszköznév>"} a `pactl list cards` kimenetéből.
    function parseCardPorts(text) {
        const result = {};
        for (const block of text.split(/^Card #/m).slice(1)) {
            const bus = (block.match(/device\.bus_path = "([^"]*)"/) || [])[1] || "";
            const lines = block.split("\n");
            let inPorts = false;
            let port = "";
            for (const line of lines) {
                if (!inPorts) {
                    if (/^\tPorts:\s*$/.test(line))
                        inPorts = true;
                    continue;
                }
                if (/^\t\S/.test(line))
                    break;
                const pm = line.match(/^\t\t(\S+): /);
                if (pm) {
                    port = pm[1];
                    continue;
                }
                const nm = line.match(/device\.product\.name = "(.*)"/);
                if (nm && port && bus)
                    result[bus + "|" + port] = nm[1].trim();
            }
        }
        return result;
    }

    function parseSoundbarState(text) {
        const parts = text.split("@@CARDS@@");
        const ports = parseCardPorts(parts[1] || "");
        const blocks = parts[0].split(/^Sink #/m).slice(1);
        const labels = {};
        let soundbar = null;

        for (const block of blocks) {
            const name = ((block.match(/^\s*Name:\s*(.+)$/m) || [])[1] || "").trim();
            if (name === "" || name === "easyeffects_sink")
                continue;
            const description = ((block.match(/^\s*Description:\s*(.+)$/m) || [])[1] || "").trim();
            const port = ((block.match(/^\s*Active Port:\s*(\S+)/m) || [])[1] || "");
            const bus = (block.match(/device\.bus_path = "([^"]*)"/) || [])[1] || "";
            const connected = ports[bus + "|" + port] || "";
            const isHdmi = /hdmi|displayport/.test((name + " " + port).toLowerCase());
            const haystack = (connected !== "" ? connected : name + " " + description).toLowerCase();
            const isSoundbar = isHdmi && soundbarKeywords.some(k => haystack.indexOf(k) !== -1);

            labels[name] = connected !== ""
                ? (isHdmi ? connected + " (HDMI)" : connected)
                : description;
            if (isSoundbar && soundbar === null) {
                soundbar = {
                    name: name,
                    state: ((block.match(/^\s*State:\s*(\S+)/m) || [])[1] || "").toUpperCase()
                };
            }
        }

        sinkLabels = labels;
        if (soundbar === null) {
            soundbarSinkName = "";
            return i18n("Nincs csatlakoztatva");
        }
        soundbarSinkName = soundbar.name;
        if (soundbar.state === "RUNNING")
            return i18n("Aktív (lejátszás)");
        if (soundbar.state === "IDLE")
            return i18n("Üresjárat");
        if (soundbar.state === "SUSPENDED")
            return i18n("Felfüggesztve");
        return soundbar.state === "" ? i18n("ismeretlen") : soundbar.state;
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []

        onNewData: (sourceName, data) => {
            const out = (data["stdout"] || "").toString().trim();

            if (sourceName === root.cmdStatus) {
                root.serviceActive = (out === "active");
            } else if (sourceName === root.cmdBacklight) {
                root.backlightState = out === ""
                    ? i18n("N/A")
                    : (parseInt(out, 10) === 0 ? i18n("Elsötétítve") : i18n("Aktív"));
            } else if (sourceName === root.cmdHdmi) {
                root.hdmiState = out === "" ? i18n("N/A") : root.parseHdmiState(out);
            } else if (sourceName === root.cmdSoundbar) {
                root.soundbarState = out === "" ? i18n("N/A") : root.parseSoundbarState(out);
            } else if (sourceName === root.cmdDefaultSink) {
                root.defaultSink = out;
            } else if (sourceName === root.cmdStart || sourceName === root.cmdStop) {
                root.refreshLight();
            } else if (sourceName === root.cmdCurrentProfile) {
                root.currentProfileName = out === "" ? i18n("ismeretlen") : out;
            } else if (sourceName === root.cmdVersion) {
                root.appVersion = out;
            } else if (sourceName === root.cmdRestartShell) {
                root.shellBusy = false;
            } else if (sourceName.indexOf(root.cmdApplyPrefix) === 0) {
                root.profileBusy = false;
                root.refreshAll();
            }

            disconnectSource(sourceName);
        }

        function exec(cmd) {
            connectSource(cmd);
        }
    }

    // Olcsó lekérdezések (systemctl, sysfs, kscreen-doctor, pactl).
    function refreshLight() {
        executable.exec(cmdStatus);
        executable.exec(cmdBacklight);
        executable.exec(cmdHdmi);
        executable.exec(cmdSoundbar);
        executable.exec(cmdDefaultSink);
    }

    // A --status egy Python-indítás — ritkábban futtatjuk.
    function refreshAll() {
        refreshLight();
        executable.exec(cmdCurrentProfile);
    }

    function startService() {
        executable.exec(cmdStart);
    }

    function stopService() {
        executable.exec(cmdStop);
    }

    function applyProfile(profileName) {
        // A monitor-config a profilváltás után (ha a Beállításokban be van
        // kapcsolva) újraindítja a plasmashell-t, emiatt ez a popup is
        // bezáródhat egy pillanatra a váltás közben.
        profileBusy = true;
        executable.exec(applyProfileCommand(profileName));
    }

    function restartShell() {
        shellBusy = true;
        executable.exec(cmdRestartShell);
    }

    function openMainWindow() {
        executable.exec(cmdOpenMainWindow);
        root.expanded = false;
    }

    function openSettings() {
        executable.exec(cmdOpenSettings);
        root.expanded = false;
    }

    onExpandedChanged: if (expanded) refreshAll()

    // Nyitott popup mellett az olcsó állapotsorok frissen tartása.
    Timer {
        interval: 5000
        running: root.expanded
        repeat: true
        onTriggered: root.refreshLight()
    }

    // Háttérben (tooltiphez) teljes frissítés félpercenként.
    Timer {
        interval: 30000
        running: true
        repeat: true
        onTriggered: root.refreshAll()
    }

    compactRepresentation: MouseArea {
        id: compactMouseArea
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded

        Kirigami.Icon {
            anchors.fill: parent
            source: Plasmoid.icon
            active: compactMouseArea.containsMouse
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 16
        Layout.maximumWidth: Kirigami.Units.gridUnit * 24
        Layout.minimumHeight: implicitHeight

        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing

            PlasmaExtras.Heading {
                Layout.fillWidth: true
                level: 3
                text: i18n("Kijelző-profilok")
            }

            PlasmaComponents3.ToolButton {
                icon.name: "configure"
                display: QQC2.AbstractButton.IconOnly
                text: i18n("Beállítások")
                QQC2.ToolTip.text: text
                QQC2.ToolTip.visible: hovered
                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                onClicked: root.openSettings()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.smallSpacing
            Layout.rightMargin: Kirigami.Units.smallSpacing

            QQC2.Label {
                text: i18n("Jelenlegi profil:")
                opacity: 0.7
            }
            QQC2.Label {
                Layout.fillWidth: true
                text: root.currentProfileName
                font.bold: true
                elide: Text.ElideRight
            }
        }

        Repeater {
            model: root.profileButtons

            delegate: PlasmaComponents3.Button {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                Layout.rightMargin: Kirigami.Units.smallSpacing
                text: modelData.label
                enabled: !modelData.inactive && !root.profileBusy && !root.shellBusy
                onClicked: root.applyProfile(modelData.name)
                QQC2.ToolTip.text: modelData.hint || ""
                QQC2.ToolTip.visible: !!modelData.hint && hoverArea.containsMouse
                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay

                // A letiltott gomb nem kap hover-eseményt, ezért a tooltiphez
                // külön, kattintást át nem vevő hover-terület kell.
                MouseArea {
                    id: hoverArea
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.NoButton
                }
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing
            visible: root.profileBusy || root.shellBusy
            opacity: 0.7
            font.italic: true
            text: root.profileBusy
                ? i18n("Profil alkalmazása…")
                : i18n("Asztal helyreállítása… (a plasmashell újraindul)")
            wrapMode: Text.WordWrap
        }

        Kirigami.Separator {
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing

            QQC2.Label {
                Layout.fillWidth: true
                text: i18n("Laptop kijelző automatikus elsötétítése idle esetén")
                wrapMode: Text.WordWrap
            }

            PlasmaComponents3.Switch {
                checked: root.serviceActive
                onToggled: checked ? root.startService() : root.stopService()
            }
        }

        Kirigami.Separator {
            Layout.fillWidth: true
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing
            columns: 2
            columnSpacing: Kirigami.Units.largeSpacing
            rowSpacing: Kirigami.Units.smallSpacing

            QQC2.Label {
                text: i18n("Szolgáltatás:")
                opacity: 0.7
            }
            QQC2.Label {
                text: root.serviceActive ? i18n("AKTÍV") : i18n("INAKTÍV")
                color: root.serviceActive ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
                font.bold: true
            }

            QQC2.Label {
                text: i18n("eDP panel:")
                opacity: 0.7
            }
            QQC2.Label {
                text: root.backlightState
            }

            QQC2.Label {
                text: i18n("HDMI kimenet:")
                opacity: 0.7
            }
            QQC2.Label {
                text: root.hdmiState
            }

            QQC2.Label {
                text: i18n("Soundbar:")
                opacity: 0.7
            }
            QQC2.Label {
                text: root.soundbarState
            }

            QQC2.Label {
                text: i18n("Hangkimenet:")
                opacity: 0.7
            }
            QQC2.Label {
                text: root.defaultSink === ""
                    ? i18n("N/A")
                    : root.defaultSink === "easyeffects_sink" ? i18n("Easy Effects")
                    : root.sinkLabels[root.defaultSink] || root.defaultSink
            }
        }

        PlasmaComponents3.ToolButton {
            Layout.alignment: Qt.AlignRight
            Layout.margins: Kirigami.Units.smallSpacing
            icon.name: "view-refresh"
            text: i18n("Frissítés")
            onClicked: root.refreshAll()
        }

        Kirigami.Separator {
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing

            PlasmaComponents3.Button {
                Layout.fillWidth: true
                icon.name: "view-restore"
                text: i18n("Asztal helyreállítása")
                enabled: !root.profileBusy && !root.shellBusy
                onClicked: root.restartShell()
            }

            PlasmaComponents3.Button {
                Layout.fillWidth: true
                icon.name: "window-new"
                text: i18n("Főablak megnyitása")
                onClicked: root.openMainWindow()
            }
        }

        QQC2.Label {
            Layout.fillWidth: true
            Layout.margins: Kirigami.Units.smallSpacing
            horizontalAlignment: Text.AlignRight
            visible: root.appVersion !== ""
            opacity: 0.5
            font: Kirigami.Theme.smallFont
            text: i18n("monitor-config %1", root.appVersion)
        }
    }

    Component.onCompleted: {
        refreshAll();
        executable.exec(cmdVersion);
    }
}
