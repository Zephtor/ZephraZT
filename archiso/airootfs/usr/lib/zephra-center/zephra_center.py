#!/usr/bin/python

import platform
import re
import shutil
import subprocess
import sys

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QFont, QIcon, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


PRIVILEGED_HELPER = "/usr/lib/zephra-center/privileged"
ICON_PATH = "/usr/share/icons/hicolor/scalable/apps/zephra.svg"


class ZephraCenter(QMainWindow):
    NAV_ITEMS = [
        ("overview", "Übersicht", "◈"),
        ("updates", "Updates", "↻"),
        ("cleanup", "Aufräumen", "⌁"),
        ("power", "Leistung", "ϟ"),
        ("drivers", "Treiber", "◉"),
        ("diagnostics", "Diagnose", "⌕"),
        ("settings", "Einstellungen", "⚙"),
        ("tools", "Werkzeuge", "▦"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Zephra Center")
        self.setWindowIcon(QIcon(ICON_PATH))
        self.resize(1240, 800)
        self.setMinimumSize(980, 650)

        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read_process_output)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)
        self.process_output = ""
        self.pending_callback = None

        self.pages = {}
        self.nav_buttons = {}
        self._build_ui()
        self.show_page("overview")

    def _build_ui(self):
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(228)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(18, 24, 18, 18)
        side_layout.setSpacing(9)

        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(ICON_PATH).pixmap(42, 42))
        brand.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_name = QLabel("ZEPHRA")
        brand_name.setObjectName("Brand")
        brand_subtitle = QLabel("CENTER")
        brand_subtitle.setObjectName("BrandSub")
        brand_text.addWidget(brand_name)
        brand_text.addWidget(brand_subtitle)
        brand.addLayout(brand_text)
        brand.addStretch()
        side_layout.addLayout(brand)

        section_label = QLabel("SYSTEM")
        section_label.setObjectName("SideSection")
        section_label.setContentsMargins(10, 24, 0, 7)
        side_layout.addWidget(section_label)

        for page_id, title, glyph in self.NAV_ITEMS:
            button = QPushButton(f"{glyph}   {title}")
            button.setObjectName("NavButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, key=page_id: self.show_page(key))
            self.nav_buttons[page_id] = button
            side_layout.addWidget(button)

        side_layout.addStretch()
        side_footer = QLabel("CONTROL YOUR SYSTEM\nZephraOS · Community Edition")
        side_footer.setObjectName("SideFooter")
        side_layout.addWidget(side_footer)

        main_panel = QWidget()
        main_panel.setObjectName("MainPanel")
        main_layout = QVBoxLayout(main_panel)
        main_layout.setContentsMargins(30, 22, 30, 24)
        main_layout.setSpacing(16)

        topbar = QHBoxLayout()
        self.page_heading = QLabel("Übersicht")
        self.page_heading.setObjectName("PageHeading")
        self.status_pill = QLabel("●  BEREIT")
        self.status_pill.setObjectName("StatusPill")
        topbar.addWidget(self.page_heading)
        topbar.addStretch()
        topbar.addWidget(self.status_pill)
        main_layout.addLayout(topbar)

        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack, 1)

        self.output_panel = QFrame()
        self.output_panel.setObjectName("OutputPanel")
        output_layout = QVBoxLayout(self.output_panel)
        output_layout.setContentsMargins(14, 11, 14, 12)
        output_layout.setSpacing(7)
        output_header = QHBoxLayout()
        self.output_title = QLabel("AKTIVITÄT")
        self.output_title.setObjectName("OutputTitle")
        self.output_state = QLabel("")
        self.output_state.setObjectName("OutputState")
        self.output_close = QPushButton("Schließen")
        self.output_close.setObjectName("QuietButton")
        self.output_close.clicked.connect(self.output_panel.hide)
        output_header.addWidget(self.output_title)
        output_header.addStretch()
        output_header.addWidget(self.output_state)
        output_header.addWidget(self.output_close)
        output_layout.addLayout(output_header)
        self.output_view = QPlainTextEdit()
        self.output_view.setReadOnly(True)
        self.output_view.setMaximumBlockCount(1200)
        self.output_view.setMinimumHeight(115)
        self.output_view.setFont(QFont("monospace", 9))
        output_layout.addWidget(self.output_view)
        self.output_panel.hide()
        main_layout.addWidget(self.output_panel)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(main_panel, 1)
        self.setCentralWidget(root)
        self._build_pages()
        self.setStyleSheet(self._stylesheet())

    def _build_pages(self):
        self._add_page("overview", self._overview_page())
        self._add_page("updates", self._updates_page())
        self._add_page("cleanup", self._cleanup_page())
        self._add_page("power", self._power_page())
        self._add_page("drivers", self._drivers_page())
        self._add_page("diagnostics", self._diagnostics_page())
        self._add_page("settings", self._settings_page())
        self._add_page("tools", self._tools_page())

    def _add_page(self, page_id, widget):
        self.pages[page_id] = self.stack.addWidget(self._scroll_page(widget))

    @staticmethod
    def _scroll_page(widget):
        from PySide6.QtWidgets import QScrollArea

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidget(widget)
        return area

    @staticmethod
    def _page_body():
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(17)
        return widget, layout

    @staticmethod
    def _card(title, description=None):
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("CardHeading")
        layout.addWidget(heading)
        if description:
            body = QLabel(description)
            body.setObjectName("CardBody")
            body.setWordWrap(True)
            layout.addWidget(body)
        return frame, layout

    @staticmethod
    def _button(text, primary=False):
        button = QPushButton(text)
        button.setObjectName("PrimaryButton" if primary else "ActionButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(40)
        return button

    @staticmethod
    def _page_title(title, subtitle):
        title_widget = QWidget()
        layout = QVBoxLayout(title_widget)
        layout.setContentsMargins(0, 0, 0, 5)
        layout.setSpacing(5)
        heading = QLabel(title)
        heading.setObjectName("SectionHeading")
        note = QLabel(subtitle)
        note.setObjectName("SectionBody")
        note.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(note)
        return title_widget

    def _overview_page(self):
        widget, layout = self._page_body()
        hero, hero_layout = self._card("DEIN SYSTEM. DEIN TAKT.")
        hero.setObjectName("HeroCard")
        intro = QLabel(
            "Ein klarer Blick auf ZephraOS — und die wichtigsten Werkzeuge, "
            "um dein System in Form zu halten."
        )
        intro.setObjectName("HeroBody")
        intro.setWordWrap(True)
        hero_layout.addWidget(intro)
        hero_buttons = QHBoxLayout()
        updates = self._button("Nach Updates suchen", True)
        updates.clicked.connect(self.check_updates)
        power = self._button("Leistungsprofil")
        power.clicked.connect(lambda: self.show_page("power"))
        hero_buttons.addWidget(updates)
        hero_buttons.addWidget(power)
        hero_buttons.addStretch()
        hero_layout.addLayout(hero_buttons)
        layout.addWidget(hero)

        grid = QGridLayout()
        grid.setSpacing(14)
        os_card, os_layout = self._card("Betriebssystem")
        os_value = QLabel("ZephraOS")
        os_value.setObjectName("MetricValue")
        os_detail = QLabel(f"{platform.machine()} · Kernel {platform.release()}")
        os_detail.setObjectName("MutedText")
        os_layout.addWidget(os_value)
        os_layout.addWidget(os_detail)

        power_card, power_layout = self._card("Energie")
        self.overview_power = QLabel("Profil wird beim Öffnen geladen")
        self.overview_power.setObjectName("MetricValue")
        power_detail = QLabel("Leistung passend zu deinem Alltag")
        power_detail.setObjectName("MutedText")
        power_layout.addWidget(self.overview_power)
        power_layout.addWidget(power_detail)

        service_card, service_layout = self._card("Wartung")
        self.overview_updates = QLabel("Noch nicht geprüft")
        self.overview_updates.setObjectName("MetricValue")
        service_detail = QLabel("Du entscheidest, wann Änderungen laufen")
        service_detail.setObjectName("MutedText")
        service_layout.addWidget(self.overview_updates)
        service_layout.addWidget(service_detail)

        grid.addWidget(os_card, 0, 0)
        grid.addWidget(power_card, 0, 1)
        grid.addWidget(service_card, 0, 2)
        layout.addLayout(grid)

        quick, quick_layout = self._card("Direktzugriff", "Häufig genutzte Systembereiche.")
        quick_row = QHBoxLayout()
        for label, command in (
            ("Einstellungen öffnen", "settings"),
            ("Systemmonitor", "monitor"),
            ("Hardware prüfen", "lspci"),
        ):
            button = self._button(label)
            if command == "lspci":
                button.clicked.connect(
                    lambda checked=False: self.run_command(
                        "lspci", ["-nnk"], "Hardwareübersicht"
                    )
                )
            elif command == "settings":
                button.clicked.connect(self.open_settings)
            elif command == "monitor":
                button.clicked.connect(self.open_system_monitor)
            else:
                button.clicked.connect(
                    lambda checked=False, app=command: self.launch_tool(app)
                )
            quick_row.addWidget(button)
        quick_row.addStretch()
        quick_layout.addLayout(quick_row)
        layout.addWidget(quick)
        layout.addStretch()
        return widget

    def _updates_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Updates",
                "Prüfe verfügbare Aktualisierungen und starte sie bewusst, wenn es dir passt.",
            )
        )
        card, card_layout = self._card(
            "System aktuell halten",
            "Die Suche verwendet checkupdates und verändert dein System nicht. "
            "Beim Installieren fragt Zephra Center über Polkit nach deiner Bestätigung.",
        )
        row = QHBoxLayout()
        check = self._button("Updates suchen")
        check.clicked.connect(self.check_updates)
        install = self._button("System aktualisieren", True)
        install.clicked.connect(
            lambda: self.confirm_action(
                "System aktualisieren",
                "Pacman installiert verfügbare Updates für das gesamte System. "
                "Speichere vorher offene Arbeit.",
                "update-system",
                "Systemupdate",
            )
        )
        row.addWidget(check)
        row.addWidget(install)
        row.addStretch()
        card_layout.addLayout(row)
        layout.addWidget(card)

        note, note_layout = self._card("Gut zu wissen")
        note_layout.addWidget(
            QLabel(
                "Ein Kernel- oder Treiberupdate kann einen Neustart erfordern. "
                "Bei einem abgebrochenen Update zeigt das Aktivitätsfenster die "
                "Pacman-Ausgabe, damit du den Fehler nachvollziehen kannst."
            )
        )
        layout.addWidget(note)
        layout.addStretch()
        return widget

    def _cleanup_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Aufräumen",
                "Schaffe Platz, ohne installierte Pakete oder persönliche Dateien anzutasten.",
            )
        )
        cache, cache_layout = self._card(
            "Paketcache bereinigen",
            "Entfernt ältere zwischengespeicherte Paketversionen und behält pro Paket "
            "die drei neuesten Versionen. Persönliche Dateien und installierte Programme "
            "bleiben unberührt.",
        )
        clean = self._button("Cache sicher bereinigen", True)
        clean.clicked.connect(
            lambda: self.confirm_action(
                "Paketcache bereinigen",
                "Ältere Paketdateien im Pacman-Cache werden entfernt. "
                "Die drei neuesten Versionen jedes Pakets bleiben erhalten.",
                "clean-cache",
                "Cache-Bereinigung",
            )
        )
        cache_layout.addWidget(clean, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(cache)

        orphan, orphan_layout = self._card(
            "Verwaiste Pakete",
            "Zephra Center entfernt keine Abhängigkeiten automatisch. "
            "Öffne Konsole, wenn du `pacman -Qtdq` prüfen und selbst entscheiden möchtest.",
        )
        terminal = self._button("Konsole öffnen")
        terminal.clicked.connect(lambda: self.launch_tool("konsole"))
        orphan_layout.addWidget(terminal, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(orphan)
        layout.addStretch()
        return widget

    def _power_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Leistung & Energie",
                "Wechsle zwischen den Profilen, die dein Gerät über power-profiles-daemon anbietet.",
            )
        )
        card, card_layout = self._card(
            "Aktives Leistungsprofil",
            "Die Auswahl wird direkt auf diesem Gerät angewendet. Verfügbare Profile "
            "hängen von Firmware und Hardware ab.",
        )
        row = QHBoxLayout()
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(220)
        self.profile_combo.setEnabled(False)
        row.addWidget(self.profile_combo)
        apply_button = self._button("Profil anwenden", True)
        apply_button.clicked.connect(self.set_power_profile)
        row.addWidget(apply_button)
        refresh = self._button("Aktualisieren")
        refresh.clicked.connect(self.refresh_power)
        row.addWidget(refresh)
        row.addStretch()
        card_layout.addLayout(row)
        self.power_hint = QLabel("Profilstatus noch nicht geladen.")
        self.power_hint.setObjectName("MutedText")
        card_layout.addWidget(self.power_hint)
        layout.addWidget(card)

        info, info_layout = self._card("Was ändert sich?")
        info_layout.addWidget(
            QLabel(
                "Leistungsprofile können Lüfterverhalten, CPU-Energieverbrauch und "
                "Akkulaufzeit beeinflussen. Zephra Center zeigt nur Profile an, die "
                "der Systemdienst meldet."
            )
        )
        layout.addWidget(info)
        layout.addStretch()
        return widget

    def _drivers_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Treiber & Hardware",
                "Erkennt die Grafikgeräte und den aktiven Kernel-Treiber. "
                "Vulkan-Laufzeiten installierst du nur nach ausdrücklicher Bestätigung.",
            )
        )
        card, card_layout = self._card("Grafikstatus")
        self.driver_summary = QLabel("Noch nicht geprüft.")
        self.driver_summary.setObjectName("CardBody")
        self.driver_summary.setWordWrap(True)
        card_layout.addWidget(self.driver_summary)
        row = QHBoxLayout()
        scan = self._button("Hardware erkennen")
        scan.clicked.connect(self.scan_drivers)
        self.intel_driver_button = self._button("Intel Vulkan-Laufzeit installieren", True)
        self.intel_driver_button.clicked.connect(
            lambda: self.confirm_driver_install(
                "Intel Vulkan-Laufzeit", "install-intel-vulkan"
            )
        )
        self.amd_driver_button = self._button("AMD Vulkan-Laufzeit installieren", True)
        self.amd_driver_button.clicked.connect(
            lambda: self.confirm_driver_install(
                "AMD Vulkan-Laufzeit", "install-amd-vulkan"
            )
        )
        self.intel_driver_button.hide()
        self.amd_driver_button.hide()
        row.addWidget(scan)
        row.addWidget(self.intel_driver_button)
        row.addWidget(self.amd_driver_button)
        row.addStretch()
        card_layout.addLayout(row)
        layout.addWidget(card)

        note, note_layout = self._card("NVIDIA-Hinweis")
        note_layout.addWidget(
            QLabel(
                "NVIDIA-Treiber hängen von GPU-Generation und Kernel ab. "
                "Zephra Center installiert sie nicht automatisch, damit ein "
                "unpassendes Kernelmodul den nächsten Start nicht blockiert."
            )
        )
        layout.addWidget(note)
        layout.addStretch()
        return widget

    def _diagnostics_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Diagnose",
                "Sammle Hardware- und Systeminformationen oder lies die letzten Fehler des aktuellen Starts.",
            )
        )
        hardware, hardware_layout = self._card(
            "Hardware & Speicher",
            "Diese Prüfungen sind lesend und verändern keine Systemeinstellungen.",
        )
        row = QHBoxLayout()
        for text, command, args in (
            ("Grafik & PCI-Geräte", "lspci", ["-nnk"]),
            ("Root-Dateisystem", "df", ["-hT", "/"]),
            ("Arbeitsspeicher", "free", ["-h"]),
        ):
            button = self._button(text)
            button.clicked.connect(
                lambda checked=False, prog=command, argv=args, label=text: self.run_command(
                    prog, argv, label
                )
            )
            row.addWidget(button)
        row.addStretch()
        hardware_layout.addLayout(row)
        layout.addWidget(hardware)

        logs, logs_layout = self._card(
            "Systemfehler",
            "Liest die letzten Fehler des aktuellen Boots. Dafür ist eine "
            "Polkit-Bestätigung erforderlich.",
        )
        errors = self._button("Bootfehler anzeigen", True)
        errors.clicked.connect(
            lambda: self.run_privileged("show-errors", "Bootfehler")
        )
        logs_layout.addWidget(errors, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(logs)
        layout.addStretch()
        return widget

    def _settings_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Einstellungen",
                "Öffne das Einstellungswerkzeug deiner installierten Desktop-Umgebung.",
            )
        )
        settings_tools = (
            (
                "Systemeinstellungen",
                "Darstellung, Netzwerk, Geräte, Benutzer und Plasma konfigurieren.",
                "systemsettings",
            ),
            (
                "GNOME-Einstellungen",
                "Geräte, Netzwerk, Darstellung und Benutzer konfigurieren.",
                "gnome-control-center",
            ),
            (
                "Xfce-Einstellungen",
                "Arbeitsfläche, Fenster und Geräte konfigurieren.",
                "xfce4-settings-manager",
            ),
            (
                "Cinnamon-Einstellungen",
                "Arbeitsfläche und Systemverhalten konfigurieren.",
                "cinnamon-settings",
            ),
            (
                "MATE-Einstellungen",
                "Arbeitsfläche und Systemverhalten konfigurieren.",
                "mate-control-center",
            ),
            (
                "LXQt-Einstellungen",
                "Arbeitsfläche und Systemverhalten konfigurieren.",
                "lxqt-config",
            ),
        )
        for title, description, command in settings_tools:
            if not shutil.which(command):
                continue
            card, card_layout = self._card(title, description)
            launch = self._button("Öffnen", True)
            launch.clicked.connect(lambda checked=False, app=command: self.launch_tool(app))
            card_layout.addWidget(launch, alignment=Qt.AlignmentFlag.AlignLeft)
            layout.addWidget(card)
        if not any(shutil.which(item[2]) for item in settings_tools):
            card, card_layout = self._card(
                "Einstellungen nicht gefunden",
                "Für die installierte Desktop-Umgebung wurde kein passendes Einstellungswerkzeug erkannt.",
            )
            layout.addWidget(card)
        if shutil.which("kinfocenter"):
            card, card_layout = self._card(
                "KDE Infozentrum",
                "Hardware, Grafik, Netzwerk und Systemressourcen ansehen.",
            )
            launch = self._button("Öffnen", True)
            launch.clicked.connect(lambda: self.launch_tool("kinfocenter"))
            card_layout.addWidget(launch, alignment=Qt.AlignmentFlag.AlignLeft)
            layout.addWidget(card)
        layout.addStretch()
        return widget

    def _tools_page(self):
        widget, layout = self._page_body()
        layout.addWidget(
            self._page_title(
                "Werkzeuge",
                "Kleine, gezielte Helfer für Diagnose und tägliche Wartung.",
            )
        )
        card, card_layout = self._card("Systemwerkzeuge")
        for title, description, command, args, terminal in (
            (
                "Netzwerk verbinden",
                "Textmenü von NetworkManager öffnen.",
                "konsole",
                ["-e", "nmtui"],
                True,
            ),
            (
                "Paketdatenbank prüfen",
                "Verfügbare Updates mit checkupdates abfragen.",
                "checkupdates",
                [],
                False,
            ),
            (
                "Datenträgerstatus",
                "Laufwerke und SMART-Unterstützung ansehen.",
                "smartctl",
                ["--scan"],
                False,
            ),
        ):
            row = QHBoxLayout()
            label = QLabel(title)
            label.setObjectName("ToolTitle")
            detail = QLabel(description)
            detail.setObjectName("MutedText")
            detail.setWordWrap(True)
            text = QVBoxLayout()
            text.addWidget(label)
            text.addWidget(detail)
            launch = self._button("Starten")
            launch.clicked.connect(
                lambda checked=False, prog=command, argv=args, name=title, terminal=terminal: (
                    self.launch_tool(prog, argv)
                    if terminal
                    else self.run_command(prog, argv, name)
                )
            )
            row.addLayout(text, 1)
            row.addWidget(launch)
            card_layout.addLayout(row)
        layout.addWidget(card)
        layout.addStretch()
        return widget

    def show_page(self, page_id):
        self.stack.setCurrentIndex(self.pages[page_id])
        title = dict((item[0], item[1]) for item in self.NAV_ITEMS)[page_id]
        self.page_heading.setText(title)
        for key, button in self.nav_buttons.items():
            active = key == page_id
            button.setProperty("active", active)
            button.style().unpolish(button)
            button.style().polish(button)
        if page_id == "power":
            self.refresh_power()
        elif page_id == "drivers":
            self.scan_drivers()

    def check_updates(self):
        self.run_command(
            "checkupdates",
            [],
            "Update-Prüfung",
            callback=self._updates_checked,
        )

    def _updates_checked(self, code, output):
        if code == 0:
            lines = [line for line in output.splitlines() if line.strip()]
            count = len(lines)
            self.overview_updates.setText(f"{count} verfügbar" if count else "Prüfung fertig")
            self.status_pill.setText(f"●  {count} UPDATES")
        elif code == 2:
            self.overview_updates.setText("System aktuell")
            self.status_pill.setText("●  AKTUELL")
            self.output_state.setText("Keine Updates verfügbar.")
        else:
            self.overview_updates.setText("Prüfung fehlgeschlagen")
            self.status_pill.setText("●  PRÜFEN")

    def confirm_action(self, title, message, action, label):
        answer = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.run_privileged(action, label)

    def confirm_driver_install(self, title, action):
        self.confirm_action(
            title,
            "Das Paket wird aus den offiziellen Arch-Repositories installiert. "
            "Dafür sind eine Internetverbindung und die Polkit-Bestätigung nötig.",
            action,
            title,
        )

    def run_privileged(self, action, label):
        self.run_command(
            "pkexec",
            [PRIVILEGED_HELPER, action],
            label,
        )

    def run_command(self, program, args, label, callback=None):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.information(
                self,
                "Aktion läuft",
                "Bitte warte, bis die aktuelle Aktion abgeschlossen ist.",
            )
            return
        self.pending_callback = callback
        self.process_output = ""
        self.output_view.clear()
        self.output_title.setText(label.upper())
        self.output_state.setText("Läuft …")
        self.output_panel.show()
        self.status_pill.setText("●  IN ARBEIT")
        self.process.start(program, args)

    def _read_process_output(self):
        chunk = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if chunk:
            self.process_output += chunk
            self.output_view.moveCursor(QTextCursor.MoveOperation.End)
            self.output_view.insertPlainText(chunk)
            self.output_view.ensureCursorVisible()

    def _process_finished(self, exit_code, _exit_status):
        self._read_process_output()
        callback = self.pending_callback
        self.pending_callback = None
        if exit_code == 0:
            self.output_state.setText("Abgeschlossen")
            self.status_pill.setText("●  BEREIT")
        else:
            self.output_state.setText(f"Beendet mit Fehlercode {exit_code}")
            self.status_pill.setText("●  FEHLER")
        if callback:
            callback(exit_code, self.process_output)

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            message = self.process.errorString()
            self.output_view.appendPlainText(f"\nFehler: {message}")
            self.output_state.setText("Programm konnte nicht gestartet werden")
            self.status_pill.setText("●  FEHLER")
            self.pending_callback = None

    def refresh_power(self):
        self.run_command(
            "powerprofilesctl",
            ["list"],
            "Verfügbare Energieprofile",
            callback=self._power_profiles_loaded,
        )

    def _power_profiles_loaded(self, code, output):
        if code != 0:
            self.profile_combo.setEnabled(False)
            self.power_hint.setText(
                "power-profiles-daemon ist nicht verfügbar oder konnte nicht abgefragt werden."
            )
            return
        profiles = re.findall(r"^\s*\*?\s*([a-z][a-z-]*):\s*$", output, re.MULTILINE)
        profiles = list(dict.fromkeys(profiles))
        if not profiles:
            self.profile_combo.clear()
            self.profile_combo.setEnabled(False)
            self.power_hint.setText("Der Dienst hat keine verfügbaren Energieprofile gemeldet.")
            return
        current_data = self.profile_combo.currentData()
        self.profile_combo.clear()
        self.profile_combo.addItems(profiles)
        self.profile_combo.setEnabled(True)
        if current_data in profiles:
            self.profile_combo.setCurrentText(current_data)
        self.run_command(
            "powerprofilesctl",
            ["get"],
            "Aktives Energieprofil",
            callback=self._power_profile_loaded,
        )

    def _power_profile_loaded(self, code, output):
        if code != 0:
            self.power_hint.setText(output.strip() or "Aktives Profil konnte nicht ermittelt werden.")
            return
        profile = output.strip().splitlines()[-1].strip()
        index = self.profile_combo.findText(profile)
        if index >= 0:
            self.profile_combo.setCurrentIndex(index)
        self.power_hint.setText(f"Aktives Profil: {profile}")
        self.overview_power.setText(profile)

    def set_power_profile(self):
        profile = self.profile_combo.currentText()
        if not profile:
            return
        self.run_command(
            "powerprofilesctl",
            ["set", profile],
            "Energieprofil setzen",
            callback=lambda code, output: self.refresh_power() if code == 0 else None,
        )

    def scan_drivers(self):
        self.intel_driver_button.hide()
        self.amd_driver_button.hide()
        self.driver_summary.setText("Grafikhardware wird erkannt …")
        self.run_command(
            "lspci",
            ["-nnk"],
            "Grafikhardware erkennen",
            callback=self._drivers_detected,
        )

    def _drivers_detected(self, code, output):
        if code != 0:
            self.driver_summary.setText(output.strip() or "lspci konnte nicht ausgeführt werden.")
            return
        lines = output.splitlines()
        gpu_lines = []
        current_gpu = False
        vendors = set()
        for line in lines:
            if re.search(r"VGA compatible controller|3D controller|Display controller", line, re.I):
                current_gpu = True
                gpu_lines.append(line.strip())
                if "intel" in line.lower():
                    vendors.add("intel")
                elif "amd" in line.lower() or "advanced micro devices" in line.lower():
                    vendors.add("amd")
                elif "nvidia" in line.lower():
                    vendors.add("nvidia")
            elif current_gpu and "Kernel driver in use:" in line:
                gpu_lines.append(line.strip())
            elif current_gpu and line and not line[0].isspace():
                current_gpu = False
        self.driver_summary.setText(
            "\n".join(gpu_lines) if gpu_lines else "Kein Grafikcontroller in lspci gefunden."
        )
        if "intel" in vendors:
            self.intel_driver_button.show()
            self.driver_summary.setText(
                self.driver_summary.text()
                + "\n\nIntel-Grafik nutzt den Kernel-Treiber i915 und Mesa. "
                "Die optionale Vulkan-Laufzeit kann ergänzt werden."
            )
        if "amd" in vendors:
            self.amd_driver_button.show()
            self.driver_summary.setText(
                self.driver_summary.text()
                + "\n\nAMD-Grafik nutzt den Kernel-Treiber amdgpu und Mesa. "
                "Die optionale Vulkan-Laufzeit kann ergänzt werden."
            )

    def launch_tool(self, program, args=None):
        executable = shutil.which(program)
        if not executable:
            QMessageBox.warning(
                self,
                "Werkzeug nicht gefunden",
                f"Das Programm „{program}“ ist auf diesem System nicht installiert.",
            )
            return
        try:
            subprocess.Popen([executable, *(args or [])], start_new_session=True)
            self.status_pill.setText("●  GESTARTET")
        except OSError as error:
            QMessageBox.critical(
                self,
                "Programm konnte nicht gestartet werden",
                str(error),
            )

    def open_settings(self):
        self.launch_first_available(
            (
                "systemsettings",
                "gnome-control-center",
                "xfce4-settings-manager",
                "cinnamon-settings",
                "mate-control-center",
                "lxqt-config",
            ),
            "Kein Einstellungswerkzeug der installierten Desktop-Umgebung gefunden.",
        )

    def open_system_monitor(self):
        self.launch_first_available(
            (
                "kinfocenter",
                "gnome-system-monitor",
                "xfce4-taskmanager",
                "mate-system-monitor",
            ),
            "Kein Systemmonitor für die installierte Desktop-Umgebung gefunden.",
        )

    def launch_first_available(self, programs, error_message):
        for program in programs:
            if shutil.which(program):
                self.launch_tool(program)
                return
        QMessageBox.warning(self, "Werkzeug nicht gefunden", error_message)

    @staticmethod
    def _stylesheet():
        return """
            QWidget {
                color: #ececf0;
                font-family: "Noto Sans", "DejaVu Sans", sans-serif;
                font-size: 13px;
            }
            QMainWindow, #MainPanel { background: #0c0d12; }
            #Sidebar {
                background: #101116;
                border-right: 1px solid #252631;
            }
            #Brand { font-size: 16px; font-weight: 800; letter-spacing: 2px; }
            #BrandSub { color: #ff454c; font-size: 9px; font-weight: 800; letter-spacing: 3px; }
            #SideSection, #OutputTitle {
                color: #777987; font-size: 10px; font-weight: 800; letter-spacing: 1.4px;
            }
            #SideFooter { color: #6d6f7a; font-size: 10px; line-height: 1.5; }
            #NavButton {
                text-align: left; color: #a7a8b1; background: transparent;
                border: 1px solid transparent; border-radius: 10px;
                padding: 11px 12px; font-size: 13px;
            }
            #NavButton:hover { background: #191a21; color: #ffffff; }
            #NavButton[active="true"] {
                color: #ffffff; background: #26171b; border: 1px solid #492126;
            }
            #PageHeading { font-size: 23px; font-weight: 750; }
            #StatusPill {
                color: #ff7479; background: #27171b; border: 1px solid #492126;
                border-radius: 12px; padding: 7px 12px; font-size: 10px; font-weight: 800;
            }
            #SectionHeading { font-size: 25px; font-weight: 750; }
            #SectionBody, #CardBody { color: #aaabb5; line-height: 1.45; }
            #Card {
                background: #15161d; border: 1px solid #282a35; border-radius: 15px;
            }
            #HeroCard {
                background: #1d1419; border: 1px solid #522127; border-radius: 17px;
            }
            #CardHeading { font-size: 15px; font-weight: 700; }
            #HeroBody { color: #c3bdc2; font-size: 14px; }
            #MetricValue { color: #ffffff; font-size: 20px; font-weight: 750; }
            #MutedText { color: #92939e; }
            #ToolTitle { color: #f0f0f4; font-weight: 650; }
            #ActionButton, #PrimaryButton, #QuietButton {
                border-radius: 9px; padding: 9px 15px; font-weight: 650;
            }
            #ActionButton {
                background: #22242d; color: #e7e7ec; border: 1px solid #343642;
            }
            #ActionButton:hover { background: #2b2d38; border-color: #50525e; }
            #PrimaryButton {
                background: #ed3038; color: white; border: 1px solid #ed3038;
            }
            #PrimaryButton:hover { background: #ff424a; border-color: #ff424a; }
            #QuietButton {
                background: transparent; color: #a7a8b1; border: 1px solid transparent;
                padding: 5px 9px;
            }
            #QuietButton:hover { color: #ffffff; background: #24252d; }
            QComboBox {
                background: #20212a; border: 1px solid #393b46; border-radius: 8px;
                padding: 9px 12px; min-height: 20px;
            }
            QComboBox::drop-down { border: 0; width: 25px; }
            QComboBox QAbstractItemView {
                background: #1c1d24; border: 1px solid #3b3d48;
                selection-background-color: #a92c33;
            }
            #OutputPanel {
                background: #111218; border: 1px solid #292b36; border-radius: 12px;
            }
            #OutputState { color: #a4a5af; font-size: 11px; }
            QPlainTextEdit {
                background: #0b0c10; color: #d7d8df; border: 1px solid #292b36;
                border-radius: 8px; padding: 8px;
                selection-background-color: #7d242b;
            }
            QScrollArea { background: transparent; }
            QScrollBar:vertical { background: #101116; width: 9px; margin: 0; }
            QScrollBar::handle:vertical { background: #383a45; border-radius: 4px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Zephra Center")
    app.setOrganizationName("ZephraOS")
    app.setWindowIcon(QIcon(ICON_PATH))
    window = ZephraCenter()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
