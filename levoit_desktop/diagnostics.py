"""Labels and interpretations of fields in the Vital 100S status response."""

from .cloud import FAN_SPEEDS, Reading

AIR_QUALITY_LEVELS = ("Very good", "Good", "Moderate", "Bad")
WHO_PM25_URL = "https://www.who.int/news-room/questions-and-answers/item/who-global-air-quality-guidelines"
EPA_PM25_URL = "https://aqs.epa.gov/aqsweb/documents/codetables/aqi_breakpoints.html"
PM25_DESCRIPTION = (
    "Live reading. WHO guidelines are 15 µg/m³ over 24 h and 5 µg/m³ annually.\n"
    "U.S. EPA outdoor AQI, 24-hour averages (µg/m³): 0–9 good · 9.1–35.4 moderate · "
    "35.5–55.4 unhealthy for sensitive groups · 55.5+ unhealthy or worse."
)
LIGHT_SENSOR_DESCRIPTION = (
    "0 = no light detected. 1 = light detected. Other values are undocumented. "
    "This is a binary reading."
)
SPEED_DESCRIPTION = "The four fan steps are 1 low, 2 medium, 3 high, and 4 turbo."
ERROR_DESCRIPTION = (
    "0 = no fault reported. A hardware issue, such as a dust sensor fault, can trigger an error. "
    "Individual VeSync error codes are undocumented for this model."
)
OPTIONAL_FIELDS = (
    ("PM1", "PM1 (µg/m³)", "Optical estimate of particulate matter up to 1 µm."),
    ("PM10", "PM10 (µg/m³)", "Optical estimate of particulate matter up to 10 µm."),
    ("AQPercent", "Air quality (%)", "Air-quality percentage reported by the firmware."),
    ("fanRotateAngle", "Fan angle", "Fan angle reported by the firmware."),
    ("filterOpenState", "Filter cover", "0 = closed. 1 = open."),
)


def duration(seconds: int) -> str:
    hours, leftover = divmod(max(seconds, 0), 3600)
    minutes, seconds = divmod(leftover, 60)
    return f"{hours:d}:{minutes:02d}:{seconds:02d}"


def speed_value(speed: int | None) -> str | None:
    if speed in FAN_SPEEDS:
        return f"{speed}/{max(FAN_SPEEDS)}"
    return str(speed) if speed is not None else None


def filter_percent(reading: Reading | None) -> str:
    percent = reading.number("filterLifePercent") if reading else None
    return f"{percent}%" if percent is not None else "Unavailable"


def device_rows(model: str, reading: Reading | None) -> list[tuple[str, str, str]]:
    rows = [("Model", model, "VeSync model identifier, including the regional suffix.")]
    if reading is None:
        return rows
    level = reading.number("AQLevel")
    quality_value = (
        f"{level}/{len(AIR_QUALITY_LEVELS)} · {AIR_QUALITY_LEVELS[level - 1]}"
        if level is not None and 1 <= level <= len(AIR_QUALITY_LEVELS)
        else level
    )
    light = reading.number("environmentLightState")
    light_labels = {0: "No light detected", 1: "Light detected"}
    error = reading.number("errorCode")
    timer = reading.number("efficientModeTimeRemain")
    fields = [
        ("PM2.5 (µg/m³)", reading.pm25, PM25_DESCRIPTION),
        ("VeSync air-quality level", quality_value, "Levoit’s own four-level indicator."),
        ("Filter life", filter_percent(reading), "Remaining filter life estimated by VeSync."),
        ("Configured manual speed", speed_value(reading.number("manualSpeedLevel")),
         f"The speed saved for Manual mode. {SPEED_DESCRIPTION}"),
        ("Actual fan speed", speed_value(reading.number("fanSpeedLevel")),
         (f"The current speed reported by the purifier. {SPEED_DESCRIPTION} "
         "Standby or automatic modes can report values outside this scale.")),
        ("Light sensor state",
         f"{light} · {light_labels.get(light, 'Unknown')}" if light is not None else None,
         LIGHT_SENSOR_DESCRIPTION),
        ("Efficient Auto high-speed time left", duration(timer) if timer is not None else None,
         ("Time left in the initial high-speed phase. Efficient Auto bases that phase on room "
         "size, then adjusts speed based on air quality. 0:00:00 means no high-speed phase remains.")),
        ("Device error code",
         f"{error} · {'No fault reported' if error == 0 else 'Fault reported'}"
         if error is not None else None,
         ERROR_DESCRIPTION),
        ("Saved VeSync schedules", reading.number("scheduleCount"),
         "Number of schedules stored by VeSync. Manage schedules in the VeSync app."),
    ]
    for field, name, description in OPTIONAL_FIELDS:
        value = reading.fields.get(field)
        if type(value) in (str, int, float, bool):
            fields.append((name, value, description))
    rows.extend(
        (name, str(value) if value is not None else "Unavailable", description)
        for name, value, description in fields
    )
    return rows
