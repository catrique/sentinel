from getpass import getpass

from argon2 import PasswordHasher


def main() -> None:
    password = getpass('Senha administrativa: ')
    confirmation = getpass('Confirme a senha: ')

    if not password:
        raise SystemExit('A senha não pode ficar vazia.')
    if password != confirmation:
        raise SystemExit('As senhas não coincidem.')

    print(PasswordHasher().hash(password))


if __name__ == '__main__':
    main()
