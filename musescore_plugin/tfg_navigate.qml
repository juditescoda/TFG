import MuseScore 4.0
import QtQuick 2.15

MuseScore {
    id:          plugin
    pluginType:  "dock"
    implicitWidth:  210
    implicitHeight: 36

    property int lastVersion: 0
    property string status:   "Esperant..."

    // ── Polling ─────────────────────────────────────────────────────────────
    Timer {
        interval: 400
        running:  true
        repeat:   true
        onTriggered: poll()
    }

    function poll() {
        var xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function() {
            if (xhr.readyState !== 4) return
            if (xhr.status !== 200) return
            try {
                var cmd = JSON.parse(xhr.responseText)
                if (cmd.version > 0 && cmd.version !== lastVersion) {
                    lastVersion = cmd.version
                    navigateTo(cmd.measure, cmd.staff,
                               cmd.offset,  cmd.voice || 1,
                               cmd.first_measure || 1)
                }
            } catch(e) { }
        }
        xhr.open("GET", "http://127.0.0.1:7890/command")
        xhr.send()
    }

    // ── Navegació ────────────────────────────────────────────────────────────
    function navigateTo(targetMeasure, targetStaff, targetOffset,
                        targetVoice, firstMeasure) {
        if (!curScore) {
            status = "Sense partitura"
            return
        }

        var cursor = curScore.newCursor()
        cursor.staffIdx = targetStaff - 1
        cursor.voice    = targetVoice - 1
        cursor.rewind(0)   // inici absolut del score

        // ── Avança fins al compàs objectiu ──────────────────────────────────
        // Compta des del primer compàs del score fins a targetMeasure.
        // Usem (targetMeasure - firstMeasure) nextMeasure() per arribar-hi.
        var steps = targetMeasure - firstMeasure
        for (var i = 0; i < steps; i++) {
            if (!cursor.nextMeasure()) break
        }

        if (!cursor.element) {
            status = "Compàs no trobat"
            return
        }

        // ── Avança dins del compàs fins a l'offset objectiu ──────────────────
        // division = ticks per negra (MuseScore 4: 1920).
        // targetOffset és en negres (quarter notes), igual que music21.
        var div            = (typeof division !== "undefined") ? division : 1920
        var measureStart   = cursor.tick
        var targetTick     = measureStart + Math.round(targetOffset * div)

        while (cursor.element) {
            if (cursor.tick >= targetTick) break
            if (!cursor.next()) break
        }

        // ── Selecciona l'element ──────────────────────────────────────────────
        if (cursor.element) {
            curScore.selection.select(cursor.element)
            status = "M" + targetMeasure + " P" + targetStaff + " off" + targetOffset
        } else {
            status = "Element no trobat"
        }
    }

    // ── UI mínim ─────────────────────────────────────────────────────────────
    Rectangle {
        anchors.fill: parent
        color:        "#EDE8F4"
        radius:       4
        Text {
            anchors.centerIn: parent
            text:             "TFG → " + plugin.status
            color:            "#685785"
            font.pixelSize:   10
        }
    }
}
