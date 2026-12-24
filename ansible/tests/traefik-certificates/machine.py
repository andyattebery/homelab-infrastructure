"""machine.py <host> <names file> <Traefik's version>: the files of a machine that stands in for this host, as a tar on stdout. Every key and
certificate in it is made up.

- Traefik's compose file, as docker_compose_traefik writes it for this host, and the .env
- its acme.json: a certificate for each name in the names file, for each of PAGES, for a name without a page that isn't in the file, and one that a
  page shares with a name without a page. page-2's is due, so Traefik tries to renew it at every start. Beside it the old files from the names file
- a container with a router for each of PAGES, and the authority that signed the certificates, for the machine to trust
"""
import base64, datetime, io, json, pathlib, sys, tarfile
import jinja2, yaml
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

HOST, NAMES, VERSION = sys.argv[1:]
ANSIBLE, DOMAIN = pathlib.Path(__file__).parents[2], "example.test"
PAGES = ["page-1", "page-2", "shared"]
NOW, PEM = datetime.datetime.now(datetime.timezone.utc), serialization.Encoding.PEM
files = []


def add(path, content, mode=0o644, owner=0):
    files.append((path, content.encode(), mode, owner))


def certificate(names, issuer=None, issuer_key=None, days=80):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, names[0])])
    builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer.subject if issuer else subject).public_key(key.public_key())
               .serial_number(x509.random_serial_number()).not_valid_before(NOW - datetime.timedelta(days=1)).not_valid_after(NOW + datetime.timedelta(days=days))
               .add_extension(x509.BasicConstraints(ca=not issuer, path_length=None), critical=True)
               # What Python checks since 3.13, and Let's Encrypt's certificates have.
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
               .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key((issuer_key or key).public_key()), critical=False)
               .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=not issuer, crl_sign=not issuer, content_commitment=False, key_encipherment=False,
                                            data_encipherment=False, key_agreement=False, encipher_only=False, decipher_only=False), critical=True))
    if issuer:
        builder = builder.add_extension(x509.SubjectAlternativeName([x509.DNSName(name) for name in names]), critical=False)
    return builder.sign(issuer_key or key, hashes.SHA256()), key


def entry(*short):
    names = [f"{name}.{DOMAIN}" for name in short]
    made, key = certificate(names, authority, authority_key, 20 if short == ("page-2",) else 80)
    pem = key.private_bytes(PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())
    encoded = lambda content: base64.b64encode(content).decode()
    return {"domain": {"main": names[0]} | ({"sans": names[1:]} if names[1:] else {}),
            "certificate": encoded(made.public_bytes(PEM) + authority.public_bytes(PEM)), "key": encoded(pem), "Store": "default"}


play = yaml.safe_load(pathlib.Path(f"{ANSIBLE}/playbook-{HOST}.yaml").read_text())[0]
role = next(item["vars"] for item in play["roles"] if isinstance(item, dict) and item.get("role") == "docker_compose_traefik")
defaults = yaml.safe_load((ANSIBLE / "roles/docker_compose_traefik/defaults/main.yaml").read_text())
template = jinja2.Environment(trim_blocks=True, keep_trailing_newline=True).from_string(
    (ANSIBLE / "roles/docker_compose_traefik/templates/docker-compose-traefik.yaml.j2").read_text())
data = "/mnt/docker" if HOST == "nas-01" else "/mnt/data"
add("opt/docker-compose/docker-compose-traefik.yaml", template.render(defaults | role))
add("opt/docker-compose/.env", f"DOMAIN_NAME={DOMAIN}\nHOSTNAME={HOST}\nDOCKER_DATA_DIRECTORY={data}\nTRAEFIK_VERSION={VERSION}\nTRAEFIK_LOG_LEVEL=ERROR\n"
    f"CERTBOT_EMAIL=nobody@{DOMAIN}\nCLOUDFLARE_API_TOKEN=made-up\n", 0o600)

authority, authority_key = certificate(["Made up"])
add("usr/local/share/ca-certificates/made-up.crt", authority.public_bytes(PEM).decode())
given = yaml.safe_load(pathlib.Path(NAMES).read_text())
gone = given["gone"][HOST]
store = {"cloudflare": {
    "Account": {"Email": f"nobody@{DOMAIN}", "Registration": {"body": {"status": "valid"}, "uri": "https://acme-v02.api.letsencrypt.org/acme/acct/1?a&b"},
                "PrivateKey": base64.b64encode(b"made up").decode()},
    "Certificates": [entry(name) for name in [*gone, f"traefik.{HOST}", *PAGES[:2], "unlisted"]] + [entry(PAGES[2], "shared-gone")]}}
folder = f"{data[1:]}/traefik/letsencrypt"
add(f"{folder}/acme.json", json.dumps(store, indent=2), 0o600, 1000)
for name in given.get("old_files", {}).get(HOST, []):
    add(f"{folder}/{name}", "{}", 0o600)

labels = ["traefik.enable=true", "traefik.http.services.pages.loadbalancer.server.port=80"]
labels += [f"traefik.http.routers.{page}.rule=Host(`{page}.{DOMAIN}`)" for page in PAGES]
add("opt/pages.yaml", yaml.dump({
    "services": {"pages": {"image": f"traefik:{VERSION}", "container_name": "pages", "entrypoint": ["sleep", "infinity"], "networks": ["traefik"], "labels": labels}},
    "networks": {"traefik": {"name": "traefik", "external": True}}}))

with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
    folder_of_store = tarfile.TarInfo(folder)
    folder_of_store.type, folder_of_store.mode, folder_of_store.uid, folder_of_store.gid = tarfile.DIRTYPE, 0o755, 1000, 1000
    archive.addfile(folder_of_store)
    for path, content, mode, owner in files:
        info = tarfile.TarInfo(path)
        info.size, info.mode, info.uid, info.gid = len(content), mode, owner, owner
        archive.addfile(info, io.BytesIO(content))
