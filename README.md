# Levoit Desktop

A Windows app for Levoit Vital 100S purifiers paired with VeSync. Sign in with
the email and password for the same VeSync account as the official app.
The country defaults to Czechia (`CZ`).

## Run

Double-click **Launch Levoit.cmd**. The first launch needs internet access to
install the pinned Python dependencies through uv. To run with startup and
connection logs, open a terminal in this directory and run:

```powershell
uv run --locked python -m levoit_desktop
```

Sign-in stays in memory until you sign out or close the app.

## Air quality history

The chart loads timestamped, 15-minute PM2.5 readings from VeSync when you
open it. Its time range ends at the last full hour because VeSync can reject
requests ending partway through an hour. Longer views request up to four weeks
in week-sized windows. Available coverage depends on the purifier's cloud
records, including readings recorded while the desktop app was closed.

## VeSync limits

- The computer and purifier both need internet access. VeSync’s status snapshot
  has no device timestamp, and a Vital 100S on the EU service was observed to
  refresh about every three minutes. A successful command updates the controls
  immediately. A subsequent read can still show the previous value for up to
  200 seconds without reverting the controls. A different new value takes
  effect immediately. During that window, an external change back to the
  previous value can look like an old snapshot. The Device tab shows the
  latest status response. [Measurements](https://github.com/home-assistant/core/issues/192578)
- The official VeSync app provides recurring schedule editing and firmware
  installation. The desktop app shows a schedule count when reported and
  checks for firmware updates.
- Room size is sent in square feet, as required by the API. The control displays
  its metric equivalent.
- Some firmware revisions expose different fields. The Device tab shows the
  reported values, including the numeric device error code when available.

## Verify

```powershell
uv run --locked python -m unittest discover -s tests -v
```
