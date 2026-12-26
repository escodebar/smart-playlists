# dj

Plays the playlists album by album, from the command line.

```bash
dj play <playlist-name>     # regenerate the playlist and play it
dj play <playlist-name> --shuffle   # ... with the albums in random order
dj skip                     # skip to the next album in the playlist
dj queue <album-name>       # play this album after the current one,
                            # then continue with the playlist
dj queue <album-name> --now # play this album right away instead
dj status                   # what's playing, and what comes next
dj cover > cover.jpg        # the cover of the album playing
dj volume                   # MPD's volume, in percent
dj volume +5 | -5 | 30      # louder, quieter, or exactly
dj albums                   # every album in the library
dj show <playlist-name>     # regenerate the playlist and list its albums
dj playlists                # list the playlists
```

- `play` runs the [curator](../curator/README.md) for
  that playlist, replaces MPD's queue with it and starts playing from the
  first album. Random and single mode are turned off so albums play in order.
  Playlist names are matched loosely: `flavor-of-the-month` or `"Flavor of the Month"`.
- `skip` jumps to the first track of the next album in the queue. Skipping
  the last album stops playback. Per the
  [definitions](../curator/README.md#definitions), this counts as
  skipping the album.
- `queue` finds the album by title (case-insensitive; part of the title works
  if it is unambiguous) and inserts it right after the current album (also
  when paused). If nothing is playing (stopped, or the queue played through),
  it clears the queue and plays the album right away: what was left in the
  queue was already played or abandoned, and doesn't play again after it.
  With `--artist <name>` it only looks at that artist's albums, for titles
  several artists share.
- `queue --now` puts the album right after the current one and jumps to it,
  so the playlist goes on after it. Per the
  [definitions](../curator/README.md#definitions), this counts as
  skipping the album that was playing.
- `status` prints `Playing`, `Paused` or `Stopped`, the current album and the
  next one in the queue:

  ```
  Playing Metronomy - Love Letters
  Next: Metronomy - Summer 08
  ```

  With `--follow` it keeps running and prints again whenever the album or the
  state changes (not on every track). `status --json` also has the track
  playing (title, number, file, MusicBrainz id); `--follow` doesn't print
  again for a new track, so the one it printed last may be out of date.
- `cover` writes the cover of the album playing (or paused) to its output, as
  it is stored: an image in the album's folder (`cover.jpg`, `cover.png`, ...)
  first, else one embedded in the track. Without a cover or nothing playing,
  it says so and exits with 1.
- `volume` changes MPD's volume, between 0 and 100. It needs a mixer in MPD's
  output (`mixer_type "software"`, or `"hardware"` for the sound card's own
  control); with `mixer_type "none"`, the volume is set elsewhere (on the
  amplifier) and dj says so. `status --json` includes the volume (`null`
  without a mixer), and `status --follow` also prints when it changes.
- `albums` lists every album MPD knows, one `artist - album` per line, sorted
  by artist, then album.
- `playlists` lists every playlist the curator makes, also those
  never generated yet.
- `show` regenerates the playlist like `play` does, and lists its albums
  without playing them.
- `status`, `albums` and `show` print JSON with `--json`, one object per line
  for `status --follow`.

## What it records

dj publishes what it was asked to do (see [events](../events/README.md)):

| Event        | Details                                                   |
|--------------|-----------------------------------------------------------|
| `played`     | the playlist, shuffled or not, how many albums, the first |
| `queued`     | the album, `now` or `next`                                |
| `skipped`    | the album skipped, and the one after it (or none)         |
| `set volume` | from, to, and the change asked for (`+5`, `30`)           |

The result is `done` (`empty` for a playlist without albums), or what went
wrong as dj said it: `nothing is playing`, `no album matches 'Parklife'`.

Commands that only show something (`status`, `albums`, `show`, `cover`,
`playlists`, `volume` without a change) record nothing. Each event says who
asked (the user running dj, or who the Telegram bot passes on in `DJ_WHO`,
`DJ_WHO_NAME`, `DJ_VIA`) and whether it worked. When `play` or `show` runs the
curator, dj passes the same on to it (`CURATOR_WHO`, ...). When NATS can't be
reached, dj says so once on its error output and does the same as without it;
the event waits and goes out next time.

## Configuration

| Environment variable | Default                                  |
|----------------------|------------------------------------------|
| `MPD_HOST`           | `localhost` (`password@host` also works) |
| `MPD_PORT`           | `6600`                                   |
| `DJ_STATE`           | `~/.local/share/rotation-fm/dj`: where unsent events wait |
| `DJ_EVENTS`          | on; `off` records nothing                |
| `ROTATION_FM_MQTT`, ... | where NATS is: see [events](../events/README.md#configuration) |

`dj play` also needs what the curator needs (`PLAYLISTS_DIR`
pointing at MPD's `playlist_directory`, NATS running).
