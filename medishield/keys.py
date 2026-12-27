"""Local key provisioning. Key material never enters SQL or command arguments."""

import os
import re
import secrets
from pathlib import Path

KEY_FILE = Path(".secrets/patient-hmac.key")
KEY_VARIABLE = "MEDISHIELD_HMAC_KEY"


def load_key(path: Path = KEY_FILE, *, initialize: bool = False) -> bytes:
    value = os.environ.get(KEY_VARIABLE)
    if value is None:
        if initialize:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(secrets.token_hex(32).encode("ascii"))
        try:
            with path.open("rb") as stream:
                value = stream.read(67).decode("ascii").removesuffix("\n").removesuffix("\r")
        except (OSError, UnicodeError):
            raise ValueError("Local key unavailable.") from None
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise ValueError("Invalid key configuration.")
    return bytes.fromhex(value)

