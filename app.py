"""Loja 3D — portfólio/marketplace em Flask.

Variáveis obrigatórias: ADMIN_USER, ADMIN_PASSWORD e SECRET_KEY.
Variáveis opcionais: APP_ENV, WHATSAPP (ex: 5585999999999) e LOJA_NOME.
"""
import os
import secrets
import sqlite3
import time
import uuid
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE, ".env"))

UPLOADS = os.path.join(BASE, "static", "uploads")
DB_PATH = os.path.join(BASE, "loja.db")
EXTENSOES = {"png", "jpg", "jpeg", "webp", "gif"}

APP_ENV = os.environ.get("APP_ENV", "development").strip().lower()
if APP_ENV not in {"development", "production"}:
    raise RuntimeError("APP_ENV deve ser 'development' ou 'production'.")

EM_PRODUCAO = APP_ENV == "production" or os.environ.get("VERCEL") == "1"
SECRET_KEY = os.environ.get("SECRET_KEY", "")
ADMIN_USER = os.environ.get("ADMIN_USER", "").strip()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if len(SECRET_KEY) < 32:
    raise RuntimeError("Defina SECRET_KEY com pelo menos 32 caracteres.")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise RuntimeError("Defina ADMIN_USER e ADMIN_PASSWORD no ambiente ou no arquivo .env.")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    MAX_CONTENT_LENGTH=40 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=EM_PRODUCAO,
)

ADMIN_HASH = generate_password_hash(ADMIN_PASSWORD)
LOJA = os.environ.get("LOJA_NOME", "Forma & Luz 3D")
WHATSAPP = os.environ.get("WHATSAPP", "")

tentativas = {}  # ip -> (falhas, bloqueado_até)


# ---------- banco ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def fechar(_):
    d = g.pop("db", None)
    if d:
        d.close()


