{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    sops-nix = {
      url = "github:Mic92/sops-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    dsm = {
      url = "github:andyattebery/dashboard-services-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # The `release` branch, not main: NIM's CI fast-forwards it only to a release tag whose
    # tests passed, and NIM's package build no longer runs the tests itself. So `nix flake
    # update` picks up releases and nothing else.
    nim = {
      url = "github:andyattebery/network-inventory-manager/release";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    needledrop = {
      url = "github:andyattebery/needledrop";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # Currently imported by no host. pi-rack used its raspberry-pi-4 module until that was
    # replaced by nixos-raspberrypi (see nix/docs/raspberry-pi.md), and the x86 hosts are
    # Proxmox VMs with no hardware quirks to patch. Kept because it is the obvious source
    # for the next piece of bare metal; drop it if that never arrives.
    nixos-hardware = {
      url = "github:NixOS/nixos-hardware";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    deploy-rs = {
      url = "github:serokell/deploy-rs";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # Deliberately NO inputs.nixpkgs.follows, unlike every other input above.
    # Its kernel and firmware come from its own locked nixpkgs via
    # nixos-raspberrypi.packages.<system>; making it follow ours produces different
    # derivations, rebuilds the vendor kernel from source, and misses
    # nixos-raspberrypi.cachix.org entirely. Do not "tidy" this.
    # See nix/docs/raspberry-pi.md.
    nixos-raspberrypi.url = "github:nvmd/nixos-raspberrypi/main";
  };

  outputs = { self, nixpkgs, nixpkgs-unstable, sops-nix, dsm, nim, needledrop, nixos-hardware, deploy-rs, nixos-raspberrypi, ... }:
  let
    inherit (nixpkgs) lib;
    vars = import ./secrets/vars.nix;

    # nixpkgs with the deploy-rs overlay applied, but forcing deploy-rs's binary
    # to come from nixpkgs (served from the binary cache) instead of being built
    # from source. Keeps the flake's `lib` for activation. Per deploy-rs README.
    deployPkgs = let
      mk = system: let pkgs = import nixpkgs { inherit system; };
      in import nixpkgs {
        inherit system;
        overlays = [
          deploy-rs.overlays.default
          (final: prev: {
            deploy-rs = { inherit (pkgs) deploy-rs; lib = prev.deploy-rs.lib; };
          })
        ];
      };
    in {
      x86_64-linux = mk "x86_64-linux";
      aarch64-linux = mk "aarch64-linux";
      aarch64-darwin = mk "aarch64-darwin";
    };

    # Everything every host gets. base.nix pulls in sops-nix and node_exporter itself;
    # capability modules (tailscale, nut, docker-host, dsm-provider), hardware modules
    # (rpi4, proxmox-guest) and stack bundles (network.nix) are opted into by the host
    # file. Adding a host means adding a directory under hosts/ -- nothing here changes.
    mkHost = hostname: lib.nixosSystem {
      specialArgs = {
        inherit sops-nix nixpkgs-unstable vars;
        # The account that logs in to this host, from its own 1Password item (secrets/vars.nix.tpl).
        username = vars.hostUsernames.${hostname};
        # Consumed by host files that import input-derived modules:
        # nixos-raspberrypi's board modules read nixos-raspberrypi.packages.<system>
        # directly, and dsm/nim/needledrop expose nixosModules the hosts import by hand.
        # Unused module args are lazy, so passing all of them to every host costs nothing.
        inherit nixos-raspberrypi dsm nim needledrop;
      };
      modules = [
        ./modules/base.nix
        ./hosts/${hostname}
      ];
    };

    # hosts/ has one directory per host. hosts/proxmox-vm-hardware.nix is a file, so
    # filtering readDir on "directory" drops it without naming it.
    hostDirs = lib.filterAttrs (_: type: type == "directory") (builtins.readDir ./hosts);

    # proxmox-template is the one host not built by mkHost: it is a bare bootstrap image
    # with root SSH and deliberately no base.nix, no sops and no login user, so it must
    # not receive the foundation. Excluding it here also keeps it out of deploy.nodes --
    # it is never a deploy target. install-proxmox-template.sh:55 installs it by this exact
    # attribute name, so do not rename it.
    managedHosts = builtins.removeAttrs hostDirs [ "proxmox-template" ];

    # A Pi host's own configuration as a flashable disk image (FIRMWARE + NIXOS_SD, the labels
    # modules/rpi4.nix mounts), built by scripts/build-image.sh from
    # packages.aarch64-linux.<host>-image. It is not the deploy target: sd-image adds
    # expand-on-boot and a /boot/firmware automount, and the first deploy-host.sh replaces it.
    # ZFS is forced off because sd-image imports profiles/base.nix, which enables it, and the
    # kernel's zfs module (nixos-raspberrypi's nixpkgs) and our zfs userland differ -- an
    # eval-time assertion. extraModules reach the image's generation only, never a deployed one.
    mkPiImage = hostname: extraModules:
      (self.nixosConfigurations.${hostname}.extendModules {
        modules = [
          nixos-raspberrypi.nixosModules.sd-image
          { boot.supportedFilesystems.zfs = lib.mkForce false; }
        ] ++ extraModules;
      }).config.system.build.sdImage;
  in {
    nixosConfigurations = (builtins.mapAttrs (hostname: _: mkHost hostname) managedHosts) // {
      proxmox-template = lib.nixosSystem {
        modules = [
          { nixpkgs.hostPlatform = "x86_64-linux"; }
          ./hosts/proxmox-template
        ];
      };
    };

    # One node per managed host, all identical in shape. The target architecture is read
    # back out of the host's own evaluated config rather than restated here; nothing under
    # nixosConfigurations reads deploy, so there is no cycle. mapAttrs is lazy per
    # attribute and deploy-rs narrows `nodes` to the one being deployed before serialising,
    # so `deploy .#some-host` never forces the others.
    deploy.nodes = builtins.mapAttrs (hostname: _: {
      hostname = "${hostname}.${vars.domainName}";
      sshUser = vars.hostUsernames.${hostname};
      remoteBuild = true;
      profiles.system = {
        user = "root";
        path = deployPkgs.${self.nixosConfigurations.${hostname}.config.nixpkgs.hostPlatform.system}
          .deploy-rs.lib.activate.nixos self.nixosConfigurations.${hostname};
      };
    }) managedHosts;

    packages.x86_64-linux.deploy-rs = deployPkgs.x86_64-linux.deploy-rs.deploy-rs;
    packages.aarch64-linux.deploy-rs = deployPkgs.aarch64-linux.deploy-rs.deploy-rs;
    packages.aarch64-darwin.deploy-rs = deployPkgs.aarch64-darwin.deploy-rs.deploy-rs;

    # Written to the CM4's eMMC via rpiboot.
    packages.aarch64-linux.pi-rack-image = mkPiImage "pi-rack" [ ];
    # Written to a microSD card. image-wifi.nix gives the image's own generation the Wi-Fi
    # password, which sops cannot supply before the host's age key is installed.
    packages.aarch64-linux.pi-turntable-image =
      mkPiImage "pi-turntable" [ ./hosts/pi-turntable/image-wifi.nix ];
    # Written to a SATA drive through a USB adapter; booted with no SD card in the slot.
    packages.aarch64-linux.pi-meshtastic-image = mkPiImage "pi-meshtastic" [ ];

    # checks = builtins.mapAttrs (system: deployLib: deployLib.deployChecks self.deploy) deploy-rs.lib;
  };
}
