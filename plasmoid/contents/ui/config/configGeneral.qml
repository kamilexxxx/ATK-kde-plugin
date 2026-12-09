import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kcmutils as KCM
import org.kde.kirigami as Kirigami

KCM.SimpleKCM {
    property int cfg_pollInterval
    property int cfg_fastPollInterval
    property bool cfg_showIcon
    property bool cfg_showPercentage
    property bool cfg_colorful
    property bool cfg_showFullChargeTime

    // Plasma also assigns the *Default values to the page; declare them so the
    // page can be created without "non-existent property" errors.
    property int cfg_pollIntervalDefault
    property int cfg_fastPollIntervalDefault
    property bool cfg_showIconDefault
    property bool cfg_showPercentageDefault
    property bool cfg_colorfulDefault
    property bool cfg_showFullChargeTimeDefault

    Kirigami.FormLayout {
        QQC2.SpinBox {
            Kirigami.FormData.label: i18n("Poll interval (seconds):")
            from: 30
            to: 3600
            stepSize: 10
            value: cfg_pollInterval
            onValueModified: cfg_pollInterval = value
        }

        QQC2.SpinBox {
            Kirigami.FormData.label: i18n("Fast poll interval (seconds):")
            from: 5
            to: 60
            stepSize: 5
            value: cfg_fastPollInterval
            onValueModified: cfg_fastPollInterval = value
        }

        QQC2.Label {
            Kirigami.FormData.label: i18n("Note:")
            text: i18n("Normal use and charging poll once per minute by default. Fast polling is only used while the receiver is disconnected; a sleeping mouse keeps the normal interval so it is not woken repeatedly.")
            wrapMode: Text.WordWrap
            opacity: 0.75
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
        }

        QQC2.Label {
            Kirigami.FormData.label: i18n("Battery impact:")
            text: i18n("A refresh is two tiny HID requests. Once a minute it has no noticeable effect on mouse battery life.")
            wrapMode: Text.WordWrap
            opacity: 0.75
            Layout.maximumWidth: Kirigami.Units.gridUnit * 22
        }

        Item {
            Kirigami.FormData.isSection: true
        }

        QQC2.CheckBox {
            text: i18n("Show battery icon")
            checked: cfg_showIcon
            onToggled: cfg_showIcon = checked
        }

        QQC2.CheckBox {
            text: i18n("Show percentage")
            checked: cfg_showPercentage
            onToggled: cfg_showPercentage = checked
        }

        QQC2.CheckBox {
            text: i18n("Color by charge level")
            checked: cfg_colorful
            onToggled: cfg_colorful = checked
        }

        QQC2.CheckBox {
            text: i18n("Show time since last full charge")
            checked: cfg_showFullChargeTime
            onToggled: cfg_showFullChargeTime = checked
        }
    }
}
