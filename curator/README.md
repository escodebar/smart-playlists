# Curator

The curator decides what's worth hearing. `curator [<name>]` builds the
playlists from what the [listening tracker](../listening-tracker/README.md)
recorded and saves them in
`$PLAYLISTS_DIR` as `.m3u` files (one per playlist, absolute paths), where
every client can play them. Running it again replaces
them with fresh results.

## Definitions

- An album counts as played, if it was listened to from start to end.
- An album counts as skipped, if while playing it, I chose to play a different album
- Most played is based on full plays
- A track counts as heard, if it was played to its end. Starting a track and
  skipping it after a few seconds doesn't count.
- A quarter is a quarter of a calendar year: January to March, April to June,
  July to September, October to December. Each year has its own four.

## Generated Playlists

Flavor of the Month
: Contains the 5 most played albums from the past month

Flavor of the Season
: Contains the 15 most played albums from the past 3 months

Flavor of the Year
: Contains the 50 most played albums from the past year

Top 10
: Contains the 10 most played albums

Top 50
: Contains the 50 most played albums

Top 250
: Contains the 250 most played albums

Unplayed
: Contains the albums of which not a single track was heard, by artist and title

Second Chance
: Contains the albums played exactly once, more than a month ago, the longest
waiting first: one listen isn't a verdict

Discarded
: Contains the albums skipped at least twice and never played, most skipped first

Forgotten
: Contains the albums played at least 3 times, but not in the past year, most played first

Keepers
: Contains the albums played in at least 3 different quarters, the ones played
in the most quarters first. Unlike the top lists, a few weeks of playing an
album a lot don't make it a keeper: it has to last.

## Running it

```bash
curator            # all playlists
curator top-10 -v  # one playlist, listing its albums
curator --shuffle  # albums in random order
curator --list     # the names of the playlists, one per line
```

Without `--shuffle`, albums are in the playlist's own order: most played
first, unless its definition above says otherwise. With `--shuffle`, the
albums are shuffled as a whole: tracks stay in album order. Each run shuffles
anew.

Albums come from the [music library](../librarian/README.md) (beets),
plays and skips from the listening tracker's [events](../events/README.md),
replayed from NATS. When NATS can't be reached, the curator stops with an error
instead of writing playlists that count nothing.

Point `PLAYLISTS_DIR` at MPD's `playlist_directory` and the playlists show up
in every MPD client.

## What it records

The curator publishes (see [events](../events/README.md)) one
`generated` event for each playlist it makes, with whether it was shuffled
and its albums in order, each with its rank, artist, title and MusicBrainz
album id. Over time, that's every album's chart history: when it entered the
Top 10, how long it stayed a Flavor of the Month, when it became a Keeper.
`--list` records nothing. dj passes on who asked for the playlist
(`CURATOR_WHO`, `CURATOR_WHO_NAME`, `CURATOR_VIA`, from its own).

## Configuration

| Environment variable    | Default                          |
|-------------------------|----------------------------------|
| `PLAYLISTS_DIR`         | `~/.local/share/mpd/playlists`   |
| `ROTATION_FM_NATS`, ... | see [events](../events/README.md) |
| `BEETSDIR`              | beets' own default (`~/.config/beets`) |
| `CURATOR_STATE`         | `~/.local/share/rotation-fm/curator`: where unsent events wait |
| `CURATOR_EVENTS`        | on; `off` records nothing        |
