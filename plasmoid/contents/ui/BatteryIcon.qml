import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: root

    property int level: -1
    property bool charging: false
    property bool connected: true
    property bool colorful: true
    property color color: Kirigami.Theme.textColor

    implicitWidth: Math.round(Kirigami.Units.iconSizes.small * 1.45)
    implicitHeight: Math.round(Kirigami.Units.iconSizes.small * 0.8)

    readonly property color effectiveColor: {
        if (!connected) {
            return Kirigami.Theme.disabledTextColor;
        }
        if (!colorful) {
            return color;
        }
        if (charging || level >= 100) {
            return Kirigami.Theme.positiveTextColor;
        }
        if (level >= 0 && level <= 10) {
            return Kirigami.Theme.negativeTextColor;
        }
        if (level >= 0 && level <= 20) {
            return Kirigami.Theme.neutralTextColor;
        }
        return color;
    }

    readonly property real clampedLevel: Math.max(0, Math.min(100, level))

    Rectangle {
        id: body
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(0, parent.width - tip.width - Math.max(1, Math.round(parent.height * 0.08)))
        height: parent.height
        radius: Math.max(1, Math.round(height * 0.2))
        color: "transparent"
        border.width: Math.max(1, Math.round(height * 0.11))
        border.color: root.effectiveColor

        Rectangle {
            id: fill
            readonly property real inset: Math.max(1, Math.round(parent.height * 0.18))
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.margins: inset
            width: Math.max(0, (parent.width - inset * 2) * root.clampedLevel / 100)
            radius: Math.max(1, Math.round(height * 0.12))
            color: root.effectiveColor
            visible: root.connected && root.level >= 0
        }
    }

    Rectangle {
        id: tip
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: Math.max(2, Math.round(parent.height * 0.18))
        height: Math.max(2, Math.round(parent.height * 0.42))
        radius: Math.max(1, Math.round(width * 0.3))
        color: root.effectiveColor
    }

    Rectangle {
        id: chargingDot
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.rightMargin: -Math.round(width * 0.15)
        anchors.topMargin: -Math.round(width * 0.15)
        width: Math.max(3, Math.round(root.height * 0.32))
        height: width
        radius: width / 2
        color: Kirigami.Theme.positiveTextColor
        visible: root.charging && root.connected

        SequentialAnimation on opacity {
            running: chargingDot.visible
            loops: Animation.Infinite
            NumberAnimation {
                from: 1.0
                to: 0.35
                duration: 700
                easing.type: Easing.InOutQuad
            }
            NumberAnimation {
                from: 0.35
                to: 1.0
                duration: 700
                easing.type: Easing.InOutQuad
            }
        }
    }
}
