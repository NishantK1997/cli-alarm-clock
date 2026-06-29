# Alarm Clock CLI

A simple alarm clock you run from your terminal. Set one-time or repeating alarms,
and when one is due it rings with a sound and an on-screen message that you can
**snooze** or **dismiss**. Your alarms are saved to a small local file, so they're
still there next time.

- No web UI, no database.
- **No dependencies** to run it — only the Python standard library.
- Works on Linux, macOS, and Windows (Python 3.10+).

```text
$ alarmclock list
ID      TIME   REPEAT         LABEL    STATUS  NEXT RING
------  -----  -------------  -------  ------  ----------------
06a56b  07:30  Weekdays       Standup  on      Tue 30 Jun 07:30
08d187  09:00  Mon, Wed, Fri  Gym      on      Wed 01 Jul 09:00
6c7d11  23:59  Once           Backup   on      today 23:59
```

## Features

- One-time alarms and repeating alarms (daily, weekdays, weekends, or chosen days).
- A label for each alarm (e.g. "Standup").
- Snooze and dismiss when an alarm rings (with an auto-dismiss timeout).
- Enable or disable an alarm without deleting it.
- Saved automatically to a local JSON file.

## Quick start

```bash
# 1. Get the code
git clone https://github.com/NishantK1997/python-cli-alarm-clock.git
cd python-cli-alarm-clock

# 2. Install
python -m venv .venv && source .venv/bin/activate   # optional, recommended
pip install -e .

# 3. Add your first alarm and start the clock
alarmclock add 07:30 --label "Wake up" --repeat daily
alarmclock run        # keep this running; press s to snooze, d to dismiss
```

## Usage

### Add an alarm

```bash
alarmclock add 07:30 --label "Standup" --repeat weekdays
alarmclock add 09:00 --label "Gym" --repeat mon,wed,fri --snooze 5
alarmclock add 22:30 --label "Sleep" --repeat daily
alarmclock add 23:59 --label "Backup"                       # one-time (next 23:59)
alarmclock add 06:00 --label "Flight" --date 2026-07-01     # one-time on a date
```

Options:

| Option | Meaning |
|--------|---------|
| `time` | When to ring, in **24-hour `HH:MM`** (e.g. `07:30`, `22:00`). |
| `-r, --repeat` | `once` (default), `daily`, `weekdays`, `weekends`, or days like `mon,wed,fri`. |
| `-d, --date` | A date `YYYY-MM-DD` for a one-time alarm (only with `--repeat once`). |
| `-s, --snooze` | Snooze length in minutes (default 9). |
| `-l, --label` | A name for the alarm. |

### Manage alarms

```bash
alarmclock list                 # show all alarms
alarmclock disable 06a56b       # turn off (id, or just the first few characters)
alarmclock enable 06a56b        # turn back on
alarmclock remove 06a56b        # delete
```

### Run the clock

```bash
alarmclock run                  # watches the time and rings due alarms
alarmclock run --timeout 30     # auto-dismiss a ring after 30s (default 60)
```

When an alarm rings you'll see:

```text
  *** Wake up - 07:30 ***
  [s] snooze   [d] dismiss
```

Press `s` to snooze, `d` (or Enter) to dismiss. Stop the clock with `Ctrl-C`.

## Good to know

- **Time format is 24-hour `HH:MM`.** So 7:30 AM is `07:30` and 10 PM is `22:00`.
- **Time zone:** alarms use your computer's **local time** — whatever your system is
  set to (for example, `Asia/Kolkata` / IST). There's no conversion: `07:30` means
  07:30 on this machine.
- **Where alarms are saved:** by default in
  `~/.config/alarmclock/alarms.json`. You can change this:
  - per command: `alarmclock --data-file /path/to/alarms.json list`
  - or with an environment variable: `export ALARMCLOCK_DATA_FILE=/path/to/alarms.json`
- **Sound:** plays a custom sound if you set `ALARMCLOCK_SOUND_FILE` to a `.wav`/`.mp3`
  (uses `paplay`/`aplay`/`ffplay`/`afplay` if available); otherwise it uses the
  terminal bell.

## Run with Docker

```bash
# Build the image
docker build -t alarmclock .

# Create a folder on your machine to store the alarms
mkdir -p alarmdata

# Add an alarm
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/alarmdata:/data" \
  alarmclock add 07:30 -l "Wake up" -r daily

# List
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/alarmdata:/data" alarmclock list

# Run the clock (interactive, so you can snooze/dismiss)
docker run --rm -it --user "$(id -u):$(id -g)" -v "$PWD/alarmdata:/data" alarmclock run
```

Alarms are stored inside the container at `/data/alarms.json`. Mounting your
`alarmdata` folder to `/data` keeps them on your machine between runs.

**Why `--user "$(id -u):$(id -g)"`?** The image runs as a non-root user, so the
mounted folder must be writable by you. Running as your own user makes the saved
file owned by you and avoids `Permission denied` errors.

> If you already ran it without `--user` and now get a permission error, Docker
> created `alarmdata/` as **root**. Remove it and start again:
> `sudo rm -rf alarmdata && mkdir -p alarmdata`.

(Audio inside Docker is limited; you'll still get the on-screen ring message.)

To make the commands shorter, add an alias:

```bash
alias alarmclock='docker run --rm -it --user "$(id -u):$(id -g)" -v "$PWD/alarmdata:/data" alarmclock'
```

## Development

```bash
pip install -e .
pip install -r requirements.txt

ruff check src tests        # lint
ruff format src tests       # format
mypy                        # type-check
pytest --cov=alarmclock     # tests + coverage
```
