"""Fail before deployment cleanup if configured SQLite files could be removed."""

from os.path import abspath
from pathlib import Path

from app.core.config import PROJECT_ROOT, Settings


def protected_by_deploy_cleanup(path: Path, deploy_root: Path) -> bool:
    root = Path(abspath(deploy_root))
    candidate = path.expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = Path(abspath(candidate))
    if not candidate.is_relative_to(root):
        return True
    return candidate.parent == root and '.sqlite3' in candidate.name


def main() -> None:
    settings = Settings()
    state = settings.state_db_path or settings.data_dir / 'state.sqlite3'
    backup = settings.state_backup_path or state.with_suffix('.backup.sqlite3')
    for path in (state, backup):
        if not protected_by_deploy_cleanup(path, PROJECT_ROOT):
            raise SystemExit(
                'Deploy interrompido: configure SQLite e backup fora da árvore publicada '
                'ou use arquivos *.sqlite3* diretamente na raiz protegida.'
            )


if __name__ == '__main__':
    main()
