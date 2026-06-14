import fnmatch
import re
import shutil
import tarfile
from pathlib import Path, PurePosixPath

PACK_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}
MAX_ARCHIVE_MEMBERS = 10_000
MAX_ARCHIVE_BYTES = 1_000_000_000

DEFAULT_IGNORE_PATTERNS = [
    "**/.*",               # Ignore hidden directories/files (like .git, .venv, etc.)
    "**/node_modules/**",
    "**/__pycache__/**",
    "**/dist/**",
    "**/build/**",
    "*.env",
    "*.env.*",
    "*.key",
    "*.pem",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "id_rsa*",
    "id_ed25519*",
    "credentials.json",
    "service-account*.json",
    "secrets.*",
    "*.sqlite",
    "*.db",
    "*.log"
]

def should_ignore(path: Path) -> bool:
    """Returns True if the file path matches any default ignore pattern."""
    path_str = str(path.resolve())
    parts = Path(path_str).parts
    
    # Check if any parent folder or filename matches the ignore patterns
    for pattern in DEFAULT_IGNORE_PATTERNS:
        # Match against relative parts or whole path
        if fnmatch.fnmatch(path_str, pattern) or fnmatch.fnmatch(path.name, pattern):
            return True
            
        # Check components of the path (e.g. node_modules, .git)
        for part in parts:
            if fnmatch.fnmatch(part, pattern.replace("**/", "").replace("/**", "")):
                return True
                
    return False


def validate_pack_id(pack_id: str) -> str:
    """Validate an identifier before it is used as a directory name."""
    windows_stem = pack_id.split(".", 1)[0].upper()
    if (
        not PACK_ID_PATTERN.fullmatch(pack_id)
        or pack_id.endswith(".")
        or windows_stem in WINDOWS_RESERVED_NAMES
    ):
        raise ValueError(
            "pack_id must start with an ASCII letter or digit and contain only "
            "letters, digits, dots, underscores, or hyphens"
        )
    return pack_id


def managed_pack_path(root: Path, pack_id: str) -> Path:
    """Return a direct child path and reject pre-existing links or junctions."""
    validate_pack_id(pack_id)
    resolved_root = Path(root).resolve()
    resolved_root.mkdir(parents=True, exist_ok=True)
    candidate = resolved_root / pack_id
    if candidate.exists() and candidate.resolve() != candidate:
        raise ValueError(f"managed pack path must not be a link: {candidate}")
    return candidate


def extract_pack_archive(archive_path: Path, destination: Path) -> None:
    """Extract a gzip tar archive without links or path traversal."""
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)

    with tarfile.open(archive_path, mode="r:gz") as archive:
        members = archive.getmembers()
        if len(members) > MAX_ARCHIVE_MEMBERS:
            raise ValueError("archive contains too many members")

        total_size = sum(member.size for member in members if member.isfile())
        if total_size > MAX_ARCHIVE_BYTES:
            raise ValueError("archive is too large when extracted")

        for member in members:
            normalized_name = member.name.replace("\\", "/")
            member_path = PurePosixPath(normalized_name)
            if member_path == PurePosixPath(".") and member.isdir():
                continue
            if (
                member_path.is_absolute()
                or ".." in member_path.parts
                or not member_path.parts
                or ":" in member_path.parts[0]
                or member.issym()
                or member.islnk()
                or not (member.isdir() or member.isfile())
            ):
                raise ValueError(f"unsafe archive member: {member.name}")

            target = destination.joinpath(*member_path.parts).resolve()
            if target != destination and destination not in target.parents:
                raise ValueError(f"unsafe archive member: {member.name}")

            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise ValueError(f"unable to read archive member: {member.name}")
            with source, open(target, "wb") as output:
                shutil.copyfileobj(source, output)
