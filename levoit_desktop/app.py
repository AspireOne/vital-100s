"""Tkinter desktop interface for one active purifier at a time."""

import asyncio
import logging
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk

from .cloud import (
    AUTO_PROFILES,
    DEFAULT_ROOM_SIZE_SQFT,
    FAN_SPEEDS,
    MODES,
    SECONDS_PER_HOUR,
    TIMER_HOURS,
    Change,
    Device,
    DeviceOfflineError,
    PurifierCloud,
    Reading,
    error_message,
)
from .diagnostics import (
    AIR_QUALITY_LEVELS,
    EPA_PM25_URL,
    WHO_PM25_URL,
    device_rows,
    duration,
    filter_percent,
    speed_value,
)
from .history import PERIODS, HistoryTab
from .settings import AcceptedSettings
from .theme import ACCENT, BACKGROUND, MUTED, DesktopTheme
from .widgets import DeviceTable, tooltip

LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = 35
POLL_SECONDS = 60
TIMER_TICK_MS = 1000
SQFT_TO_SQM = 0.09290304
QUALITY_COLORS = ("#2268a0", ACCENT, "#8b530c", "#a23435")
DISPLAY_HELP = (
    "With display lights off, tapping a button on the purifier wakes the panel briefly. "
    "It goes dark again after about 6 seconds without another tap. The filter warning can "
    "still light up."
)
LIGHT_HELP = (
    "Uses room light to control the panel. In darkness the panel turns off, "
    "and Auto and Pet modes are limited to medium speed. Light detection also "
    "controls the panel when another fan mode is selected."
)
MODE_HELP = "The highlight updates as soon as VeSync accepts the command."


class PurifierApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Levoit Desktop")
        self.configure(background=BACKGROUND)
        self.geometry("960x700")
        self.minsize(780, 650)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.cloud = PurifierCloud()
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.pending = None
        self.poll_job = None
        self.closing = False
        self.devices: list[Device] = []
        self.device: Device | None = None
        self.reading: Reading | None = None
        self.stale = False
        self.pending_mode: str | None = None
        self.accepted_by_device: dict[str, AcceptedSettings] = {}
        self.accepted = AcceptedSettings()
        self.auto_dirty = False
        self.auto_rendering = False
        self.firmware_versions: dict[str, tuple[str | None, str | None]] = {}
        self.history_query: tuple[str, int, int] | None = None
        self.theme = DesktopTheme(self)
        self.login = self._build_login()
        self.dashboard = self._build_dashboard()
        self.login.pack(fill="both", expand=True)
        self.email_entry.focus_set()
        self.after(TIMER_TICK_MS, self._tick_timer)

    def _build_login(self) -> ttk.Frame:
        frame = ttk.Frame(self, padding=24)
        card = ttk.Frame(frame, style="Card.TFrame", padding=(34, 30))
        card.place(relx=0.5, rely=0.47, anchor="center")
        card.columnconfigure(0, weight=1)
        ttk.Label(card, text="Levoit Desktop", style="Login.TLabel").grid(sticky="w")
        ttk.Label(
            card, text="Sign in to VeSync to connect your Vital 100S.", style="Hint.TLabel",
        ).grid(sticky="w", pady=(3, 22))
        ttk.Label(card, text="VeSync email", style="Card.TLabel").grid(sticky="w")
        self.email_entry = ttk.Entry(card, width=47)
        self.email_entry.grid(sticky="ew", pady=(4, 12))
        ttk.Label(card, text="VeSync password", style="Card.TLabel").grid(sticky="w")
        self.password_entry = ttk.Entry(card, show="•")
        self.password_entry.grid(sticky="ew", pady=(4, 12))
        ttk.Label(card, text="Account country code", style="Card.TLabel").grid(sticky="w")
        self.country_entry = ttk.Entry(card, width=6)
        self.country_entry.insert(0, "CZ")
        self.country_entry.grid(sticky="w", pady=(4, 15))
        self.sign_in_button = ttk.Button(
            card, text="Sign in", style="Primary.TButton", command=self._sign_in,
        )
        self.sign_in_button.grid(sticky="ew")
        self.login_status = ttk.Label(
            card, text="Credentials are held for this session.", wraplength=355,
            style="Hint.TLabel",
        )
        self.login_status.grid(sticky="w", pady=(10, 0))
        for entry in (self.email_entry, self.password_entry, self.country_entry):
            entry.bind("<Return>", lambda _: self._sign_in())
        return frame

    def _build_dashboard(self) -> ttk.Frame:
        frame = ttk.Frame(self, padding=(26, 18, 26, 12))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        header = ttk.Frame(frame)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        self.device_title = ttk.Label(header, text="Vital 100S", style="Title.TLabel")
        self.device_title.grid(row=0, column=0, sticky="w")
        self.refresh_button = ttk.Button(
            header, text="Refresh", style="Toolbar.TButton", command=self._manual_refresh,
        )
        self.refresh_button.grid(row=0, column=1, padx=(10, 8))
        self.sign_out_button = ttk.Button(
            header, text="Sign out", style="Toolbar.TButton", command=self._sign_out,
        )
        self.sign_out_button.grid(row=0, column=2)
        self.device_select = ttk.Combobox(header, state="readonly", width=33)
        self.device_select.bind(
            "<<ComboboxSelected>>", lambda _: self._select_device(self.device_select.current()),
        )
        self.connection = ttk.Label(frame, style="Status.TLabel")
        self.connection.grid(row=1, column=0, sticky="w", pady=(3, 12))
        tooltip(
            self.connection, f"The next auto-refresh starts {POLL_SECONDS} seconds after "
            "a VeSync request finishes. Refresh fetches status and reloads an open history chart.",
        )
        navigation = ttk.Frame(frame)
        navigation.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self.tabs = ttk.Notebook(frame)
        self.tabs.grid(row=3, column=0, sticky="nsew")
        self.tabs.add(self._build_controls(), text="Controls")
        self.history_tab = HistoryTab(self.tabs)
        self.history_tab.period_box.bind("<<ComboboxSelected>>", self._refresh_history)
        self.tabs.add(self.history_tab, text="Air quality history")
        self.tabs.add(self._build_details(), text="Device")
        self.tab_buttons = []
        for index, tab in enumerate(self.tabs.tabs()):
            button = ttk.Button(
                navigation, text=self.tabs.tab(tab, "text"), style="Nav.TButton",
                command=lambda index=index: self.tabs.select(index),
            )
            button.pack(side="left", padx=(0, 5))
            self.tab_buttons.append(button)
        self.tabs.bind("<<NotebookTabChanged>>", self._highlight_tab)
        self._highlight_tab()
        self.operation_status = ttk.Label(frame, style="Status.TLabel", wraplength=730)
        self.operation_status.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        return frame

    def _highlight_tab(self, _=None) -> None:
        selected = self.tabs.index(self.tabs.select())
        for index, button in enumerate(self.tab_buttons):
            button.configure(style="Current.Nav.TButton" if index == selected else "Nav.TButton")
        self._refresh_history()

    def _build_controls(self) -> ttk.Frame:
        frame = ttk.Frame(self.tabs)
        frame.columnconfigure((0, 1), weight=1, uniform="controls")
        metrics = ttk.Frame(frame)
        metrics.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        metrics.columnconfigure(0, weight=2, uniform="metrics")
        metrics.columnconfigure((1, 2), weight=1, uniform="metrics")
        hero = ttk.Frame(metrics, style="Hero.TFrame", padding=(20, 10, 20, 9))
        hero.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(hero, text="Fine particles · PM2.5", style="HeroNote.TLabel").pack(anchor="w")
        measure = ttk.Frame(hero, style="HeroBody.TFrame")
        measure.pack(fill="x")
        self.pm25_value = ttk.Label(measure, text="—", style="HeroValue.TLabel")
        self.pm25_value.grid(row=0, column=0, sticky="w")
        tooltip(self.pm25_value, "Live PM2.5 from the purifier. See Device for 24-hour references.")
        ttk.Label(measure, text="µg/m³", style="HeroUnit.TLabel").grid(
            row=0, column=1, sticky="sw", padx=(9, 0), pady=(0, 10),
        )
        self.quality_value, quality_card = self._metric(metrics, 1, "Air quality")
        tooltip(self.quality_value, "The purifier’s own four-level air-quality indicator.")
        self.quality_scale = ttk.Label(quality_card, style="Hint.TLabel")
        self.quality_scale.pack(anchor="w", pady=(6, 0))
        self.filter_value, filter_card = self._metric(metrics, 2, "Filter life")
        tooltip(self.filter_value, "VeSync’s estimate of the percentage of filter life remaining.")
        self.overview_filter = ttk.Progressbar(
            filter_card, maximum=100, style="Filter.Horizontal.TProgressbar",
        )
        self.overview_filter.pack(fill="x", expand=True, anchor="s", pady=(10, 4))

        fan = self._group(frame, 1, 0, "Fan", gap=(0, 6))
        self.power_button = ttk.Button(fan, text="Power", style="Primary.TButton",
                                       command=self._toggle_power)
        self.power_button.grid(row=0, column=0, sticky="w")
        tooltip(self.power_button, "Turn the fan on or put the purifier in standby.")
        self.fan_status = ttk.Label(fan, style="Hint.TLabel")
        self.fan_status.grid(row=0, column=1, sticky="e")
        modes_row = ttk.Frame(fan, style="CardBody.TFrame")
        modes_row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(11, 3))
        self.mode_buttons = {}
        for mode in MODES:
            button = ttk.Button(modes_row, text=mode.title(), width=5, style="Segment.TButton",
                                command=lambda mode=mode: self._change_mode(mode))
            button.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self.mode_buttons[mode] = button
            tooltip(button, f"Switch to {mode.title()} mode. {MODE_HELP}")
        self.speeds_row = ttk.Frame(fan, style="CardBody.TFrame")
        self.speeds_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        speed_label = ttk.Label(self.speeds_row, text="Manual speed", style="Hint.TLabel")
        speed_label.pack(side="left", padx=(0, 12))
        tooltip(speed_label, "Fan speeds run from 1 (low) to 4 (turbo).")
        self.speed_buttons = {}
        for speed in FAN_SPEEDS:
            button = ttk.Button(
                self.speeds_row, text=str(speed), width=2, style="Segment.TButton",
                command=lambda speed=speed: self._change("Setting fan speed", self.cloud.set_speed,
                                                         speed),
            )
            button.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self.speed_buttons[speed] = button

        auto = self._group(frame, 1, 1, "Auto mode", gap=(6, 0))
        self.auto_profile = tk.StringVar()
        self.room_size = tk.StringVar()
        ttk.Label(auto, text="Profile", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.profile_box = ttk.Combobox(
            auto, values=[profile.title() for profile in AUTO_PROFILES],
            textvariable=self.auto_profile, state="readonly", width=13,
        )
        self.profile_box.grid(row=0, column=1, sticky="ew", padx=(12, 0))
        tooltip(
            self.profile_box,
            "Default follows air quality. Quiet limits the fan to medium. Efficient starts "
            "at high speed for a time based on room size, then follows air quality.",
        )
        ttk.Label(auto, text="Room size (ft²)", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=(6, 0),
        )
        self.room_entry = ttk.Entry(auto, textvariable=self.room_size, width=13)
        self.room_entry.grid(row=1, column=1, sticky="ew", padx=(12, 0), pady=(6, 0))
        tooltip(self.room_entry, "Efficient Auto uses the room area to set the initial run time.")
        self.room_hint = ttk.Label(auto, style="Hint.TLabel")
        self.room_hint.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.apply_auto = ttk.Button(auto, text="Apply profile", command=self._change_auto)
        self.apply_auto.grid(row=2, column=1, sticky="e", pady=(6, 0))
        self.auto_profile.trace_add("write", self._auto_edited)
        self.room_size.trace_add("write", self._auto_edited)

        display = self._group(frame, 2, 0, "Display and panel", gap=(0, 6))
        self.switch_buttons = {}
        for row, (label, field, method, help_text) in enumerate((
            ("Display lights", "screenSwitch", self.cloud.set_display, DISPLAY_HELP),
            ("Light detection", "lightDetectionSwitch", self.cloud.set_light_detection, LIGHT_HELP),
            ("Panel lock", "childLockSwitch", self.cloud.set_lock,
             "Locks the physical controls to prevent accidental changes."),
        )):
            label_widget = ttk.Label(display, text=f"{label}  ⓘ", style="Card.TLabel")
            label_widget.grid(row=row, column=0, sticky="w", pady=1)
            tooltip(label_widget, help_text)
            button = ttk.Button(
                display, width=5, command=lambda label=label, field=field, method=method:
                self._toggle_setting(label, field, method),
            )
            button.grid(row=row, column=1, sticky="e", pady=1)
            tooltip(button, help_text)
            self.switch_buttons[field] = button
        self.light_hint = ttk.Label(display, style="Hint.TLabel", wraplength=290)
        self.light_hint.grid(row=3, column=0, columnspan=2, sticky="w", pady=(5, 0))

        timer = self._group(frame, 2, 1, "Off timer", gap=(6, 0))
        self.timer_readout = ttk.Label(timer, style="Value.TLabel")
        self.timer_readout.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(timer, text="Hours", style="Card.TLabel").grid(row=1, column=0, sticky="w")
        self.timer_duration = ttk.Combobox(
            timer, state="readonly", width=9, values=tuple(TIMER_HOURS),
        )
        self.timer_duration.current(0)
        self.timer_duration.grid(row=1, column=1, sticky="e")
        tooltip(self.timer_duration, "The purifier switches off when the timer reaches zero.")
        self.start_timer = ttk.Button(
            timer, text="Start timer", command=lambda: self._change(
                "Starting timer", self.cloud.set_timer, int(self.timer_duration.get()),
            ),
        )
        self.start_timer.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.cancel_timer = ttk.Button(
            timer, text="Cancel timer",
            command=lambda: self._change("Cancelling timer", self.cloud.cancel_timer),
        )
        self.cancel_timer.grid(row=2, column=1, sticky="e", pady=(8, 0))
        return frame

    @staticmethod
    def _metric(parent: ttk.Frame, column: int, title: str) -> tuple[ttk.Label, ttk.Frame]:
        panel = ttk.Frame(parent, style="Card.TFrame", padding=(16, 15))
        panel.grid(row=0, column=column, sticky="nsew", padx=(0, 12 if column == 1 else 0))
        ttk.Label(panel, text=title, style="Hint.TLabel").pack(anchor="w")
        value = ttk.Label(panel, text="—", style="Value.TLabel")
        value.pack(anchor="w", pady=(2, 0))
        return value, panel

    @staticmethod
    def _group(parent: ttk.Frame, row: int, column: int, title: str, *,
               gap: tuple[int, int] = (0, 0), span: int = 1) -> ttk.Frame:
        box = ttk.Frame(parent, style="Card.TFrame", padding=(16, 10, 16, 11))
        box.grid(row=row, column=column, columnspan=span, sticky="nsew", padx=gap, pady=(0, 12))
        ttk.Label(box, text=title, style="Heading.TLabel").pack(anchor="w", pady=(0, 7))
        body = ttk.Frame(box, style="CardBody.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        return body

    def _build_details(self) -> ttk.Frame:
        frame = ttk.Frame(self.tabs)
        frame.columnconfigure((0, 1), weight=1, uniform="details")
        frame.rowconfigure(1, weight=1)
        filter_box = self._group(frame, 0, 0, "Filter", gap=(0, 6))
        filter_box.columnconfigure(0, weight=1)
        filter_box.columnconfigure(1, weight=0)
        self.filter_progress = ttk.Progressbar(
            filter_box, maximum=100, style="Filter.Horizontal.TProgressbar",
        )
        self.filter_progress.grid(row=0, column=0, sticky="ew", pady=(3, 9))
        self.filter_exact = ttk.Label(filter_box, style="Card.TLabel")
        self.filter_exact.grid(row=0, column=1, sticky="e", padx=(12, 0), pady=(0, 6))
        self.reset_filter_button = ttk.Button(
            filter_box, text="Reset after replacement…", command=self._reset_filter,
        )
        self.reset_filter_button.grid(row=1, column=0, sticky="w")
        firmware = self._group(frame, 0, 1, "Firmware", gap=(6, 0))
        self.firmware_version = ttk.Label(firmware, style="Card.TLabel")
        self.firmware_version.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.firmware_button = ttk.Button(
            firmware, text="Check for updates", command=self._check_firmware,
        )
        self.firmware_button.grid(row=1, column=0, sticky="w")
        details = self._group(frame, 1, 0, "Reported device data", span=2)
        details.columnconfigure(0, weight=1)
        details.columnconfigure(1, weight=0)
        details.rowconfigure(0, weight=1)
        self.detail_grid = DeviceTable(details)
        self.detail_grid.grid(row=0, column=0, sticky="nsew")
        sources = ttk.Frame(details, style="CardBody.TFrame")
        sources.grid(row=1, column=0, sticky="w", pady=(8, 0))
        for label, url in (("WHO guidelines", WHO_PM25_URL), ("EPA AQI ranges", EPA_PM25_URL)):
            ttk.Button(sources, text=label, command=lambda url=url: webbrowser.open(url)).pack(
                side="left", padx=(0, 6),
            )
        return frame

    def _sign_in(self) -> None:
        if self.pending is not None:
            return
        email = self.email_entry.get().strip()
        password = self.password_entry.get()
        country = self.country_entry.get().strip().upper()
        if not email or not password or len(country) != 2 or not country.isascii() or not country.isalpha():
            self.login_status.configure(text="Enter your VeSync email, password, and country code.")
            return
        self.password_entry.delete(0, "end")
        self.login_status.configure(text="Connecting to VeSync…")
        self._request(self.cloud.connect(email, password, country), self._signed_in, self._login_error)

    def _signed_in(self, devices: list[Device]) -> None:
        self.devices = devices
        self.device_select.configure(values=[
            f"{index}. {device.name}" for index, device in enumerate(devices, start=1)
        ])
        if len(devices) > 1:
            self.device_select.grid(row=1, column=0, columnspan=3, sticky="w", pady=(5, 0))
        else:
            self.device_select.grid_remove()
        self.login.pack_forget()
        self.dashboard.pack(fill="both", expand=True)
        self._select_device(0)

    def _login_error(self, message: str) -> None:
        self.login_status.configure(text=message)
        self.password_entry.focus_set()

    def _select_device(self, index: int) -> None:
        if index < 0:
            return
        self.device = self.devices[index]
        self.device_select.current(index)
        self.reading = None
        self.accepted = self.accepted_by_device.setdefault(self.device.key, AcceptedSettings())
        self.stale = False
        self.auto_dirty = False
        self.device_title.configure(text=self.device.name)
        self._render()
        self.history_query = None
        self.history_tab.reset()
        self._refresh()

    def _sign_out(self) -> None:
        if self.pending is not None:
            return
        self._request(self.cloud.close(), self._signed_out, self._show_error)

    def _signed_out(self, _: None) -> None:
        self.devices = []
        self.device = None
        self.reading = None
        self.accepted_by_device.clear()
        self.accepted = AcceptedSettings()
        self.firmware_versions.clear()
        self.history_query = None
        self.history_tab.reset()
        self.dashboard.pack_forget()
        self.login.pack(fill="both", expand=True)
        self.login_status.configure(text="Signed out.")
        self.password_entry.focus_set()

    def _request(self, operation, success, failure) -> None:
        if self.poll_job is not None:
            self.after_cancel(self.poll_job)
            self.poll_job = None
        future = asyncio.run_coroutine_threadsafe(self._with_timeout(operation), self.loop)
        self.pending = future
        self._enable_controls()

        def finish():
            if not future.done():
                self.after(40, finish)
                return
            self.pending = None
            if self.closing:
                self._finish_close()
                return
            self._enable_controls()
            try:
                result = future.result()
            except Exception as error:  # noqa: BLE001 - handle worker errors without leaking data
                LOGGER.warning("VeSync operation failed (%s)", type(error).__name__)
                if isinstance(error, DeviceOfflineError):
                    self.stale = True
                failure(error_message(error))
            else:
                success(result)
            if self.device is not None and self.pending is None:
                self._refresh_history()
                if self.pending is None:
                    self.poll_job = self.after(POLL_SECONDS * 1000, self._refresh)

        self.after(40, finish)

    @staticmethod
    async def _with_timeout(operation):
        async with asyncio.timeout(REQUEST_TIMEOUT):
            return await operation

    def _refresh(self) -> None:
        if self.device is not None and self.pending is None:
            self.operation_status.configure(text="Reading purifier status…")
            self._request(self.cloud.status(self.device.key), self._refreshed, self._show_error)

    def _manual_refresh(self) -> None:
        if self.tabs.select() == str(self.history_tab):
            self.history_query = None
        self._refresh()

    def _refresh_history(self, _=None) -> None:
        if (
            self.device is None or self.pending is not None or self.closing
            or self.tabs.select() != str(self.history_tab)
        ):
            return
        # VeSync rejected requests ending between reporting hours.
        end = int(time.time()) // SECONDS_PER_HOUR * SECONDS_PER_HOUR
        start = end - PERIODS[self.history_tab.period.get()]
        query = self.device.key, start, end
        if query == self.history_query:
            return
        self.history_query = query
        self.history_tab.loading(start, end)
        self._request(
            self.cloud.history(*query), self.history_tab.show, self.history_tab.show_error,
        )

    def _refreshed(self, reading: Reading) -> None:
        expired = self._accept_reading(reading)
        message = ""
        if expired:
            message = "VeSync still reports a different setting. Showing its latest status."
        elif self.accepted:
            message = "VeSync accepted the change. Status is catching up."
        self.operation_status.configure(text=message)

    def _accept_reading(self, reading: Reading) -> bool:
        if self.reading is None:
            LOGGER.info("Received first status from %s", self.device.model)
        self.reading, self.stale = reading, False
        expired = self.accepted.reconcile(reading)
        if expired:
            LOGGER.info("VeSync status differed from an accepted setting after the grace period")
        self._render()
        return expired

    @property
    def control_reading(self) -> Reading | None:
        return self.accepted.overlay(self.reading) if self.reading is not None else None

    def _change(self, description, command, *args, after=None, requested_mode=None) -> None:
        if self.device is None or self.reading is None or self.stale or self.pending is not None:
            return
        self.operation_status.configure(text=f"{description}…")
        self.pending_mode = requested_mode
        if requested_mode is not None:
            self.fan_status.configure(text=f"Switching to {requested_mode.title()}…")

        def applied(change: Change):
            self.pending_mode = None
            accepted_at = datetime.now(self.reading.at.tzinfo)
            self.accepted.apply(change, self.reading, accepted_at)
            if after is not None:
                after()
            self._render()
            message = "VeSync accepted the change."
            if self.accepted:
                message += " Status is catching up."
            self.operation_status.configure(text=message)

        def failed(message: str):
            self.pending_mode = None
            self._render()
            self.operation_status.configure(text=message)

        self._request(command(self.device.key, *args), applied, failed)

    def _show_error(self, message: str) -> None:
        self.pending_mode = None
        self.stale = True
        self._render()
        self.operation_status.configure(text=message)

    def _toggle_power(self) -> None:
        current = self.control_reading.switch("powerSwitch")
        if current is not None:
            self._change("Turning power on" if not current else "Turning power off",
                         self.cloud.set_power, not current)

    def _change_mode(self, mode: str) -> None:
        self._change(f"Setting {mode.title()} mode", self.cloud.set_mode,
                     mode, self.control_reading.number("manualSpeedLevel"), requested_mode=mode)

    def _toggle_setting(self, label, field, method) -> None:
        current = self.control_reading.switch(field)
        if current is not None:
            self._change(f"Changing {label.lower()}", method, not current)

    def _auto_edited(self, *_):
        if not self.auto_rendering:
            self.auto_dirty = True
        size = self.room_size.get().strip()
        converted = f"≈ {int(size) * SQFT_TO_SQM:.1f} m²" if (
            size.isascii() and size.isdecimal() and len(size) <= 8
        ) else ""
        self.room_hint.configure(text=converted or "Used in Efficient mode")

    def _change_auto(self) -> None:
        profile = self.auto_profile.get().lower()
        room_size = self.room_size.get().strip()
        try:
            size = int(room_size) if room_size or profile == "efficient" else DEFAULT_ROOM_SIZE_SQFT
        except ValueError:
            self.operation_status.configure(text="Enter the room size as a whole number in ft².")
            return
        self._change("Saving Auto settings", self.cloud.set_auto, profile, size,
                     after=lambda: setattr(self, "auto_dirty", False))

    def _reset_filter(self) -> None:
        if messagebox.askyesno(
            "Reset filter life",
            "Reset the purifier’s filter life to 100%? Use this after replacing the filter.",
            icon="warning", parent=self,
        ):
            self._change("Resetting filter life", self.cloud.reset_filter)

    def _check_firmware(self) -> None:
        if self.device is None or self.pending is not None:
            return
        self.operation_status.configure(text="Checking firmware…")
        self._request(self.cloud.firmware(self.device.key), self._firmware_loaded,
                      lambda message: self.operation_status.configure(text=message))

    def _firmware_loaded(self, versions: tuple[str | None, str | None]) -> None:
        self.firmware_versions[self.device.key] = versions
        self._render()
        current, latest = versions
        if not current or not latest:
            message = "VeSync did not report both firmware versions."
        elif current == latest:
            message = "Firmware is up to date."
        else:
            message = "A firmware update is available in VeSync."
        self.operation_status.configure(text=message)

    def _render(self) -> None:
        reading = self.control_reading
        fields = reading.fields if reading else {}
        if self.device is not None:
            status = "Status unavailable" if self.stale and not reading else "Connecting…"
            if reading:
                timestamp = reading.at.strftime("%H:%M:%S")
                status = (f"Last update failed · {timestamp}" if self.stale
                          else f"Online · VeSync read at {timestamp}")
            self.connection.configure(
                text=f"{self.device.model}   ·   {status}   ·   Auto-refresh every {POLL_SECONDS} s",
                foreground=ACCENT if reading and not self.stale else MUTED,
            )
        pm25 = reading.pm25 if reading else None
        self.pm25_value.configure(text=str(pm25) if pm25 is not None else "—")
        quality_level = reading.number("AQLevel") if reading else None
        quality_known = quality_level is not None and 1 <= quality_level <= len(AIR_QUALITY_LEVELS)
        quality = AIR_QUALITY_LEVELS[quality_level - 1] if quality_known else "—"
        quality_color = QUALITY_COLORS[quality_level - 1] if quality_known else MUTED
        self.quality_value.configure(text=quality, foreground=quality_color)
        self.quality_scale.configure(
            text=f"Level {quality_level} of {len(AIR_QUALITY_LEVELS)}" if quality_known else "",
        )
        remaining_filter = reading.number("filterLifePercent") if reading else None
        self.filter_value.configure(
            text=f"{remaining_filter}%" if remaining_filter is not None else "—",
        )
        self.filter_progress.configure(value=remaining_filter or 0)
        percent = filter_percent(reading)
        self.filter_exact.configure(text=f"{percent} remaining" if remaining_filter is not None else percent)
        self.overview_filter.configure(value=remaining_filter or 0)
        power = reading.switch("powerSwitch") if reading else None
        self.power_button.configure(
            text="Power" if power is None else ("Turn off" if power else "Turn on"),
        )
        active_speed = fields.get("fanSpeedLevel")
        mode = reading.mode if reading and power else None
        if mode == "manual":
            active_speed = fields.get("manualSpeedLevel")
        elif self.accepted.accepted_at("workMode"):
            active_speed = None
        if self.pending_mode is not None:
            text = f"Switching to {self.pending_mode.title()}…"
        elif mode:
            text = mode.title()
            if active_speed in FAN_SPEEDS:
                text += f" · speed {speed_value(active_speed)}"
        else:
            text = "Running" if power else ("Standby" if power is False else "—")
        self.fan_status.configure(text=text)
        for name, button in self.mode_buttons.items():
            button.configure(
                style="Current.Segment.TButton" if mode == name else "Segment.TButton",
            )
        if mode == "manual":
            self.speeds_row.grid()
        else:
            self.speeds_row.grid_remove()
        for speed, button in self.speed_buttons.items():
            selected = mode == "manual" and fields.get("manualSpeedLevel") == speed
            button.configure(style="Current.Segment.TButton" if selected else "Segment.TButton")
        for field, button in self.switch_buttons.items():
            value = reading.switch(field) if reading else None
            button.configure(
                text="—" if value is None else ("On" if value else "Off"),
                style="Selected.TButton" if value else "TButton",
            )
        screen = reading.switch("screenState") if reading else None
        self.light_hint.configure(
            text="" if screen is None else f"Panel lights are currently {'on' if screen else 'off'}.",
        )
        if not self.auto_dirty:
            self.auto_rendering = True
            preferences = reading.auto_preferences if reading else {}
            profile = preferences.get("autoPreferenceType")
            self.auto_profile.set(profile.title() if profile in AUTO_PROFILES else "")
            size = preferences.get("roomSize")
            self.room_size.set(str(size) if type(size) is int and size > 0 else "")
            self.auto_rendering = False
        self._render_timer()
        self._render_details()
        self._enable_controls()

    def _render_timer(self) -> None:
        reading = self.control_reading
        timer = reading.number("timerRemain") if reading else None
        if timer is not None and timer > 0 and not self.stale:
            since = self.accepted.accepted_at("timerRemain") or reading.at
            elapsed = datetime.now(since.tzinfo).timestamp() - since.timestamp()
            display = duration(timer - int(elapsed))
        else:
            display = "—" if timer is None else (duration(timer) if timer else "No timer")
        self.timer_readout.configure(
            text=display,
        )

    def _tick_timer(self) -> None:
        if not self.closing:
            self._render_timer()
            self.after(TIMER_TICK_MS, self._tick_timer)

    def _render_details(self) -> None:
        key = self.device.key if self.device else ""
        current, latest = self.firmware_versions.get(key, (None, None))
        self.firmware_version.configure(text=f"Installed  {current or '—'}    Latest  {latest or '—'}")
        self.detail_grid.set_rows(device_rows(self.device.model, self.reading) if self.device else [])

    def _enable_controls(self) -> None:
        available = self.pending is None and not self.closing
        reading = self.control_reading
        ready = available and reading is not None and not self.stale
        for widget in (self.sign_in_button, self.refresh_button, self.sign_out_button):
            widget.configure(state="normal" if available else "disabled")
        self.device_select.configure(state="readonly" if available else "disabled")
        self.history_tab.period_box.configure(state="readonly" if available else "disabled")
        for widget in (self.power_button, self.room_entry, self.apply_auto, self.reset_filter_button,
                       self.firmware_button, *self.mode_buttons.values(), *self.speed_buttons.values()):
            widget.configure(state="normal" if ready else "disabled")
        self.profile_box.configure(state="readonly" if ready else "disabled")
        for field, button in self.switch_buttons.items():
            can_change = ready and reading.switch(field) is not None
            button.configure(state="normal" if can_change else "disabled")
        timer = reading.number("timerRemain") if ready else None
        can_start = timer == 0 and reading.switch("powerSwitch") is True
        self.start_timer.configure(state="normal" if can_start else "disabled")
        self.timer_duration.configure(state="readonly" if can_start else "disabled")
        self.cancel_timer.configure(state="normal" if timer is not None and timer > 0 else "disabled")

    def _close(self) -> None:
        self.closing = True
        self.withdraw()
        if self.poll_job is not None:
            self.after_cancel(self.poll_job)
            self.poll_job = None
        if self.pending is None:
            self._finish_close()

    def _finish_close(self) -> None:
        future = asyncio.run_coroutine_threadsafe(self.cloud.close(), self.loop)

        def finish():
            if not future.done():
                self.after(30, finish)
                return
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.destroy()

        self.after(30, finish)
