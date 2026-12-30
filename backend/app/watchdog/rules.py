"""
What Watchdog never reads. Decided by name alone, so an excluded file is never opened.

Secrets, identity papers and signatures, operating system files, data folders and databases,
and anything a tool can regenerate. Change these deliberately: tests/test_watchdog_rules.py covers them.
"""
import fnmatch
import re
from pathlib import Path

# Regeneratable: dependencies, builds, caches.
REGENERATABLE_FOLDERS = frozenset(
    "node_modules bower_components jspm_packages vendor pods venv env virtualenv site-packages "
    "dist-packages __pycache__ build dist out target obj coverage htmlcov deriveddata cmakefiles "
    "snap miniconda3 anaconda3 cache caches tmp temp logs trash sdk curseforge".split()
)
REGENERATABLE_FILES = (
    "*.lock", "package-lock.json", "pnpm-lock.yaml", "*.min.js", "*.min.css", "*.map", "*.bundle.js",
    "*.pyc", "*.class", "*.o", "*.so", "*.dll", "*.exe", "*.bin", "*.log", "*.tmp", "*.bak", "*.swp",
    "*.tsbuildinfo",
)

SECURE_FOLDERS = frozenset("secrets secret credentials certs certificates keys keystore vault passwords".split())
SECURE_FILES = (
    "*.env", "*.env.*", "env", "*.pem", "*.key", "*.p12", "*.pfx", "*.ppk", "*.gpg", "*.pgp", "*.asc",
    "*.kdbx", "*.keystore", "*.jks", "*.crt", "*.cer", "*.der", "*.p7b", "*.p7s", "*.sig", "*.ovpn",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", "*credential*", "*secret*", "*password*",
    "*passwd*", "*client_secret*", "*service-account*", "*service_account*", "token*.json",
    "*.tfvars", "*.tfstate*", "kubeconfig",
)

# Identity papers and signatures. Matched as whole words in the name.
IDENTITY_WORDS = frozenset(
    "signature signatures sign signed signs esign aadhaar aadhar adhaar pan pancard passport "
    "kyc voter licence license id ids idcard identity".split()
)

# Data: datasets and databases, not documents.
DATA_FOLDERS = frozenset(
    "data datasets dataset database databases db pgdata mysql postgres mongodb dumps backups".split()
)
DATA_FILES = (
    "*.sql", "*.sqlite", "*.sqlite3", "*.db", "*.mdb", "*.accdb", "*.dump", "*.dmp", "*.parquet",
    "*.feather", "*.h5", "*.hdf5", "*.npy", "*.npz", "*.pkl", "*.pickle", "*.ndjson", "*.jsonl",
)

# Pay, money and health papers: private, so treated like identity papers.
PRIVATE_WORDS = frozenset(
    "salary salaries payslip payslips payroll ctc form16 itr tax taxes invoice invoices receipt receipts "
    "bill bills bankstatement insurance "
    "health medical medicine medicines doctor doctors dr hospital clinic prescription prescriptions "
    "diagnosis pathology radiology xray mri sonography vaccine vaccination discharge".split()
)

# Words inside a document that give away a badly named one. One strong sign, or two weaker ones.
_STRONG = re.compile(
    r"\b(?:pay ?slip|salary slip|tax invoice|invoice (?:no|number)|gstin|net (?:pay|salary)|basic salary|"
    r"prescription|patient (?:name|id)|discharge summary|lab(?:oratory)? report)\b", re.I)
_WEAK = re.compile(
    r"\b(?:invoice|amount due|subtotal|gst|cgst|sgst|salary|earnings|deductions|provident fund|"
    r"diagnosis|patient|doctor|dr\.|hospital|clinic|dosage|tablets?|blood|haemoglobin|hemoglobin)(?!\w)", re.I)


def private_content(text: str) -> bool:
    """For documents, not code: does this read like a pay, billing or medical paper?"""
    return bool(_STRONG.search(text)) or len({m.lower() for m in _WEAK.findall(text)}) >= 2


