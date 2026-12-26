# home-manager module for Rotation FM. See README.md next to this file.
{packages}: {
  config,
  lib,
  pkgs,
  ...
}: let
  inherit (lib) mkEnableOption mkIf mkOption types;
  cfg = config.services.rotation-fm;
  mpd = config.services.mpd;
  pkgSet = packages.${pkgs.stdenv.hostPlatform.system};

  # Setting beets' plugins replaces its default list, which holds musicbrainz.
  beets = config.programs.beets.settings;
  beetsPlugins = lib.concatMap (p: lib.splitString " " p) (lib.toList (beets.plugins or ["musicbrainz"]));
  beetsHasMusicBrainz = lib.elem "musicbrainz" beetsPlugins || (beets.musicbrainz.enabled or false) == true;

  mpdHost =
    if cfg.mpd.host != null
    then cfg.mpd.host
    else if mpd.network.listenAddress == "any"
    then "localhost"
    else mpd.network.listenAddress;

  incoming = lib.concatMapStringsSep ":" (f: f.path + lib.optionalString f.move "=move") cfg.incoming;

  environment =
    {
      MPD_PORT = toString mpd.network.port;
      ROTATION_FM_MQTT = cfg.events.mqtt;
      ROTATION_FM_NATS = cfg.events.nats;
      PLAYLISTS_DIR = mpd.playlistDirectory;
      LIBRARIAN_STATE = "${config.xdg.dataHome}/rotation-fm/librarian";
      BEETSDIR = "${config.xdg.configHome}/beets";
    }
    // lib.optionalAttrs (cfg.incoming != []) {LIBRARIAN_INCOMING = incoming;}
    // lib.optionalAttrs (cfg.events.user != null) {ROTATION_FM_EVENTS_USER = cfg.events.user;}
    # The file's path, not the password: read at run time.
    // lib.optionalAttrs (cfg.events.passwordFile != null) {ROTATION_FM_EVENTS_PASSWORD_FILE = cfg.events.passwordFile;};

  # Runs a command with Rotation FM's configuration, including the MPD
  # password, which is read from its file at run time (never in the store).
  withConfig = name: program:
    pkgs.writeShellScriptBin name ''
      ${lib.concatStrings (lib.mapAttrsToList (k: v: "export ${k}=${lib.escapeShellArg v}\n") environment)}
      ${
        if cfg.mpd.passwordFile != null
        then ''export MPD_HOST="$(< ${lib.escapeShellArg cfg.mpd.passwordFile})@${mpdHost}"''
        else "export MPD_HOST=${lib.escapeShellArg mpdHost}"
      }
      exec ${program} "$@"
    '';

  commands = {
    dj = withConfig "dj" (lib.getExe pkgSet.dj);
    librarian = withConfig "librarian" (lib.getExe pkgSet.librarian);
    curator = withConfig "curator" (lib.getExe pkgSet.curator);
    events = withConfig "rotation-fm-events" (lib.getExe pkgSet.events);
    listening-tracker = withConfig "rotation-fm-listening-tracker" (lib.getExe pkgSet.listening-tracker);
    telegram-bot = withConfig "rotation-fm-telegram-bot" (lib.getExe pkgSet.telegram-bot);
  };

  service = description: command: extra:
    lib.recursiveUpdate {
      Unit.Description = description;
      Service = {
        ExecStart = lib.getExe command;
        Restart = "on-failure";
        RestartSec = 10;
      };
      Install.WantedBy = ["default.target"];
    }
    extra;
