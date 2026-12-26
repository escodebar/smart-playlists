# Music Daemon

The music server is [MPD](https://www.musicpd.org/). It plays the music
library, and offers the generated playlists to every client.

- **Library:** MPD indexes the music directory, which the
  [librarian](../librarian/README.md) keeps; MPD only reads it. Albums are
  identified by their tags (MusicBrainz album id, else album artist + album).
- **Playback:** every client (`mpc`, ncmpcpp, phone apps, [dj](../dj/README.md),
  the [Telegram bot](../telegram-bot/README.md)) only remote-controls MPD, so
  the [listening tracker](../listening-tracker/README.md), following MPD,
  records everything, whichever client is used.
- **Playlists:** the [curator](../curator/README.md)
  writes `.m3u` files into MPD's `playlist_directory`, so they appear in every
  client.

## Setup

[`mpd.conf`](mpd.conf) is an example configuration; adjust the paths and the
audio output. The other components reach MPD through `MPD_HOST` and
`MPD_PORT`, like `mpc` does. To change the volume from dj or the bot, MPD
needs a mixer in its output (`mixer_type "software"`, or the sound card's own
control): see the [home-manager module](../home-manager/README.md) for ALSA.

Its `music_directory` is the [music library](../librarian/README.md)'s
directory, and its `playlist_directory` is where the curator writes
(`PLAYLISTS_DIR`).
