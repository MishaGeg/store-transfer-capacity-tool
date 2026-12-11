import base64
import hashlib
import re
from pathlib import Path

SHEETJS = "vendor/xlsx-0.20.3.mini.min.js"


def test_vendored_sheetjs_is_served(client):
    response = client.get(f"/static/{SHEETJS}")

    assert response.status_code == 200
    assert response.data.startswith(b"/*! xlsx.js")
    response.close()


def test_sheetjs_integrity_hash_matches_the_file():
    template = Path("templates/transfers.html").read_text(encoding="utf-8")
    match = re.search(re.escape(SHEETJS) + r"""[^>]*integrity="(sha384-[^"]+)\"""", template)
    assert match, "SheetJS script tag has no integrity hash"

    digest = hashlib.sha384(Path("static", SHEETJS).read_bytes()).digest()
    assert match.group(1) == "sha384-" + base64.b64encode(digest).decode()