def iniciar_db():
    with sqlite3.connect(DB_PATH) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS produtos(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL, preco REAL, categoria TEXT,
            descricao TEXT, criado INTEGER DEFAULT (strftime('%s','now')));
        CREATE TABLE IF NOT EXISTS imagens(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
            arquivo TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS produto_categorias(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
            categoria TEXT NOT NULL,
            UNIQUE(produto_id, categoria));
        INSERT OR IGNORE INTO produto_categorias(produto_id, categoria)
        SELECT id, TRIM(categoria) FROM produtos
        WHERE categoria IS NOT NULL AND TRIM(categoria) != '';
        """)


def produtos_com_capa(where="", args=()):
    produtos = db().execute(f"""
        SELECT p.*, (SELECT arquivo FROM imagens WHERE produto_id=p.id ORDER BY id LIMIT 1) AS capa
        FROM produtos p {where} ORDER BY p.id DESC""", args).fetchall()
    if not produtos:
        return []
    ids = [p["id"] for p in produtos]
    placeholders = ",".join("?" for _ in ids)
    categorias_por_produto = {}
    for row in db().execute(
            f"SELECT produto_id, categoria FROM produto_categorias "
            f"WHERE produto_id IN ({placeholders}) ORDER BY id", ids):
        categorias_por_produto.setdefault(row["produto_id"], []).append(row["categoria"])
    return [
        dict(p, categorias=categorias_por_produto.get(p["id"], []))
        for p in produtos
    ]


def categorias_do_produto(produto_id):
    return [r["categoria"] for r in db().execute(
        "SELECT categoria FROM produto_categorias WHERE produto_id=? ORDER BY id",
        (produto_id,))]


def categorias_do_form():
    categorias = []
    encontradas = set()
    for valor in request.form.get("categorias", "").split(","):
        categoria = valor.strip()
        chave = categoria.casefold()
        if categoria and chave not in encontradas:
            categorias.append(categoria)
            encontradas.add(chave)
    return categorias


def salvar_categorias(produto_id, categorias):
    db().execute("DELETE FROM produto_categorias WHERE produto_id=?", (produto_id,))
    db().executemany(
        "INSERT INTO produto_categorias(produto_id, categoria) VALUES(?,?)",
        [(produto_id, categoria) for categoria in categorias])


# ---------- segurança ----------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def checar_csrf():
    if request.method == "POST":
        enviado = request.headers.get("X-CSRF") or request.form.get("csrf")
        if not enviado or not secrets.compare_digest(enviado, session.get("csrf", "")):
            abort(400, "Sessão expirada. Recarregue a página.")


def admin_required(f):
    @wraps(f)
    def wrap(*a, **k):
        if not session.get("admin"):
            abort(404)  # esconde a existência do painel
        return f(*a, **k)
    return wrap


@app.context_processor
def globais():
    return dict(csrf_token=csrf_token, loja=LOJA, whatsapp=WHATSAPP)


@app.template_filter("brl")
def brl(v):
    if v is None:
        return "Sob consulta"
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def salvar_imagens(produto_id, arquivos):
    for f in arquivos:
        if not f or not f.filename:
            continue
        ext = secure_filename(f.filename).rsplit(".", 1)[-1].lower()
        if ext not in EXTENSOES:
            continue
        nome = f"{uuid.uuid4().hex}.{ext}"
        f.save(os.path.join(UPLOADS, nome))
        db().execute("INSERT INTO imagens(produto_id, arquivo) VALUES(?,?)", (produto_id, nome))


def preco_do_form():
    bruto = request.form.get("preco", "").strip().replace(".", "").replace(",", ".")
    try:
        return float(bruto) if bruto else None
    except ValueError:
        return None


# ---------- público ----------
@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    cat = request.args.get("cat", "").strip()
    where, args = [], []
    if q:
        where.append("(p.nome LIKE ? OR p.descricao LIKE ?)")
        args += [f"%{q}%"] * 2
    if cat:
        where.append(
            "EXISTS (SELECT 1 FROM produto_categorias pc "
            "WHERE pc.produto_id=p.id AND pc.categoria=?)")
        args.append(cat)
    produtos = produtos_com_capa("WHERE " + " AND ".join(where) if where else "", args)
    categorias = [r[0] for r in db().execute(
        "SELECT DISTINCT categoria FROM produto_categorias ORDER BY categoria")]
    return render_template("index.html", produtos=produtos, categorias=categorias, q=q, cat=cat)


@app.route("/produto/<int:pid>")
def produto(pid):
    p = db().execute("SELECT * FROM produtos WHERE id=?", (pid,)).fetchone()
    if not p:
        abort(404)
    imgs = db().execute("SELECT * FROM imagens WHERE produto_id=? ORDER BY id", (pid,)).fetchall()
    return render_template(
        "produto.html", p=p, imgs=imgs, categorias=categorias_do_produto(pid))


# ---------- admin ----------
@app.post("/admin/login")
def login():
    ip = request.remote_addr
    falhas, ate = tentativas.get(ip, (0, 0))
    if time.time() < ate:
        return jsonify(ok=False, erro="Muitas tentativas. Aguarde alguns minutos."), 429
    d = request.get_json(silent=True) or {}
    user_ok = secrets.compare_digest(str(d.get("usuario", "")), ADMIN_USER)
    if user_ok and check_password_hash(ADMIN_HASH, str(d.get("senha", ""))):
        tentativas.pop(ip, None)
        session["admin"] = True
        return jsonify(ok=True, url=url_for("admin"))
    falhas += 1
    tentativas[ip] = (falhas, time.time() + 300 if falhas >= 5 else 0)
    return jsonify(ok=False, erro="Usuário ou senha incorretos."), 401


@app.post("/admin/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", produtos=produtos_com_capa())


@app.route("/admin/novo", methods=["GET", "POST"])
@admin_required
def novo():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        categorias = categorias_do_form()
        if not nome:
            return render_template(
                "form.html", p=None, imgs=[], categorias=categorias,
                erro="Dê um nome ao produto.")
        cur = db().execute(
            "INSERT INTO produtos(nome, preco, categoria, descricao) VALUES(?,?,?,?)",
            (nome, preco_do_form(), categorias[0] if categorias else "",
             request.form.get("descricao", "").strip()))
        salvar_categorias(cur.lastrowid, categorias)
        salvar_imagens(cur.lastrowid, request.files.getlist("imagens"))
        db().commit()
        return redirect(url_for("admin"))
    return render_template("form.html", p=None, imgs=[], categorias=[])


@app.route("/admin/<int:pid>/editar", methods=["GET", "POST"])
@admin_required
def editar(pid):
    p = db().execute("SELECT * FROM produtos WHERE id=?", (pid,)).fetchone()
    if not p:
        abort(404)
    if request.method == "POST":
        nome = request.form.get("nome", "").strip() or p["nome"]
        categorias = categorias_do_form()
        db().execute(
            "UPDATE produtos SET nome=?, preco=?, categoria=?, descricao=? WHERE id=?",
            (nome, preco_do_form(), categorias[0] if categorias else "",
             request.form.get("descricao", "").strip(), pid))
        salvar_categorias(pid, categorias)
        salvar_imagens(pid, request.files.getlist("imagens"))
        db().commit()
        return redirect(url_for("admin"))
    imgs = db().execute("SELECT * FROM imagens WHERE produto_id=? ORDER BY id", (pid,)).fetchall()
    return render_template(
        "form.html", p=p, imgs=imgs, categorias=categorias_do_produto(pid))


def apagar_arquivo(nome):
    try:
        os.remove(os.path.join(UPLOADS, os.path.basename(nome)))
    except OSError:
        pass


@app.post("/admin/<int:pid>/excluir")
@admin_required
def excluir(pid):
    for r in db().execute("SELECT arquivo FROM imagens WHERE produto_id=?", (pid,)):
        apagar_arquivo(r["arquivo"])
    db().execute("DELETE FROM produtos WHERE id=?", (pid,))
    db().commit()
    return redirect(url_for("admin"))


@app.post("/admin/imagem/<int:iid>/excluir")
@admin_required
def excluir_imagem(iid):
    r = db().execute("SELECT arquivo FROM imagens WHERE id=?", (iid,)).fetchone()
    if r:
        apagar_arquivo(r["arquivo"])
        db().execute("DELETE FROM imagens WHERE id=?", (iid,))
        db().commit()
    return jsonify(ok=True)


@app.errorhandler(404)
def nao_encontrado(_):
    return render_template("404.html"), 404


iniciar_db()
os.makedirs(UPLOADS, exist_ok=True)

if __name__ == "__main__":
    app.run(debug=not EM_PRODUCAO)
