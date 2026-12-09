import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

MouseArea {
    id: compact

    property var service: ({})
    property bool expanded: false

    signal toggleExpanded()

    readonly property bool serviceConnected: !!(service && service.connected)
    readonly property int serviceBattery: (service && typeof service.battery === "number") ? service.battery : -1
    readonly property bool serviceCharging: !!(service && service.charging)

    readonly property bool isVertical: {
        switch (Plasmoid.formFactor) {
        case PlasmaCore.Types.Vertical:
            return true;
        case PlasmaCore.Types.Horizontal:
            return false;
        default:
            return height > width;
        }
    }
    readonly property bool showIcon: Plasmoid.configuration.showIcon !== false
        || Plasmoid.configuration.showPercentage === false
    readonly property bool showText: Plasmoid.configuration.showPercentage !== false
    readonly property string batteryText: {
        if (!compact.serviceConnected || compact.serviceBattery < 0) {
            return "—";
        }
        return compact.serviceBattery + "%";
    }
    readonly property color textColor: {
        if (!compact.serviceConnected) {
            return Kirigami.Theme.disabledTextColor;
        }
        if (Plasmoid.configuration.colorful === false) {
            return Kirigami.Theme.textColor;
        }
        return batteryIcon.effectiveColor;
    }

    Layout.preferredWidth: compact.isVertical
        ? Kirigami.Units.iconSizes.small
        : Math.max(Kirigami.Units.iconSizes.small, layout.implicitWidth)
    Layout.preferredHeight: compact.isVertical
        ? Math.max(Kirigami.Units.iconSizes.small, layout.implicitHeight)
        : Kirigami.Units.iconSizes.small
    Layout.minimumWidth: Layout.preferredWidth
    Layout.minimumHeight: Layout.preferredHeight

    hoverEnabled: true
    onClicked: compact.toggleExpanded()

    GridLayout {
        id: layout
        anchors.centerIn: parent
        columns: (compact.showIcon && compact.showText && !compact.isVertical) ? 2 : 1
        columnSpacing: Kirigami.Units.smallSpacing
        rowSpacing: 0

        BatteryIcon {
            id: batteryIcon
            Layout.alignment: Qt.AlignCenter
            visible: compact.showIcon
            level: compact.serviceBattery
            charging: compact.serviceCharging
            connected: compact.serviceConnected
            colorful: Plasmoid.configuration.colorful !== false
        }

        Text {
            Layout.alignment: Qt.AlignCenter
            visible: compact.showText
            text: compact.batteryText
            color: compact.textColor
            font.family: Kirigami.Theme.defaultFont.family
            font.pointSize: Kirigami.Theme.defaultFont.pointSize
            font.bold: true
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
