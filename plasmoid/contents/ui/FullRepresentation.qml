import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami

PlasmaExtras.Representation {
    id: full

    property var service: ({})

    readonly property bool serviceConnected: !!(service && service.connected)
    readonly property int serviceBattery: (service && typeof service.battery === "number") ? service.battery : -1
    readonly property bool serviceWired: !!(service && service.wired)
    readonly property bool serviceCharging: !!(service && service.charging)
    readonly property bool serviceFull: !!(service && service.full)
    readonly property bool serviceLoading: !!(service && service.loading)
    readonly property bool serviceResetting: !!(service && service.resetting)
    readonly property string serviceModel: (service && service.model) ? service.model : ""
    readonly property string serviceLastError: (service && service.lastError) ? service.lastError : ""
    readonly property string serviceHint: (service && service.hint) ? service.hint : ""
    readonly property double serviceSinceFullCharge: (service && typeof service.sinceFullCharge === "number")
        ? service.sinceFullCharge
        : -1
    readonly property double serviceLastUpdated: (service && typeof service.lastUpdated === "number")
        ? service.lastUpdated
        : 0
    readonly property var configureAction: (typeof Plasmoid.internalAction === "function")
        ? Plasmoid.internalAction("configure")
        : null

    Layout.preferredWidth: Kirigami.Units.gridUnit * 20
    Layout.preferredHeight: Kirigami.Units.gridUnit * 18
    Layout.minimumWidth: Kirigami.Units.gridUnit * 16
    Layout.minimumHeight: Kirigami.Units.gridUnit * 14
    Layout.maximumWidth: Kirigami.Units.gridUnit * 32
    Layout.maximumHeight: Kirigami.Units.gridUnit * 26

    function refresh() {
        if (service && service.refresh) {
            service.refresh();
        }
    }

    function resetTimer() {
        if (service && service.resetTimer) {
            service.resetTimer();
        }
    }

    function formatDuration(seconds) {
        if (!isFinite(seconds) || seconds < 0) {
            return i18n("unknown");
        }
        const days = Math.floor(seconds / 86400);
        const hours = Math.floor((seconds % 86400) / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        if (days > 0) {
            return i18n("%1 d %2 h", days, hours);
        }
        if (hours > 0) {
            return i18n("%1 h %2 min", hours, minutes);
        }
        return i18n("%1 min", minutes);
    }

    header: PlasmaExtras.PlasmoidHeading {
        contentHeight: headerRow.implicitHeight

        RowLayout {
            id: headerRow
            anchors.fill: parent

            PlasmaExtras.Heading {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                level: 3
                text: full.serviceConnected ? full.serviceModel : i18n("ATK Meter")
                elide: Text.ElideRight
            }

            PlasmaComponents.ToolButton {
                icon.name: "view-refresh-symbolic"
                text: i18n("Refresh")
                display: PlasmaComponents.ToolButton.IconOnly
                enabled: !full.serviceLoading
                onClicked: full.refresh()

                PlasmaComponents.ToolTip.text: text
                PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay
                PlasmaComponents.ToolTip.visible: hovered
            }

            PlasmaComponents.ToolButton {
                icon.name: "configure-symbolic"
                text: full.configureAction ? full.configureAction.text : i18n("Configure")
                display: PlasmaComponents.ToolButton.IconOnly
                enabled: full.configureAction !== null
                onClicked: {
                    if (full.configureAction) {
                        full.configureAction.trigger();
                    }
                }

                PlasmaComponents.ToolTip.text: text
                PlasmaComponents.ToolTip.delay: Kirigami.Units.toolTipDelay
                PlasmaComponents.ToolTip.visible: hovered
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Item {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.gridUnit * 10
            Layout.preferredHeight: Kirigami.Units.gridUnit * 4.5

            BatteryIcon {
                id: bigBattery
                anchors.fill: parent
                level: full.serviceBattery
                charging: full.serviceCharging
                connected: full.serviceConnected
                colorful: Plasmoid.configuration.colorful !== false
            }
        }

        PlasmaComponents.Label {
            Layout.alignment: Qt.AlignHCenter
            text: full.serviceConnected && full.serviceBattery >= 0
                ? i18n("%1%", full.serviceBattery)
                : i18n("—")
            color: bigBattery.effectiveColor
            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 2.6
            font.bold: true
        }

        PlasmaComponents.Label {
            Layout.alignment: Qt.AlignHCenter
            font.bold: true
            text: {
                if (!full.serviceConnected) {
                    return i18n("No supported mouse detected");
                }
                if (full.serviceBattery < 0) {
                    return i18n("No battery reading");
                }
                if (full.serviceCharging) {
                    return i18n("Charging");
                }
                if (full.serviceFull) {
                    return i18n("Fully charged");
                }
                return full.serviceWired ? i18n("Wired") : i18n("Wireless");
            }
        }

        PlasmaComponents.Label {
            Layout.alignment: Qt.AlignHCenter
            visible: Plasmoid.configuration.showFullChargeTime !== false
            opacity: 0.75
            text: full.serviceSinceFullCharge >= 0
                ? i18n("Last full charge: %1 ago", full.formatDuration(full.serviceSinceFullCharge))
                : i18n("Last full charge: unknown")
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            color: Kirigami.Theme.negativeTextColor
            text: full.serviceLastError
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            visible: full.serviceConnected && full.serviceBattery < 0 && !full.serviceLastError
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            opacity: 0.75
            text: full.serviceHint.length > 0 ? full.serviceHint : i18n("Move the mouse to wake it up.")
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            visible: !full.serviceConnected && !full.serviceLastError
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            opacity: 0.75
            text: full.serviceHint.length > 0
                ? full.serviceHint
                : i18n("Connect the mouse's USB receiver or cable.")
        }

        Item {
            Layout.fillHeight: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            PlasmaComponents.Button {
                Layout.fillWidth: true
                icon.name: "view-refresh-symbolic"
                text: i18n("Refresh")
                enabled: !full.serviceLoading
                onClicked: full.refresh()
            }

            PlasmaComponents.Button {
                Layout.fillWidth: true
                icon.name: "edit-reset"
                text: i18n("Reset timer")
                enabled: full.serviceConnected && !full.serviceResetting
                onClicked: full.resetTimer()
            }
        }

        PlasmaComponents.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            opacity: 0.5
            font.pointSize: Kirigami.Theme.smallFont.pointSize
            text: full.serviceLastUpdated > 0
                ? i18n("Updated %1", Qt.formatTime(new Date(full.serviceLastUpdated), "hh:mm:ss"))
                : i18n("Not updated yet")
        }
    }
}
