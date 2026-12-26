# Rotation FM

Back in 2013ish I used to have a setup to identify and filter Albums I liked.
Using iTunes' smart playlists feature I created a series of playlists which
would list newly added albums, or the most played albums, discarded albums etc.
This repository aims to reproduce some of that functionality.

## The playlists

Everything here exists to make these playlists of albums, from what was
actually listened to. They show up in every MPD client.

| Playlist             | Albums                                                  | For                         |
|----------------------|---------------------------------------------------------|-----------------------------|
| Flavor of the Month  | the 5 most played of the past month                     | what I'm into right now     |
| Flavor of the Season | the 15 most played of the past 3 months                 | what I'm into right now     |
| Flavor of the Year   | the 50 most played of the past year                     | what I'm into right now     |
| Top 10, 50 and 250   | the most played ever                                    | my all-time favourites      |
| Unplayed             | not a single track heard yet                            | giving new music a chance   |
| Second Chance        | played once, more than a month ago                      | a second listen before judging |
| Discarded            | skipped at least twice, never heard to the end          | what to remove              |
| Forgotten            | played at least 3 times, but not in the past year       | rediscovering old favourites |
| Keepers              | played in at least 3 different quarters of the year     | what to buy on vinyl        |

The [curator](curator/README.md) makes them; its README has the exact
definitions (what counts as played, skipped, a quarter).

## Motivation

People often ask me: But why not spotify?

There are a couple of reasons:

Albums as unit of music
: Many artists put a lot of effort into creating an album. I want to consume
the art by listening to it as it was meant. Listening to single songs does not
feel as immersive as listening to whole albums. While you can tune these
clients to play full albums, the recommendations work only on single songs.

A different way to experience music
: I believe that taste is seasonal. While you might enjoy something right now,
it might get boring in a couple of weeks, but interesting again in a year. With
streaming platforms it is really hard to get to this data and generate
playlists based on that data.

Ownership of music
: If for some reason one of my albums is not available on one of the streaming
platforms, I will be missing something. With this set of playlists I can
determine which music is really valuable to me and use it as a filter to later
buy it on vinyl.

## How it works

```
 dj, telegram-bot ──── play ────▶ MPD ◀──── follows ──── listening-tracker
 or any MPD client                 ▲  ▲                         │
                                   │  └─ playlists ─┐           │ what was played
 librarian ── imports ──▶ library ─┘                │           ▼
                (music + beets) ──── albums ──▶ curator ◀──── NATS (one stream of events)
                                                                ▲
                          dj, the bot, the librarian and the curator publish what they did
```

- **MPD** plays the music; any client can control it.
- The **listening tracker** follows MPD and publishes what was played, track
  by track.
- Every component publishes what happened as [events](events/README.md) to
  **NATS**, which keeps them all in one stream.
- The **curator** reads the albums from the library and what was played from
  the stream, and writes the playlists where MPD finds them.
- The **librarian** brings new music into the library.

Any MPD client can play the music (`mpc`, ncmpcpp, a phone app): what's played
is recorded at MPD, not in the client, and the playlists show up in every
client as MPD playlists. [dj](dj/README.md) plays them album by album from the
command line, the [Telegram bot](telegram-bot/README.md) from your phone.

### Components

| Folder                                     | What it is                                       |
|--------------------------------------------|--------------------------------------------------|
| [music-daemon](music-daemon/README.md)     | MPD, the music server, and how it's set up       |
| [listening-tracker](listening-tracker/README.md) | follows MPD, publishes what was played      |
| [events](events/README.md)                 | publishing to NATS and reading the stream back   |
| [curator](curator/README.md)               | makes the playlists, and defines them            |
| [librarian](librarian/README.md)           | imports new music and keeps the library sound    |
| [dj](dj/README.md)                         | plays the playlists album by album, from the terminal |
| [telegram-bot](telegram-bot/README.md)     | the same from your phone, for you and your guests |
| [home-manager](home-manager/README.md)     | runs it all on NixOS, including how to set up NATS |
| [features](features/README.md)             | how the whole system behaves, as scenarios       |

### Configuration

| Environment variable  | Default                                    |
|-----------------------|--------------------------------------------|
| `MPD_HOST`            | `localhost` (`password@host` also works)   |
| `MPD_PORT`            | `6600`                                     |
| `PLAYLISTS_DIR`       | `~/.local/share/mpd/playlists`             |
| `ROTATION_FM_MQTT`    | `mqtt://localhost:1883`: where events are published |
| `ROTATION_FM_NATS`    | `nats://localhost:4222`: where they're read back (a user and password: see [events](events/README.md#configuration)) |
| `BEETSDIR`            | `~/.config/beets`                          |
| `LIBRARIAN_INCOMING`  | none: folders new music is copied into     |

Each component's README lists its own.

### Installing it

On NixOS with home-manager, use the [home-manager module](home-manager/README.md):
it runs everything as services that start at boot. Each component is also a
Nix package (`nix build .#dj`, ...).

### Running it

In the dev shell (`nix develop` or `direnv allow`), with MPD running and
beets configured (see [librarian](librarian/README.md)), start NATS with
JetStream and MQTT, from a configuration file such as `nats.conf`:

```
server_name: rotation-fm
jetstream { store_dir: "/home/me/.local/share/rotation-fm/nats" }  # absolute: NATS doesn't expand ~
mqtt { listen: "localhost:1883" }
```

```bash
nats-server -c nats.conf   # keep running
rotation-fm-events setup   # once: the stream that keeps the events
listening-tracker          # keep running
dj play top-10             # regenerate a playlist and play it
dj skip                    # next album
dj queue "Some Album"      # play an album after the current one
librarian import           # "look, I brought you this": import new music
```

See [dj](dj/README.md) and the [librarian](librarian/README.md); `curator` regenerates playlists
without playing them. To do the same from your phone, run the
[Telegram bot](telegram-bot/README.md).

## License

Rotation FM is free software under the GNU General Public License, version 3
or (at your option) any later version: see [`LICENSE`](LICENSE). Use it, build
it on your own hardware, change it and share it; if you distribute it, changed
or not, its source goes with it under the same license.
