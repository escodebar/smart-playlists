# Events

Every application says what happened, and doesn't care who listens: it
publishes events to [NATS](https://nats.io), which keeps them all in one
stream, only ever added to. The listening tracker publishes what MPD played,
dj what it was asked to do, the bot who pressed what, and so on. The curator
reads the stream back to count plays and skips. Later, the analyst reads it
all to learn from it (which albums suit a Friday night, which never a
Tuesday).

```
 dj ──────────────┐
 telegram-bot ────┤  publish (MQTT)       ┌──────────────────────┐  replay (NATS)
 librarian ───────┼─────────────────────▶ │ NATS                 │ ─────────────▶ curator
 curator ─────────┤  rotation-fm/dj/...   │ stream ROTATION_FM   │ ─────────────▶ (later) the analyst
 listening-tracker┘                       │ (JetStream, on disk) │  live: nats sub 'rotation-fm.>'
                                          └──────────────────────┘
```

The code to publish and read lives here, shared. NATS is not part of
Rotation FM: it runs on your machine like MPD does (see the
[home-manager module](../home-manager/README.md#nats) for setting it up on
NixOS).

## An event

Each event is a JSON object, published with MQTT to the topic
`rotation-fm/<app>/<kind>` (spaces in the kind become dashes:
`rotation-fm/dj/set-volume`). NATS sees the topic as the subject
`rotation-fm.<app>.<kind>`.

| Field        | Example                                     |
|--------------|---------------------------------------------|
| `time`       | `2026-12-26T21:14:03.250Z`: when, in UTC, to the millisecond |
| `utc_offset` | `60`: minutes ahead of UTC where it happened, so "Friday night" stays Friday night across daylight saving time |
| `app`        | `dj`                                        |
| `kind`       | `skipped`                                   |
| `result`     | `done`, or what went wrong: `nothing is playing` |
| `who`        | `telegram:123456789`, `user:rotation-fm`, `mpd`: a stable id |
| `who_name`   | `Ana (@ana)`: their name at the time        |
| `via`        | `terminal`, `telegram`, `mpd`               |
| `details`    | the album, the playlist, the volume …       |

The time is when it happened, not when it reached NATS: an event that had to
wait (see below) keeps its time.

Albums are described by artist, title, MusicBrainz album id (when the files
have one) and the path of one of their files, so they can be matched even
after a re-import.

Each application records what happened in it, as it saw it. Several record
the same action (in the bot, someone pressed skip; dj skipped; MPD started the
next album). Comparing them is left to whoever analyses the data later, not
to the applications.

## Never in the way

Recording is optional. When NATS can't be reached, an application keeps the
event in `$<APP>_STATE/unsent.jsonl` (the bot's prefix is `TELEGRAM`), prints
one warning (`<app>: warning: could not record ...`) and carries on: its
answer and exit status are the same as without it. The next time it records
something, it sends what waited first, oldest first. `<APP>_EVENTS=off`
(e.g. `DJ_EVENTS=off`) switches recording off.

## Who

Without being told otherwise, the one acting is the user running the
application, through the terminal. An application acting for many people
(the bot) says who with each event. An application that runs another passes
on who's acting: `<APP>_WHO`, `<APP>_WHO_NAME` and `<APP>_VIA` (the bot sets
`DJ_WHO=telegram:<id>`, `DJ_WHO_NAME` and `DJ_VIA=telegram` when it runs dj).
The listening tracker records what MPD did, which doesn't say who: `who` and
`via` are `mpd`.

## The stream

`ROTATION_FM`, holding the subjects `rotation-fm.>`, on disk, kept forever.
NATS stores only what's published while the stream exists: an event published
before, while NATS is already up, is acknowledged and lost. So the stream is
made before anything else starts:

```bash
rotation-fm-events setup              # make the stream, if it's not there yet
rotation-fm-events setup --wait 120   # ... waiting up to 2 minutes for NATS to answer
```

The home-manager module runs it with `--wait` before the other services, which
start only once it's done. Should NATS not answer in time, they start anyway:
their events wait until NATS is back (see above), and the module tries to make
the stream again. To watch the
events as they happen, or look back (with the [`nats`](https://github.com/nats-io/natscli)
command):

```bash
nats sub 'rotation-fm.>'                  # live
nats stream view ROTATION_FM              # everything so far
nats sub 'rotation-fm.dj.>' --all         # all of dj's
```

When NATS asks for a user, add `--user rotation-fm --password …`.

## Moving from the databases

Before the stream, each application kept its own SQLite database, and the
listening history its own service. Import them once; importing again skips
the events already in the stream:

```bash
rotation-fm-events import listening-tracker ~/.local/share/rotation-fm/listening-history.db
rotation-fm-events import dj ~/.local/share/rotation-fm/dj/events.sqlite
rotation-fm-events import telegram-bot ~/.local/share/rotation-fm/telegram-bot/events.sqlite
rotation-fm-events import librarian ~/.local/share/rotation-fm/librarian/events.sqlite
rotation-fm-events import curator ~/.local/share/rotation-fm/curator/events.sqlite
```

The listening history's events from before it kept the local offset get
`utc_offset` `null`. The databases can be deleted afterwards.

## Configuration

| Environment variable                | Default                    |
|-------------------------------------|----------------------------|
| `ROTATION_FM_MQTT`                  | `mqtt://localhost:1883`: where events are published |
| `ROTATION_FM_NATS`                  | `nats://localhost:4222`: where they're read back |
| `ROTATION_FM_EVENTS_USER`           | none: NATS's user, if it asks for one |
| `ROTATION_FM_EVENTS_PASSWORD_FILE`  | none: file holding that user's password. Read at run time |
| `<APP>_STATE`                       | `~/.local/share/rotation-fm/<app>`: where unsent events wait |
| `<APP>_EVENTS`                      | on; `off` records nothing  |
