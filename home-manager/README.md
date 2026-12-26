# home-manager module

Runs Rotation FM for your user: the listening tracker and (optionally) the
Telegram bot as user services, and the `dj`, `curator`, `librarian` and
`rotation-fm-events` commands. It reads MPD's and beets' configuration and makes no decisions about
them: you configure `services.mpd` and `programs.beets` yourself, and NATS,
which keeps the [events](../events/README.md), in your NixOS configuration
(see [NATS](#nats)).

## Use it

In your system flake:

```nix
inputs.rotation-fm = {
  url = "github:escodebar/rotation-fm";
  inputs.nixpkgs.follows = "nixpkgs";
};
```

Add `inputs.rotation-fm.homeManagerModules.default` to your home-manager
modules, then:

```nix
{config, ...}: {
  services.mpd = {
    enable = true;
    musicDirectory = "/home/me/Music";
    extraConfig = ''
      audio_output {
        type "alsa"
        name "Speakers"
        device "plughw:CARD=PCH,DEV=0" # CARD: the id in [brackets] in /proc/asound/cards
      }
    '';
  };

  programs.beets = {
    enable = true;
    settings.directory = "/home/me/Music"; # must be MPD's musicDirectory
    settings.plugins = ["musicbrainz" "fetchart"]; # releases, and their covers
    mpdIntegration.enableUpdate = true;   # MPD rescans after imports
  };

  sops.secrets."rotation-fm/telegram-token" = {};

  services.rotation-fm = {
    enable = true;
    incoming = [{ path = "/home/me/Incoming"; move = true; }];
    telegramBot = {
      enable = true;
      tokenFile = config.sops.secrets."rotation-fm/telegram-token".path;
      allowedUsers = [ 123456789 ];
    };
  };
}
```

Play straight to the sound card (ALSA, as above): unlike PipeWire or
PulseAudio, it doesn't need anyone to be logged in. Name the card's device:
when PipeWire's ALSA support is on (`services.pipewire.alsa.enable`), ALSA's
default device is PipeWire, not the card. While someone uses the same card
from a desktop session, MPD and the desktop compete for it. NixOS turns
PipeWire on for any graphical desktop (`services.xserver.enable`); on a box
nobody logs into, turn it off with `services.pipewire.enable = false;`.

MPD's volume control (its mixer) also defaults to ALSA's default device. Name
the card's mixer (`mixer_device "hw:CARD=…"` and `mixer_control`, see
`amixer -c <card> scontrols`), or use `mixer_type "software"`, or
`mixer_type "none"` if you only turn the amplifier's knob. To change the
volume from Telegram (`dj volume`), MPD needs one of the first two:
`"software"` works with any card; a card's own control (`"hardware"`) only
when the card has one.

## NATS

Every component publishes what happened as [events](../events/README.md) to
NATS, which keeps them on disk in one stream; the curator reads them back to
count plays and skips. NATS is a system service, shared like MPD could be, so
it's set up in your NixOS configuration, not by this module: with JetStream
(the stream) and MQTT (what the components publish with), reachable only from
the machine itself. The module makes the stream when it starts
(`rotation-fm-events` service).

Events hold names and Telegram ids, so give NATS a password that only
Rotation FM knows:

1. Choose a password and make its hash; NATS's configuration gets only the
   hash, which can sit in the Nix store:

   ```bash
   nix shell nixpkgs#natscli -c nats server passwd
   ```

2. Put the password itself in your sops file (`sops secrets/<host>.yaml`),
   quoted so YAML keeps it a string:

   ```yaml
   rotation-fm:
     nats-password: "the password"
   ```

3. In your NixOS configuration (here for the `music` user of
   [the next section](#run-it-on-a-box-nobody-logs-into)):

   ```nix
   {config, ...}: {
     services.nats = {
       enable = true;
       jetstream = true;          # the stream, in /var/lib/nats
       serverName = "rotation-fm";
       settings = {
         host = "127.0.0.1";      # only from this machine
         mqtt = { host = "127.0.0.1"; port = 1883; };
         authorization.users = [
           { user = "rotation-fm"; password = "$2a$11$…"; } # the hash from step 1
         ];
       };
     };

     sops.secrets."rotation-fm/nats-password".owner = "music";

     home-manager.users.music.services.rotation-fm.events = {
       user = "rotation-fm";
       passwordFile = config.sops.secrets."rotation-fm/nats-password".path;
     };
   }
   ```

   In a home-manager file of its own, NixOS's configuration is `osConfig`:
   `passwordFile = osConfig.sops.secrets."rotation-fm/nats-password".path;`.

4. Deploy (`nixos-rebuild switch`) and check that the events come in: play
   something and watch them arrive.

   ```bash
   nix shell nixpkgs#natscli -c nats --user rotation-fm --password "$(sudo cat /run/secrets/rotation-fm/nats-password)" sub 'rotation-fm.>'
   ```

   A wrong password shows as a warning in the services' logs (`could not
   record what happened`); nothing is lost meanwhile, the events wait in each
   component's state folder and go out once it's right.

Coming from before NATS, when each component kept its own database and the
listening history ran as a service? Import them once, so the playlists keep
what was played (see [events](../events/README.md#moving-from-the-databases)):

```bash
sudo -iu music rotation-fm-events import listening-tracker .local/share/rotation-fm/listening-history.db
```

and likewise `dj`, `telegram-bot`, `librarian` and `curator`, each from
`.local/share/rotation-fm/<name>/events.sqlite` (skip those that don't
exist). Importing again skips what's already there.

## Run it on a box nobody logs into

User services normally start when the user logs in. To start them at boot,
run Rotation FM as its own user with *linger*: systemd then starts that
user's services at boot, with no login.

Deploy that user's home-manager configuration from NixOS (home-manager's NixOS
module), so `nixos-rebuild switch` sets it up; nobody has to log in as the user
to run `home-manager switch`.

This needs home-manager's and sops-nix's NixOS modules in your system
(`home-manager.nixosModules.home-manager`, `sops-nix.nixosModules.sops`; once,
usually in the flake's `modules` list), and the flake's inputs passed to your
modules (`specialArgs = { inherit inputs; };`). Then, in your NixOS
configuration:

```nix
{config, inputs, ...}: {
  users.users.music = {
    isNormalUser = true;      # a home for MPD's database and beets
    linger = true;            # start its services at boot, without a login
    extraGroups = [ "audio" ]; # use the sound card without a session
    # No password and no SSH keys: nobody logs in as this user.
  };

  # Decrypted by NixOS at boot, before any user service starts.
  # (NATS and its password: see the section above.)
  sops.secrets."rotation-fm/telegram-token".owner = "music";
  sops.secrets."rotation-fm/telegram-users".owner = "music";

  home-manager.users.music = {
    imports = [ inputs.rotation-fm.homeManagerModules.default ];
    home.stateVersion = "25.11";
    # services.mpd and programs.beets as above, with /home/music/Music
    services.rotation-fm = {
      enable = true;
      incoming = [{ path = "/srv/incoming"; }];
      telegramBot = {
        enable = true;
        tokenFile = config.sops.secrets."rotation-fm/telegram-token".path;
        allowedUsersFile = config.sops.secrets."rotation-fm/telegram-users".path;
      };
    };
  };

  # A folder you copy new albums into from your own account.
  systemd.tmpfiles.rules = [ "d /srv/incoming 0755 me users -" ];
}
```

Here the secret is decrypted by sops-nix's NixOS module, not its home-manager
module: the latter would need a decryption key in the `music` user's home.

The incoming folder belongs to you, so the `music` user can read it but not
delete from it: keep it in copy mode (the default) and clean it up yourself
after an import. Use `move = true` only for a folder the `music` user owns.

Talk to it through the Telegram bot, or from your account:

```bash
sudo -iu music dj play top-10
```

Check on the services: NATS runs as a system service, the rest as the
`music` user's (reaching another user's services takes `sudo`):

```bash
systemctl status nats
```

```bash
sudo systemctl --user -M music@ status mpd 'rotation-fm-*'
```

`rotation-fm-events` shows `active (exited)` once it has made the stream; the
others run.

```bash
sudo journalctl _UID=$(id -u music) _SYSTEMD_USER_UNIT=rotation-fm-tracker.service
```

## Options

| Option                              | Default                                             |
|-------------------------------------|-----------------------------------------------------|
| `enable`                            | `false`                                             |
| `incoming`                          | `[]`: folders `librarian import` looks in, each `{ path; move ? false; }` |
| `mpd.host`                          | from `services.mpd.network.listenAddress`           |
| `mpd.passwordFile`                  | `null`: file with MPD's password, if it has one     |
| `events.mqtt`                       | `"mqtt://localhost:1883"`: NATS's MQTT, where events are published |
| `events.nats`                       | `"nats://localhost:4222"`: NATS, where they're read back |
| `events.user`                       | `null`: NATS's user, if it asks for one             |
| `events.passwordFile`               | `null`: file with that user's password (e.g. from sops-nix) |
| `telegramBot.enable`                | `false`                                             |
| `telegramBot.tokenFile`             | file with the token from @BotFather                 |
| `telegramBot.allowedUsers`          | `[]`: the admins' Telegram user ids; they let guests in |
| `telegramBot.allowedUsersFile`      | `null`: file with more admins (e.g. from sops-nix)   |
| `telegramBot.volumeRange`           | `null`: the range in dB of the card's control MPD turns, for the player's volume levels (see the [bot](../telegram-bot/README.md#the-player)) |

Services: `rotation-fm-events` (makes the stream, waiting up to 2 minutes
for NATS to answer, then exits), then, once it's done, `rotation-fm-tracker`
and `rotation-fm-telegram-bot`. They start after `sops-nix.service`, so the
token and password files exist when they're read.
