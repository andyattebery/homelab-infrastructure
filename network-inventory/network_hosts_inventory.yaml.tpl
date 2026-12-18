homelab_domain: {{ op://Home Lab/Home Lab/domains/internal }}

homelab_hosts:

  # Home Lab Bare Metal
  backup-01:
    ip: 192.168.1.249
    mac: {{ op://Home Lab/backup-01/hardware/mac address }}
    skip_dhcp: true
  management.backup-01:
    ip: 192.168.1.248
    mac: {{ op://Home Lab/backup-01/hardware/management mac address }}
    skip_dhcp: true
  nas-host-01:
    ip: 192.168.1.231
    mac: {{ op://Home Lab/nas-host-01/hardware/mac address }}
    skip_dhcp: true
  bmc.nas-host-01:
    ip: 192.168.1.230
  ipmi.nas-host-01:
    ip: 192.168.1.230
    mac: {{ op://Home Lab/nas-host-01/hardware/ipmi mac address }}
  mac-mini-01:
    ip: 192.168.1.201
    mac: {{ op://Home Lab/mac-mini-01/hardware/mac address }}
  pi-rack:
    ip: 192.168.1.226
    mac: {{ op://Home Lab/pi-rack/hardware/mac address }}
  vm-host-01:
    ip: 192.168.1.241
    mac: {{ op://Home Lab/vm-host-01/hardware/mac address }}
    skip_dhcp: true
  vm-host-02:
    ip: 192.168.1.242
    mac: {{ op://Home Lab/vm-host-02/hardware/mac address }}
    skip_dhcp: true

  # Workstations
  eta:
    ip: 192.168.1.207
    mac: {{ op://Home Lab/eta/hardware/mac address }}
  wsl-01:
    ip: 192.168.1.207

  # VMs
  docker-01:
    ip: 192.168.1.238
    mac: {{ op://Home Lab/docker-01/hardware/mac address }}
  nas-01:
    ip: 192.168.1.232
    mac: {{ op://Home Lab/nas-01/hardware/mac address }}
  network-01:
    ip: 192.168.1.224
    mac: {{ op://Home Lab/network-01/hardware/mac address }}
  network-03:
    ip: 192.168.1.228
    mac: {{ op://Home Lab/network-03/hardware/mac address }}
  media-01:
    ip: 192.168.1.233
    mac: {{ op://Home Lab/media-01/hardware/mac address }}
  vdesktop-01:
    ip: 192.168.1.237
    mac: {{ op://Home Lab/vdesktop-01/hardware/mac address }}
  claude-01:
    ip: 192.168.1.239
    mac: {{ op://Home Lab/claude-01/hardware/mac address }}

  # Single Purpose
  pi-camera:
    ip: 192.168.1.191
    mac: {{ op://Home Lab/pi-camera/hardware/mac address }}
  pi-meshtastic:
    ip: 192.168.1.193
    mac: {{ op://Home Lab/pi-meshtastic/hardware/mac address }}
  pi-turntable:
    ip: 192.168.1.192
    mac: {{ op://Home Lab/pi-turntable/hardware/mac address }}

  # Infrastructure
  pikvm:
    ip: 192.168.1.227
    mac: {{ op://Home Lab/pikvm/hardware/mac address }}
  pikvm-hid:
    ip: 192.168.1.196
    mac: {{ op://Home Lab/pikvm-hid/hardware/mac address }}
  pdu-rack-network:
    ip: 192.168.1.194
    mac: {{ op://Home Lab/pdu-rack-network/hardware/mac address }}
  ups-rack:
    ip: 192.168.1.197
    mac: {{ op://Home Lab/ups-rack/hardware/mac address }}

  # Appliances
  tuneshine:
    ip: 192.168.1.120

  # Smart Home
  homeassistant:
    ip: 192.168.1.225
    mac: {{ op://Home Lab/Home Assistant/hardware/mac address }}
  tubeszb:
    ip: 192.168.1.198
    mac: {{ op://Home Lab/tubeszb/hardware/mac address }}

  # Network
  unifi:
    ip: 192.168.1.1

  # Turing Pi
  turingpi:
    ip: 192.168.1.215
    mac: {{ op://Home Lab/turingpi/hardware/mac address }}
  turingpi-rk1-01:
    ip: 192.168.1.216
    mac: {{ op://Home Lab/turingpi-rk1-01/hardware/mac address }}
  turingpi-rk1-02:
    ip: 192.168.1.217
    mac: {{ op://Home Lab/turingpi-rk1-02/hardware/mac address }}
  turingpi-cm4-01:
    ip: 192.168.1.218
    mac: {{ op://Home Lab/turingpi-cm4-01/hardware/mac address }}
  turingpi-jetson-01:
    ip: 192.168.1.219
    mac: {{ op://Home Lab/turingpi-jetson-01/hardware/mac address }}

  # Pi Cluster (Talos, Super6C)
  pi-cluster-01:
    ip: 192.168.1.181
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-01 }}
  pi-cluster-02:
    ip: 192.168.1.182
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-02 }}
  pi-cluster-03:
    ip: 192.168.1.183
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-03 }}
  pi-cluster-04:
    ip: 192.168.1.184
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-04 }}
  pi-cluster-05:
    ip: 192.168.1.185
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-05 }}
  pi-cluster-06:
    ip: 192.168.1.186
    mac: {{ op://Home Lab/pi-cluster/mac address/pi-cluster-06 }}
  # the Kubernetes API VIP, held by one of pi-cluster-01..03 (talos/patches/controlplane.yaml)
  pi-cluster-k8s:
    ip: 192.168.1.187
  # the cluster's Gateway (Istio), from MetalLB (talos/ingress/metallb-pool.yaml)
  pi-cluster-ingress:
    ip: 192.168.1.188

  # Gaming
  htpc-01:
    ip: 192.168.1.180
    mac: {{ op://Home Lab/bazzite/hardware/mac address }}
  rg35xxsp:
    ip: 192.168.1.171
  rg35xxh:
    ip: 192.168.1.172
  miyooa30:
    ip: 192.168.1.173
  trimui-brick:
    ip: 192.168.1.174
  trimuibrick:
    ip: 192.168.1.174
  retroid-pocket-5:
    ip: 192.168.1.175
  rgcubexx:
    ip: 192.168.1.176

# Services (that work like ones returned by dashboard-services-manager)
services:
  # dashboard-services-manager advertises one router per container, and calibre's is pinned to
  # the desktop UI, so the content server needs a static entry.
  calibre-server:
    hostname: nas-01
  comfyui.htpc-01:
    hostname: htpc-01
  llama-swap.htpc-01:
    hostname: htpc-01
  dashboard-services-manager:
    hostname: docker-01
  dashy:
    hostname: docker-01
  ges-hub:
    hostname: nas-01
  home:
    hostname: docker-01
  homepage:
    hostname: docker-01
  influxdb:
    hostname: docker-01
  loki:
    hostname: docker-01
  # silo's console under its name from before the rename. dashboard-services-manager advertises
  # one router per container, and silo's is pinned to silo.<domain_name>.
  minio:
    hostname: nas-01
  netbootxyz-assets:
    hostname: nas-01
  obico-ml:
    hostname: media-01
  ollama:
    hostname: media-01
  plex:
    hostname: media-01
  s3:
    hostname: nas-01
  network-inventory-manager:
    hostname: network-01
  # every name under picluster, for the cluster's Gateway; quoted: a bare * starts a YAML alias
  "*.picluster":
    hostname: pi-cluster-ingress
  # aliases
  bazzite:
    hostname: htpc-01
  network-02:
    hostname: pi-rack
  ups-monitor-rack:
    hostname: pi-rack
