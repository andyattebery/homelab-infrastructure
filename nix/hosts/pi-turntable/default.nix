{ config, lib, pkgs, vars, nixos-raspberrypi, dsm, needledrop, ... }:
let
  # One value each for the whole audio path. OwnTone and needledrop both read these, so the capture
  # rate cannot drift between them.
  rate = 48000;
  # The USB interface, named rather than numbered: NixOS registers the vc4 HDMI cards early, so the
  # index Ubuntu gave it (hw:1,0) can point elsewhere here. needledrop is its only reader, so it
  # captures from the card directly, in the card's own S16_LE stereo at 48 kHz.
  pcm = "hw:CARD=CODEC,DEV=0";
  # OwnTone's library holds only the turntable's named pipes. This is the container's path, so the
  # database carried over from it still points at the right file.
  media = "/srv/media";
  owntoneHost = "owntone.${vars.domainName}";
in {
  imports = [
    # hardware -- a Raspberry Pi 4 Model B (Rev 1.1, 4 GB), root on a microSD card. The same
    # block as hosts/pi-rack; see the comments there and nix/docs/raspberry-pi.md.
    nixos-raspberrypi.lib.inject-overlays
    nixos-raspberrypi.nixosModules.trusted-nix-caches
    nixos-raspberrypi.nixosModules.raspberry-pi-4.base
    ../../modules/rpi4.nix
    # capabilities
    ../../modules/owntone.nix
    dsm.nixosModules.dsm-provider
    needledrop.nixosModules.default
  ];

  nixpkgs.hostPlatform = "aarch64-linux";
  networking.hostName = "pi-turntable";
  system.stateVersion = "26.05";

  # Generational bootloader, as on pi-rack: each generation keeps its own kernel, initrd and
  # DTBs, so a rollback across a kernel change still boots.
  boot.loader.raspberry-pi.bootloader = "kernel";

  # Keep temp files off the SD card; the host has 4 GB.
  boot.tmp.useTmpfs = true;

  # --- Wi-Fi, the only network this host has ---
  # The hardened wpa_supplicant unit runs as user wpa_supplicant and bind-mounts this file
  # read-only, so a root-owned secret would be unreadable to it. The first-boot image swaps the
  # file for a plaintext one because it has no age key yet: see image-wifi.nix.
  sops.secrets."pi-turntable-wifi".owner = "wpa_supplicant";
  networking.wireless = {
    enable = true;
    secretsFile = config.sops.secrets."pi-turntable-wifi".path;
    networks.${vars.pi-turntable.wifiSsid}.pskRaw = "ext:wifi_psk";
  };

  # BCM43455 firmware 7.45.265, not the 7.45.286 that nixos-raspberrypi's v6_18_65 bundle pairs with
  # this kernel (raspberrypiWirelessFirmware_20261123). On 7.45.286 joins fail with
  # `ASSOC-REJECT bssid=00:00:00:00:00:00 status_code=16`, sometimes without recovering, and Wi-Fi is
  # this host's only network: raspberrypi/linux#7806. Raspberry Pi reverted the firmware
  # (RPi-Distro/firmware-nonfree#71), and nixos-raspberrypi's develop branch followed (19350acc,
  # raspberrypiWirelessFirmware_20261209). Drop this once the locked nixos-raspberrypi's default
  # bundle carries that release.
  nixpkgs.overlays = lib.mkAfter [
    (final: prev: { raspberrypiWirelessFirmware = prev.raspberrypiWirelessFirmware_20260321; })
  ];

  # OwnTone plays the named pipes it finds in its library. needledrop writes the turntable into
  # Turntable while a record plays, and its track info into Turntable.metadata.
  systemd.tmpfiles.rules = [
    "d ${media} 0755 root root -"
    "p ${media}/Turntable 0666 root root -"
    "p ${media}/Turntable.metadata 0666 root root -"
  ];

  services.owntone = {
    enable = true;
    libraryDirectories = [ media ];
    pipeSampleRate = rate;
    # The container's value (its Dockerfile rewrites the default "lan"), kept for parity.
    trustedNetworks = [ "any" ];
  };

  # --- needledrop: captures the turntable for OwnTone and Music Assistant, identifies the record,
  # scrobbles it, and feeds the Tuneshine ---
  # owntone_audio replaces the owntone-alsa-pipe service and its sox silence filter: it opens the
  # pipe 0.1 s after sound starts and closes it after 5 s of silence (audio.silence_hold_seconds).
  # sendspin makes the turntable a live input in Music Assistant; openFirewall lets it be found.
  # mp3_stream serves it as an Icecast-style MP3 stream with track titles, at
  # http://<this host>:8000/turntable.mp3; openFirewall opens its port too.
  # The module reads these through LoadCredential, so they stay root-owned.
  sops.secrets."needledrop-lastfm-api-key" = { };
  sops.secrets."needledrop-lastfm-api-secret" = { };
  sops.secrets."needledrop-lastfm-username" = { };
  sops.secrets."needledrop-lastfm-password-hash" = { };

  services.needledrop = {
    enable = true;
    openFirewall = true;
    secretFiles = {
      LASTFM_API_KEY = config.sops.secrets."needledrop-lastfm-api-key".path;
      LASTFM_API_SECRET = config.sops.secrets."needledrop-lastfm-api-secret".path;
      LASTFM_USERNAME = config.sops.secrets."needledrop-lastfm-username".path;
      LASTFM_PASSWORD_HASH = config.sops.secrets."needledrop-lastfm-password-hash".path;
    };
    settings = {
      audio = {
        alsa_device = pcm;
        sample_rate = rate;
      };
      outputs = {
        lastfm = {
          enabled = true;
          api_key = "$LASTFM_API_KEY";
          api_secret = "$LASTFM_API_SECRET";
          username = "$LASTFM_USERNAME";
          password_hash = "$LASTFM_PASSWORD_HASH";
          scrobble_threshold_seconds = 30;
        };
        owntone_audio = {
          enabled = true;
          audio_fifo = "${media}/Turntable";
        };
        owntone_metadata = {
          enabled = true;
          metadata_fifo = "${media}/Turntable.metadata";
        };
        sendspin.enabled = true;
        mp3_stream.enabled = true;
        tuneshine = {
          enabled = true;
          host = "tuneshine.${vars.domainName}";
        };
        log.enabled = true;
      };
    };
  };

  # --- HTTPS for OwnTone's web interface: network.nix's pattern, for one name ---
  sops.secrets."cloudflare-api-token" = { };
  security.acme = {
    acceptTerms = true;
    defaults.email = vars.acmeEmail;
    certs.${owntoneHost} = {
      dnsProvider = "cloudflare";
      credentialFiles."CLOUDFLARE_DNS_API_TOKEN_FILE" = config.sops.secrets."cloudflare-api-token".path;
      group = "nginx";
      reloadServices = [ "nginx.service" ];
    };
  };

  services.nginx = {
    enable = true;
    recommendedProxySettings = true;
    recommendedTlsSettings = true;
    recommendedOptimisation = true;
    recommendedGzipSettings = true;

    virtualHosts = {
      "_" = {
        default = true;
        rejectSSL = true;
      };
      ${owntoneHost} = {
        forceSSL = true;
        useACMEHost = owntoneHost;
        locations."/".proxyPass = "http://127.0.0.1:3689";
        # The web interface's live updates: OwnTone serves its websocket here (websocket_port = 0,
        # modules/owntone.nix). It sends no pings, so this timeout is what ends an idle one; the
        # 60 s default would reconnect it, and the page would reload all its state, every minute.
        locations."= /ws" = {
          proxyPass = "http://127.0.0.1:3689";
          proxyWebsockets = true;
          extraConfig = "proxy_read_timeout 1h;";
        };
      };
    };
  };

  # The dashboard entry, which NIM also turns into the owntone.<domain_name> DNS rewrite. Under
  # Docker, DSM read it from the container's traefik labels.
  services.dsm-provider = {
    enable = true;
    apiUrl = "https://dashboard-services-manager.${vars.domainName}";
    services = [
      {
        name = "owntone";
        url = "https://${owntoneHost}";
        hostname = config.networking.hostName;
      }
    ];
  };
}
