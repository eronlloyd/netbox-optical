"""Install the optical custom fields in a live NetBox and check them against ictdesigntools.

    NETBOX_URL=http://localhost:8000 NETBOX_TOKEN=... python tests/netbox_integration.py

Uploads ``netbox_optical_setup.py`` as a script module and runs its scripts through the REST
API (NetBox needs a running worker): create, update, remove and create again. It checks that
every field is there on the right objects, that every fiber type is a category ictdesigntools
knows, then cables
two devices, writes an ictdesigntools loss budget into the cable's fields through the REST API
and reads it back, and checks that NetBox refuses a loss outside the fields' limits.
Uses the standard library and ictdesigntools only. Exits 1 on any failure.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from ictdesigntools.optical.budget import LossInput, calculate_loss
from ictdesigntools.optical.media import fiber

URL = os.environ.get("NETBOX_URL", "http://localhost:8000").rstrip("/")
TOKEN = os.environ.get("NETBOX_TOKEN", "")
EXPECTED = {
    "fiber_type": {"dcim.cable"}, "attenuation_coeff": {"dcim.cable"},
    "power_loss": {"dcim.cable"}, "attenuator_loss": {"dcim.frontport", "dcim.rearport"},
    "insertion_loss": {"dcim.frontport", "dcim.rearport"},
    "return_loss": {"dcim.frontport", "dcim.rearport"},
    **{f: {"dcim.interface"} for f in ("max_tx_power", "min_tx_power", "rx_overload",
                                       "rx_sensitivity", "tx_wavelength", "rx_wavelength")},
}


def call(method, path, body=None, ok=True):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{URL}/api/{path}", data=data, method=method, headers={
        "Authorization": f"Token {TOKEN}", "Content-Type": "application/json",
        "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        if ok:
            raise SystemExit(f"{method} {path}: {e.code} {e.read()[:2000]!r}") from None
        return e.code, json.loads(e.read() or b"null")


def upload(path: Path) -> int:
    """Upload a script module; its id."""
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{path.name}\"\r\nContent-Type: text/x-python\r\n\r\n").encode()
    body += path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    headers = {"Authorization": f"Token {TOKEN}", "Accept": "application/json",
               "Content-Type": f"multipart/form-data; boundary={boundary}"}
    req = urllib.request.Request(f"{URL}/api/extras/scripts/upload/", data=body, method="POST",
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())["id"]
    except urllib.error.HTTPError as e:
        raise SystemExit(f"upload {path.name}: {e.code} {e.read()[:2000]!r}") from None


def run_script(module: int, name: str) -> str:
    """Run script class ``name`` of ``module`` through the API and wait for its job; the job's
    status."""
    _, scripts = call("GET", f"extras/scripts/?module_id={module}")
    script = next(s for s in scripts["results"] if s["name"] == name)
    _, job = call("POST", f"extras/scripts/{script['id']}/", {"data": {}, "commit": True})
    job_id = job["result"]["id"]
    for _ in range(120):
        _, job = call("GET", f"core/jobs/{job_id}/")
        if job["status"]["value"] in ("completed", "errored", "failed"):
            for line in job["data"]["log"] if job.get("data") else []:
                print(f"     {line.get('status', '')}: {line.get('message', '')}")
            return job["status"]["value"]
        time.sleep(1)
    return "timed out"


def main() -> int:
    failures = []

    def expect(cond, what):
        print(("ok   " if cond else "FAIL ") + what)
        if not cond:
            failures.append(what)

    _, status = call("GET", "status/")
    print(f"NetBox {status['netbox-version']}")

    module = upload(Path(__file__).parent.parent / "netbox_optical_setup.py")
    for name in ("CreateCustomFieldsScript", "UpdateCustomFieldsScript",
                 "RemoveCustomFieldsScript", "CreateCustomFieldsScript"):
        result = run_script(module, name)
        expect(result == "completed", f"{name}: {result}")

    _, fields = call("GET", "extras/custom-fields/?group_name=Optical%20Settings&limit=100")
    got = {f["name"]: set(f["object_types"]) for f in fields["results"]}
    expect(got == EXPECTED, f"{len(EXPECTED)} optical custom fields on their objects")

    _, sets = call("GET", "extras/custom-field-choice-sets/?name=Optical%20fiber%20types")
    if not sets["results"]:
        expect(False, "the fiber type choice set exists")
        return 1
    types = [c[0] for c in sets["results"][0]["extra_choices"]]
    unknown = []
    for t in types:
        try:
            fiber(t)
        except ValueError:
            unknown.append(t)
    expect(not unknown, f"{len(types)} fiber types are ictdesigntools categories {unknown or ''}")

    _, site = call("POST", "dcim/sites/", {"name": "Optical test", "slug": "optical-test"})
    _, maker = call("POST", "dcim/manufacturers/", {"name": "Optical test", "slug": "optical-test"})
    _, dtype = call("POST", "dcim/device-types/", {"manufacturer": maker["id"],
                                                    "model": "Optical test switch",
                                                    "slug": "optical-test-switch"})
    _, role = call("POST", "dcim/device-roles/", {"name": "Optical test", "slug": "optical-test"})
    ends = []
    for name in ("A", "B"):
        _, dev = call("POST", "dcim/devices/", {
            "name": f"optical-{name}", "device_type": dtype["id"], "role": role["id"],
            "site": site["id"]})
        _, iface = call("POST", "dcim/interfaces/", {
            "device": dev["id"], "name": "eth1", "type": "10gbase-x-sfpp",
            "custom_fields": {"tx_wavelength": 1310, "rx_wavelength": 1310}})
        ends.append(iface["id"])

    link = calculate_loss(LossInput(1310, 10.0, fiber="ITU-T G.652.D",
                                    connector_count=2, splice_count=4))
    _, cable = call("POST", "dcim/cables/", {
        "a_terminations": [{"object_type": "dcim.interface", "object_id": ends[0]}],
        "b_terminations": [{"object_type": "dcim.interface", "object_id": ends[1]}],
        "type": "smf", "length": 10, "length_unit": "km",
        "custom_fields": {"fiber_type": "G.652.D",
                          "attenuation_coeff": link.attenuation_db_per_km,
                          "power_loss": -round(link.total_db, 2)}})
    _, back = call("GET", f"dcim/cables/{cable['id']}/")
    cf = back["custom_fields"]
    expect(cf["fiber_type"]["value"] == "G.652.D", "fiber type reads back")
    expect(float(cf["attenuation_coeff"]) == link.attenuation_db_per_km,
           f"attenuation {link.attenuation_db_per_km} dB/km reads back")
    expect(float(cf["power_loss"]) == -round(link.total_db, 2),
           f"loss budget {-round(link.total_db, 2)} dB reads back")
    _, iface = call("GET", f"dcim/interfaces/{ends[0]}/")
    expect(float(iface["custom_fields"]["tx_wavelength"]) == 1310, "wavelength reads back")

    code, _ = call("PATCH", f"dcim/cables/{cable['id']}/",
                   {"custom_fields": {"power_loss": -70}}, ok=False)
    expect(code == 400, "a loss below -60 dB is refused")
    code, _ = call("PATCH", f"dcim/cables/{cable['id']}/",
                   {"custom_fields": {"fiber_type": "G.652"}}, ok=False)
    expect(code == 400, "a fiber type outside the choice set is refused")

    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
