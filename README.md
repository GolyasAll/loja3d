# Loja 3D

## Rodar localmente

O arquivo `.env` local não é enviado ao Git. Se ele não existir, copie o exemplo:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `.env` com seu login e senha atuais. Para `SECRET_KEY`, gere um valor com:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Depois rode:

```powershell
python app.py
```

Abra http://127.0.0.1:5000.

Ao cadastrar ou editar um produto, informe várias categorias separadas por vírgula (por exemplo: `Decoração, Organização`). Os filtros da loja exibem cada categoria como uma tag; os produtos existentes mantêm sua categoria atual.

## Publicar pelo GitHub no Render

1. Envie o projeto para um repositório no GitHub. O `.env` local é ignorado; não force sua inclusão.
2. No Render, escolha **New > Blueprint** e conecte o repositório.
3. Quando solicitado, informe seu `ADMIN_USER` e `ADMIN_PASSWORD` atuais. O Render gera `SECRET_KEY` automaticamente.
4. Confirme a criação. O Render instala as dependências e inicia o app usando a configuração em `render.yaml`.

O banco `loja.db` e as imagens atuais fazem parte do protótipo para que o catálogo inicial apareça. No plano gratuito, os dados alterados e as novas imagens ficam em armazenamento temporário e podem ser perdidos após reinícios ou novos deploys. Para uma demonstração entre amigos, evite cadastrar dados importantes.
