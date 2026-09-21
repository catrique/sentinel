import sys
from getpass import getpass
from pathlib import Path

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from app.core.security import hash_password


def main() -> None:
    password = getpass('Senha administrativa: ')
    confirmation = getpass('Confirme a senha: ')

    if not password:
        raise SystemExit('A senha não pode ficar vazia.')
    if password != confirmation:
        raise SystemExit('As senhas não coincidem.')

    print(hash_password(password))


if __name__ == '__main__':
    main()
