"""Structural screening only. Never executes G-code or extracts archive members."""
import re
import zipfile
import zlib


def plate_payload(path, plate):
    """Match the one-based Studio plate identifier to its exact G-code member."""
    if not re.fullmatch(r'[1-9][0-9]*', str(plate)):
        return False
    target = f'Metadata/plate_{plate}.gcode'
    try:
        with zipfile.ZipFile(path) as archive:
            members = [entry for entry in archive.infolist() if entry.filename == target]
            if len(members) != 1 or not 0 < members[0].file_size <= 1024**3:
                return False
            with archive.open(members[0]) as stream:
                motion = False
                while line := stream.readline(65537):
                    if len(line) > 65536 or b'\x00' in line:
                        return False
                    code = line.partition(b';')[0].strip().upper()
                    if re.match(rb'G0?[0123]\s', code) and re.search(rb'[XY][-+.0-9]', code) and re.search(rb'E[-+.0-9]', code):
                        motion = True
                return motion
    except (OSError, EOFError, RuntimeError, zipfile.BadZipFile, zlib.error):
        return False
