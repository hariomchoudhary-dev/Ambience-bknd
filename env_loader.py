import os


def _strip_quotes(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def load_env_file(filepath: str, override: bool = False) -> bool:
    """
    Zero-dependency .env parser using Python standard library only.
    Loads KEY=VALUE pairs into os.environ.
    """
    if not os.path.isfile(filepath):
        return False

    with open(filepath, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            if "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            if not key:
                continue

            # Strip inline comments only for unquoted values
            val_stripped = value.strip()
            if val_stripped and val_stripped[0] not in ('"', "'") and " #" in val_stripped:
                val_stripped = val_stripped.split(" #", 1)[0].strip()

            clean_val = _strip_quotes(val_stripped)
            if override or key not in os.environ:
                os.environ[key] = clean_val
    return True


def init_env() -> None:
    """
    Loads environment variables from backend/.env and project-root .env (if present).
    """
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.abspath(os.path.join(backend_dir, ".."))

    load_env_file(os.path.join(backend_dir, ".env"), override=False)
    load_env_file(os.path.join(root_dir, ".env"), override=False)
    load_env_file(os.path.join(root_dir, "frontend", ".env"), override=False)


def get_env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


# Load automatically on module import
init_env()
