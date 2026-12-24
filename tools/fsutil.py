"""File moves that hold on Windows."""
import os, time

WAITS = (0.05, 0.1, 0.2, 0.5, 1, 2, 4, 8)


def replace(tmp, dst):
    """os.replace(tmp, dst), waiting out a refusal. Windows refuses to rename over a file some process has open
    (PermissionError, "Access is denied"): another pass of the build reading the file just now, or an antivirus
    scanning the one just written. Both let go in a moment, so the rename is tried again for a while before it fails."""
    for wait in WAITS:
        try: return os.replace(tmp, dst)
        except PermissionError: time.sleep(wait)
    os.replace(tmp, dst)
