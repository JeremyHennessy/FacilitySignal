"""One same-file retry for the hosted fiscal verification read on HTTP 503."""
from time import sleep
from urllib.error import HTTPError

HOST = "https://jeremyhennessy.github.io/FacilitySignal/"
FILES = {"web/cms-hospital-fy2024/property-periods.json",
         "web/cms-hospital-fiscal-detail/statement.json"}


def read_fiscal(read, base, entry):
    path, pin, size = entry["path"], entry["sha256"], entry["bytes"]
    try:
        return read(base, path, pin, size)
    except HTTPError as error:
        if (error.code != 503 or base != HOST or path not in FILES
                or error.geturl() != base + path):
            raise
        error.close()
    print(f"Hosted fiscal read returned HTTP 503 for {path}. Retrying once.", flush=True)
    sleep(1)
    return read(base, path, pin, size)
