import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root

    BatteryService {
        id: batteryService
    }

    preferredRepresentation: compactRepresentation
    compactRepresentation: CompactRepresentation {
        service: batteryService
        expanded: root.expanded
        onToggleExpanded: root.expanded = !root.expanded
    }
    fullRepresentation: FullRepresentation {
        service: batteryService
    }

    Plasmoid.backgroundHints: PlasmaCore.Types.DefaultBackground | PlasmaCore.Types.ConfigurableBackground

    onExpandedChanged: {
        if (root.expanded) {
            // Show a fresh reading when the popup opens, but do not query the
            // mouse again if the last result is only a few seconds old.
            batteryService.refreshIfStale(10000);
        }
    }

    toolTipMainText: i18n("ATK Meter")
    toolTipSubText: {
        if (!batteryService.connected) {
            return batteryService.lastError ? batteryService.lastError : i18n("No supported mouse detected");
        }

        let lines = [batteryService.model];
        if (batteryService.battery >= 0) {
            lines.push(batteryService.charging
                ? i18n("Charging: %1%", batteryService.battery)
                : i18n("Battery: %1%", batteryService.battery));
        } else {
            lines.push(i18n("No battery reading"));
        }

        if (Plasmoid.configuration.showFullChargeTime !== false && batteryService.sinceFullCharge >= 0) {
            lines.push(i18n("Last full charge: %1 ago", root.formatDuration(batteryService.sinceFullCharge)));
        }

        if (batteryService.lastError) {
            lines.push(batteryService.lastError);
        }

        return lines.join("\n");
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
}
