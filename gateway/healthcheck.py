"""Saudável só com o proxy respondendo e as chaves já criadas."""

import sys
import urllib.request
from pathlib import Path

if not Path("/tmp/keys-ready").exists():
    sys.exit(1)
urllib.request.urlopen("http://127.0.0.1:4000/health/liveliness", timeout=3).close()
