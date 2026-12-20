{ stdenv, fetchurl }:
let
  arch = if stdenv.hostPlatform.isAarch64 then "arm64" else "amd64";
in stdenv.mkDerivation rec {
  pname = "adguardhome-sync";
  version = "0.10.3";
  src = fetchurl {
    url = "https://github.com/bakito/adguardhome-sync/releases/download/v${version}/adguardhome-sync_${version}_linux_${arch}.tar.gz";
    hash = {
      amd64 = "sha256-0C9KpbrRBFnaKvA9p47yzL02tbkPmQzUtfzs0xA3x+c=";
      arm64 = "sha256-KPDjT/vW3znvzKRr3LmwEIXc7csIZ4XBq4LEJRP+w2M=";
    }.${arch};
  };
  sourceRoot = ".";
  installPhase = ''
    install -Dm755 adguardhome-sync $out/bin/adguardhome-sync
  '';
}
