# Sentinel

Base inicial da plataforma privada Sentinel, com API FastAPI autenticada por JWT e interface React + TypeScript mínima. Esta etapa não inclui monitoramento, banco de dados, serviços ou alterações de Nginx.

## Backend no Windows Git Bash

```bash
cd backend
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
cp apps.example.yml apps.yml
python scripts/create_password_hash.py
```

Copie o hash Argon2 exibido pelo script para `SENTINEL_PASSWORD_HASH` no `.env`. Gere também uma chave aleatória forte, por exemplo:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Copie o resultado para `SENTINEL_SECRET_KEY`. O backend interrompe a inicialização com um erro de configuração se o hash ou a chave estiverem ausentes. Em seguida, execute:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 9000
```

A API estará em `http://127.0.0.1:9000`; o health check público estará em `http://127.0.0.1:9000/health`.

## Frontend

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

A interface estará em `http://127.0.0.1:5173`. O proxy de desenvolvimento do Vite encaminha `/api` para a API local. O build de produção é criado em `frontend/dist/` com `npm run build`.

O backend é organizado por módulos de negócio e casos de uso CQRS-lite. No frontend, módulos React consomem Commands e Queries baseados em RxJS; somente o cliente HTTP compartilhado conhece `fetch`, e somente o serviço de armazenamento de token conhece `sessionStorage`.

## Configuração portátil

As diferenças entre ambientes ficam em `backend/.env` e `backend/apps.yml`. Esses arquivos, a virtualenv, dependências Node e builds não são versionados. Use `.env.example` e `apps.example.yml` apenas como modelos.

## Endpoints

- `GET /health`: health check público.
- `POST /api/auth/token`: recebe `username` e `password` em JSON e retorna o Bearer Token.
- `GET /api/status`: exige `Authorization: Bearer <token>`.

Os workflows em `.github/workflows/` somente publicam os arquivos nos destinos configurados; eles não reiniciam serviços nem alteram o Nginx.