def is_code(name: str) -> bool:
    return Path(name.lower()).suffix in _CODE_SUFFIXES


# Operating system places.
OS_FOLDERS = frozenset("windows programdata appdata library system32 $recycle.bin lost+found".split()) | {
    "program files", "program files (x86)", "system volume information",
}
OS_FILES = ("thumbs.db", "desktop.ini", "*.sys", "pagefile.*", "swapfile.*", "*.desktop")
SYSTEM_ROOTS = tuple(Path(p) for p in (
    "/bin /boot /dev /etc /lib /lib64 /opt /proc /root /run /sbin /snap /srv /sys /usr /var /System /Library".split()
))

# The only things Watchdog picks up: documents, notes, web pages, code and Docker files.
_DOCUMENTS = frozenset(".pdf .docx .odt .rtf .txt .md .markdown .rst .html .htm".split())
# Code may say "sign" or "id" in its name without being anyone's papers.
_CODE_SUFFIXES = frozenset(
    ".py .js .jsx .ts .tsx .java .c .h .cpp .cc .cxx .c++ .hpp .hh .cs .kt .swift .go .rs .rb "
    ".php .sh .sol .css .scss".split()
)
_DOCKER_FILES = ("dockerfile", "dockerfile.*", "*.dockerfile", "docker-compose*.yml", "docker-compose*.yaml",
                 "compose.yml", "compose.yaml", "compose.*.yml", "compose.*.yaml")


def wanted_file(name: str) -> bool:
    lower = name.lower()
    return Path(lower).suffix in _DOCUMENTS | _CODE_SUFFIXES or any(
        fnmatch.fnmatch(lower, p) for p in _DOCKER_FILES
    )


def _identity(name: str, is_file: bool) -> bool:
    path = Path(name.lower())
    if is_file and path.suffix in _CODE_SUFFIXES:
        return False
    stem = path.stem if is_file else path.name
    words = set(re.split(r"[^a-z0-9]+", stem))
    words |= {w.rstrip("0123456789") for w in words}  # invoice2024, salary03
    if "bank" in words and words & {"statement", "statements"}:
        return True
    return not (IDENTITY_WORDS | PRIVATE_WORDS).isdisjoint(words)


def system_path(path: Path) -> bool:
    return path == Path("/") or any(path == root or path.is_relative_to(root) for root in SYSTEM_ROOTS)


def excluded_folder(name: str, path: Path | None = None) -> bool:
    lower = name.lower()
    if lower.startswith(".") or lower in REGENERATABLE_FOLDERS | SECURE_FOLDERS | OS_FOLDERS | DATA_FOLDERS:
        return True
    if _identity(lower, is_file=False):
        return True
    # Downloaded toolkits (google-cloud-sdk, android-sdk) and Go's module cache.
    if lower.endswith(("-sdk", "_sdk")) or (lower == "pkg" and path is not None and path.parent.name == "go"):
        return True
    # Folders that declare themselves regeneratable, whatever they are called.
    return bool(path) and any((path / marker).exists() for marker in ("pyvenv.cfg", "CACHEDIR.TAG"))


def excluded_file(name: str) -> bool:
    lower = name.lower()
    patterns = REGENERATABLE_FILES + SECURE_FILES + OS_FILES + DATA_FILES
    return (
        lower.startswith((".", "~$"))
        or any(fnmatch.fnmatch(lower, p) for p in patterns)
        or _identity(lower, is_file=True)
    )


def excluded_below(path: Path, folders: list[Path]) -> bool:
    """For a path stored earlier: would the rules leave it out today?"""
    for folder in folders:
        root = folder.expanduser().resolve()
        if path.is_relative_to(root):
            parts = path.relative_to(root).parts
            return excluded_file(parts[-1]) or any(excluded_folder(p, root.joinpath(*parts[:i + 1])) for i, p in enumerate(parts[:-1]))
    return excluded_file(path.name)
