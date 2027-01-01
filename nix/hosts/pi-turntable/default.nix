{ config, lib, pkgs, vars, nixos-raspberrypi, needledrop, ... }:
{
  imports = [
    # hardware -- a Raspberry Pi 4 Model B (Rev 1.1, 4 GB), root on a microSD card. The same
    # block as hosts/pi-rack; see the comments there and nix/docs/raspberry-pi.md.
    nixos-raspberrypi.lib.inject-overlays
    nixos-raspberrypi.nixosModules.trusted-nix-caches
    nixos-raspberrypi.nixosModules.raspberry-pi-4.base
    ../../modules/rpi4.nix
    # capabilities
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

  # --- needledrop: captures the turntable for Music Assistant, identifies the record, scrobbles it,
  # and feeds the Tuneshine ---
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
        # The USB interface, named rather than numbered: NixOS registers the vc4 HDMI cards early, so
        # the index Ubuntu gave it (hw:1,0) can point elsewhere here. needledrop is its only reader,
        # so it captures from the card directly, in the card's own S16_LE stereo at 48 kHz.
        alsa_device = "hw:CARD=CODEC,DEV=0";
        sample_rate = 48000;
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
}
