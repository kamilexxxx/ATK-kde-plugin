import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

Item {
    id: service

    property var status: ({})
    property bool loading: false
    property bool resetting: false
    property string lastError: ""
    property double lastUpdated: 0

    readonly property string helperPath: {
        const url = Qt.resolvedUrl("../backend/atk_meter_helper.py");
        return decodeURIComponent(url.toString().replace(/^file:\/\//, ""));
    }
    readonly property string helperCommand: "/usr/bin/env python3 \"" + helperPath + "\""

    readonly property int battery: (status && typeof status.battery === "number") ? status.battery : -1
    readonly property bool connected: !!(status && status.connected)
    readonly property bool wired: !!(status && status.wired)
    readonly property bool charging: !!(status && status.charging)
    readonly property bool full: connected && battery >= 100 && !charging
    readonly property string model: (status && status.model) ? status.model : ""
    readonly property double fullChargeDate: {
        if (!status || !status.full_charge_date) {
            return NaN;
        }
        return Date.parse(status.full_charge_date);
    }
    readonly property double sinceFullCharge: {
        if (status && typeof status.since_full_charge === "number") {
            return status.since_full_charge;
        }
        if (!isNaN(fullChargeDate)) {
            return Math.max(0, (Date.now() - fullChargeDate) / 1000);
        }
        return -1;
    }
    readonly property string hint: (status && status.hint) ? status.hint : ""

    readonly property int effectivePollInterval: {
        const fast = Math.max(5, Plasmoid.configuration.fastPollInterval || 10);
        const slow = Math.max(30, Plasmoid.configuration.pollInterval || 60);
        // Fast polling only runs while the receiver is missing.  If the
        // receiver is present but the mouse is asleep, the normal interval is
        // used so we do not wake the mouse every few seconds.
        if (!connected) {
            return fast;
        }
        return slow;
    }

    signal refreshed()

    function refresh() {
        if (loading || resetting) {
            return;
        }
        loading = true;
        lastError = "";
        watchdog.restart();
        batterySource.connectSource(helperCommand);
    }

    function refreshIfStale(maxAgeMs) {
        if (Date.now() - lastUpdated >= maxAgeMs) {
            refresh();
        }
    }

    function resetTimer() {
        if (loading || resetting) {
            return;
        }
        resetting = true;
        lastError = "";
        resetWatchdog.restart();
        resetSource.connectSource(helperCommand + " --reset-timer");
    }

    function scheduleNext() {
        pollTimer.interval = Math.max(2000, effectivePollInterval * 1000);
        pollTimer.restart();
    }

    function handleResult(source, data) {
        watchdog.stop();
        loading = false;

        const exitCode = data["exit code"];
        const stdout = (data["stdout"] || "").trim();
        const stderr = (data["stderr"] || "").trim();

        if (exitCode !== 0) {
            lastError = stderr || i18n("The battery helper exited with code %1.", exitCode);
            scheduleNext();
            return;
        }

        if (!stdout) {
            lastError = i18n("The battery helper returned no data.");
            scheduleNext();
            return;
        }

        try {
            const parsed = JSON.parse(stdout);
            status = parsed;
            if (parsed && parsed.ok === false && parsed.error) {
                lastError = parsed.error;
            }
            lastUpdated = Date.now();
        } catch (error) {
            lastError = i18n("Invalid battery helper output: %1", stdout);
        }

        scheduleNext();
        refreshed();
    }

    Component.onCompleted: refresh()

    onEffectivePollIntervalChanged: {
        if (!loading && !resetting) {
            scheduleNext();
        }
    }

    P5Support.DataSource {
        id: batterySource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            batterySource.disconnectSource(source);
            service.handleResult(source, data);
        }
    }

    P5Support.DataSource {
        id: resetSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            resetSource.disconnectSource(source);
            resetWatchdog.stop();
            service.resetting = false;

            const exitCode = data["exit code"];
            const stderr = (data["stderr"] || "").trim();
            if (exitCode !== 0) {
                service.lastError = stderr || i18n("Could not reset the full-charge timer.");
            }
            service.refresh();
        }
    }

    Timer {
        id: pollTimer
        repeat: false
        onTriggered: service.refresh()
    }

    Timer {
        id: watchdog
        interval: 20000
        repeat: false
        onTriggered: {
            if (!service.loading) {
                return;
            }
            batterySource.disconnectSource(service.helperCommand);
            service.loading = false;
            service.lastError = i18n("The battery helper did not respond in time.");
            service.scheduleNext();
        }
    }

    Timer {
        id: resetWatchdog
        interval: 20000
        repeat: false
        onTriggered: {
            if (!service.resetting) {
                return;
            }
            resetSource.disconnectSource(service.helperCommand + " --reset-timer");
            service.resetting = false;
            service.lastError = i18n("Resetting the timer took too long.");
            service.scheduleNext();
        }
    }
}
