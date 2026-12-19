services-user-password-hash: {{ op://Home Lab/NixOS Template/nixos/password hash }}
tailscale-auth-key: {{ op://Home Lab/Tailscale - Tokens/auth keys/ansible artis3n.tailscale.machine }}
beszel-agent-env: |
  KEY={{ op://Home Lab/Beszel/config/key }}
  TOKEN={{ op://Home Lab/Beszel/config/universal token }}

cloudflare-api-token: {{ op://Home Lab/Cloudflare API Token - Ansible Vault DNS Edit/credential }}

# adguardhome-sync
adguardhome-sync-origin-username: {{ op://Home Lab/adguardhome/username }}
adguardhome-sync-origin-password: {{ op://Home Lab/adguardhome/password }}
adguardhome-sync-replica-02-username: {{ op://Home Lab/adguardhome-02/username }}
adguardhome-sync-replica-02-password: {{ op://Home Lab/adguardhome-02/password }}
adguardhome-sync-replica-03-username: {{ op://Home Lab/adguardhome-03/username }}
adguardhome-sync-replica-03-password: {{ op://Home Lab/adguardhome-03/password }}

# network-inventory-manager
nim-adguardhome-password: {{ op://Home Lab/adguardhome/password }}
nim-unifi-password: {{ op://Home Lab/UniFi/users/network-inventory-manager password }}
nim-github-token: {{ op://Home Lab/Github - Tokens/PAT/network-inventory-manager }}
nim-op-service-account-token: {{ op://Home Lab/lnzrja773b2mol4qksvzhtgopq/credential }}
diun-pushover-token: {{ op://Home Lab/Pushover - API/tokens/diun }}
pushover-user-key: {{ op://Home Lab/Pushover - API/add more/user key }}

# nut
nut-admin-password: {{ op://Home Lab/pi-rack/nut/admin password }}
nut-monitor-primary-password: {{ op://Home Lab/pi-rack/nut/upsmon password }}
nut-homeassistant-password: {{ op://Home Lab/pi-rack/nut/homeassistant password }}
nut-client-nas-host-01-password: {{ op://Home Lab/pi-rack/nut/nas-host-01 password }}
nut-client-vm-host-01-password: {{ op://Home Lab/pi-rack/nut/vm-host-01 password }}
nut-client-vm-host-02-password: {{ op://Home Lab/pi-rack/nut/vm-host-02 password }}
nut-client-backup-01-password: {{ op://Home Lab/pi-rack/nut/backup-01 password }}
nut-pushover-token: {{ op://Home Lab/Pushover - API/tokens/nut }}

# needledrop (pi-turntable)
needledrop-lastfm-api-key: {{ op://Home Lab/Last.fm - API/api/key }}
needledrop-lastfm-api-secret: {{ op://Home Lab/Last.fm - API/api/shared secret }}
needledrop-lastfm-username: {{ op://Home Lab/Last.fm - API/username }}
needledrop-lastfm-password-hash: {{ op://Home Lab/Last.fm - API/add more/password md5 }}

# pi-turntable Wi-Fi: wpa_supplicant's secretsFile, one name=value line per secret. A block
# scalar, so YAML never parses the password. Referenced by ID: the name form contains the SSID.
pi-turntable-wifi: |
  wifi_psk={{ op://Home Lab/omega.2 - Wi-Fi/network/password }}

# MeshMonitor (pi-meshtastic): its EnvironmentFile. A block scalar, so YAML never parses the value.
meshmonitor-env: |
  SESSION_SECRET={{ op://Home Lab/meshmonitor/config/session secret }}
