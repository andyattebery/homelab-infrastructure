#!/usr/bin/env python3
"""Stand-in for dkms, scoped to the one call the role's build makes: `dkms autoinstall -k <kernel>`.

$STUB_DKMS_DIR holds modules/, a scratch /lib/modules, and calls.log, where each call is appended.
$STUB_DKMS_MODULE is the driver. It answers as dkms 3.2.2 (Debian 13) does. For a kernel that has the
module already, it prints nothing. Otherwise it puts the module in that kernel's updates/dkms and prints
dkms's two summary lines.
"""

import os
import sys


def main(argv):
    if len(argv) != 4 or argv[1:3] != ["autoinstall", "-k"]:
        sys.exit("unexpected call: " + " ".join(argv[1:]))
    root, module, kernel = os.environ["STUB_DKMS_DIR"], os.environ["STUB_DKMS_MODULE"], argv[3]
    with open(os.path.join(root, "calls.log"), "a") as f:
        f.write(" ".join(argv[1:]) + "\n")
    dkms_dir = os.path.join(root, "modules", kernel, "updates", "dkms")
    ko = os.path.join(dkms_dir, module + ".ko")
    if os.path.exists(ko):
        return 0
    os.makedirs(dkms_dir, exist_ok=True)
    open(ko, "w").close()
    print(f"Autoinstall of module {module}/9.015.00 for kernel {kernel} (x86_64)")
    print()
    print(f"Autoinstall on {kernel} succeeded for module(s) {module}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
