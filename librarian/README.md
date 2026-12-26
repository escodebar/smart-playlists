# Librarian

The dj plays the library; the librarian keeps it.

**The library** is the music: the music directory, one folder per album, and
[beets](https://beets.io)' database of what's in it (tagged from
MusicBrainz). MPD indexes the same directory to play it, and the
[curator](../curator/README.md) reads albums from beets'
database. They only read the library.

**The librarian** (`librarian`) is the one that changes it: it brings new music
in, and takes care of what's there.

## Adding music

Copy albums (one folder per album) into one of the incoming folders, then tell
the librarian to look for them: `librarian import`, or `/import` in the
[Telegram bot](../telegram-bot/README.md).

- Albums beets matches confidently on MusicBrainz are imported: tagged, filed
  into the music directory, and MPD is told to rescan.
- The others are skipped and stay in the incoming folder, waiting for a
  decision along with beets' suggestions. The Telegram bot, if it runs, asks
  about each of them; otherwise `librarian pending` lists them and `librarian
  resolve` decides:

```bash
librarian pending                          # albums waiting, with numbered suggestions
librarian resolve <id> --release <release-id>   # import as this release
librarian resolve <id> --as-is             # import with the files' own tags
librarian resolve <id> --skip              # leave it, stop asking
```

Albums already in the library (same album artist and album) are not imported
again; they are reported and stay in the incoming folder.

Each incoming folder is imported once: adding more albums to it later only
imports the new ones. `beet import <folder>` still works for anything else.

## Keeping the library sound

A play only counts an album heard from start to end, so an album with a track
that doesn't play, or a track missing, is no use. The librarian removes such
albums from the library and deletes their files; a good copy can be imported
again.

```bash
librarian check                  # every album in the library
librarian check <album-name>     # one album (part of the title works if unambiguous)
librarian check <album-name> --artist <name>
```

It also checks every album right after importing it (`import`, and `resolve`
when it imports).

An album is removed when one of its tracks:

- **doesn't play to the end:** decoding it from start to end fails (`flac -t`
  for FLAC files, which also verifies the checksum stored in them; ffmpeg for
  other formats), or
- **is missing:** its file is gone, or a disc has fewer tracks than its tags
  say (the track total MusicBrainz gives on import). Without a track total
  in the tags, an album isn't judged incomplete.

It is removed right away, without asking, and reported: what was removed and
why, track by track. With `--json`, `check` prints
`{"checked": <number>, "removed": [{"album": ..., "problems": [...]}]}`;
`import --json` adds the same `removed` list, and `resolve` says so instead of
"Imported".

## What it records

The librarian publishes what happens to the library (see
[events](../events/README.md)), one event per album:

| Event            | Details                                                    |
|------------------|------------------------------------------------------------|
| `imported`       | the album (artist, title, MusicBrainz album id, its folder in the library), the incoming folder it came from, and how: `matched` (beets was confident), `as tagged`, or `chosen release` (with the release id) |
| `put on hold`    | an album beets couldn't place: the incoming folder, how many tracks, what the tags say, how many suggestions |
| `left out`       | a held album someone skipped: the incoming folder          |
| `already there`  | an incoming album already in the library: the incoming folder |
| `removed`        | the album, each problem, and `after import` or `on request` |
| `checked`        | an album someone asked to check: `sound`, or the problems (a `removed` follows) |
| `import failed`  | an incoming folder beets couldn't import, and its error    |

The result is `done`, or what went wrong. `pending` records nothing. Each
event says who: the user running it, or who the Telegram bot passes on
(`LIBRARIAN_WHO`, `LIBRARIAN_WHO_NAME`, `LIBRARIAN_VIA`).

## Configuration

| Environment variable     | Meaning                                                    |
|--------------------------|------------------------------------------------------------|
| `LIBRARIAN_INCOMING`     | Incoming folders separated by `:`; append `=move` to move the files into the library instead of copying them, e.g. `~/Incoming=move:/mnt/music` |
| `LIBRARIAN_STATE`        | Where pending albums and unsent events are kept (default `~/.local/share/rotation-fm/librarian`) |
| `LIBRARIAN_EVENTS`       | on; `off` records nothing                                  |
| `ROTATION_FM_MQTT`, ...  | where NATS is: see [events](../events/README.md#configuration) |
| `BEETSDIR`               | beets' own configuration folder (default `~/.config/beets`) |

## Setup

Copy [`config.yaml`](config.yaml) to `~/.config/beets/config.yaml` and adjust
it. Its `directory` must be MPD's `music_directory`: tracks are matched
between the two by their path relative to it (or by MusicBrainz track id when
tagged).

Don't move files around after importing: for MPD a moved file is a new one.

