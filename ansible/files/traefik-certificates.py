#!/usr/bin/env python3
"""Shows which certificates this host's Traefik holds, and with --remove takes some out. playbook-traefik-remove-certificates.yaml runs it, as root:

    traefik-certificates.py <folder of acme.json> <address of Traefik's dashboard> [--remove] <name> ...

acme.json holds the private key of every page. So this prints names and numbers, never a line of it, and makes no file that others can read.
"""
import fcntl
import http.client
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time

FOLDER, DASHBOARD, *ARGUMENTS = sys.argv[1:]
REMOVE, LISTED = "--remove" in ARGUMENTS, set(ARGUMENTS) - {"--remove"}
STORE, OLD, NEW = (os.path.join(FOLDER, name) for name in ("acme.json", "acme.json.old", "acme.json.new"))
BROWSER = ssl.create_default_context()


def docker(*command):
    done = subprocess.run(["docker", *command, "traefik"], capture_output=True, text=True)
    if done.returncode:
        raise OSError(f"docker {command[0]} traefik: {done.stderr.strip()}")


def stop():
    # Traefik gives requests that are still running 10 seconds. That is also when Docker would kill it, so Docker gets more patience.
    docker("stop", "-t", "30")


def visit(page):
    """A browser's connection to this page, on this host. Fails unless Traefik shows a certificate that is valid for it."""
    try:
        return BROWSER.wrap_socket(socket.create_connection(("127.0.0.1", 443), 5), server_hostname=page)
    except OSError as error:
        raise OSError(f"{page}: {error}") from None


def ask(path):
    connection = http.client.HTTPSConnection(DASHBOARD)
    connection.sock = visit(DASHBOARD)
    connection.request("GET", f"/api/{path}?per_page=500")
    answer = connection.getresponse()
    if answer.status != 200:
        raise OSError(f"{DASHBOARD} answers {answer.status}")
    return json.load(answer)


def traefik():
    """The certificates that Traefik has loaded, each as the names in it, and the pages it serves."""
    loaded = {tuple(sorted(certificate["sans"])) for certificate in ask("certificates")}
    return loaded, {page for router in ask("http/routers") for page in re.findall(r"Host\(`([^`]+)`\)", router["rule"])}


def trouble(certificates, pages, seconds=0):
    """What is still wrong after this many seconds, or None if Traefik has loaded just these certificates and every page has a valid one."""
    end = time.monotonic() + seconds
    while True:
        try:
            for page in pages:
                visit(page).close()
            loaded, served = traefik()
            if loaded == certificates and served >= pages:
                return None
            found = f"missing in Traefik, or too many: {listing((loaded ^ certificates) | {(page,) for page in pages - served})}"
        except (OSError, ValueError, http.client.HTTPException) as error:
            found = str(error)
        if time.monotonic() > end:
            return found
        time.sleep(0.5)


def read(path):
    with open(path) as file:
        return json.load(file)


def certificates_in(store):
    return [certificate for resolver in store.values() for certificate in resolver["Certificates"] or []]


def names(certificate):
    return tuple(sorted([certificate["domain"]["main"], *certificate["domain"].get("sans", [])]))


def write_without(going):
    """Makes NEW: OLD without these certificates, with the same owner and mode. Reads it back and compares it with OLD."""
    store = read(OLD)
    for resolver in store.values():
        if resolver["Certificates"]:
            resolver["Certificates"] = [certificate for certificate in resolver["Certificates"] if names(certificate) not in going]
    with open(NEW, "w") as file:
        json.dump(store, file, indent=2)
        file.flush()
        os.fsync(file.fileno())
    owner = os.stat(OLD)
    os.chown(NEW, owner.st_uid, owner.st_gid)
    os.chmod(NEW, owner.st_mode & 0o777)

    old, new = read(OLD), read(NEW)
    before, after = certificates_in(old), certificates_in(new)
    for resolver in [*old.values(), *new.values()]:
        del resolver["Certificates"]
    if old != new or [c for c in before if c in after] != after or {names(c) for c in before if c not in after} != going:
        raise ValueError("the new file isn't the old one without them")


def start():
    docker("start")


def restore():
    if os.path.exists(OLD):
        os.replace(OLD, STORE)
    clean_up()


def clean_up():
    for path in (OLD, NEW):
        if os.path.exists(path):
            os.remove(path)


def put_back():
    """Everything as it was, however far it had got. Returns what is wrong after that, or None."""
    failed = []
    for step in (stop, restore, start):  # each one, whatever became of the one before: a Traefik that stays off is the worst that can happen
        try:
            step()
        except OSError as error:
            failed.append(str(error))
    wrong = trouble(held, pages, 30)
    return "; ".join([wrong, *failed]) if wrong else None


def listing(certificates):
    return ", ".join(sorted("+".join(certificate) for certificate in certificates))


os.umask(0o077)
if REMOVE:
    # Held until this ends. A run whose connection broke goes on by itself, so it may still be at work.
    folder = os.open(FOLDER, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Nothing was changed. Another run is still at work on this host.")

held = {names(certificate) for certificate in certificates_in(read(STORE))}
try:
    loaded, pages = traefik()
except (OSError, ValueError, http.client.HTTPException) as error:
    sys.exit(f"Nothing was changed. Something is wrong already: {error}")
going = {certificate for certificate in held if LISTED.issuperset(certificate)}
staying = held - going
unused = {certificate for certificate in staying if not pages.intersection(certificate)}
absent = LISTED - {name for certificate in held for name in certificate}
beside = sorted(set(os.listdir(FOLDER)) - {"acme.json"})
print(f"{len(held)} certificates, {len(pages)} pages. On the list and here: {len(going)}")
for title, certificates in (("To take out", going), ("On the list but not here", {(name,) for name in absent}), ("Without a page and not on the list", unused)):
    if certificates:
        print(f"{title}: {listing(certificates)}")
if beside:
    print(f"Also in the folder: {', '.join(map(repr, beside))}")

shared = {certificate for certificate in staying if LISTED.intersection(certificate)}
if LISTED & pages:
    sys.exit(f"Nothing was changed. These still have a page: {', '.join(sorted(LISTED & pages))}")
if shared:
    sys.exit(f"Nothing was changed. These share a certificate with a name that isn't on the list: {listing(shared)}")
if held != loaded:
    sys.exit(f"Nothing was changed. Traefik has loaded other certificates than the file holds: {listing(held ^ loaded)}")
if not REMOVE:
    sys.exit()
wrong = trouble(held, pages)
if wrong:
    sys.exit(f"Nothing was changed. Something is wrong already: {wrong}")

clean_up()  # what a run left behind that the host's power cut short: all is well without it
if not going:
    sys.exit()
began = time.monotonic()
try:
    stop()
    os.link(STORE, OLD)  # not a copy: the old file itself, which nothing writes to from here on
    write_without(going)
    os.replace(NEW, STORE)
    start()
    wrong = trouble(staying, pages, 30)
    if wrong:
        raise OSError(wrong)
except Exception as error:
    wrong = put_back()
    sys.exit(f"It didn't work: {error}\n" + (f"Putting it back didn't work either: {wrong}" if wrong else "Everything was put back. Every page has a valid certificate, as before."))
clean_up()
print(f"{len(going)} taken out, {len(staying)} stay. All {len(pages)} pages have a valid certificate again after {time.monotonic() - began:.0f} s.")
