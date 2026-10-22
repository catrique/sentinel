"""Initialize one local Sentinel installation without root or an apps.yml."""

import os
import secrets
import sys
from getpass import getpass
from pathlib import Path

root = Path(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from app.core.security import hash_password


def main() -> None:
    target = root / '.env'
    if target.exists():
        raise SystemExit('.env já existe; configuração preservada.')
    password = getpass('Senha administrativa: ')
    if not password or password != getpass('Confirme a senha: '):
        raise SystemExit('Senha vazia ou confirmação diferente.')
    template = (root / '.env.example').read_text(encoding='utf-8')
    template = template.replace('SENTINEL_PASSWORD_HASH=\n',
                                f'SENTINEL_PASSWORD_HASH={hash_password(password)}\n')
    template = template.replace('SENTINEL_SECRET_KEY=\n',
                                f'SENTINEL_SECRET_KEY={secrets.token_urlsafe(48)}\n')
    template = template.replace('SENTINEL_ALLOWED_CLIENT_IPS=10.1.13.19',
                                'SENTINEL_ALLOWED_CLIENT_IPS=127.0.0.1,::1')
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        stream.write(template)
    print('.env criado. Ajuste allowlist, hosts e integrações antes de expor a API.')


if __name__ == '__main__':
    main()