in {
  imports = [
    (lib.mkRemovedOptionModule ["services" "rotation-fm" "listeningHistory" "port"]
      "The listening history is gone: events are kept by NATS (see services.rotation-fm.events).")
    (lib.mkRemovedOptionModule ["services" "rotation-fm" "listeningHistory" "database"]
      "The listening history is gone: events are kept by NATS. Import the old database with rotation-fm-events import.")
  ];

  options.services.rotation-fm = {
    enable = mkEnableOption "Rotation FM, album playlists from your listening history";

    mpd = {
      host = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Where to reach MPD. Default: from `services.mpd.network.listenAddress` (`localhost` when it listens on `any`).";
      };
      passwordFile = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = lib.literalExpression ''config.sops.secrets."mpd-password".path'';
        description = "File holding MPD's password, if MPD has one. Read at run time.";
      };
    };

    events = {
      mqtt = mkOption {
        type = types.str;
        default = "mqtt://localhost:1883";
        description = "NATS's MQTT, where the components publish their events.";
      };
      nats = mkOption {
        type = types.str;
        default = "nats://localhost:4222";
        description = "NATS, where the events are read back.";
      };
      user = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = "rotation-fm";
        description = "NATS's user, if it asks for one.";
      };
      passwordFile = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = lib.literalExpression ''config.sops.secrets."rotation-fm/nats-password".path'';
        description = "File holding that user's password. Read at run time.";
      };
    };

    incoming = mkOption {
      type = types.listOf (types.submodule {
        options = {
          path = mkOption {
            type = types.str;
            description = "Folder new albums are copied into.";
          };
          move = mkOption {
            type = types.bool;
            default = false;
            description = "Move the files into the library instead of copying them.";
          };
        };
      });
      default = [];
      example = lib.literalExpression ''[ { path = "/home/me/Incoming"; move = true; } ]'';
      description = "Folders `librarian import` looks for new music in.";
    };

    telegramBot = {
      enable = mkEnableOption "the Telegram bot";
      tokenFile = mkOption {
        type = types.str;
        example = lib.literalExpression ''config.sops.secrets."rotation-fm/telegram-token".path'';
        description = "File holding the bot token from @BotFather. Read at run time.";
      };
      allowedUsers = mkOption {
        type = types.listOf types.int;
        default = [];
        description = "Telegram user ids of the bot's admins. Others can ask to be let in as guests.";
      };
      allowedUsersFile = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = lib.literalExpression ''config.sops.secrets."rotation-fm/telegram-users".path'';
        description = "File with more admins' user ids (separated by commas, spaces or lines), to keep them out of the configuration and the Nix store. Read at run time.";
      };
      volumeRange = mkOption {
        type = types.nullOr types.ints.positive;
        default = null;
        example = 42;
        description = "Range in dB of the sound card's volume control that MPD turns (its ALSA mixer): the player's volume levels are then spaced evenly in dB. `amixer -c <card> sget <control>` at 0% shows it.";
      };
    };
  };

  config = mkIf cfg.enable {
    assertions = [
      {
        assertion = mpd.enable;
        message = "services.rotation-fm needs services.mpd: Rotation FM reads MPD's configuration.";
      }
    ];
    warnings =
      lib.optional (!config.programs.beets.enable)
      "services.rotation-fm: programs.beets is not enabled; albums are read from and imported into beets."
      ++ lib.optional (
        config.programs.beets.enable
        && (config.programs.beets.settings.directory or null) != mpd.musicDirectory
      )
      "services.rotation-fm: programs.beets.settings.directory should be services.mpd.musicDirectory (${mpd.musicDirectory}), or tracks can't be matched."
      ++ lib.optional (config.programs.beets.enable && !beetsHasMusicBrainz)
      "services.rotation-fm: programs.beets.settings.plugins replaces beets' default plugins and lacks \"musicbrainz\": imports will find no matching releases. Add it: programs.beets.settings.plugins = [\"musicbrainz\"];";

    home.packages = [commands.dj commands.librarian commands.curator commands.events];

    # The librarian was called music-library: keep the albums waiting for a decision.
    home.activation.rotationFmLibrarianState = lib.hm.dag.entryAfter ["writeBoundary"] ''
      old="${config.xdg.dataHome}/rotation-fm/music-library"
      new="${config.xdg.dataHome}/rotation-fm/librarian"
      if [ -d "$old" ] && [ ! -e "$new" ]; then
        run mv "$old" "$new"
      fi
    '';

    systemd.user.services = {
      # NATS keeps only what's published while the stream exists: make it first.
      rotation-fm-events = {
        Unit.Description = "Rotation FM event stream";
        Unit.After = ["sops-nix.service"];
        Service = {
          Type = "oneshot";
          RemainAfterExit = true;
          # NATS may still be starting: the others start only once this is done.
          ExecStart = "${lib.getExe commands.events} setup --wait 120";
          TimeoutStartSec = 180;
          Restart = "on-failure"; # still no NATS: try again (the others start meanwhile)
          RestartSec = 30;
        };
        Install.WantedBy = ["default.target"];
      };
      rotation-fm-tracker = service "Rotation FM listening tracker" commands.listening-tracker {
        Unit = {
          After = ["mpd.service" "rotation-fm-events.service"];
          Wants = ["rotation-fm-events.service"];
        };
      };
      rotation-fm-telegram-bot = mkIf cfg.telegramBot.enable (
        service "Rotation FM Telegram bot" commands.telegram-bot {
          Unit.After = ["sops-nix.service" "rotation-fm-events.service"];
          Unit.Wants = ["rotation-fm-events.service"];
          Service.Environment =
            [
              "TELEGRAM_BOT_TOKEN_FILE=${cfg.telegramBot.tokenFile}"
              "TELEGRAM_ALLOWED_USERS=${lib.concatMapStringsSep "," toString cfg.telegramBot.allowedUsers}"
            ]
            ++ lib.optional (cfg.telegramBot.allowedUsersFile != null)
            "TELEGRAM_ALLOWED_USERS_FILE=${cfg.telegramBot.allowedUsersFile}"
            ++ lib.optional (cfg.telegramBot.volumeRange != null)
            "TELEGRAM_VOLUME_RANGE=${toString cfg.telegramBot.volumeRange}";
        }
      );
    };
  };
}
