"""SaúdeFácil - servidor do MVP (somente biblioteca padrão do Python).

Serve o front-end (pasta public/) e uma API REST em JSON (/api/...).
Execução:  python server.py   ->  http://localhost:8000
"""
import json
import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import database as db

PUBLIC = os.path.join(db.BASE_DIR, "public")
SESSOES = {}  # token -> id_usuario  (em memória; reiniciar o servidor encerra as sessões)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon"}


class ErroNegocio(Exception):
    def __init__(self, mensagem, codigo=400):
        super().__init__(mensagem)
        self.mensagem, self.codigo = mensagem, codigo


# ------------------------- validações / regras -------------------------
def cpf_valido(cpf: str) -> bool:
    if len(cpf) != 11 or not cpf.isdigit() or cpf == cpf[0] * 11:
        return False
    for i in (9, 10):
        soma = sum(int(cpf[n]) * (i + 1 - n) for n in range(i))
        if int(cpf[i]) != (soma * 10 % 11) % 10:
            return False
    return True


def so_digitos(v):
    return re.sub(r"\D", "", v or "")


def texto(d, campo):
    return str(d.get(campo) or "").strip()


# ------------------------- operações (uma por RF) -------------------------
def cadastrar_usuario(con, d):
    """RF01 / Algoritmo 1.  RN01, RN02, RN05, RN06."""
    nome, email, senha = texto(d, "nome"), texto(d, "email").lower(), str(d.get("senha") or "")
    cpf, tel, sus = so_digitos(d.get("cpf")), so_digitos(d.get("telefone")), so_digitos(d.get("cartao_sus"))
    if not nome or not cpf or not email or not senha:                       # RN02
        raise ErroNegocio("Preencha todos os campos obrigatórios (nome, CPF, e-mail e senha).")
    if not EMAIL_RE.match(email):
        raise ErroNegocio("E-mail inválido.")
    if not cpf_valido(cpf):                                                 # RN05
        raise ErroNegocio("CPF inválido.")
    if len(senha) < 6:                                                      # RN06
        raise ErroNegocio("A senha deve ter pelo menos 6 caracteres.")
    if sus and len(sus) != 15:
        raise ErroNegocio("O Cartão SUS deve ter 15 dígitos.")
    if con.execute("SELECT 1 FROM usuario WHERE cpf=? OR email=?", (cpf, email)).fetchone():  # RN01
        raise ErroNegocio("Usuário já cadastrado (CPF ou e-mail em uso).", 409)
    cur = con.execute(
        "INSERT INTO usuario (nome,cpf,cartao_sus,telefone,email,senha,perfil) VALUES (?,?,?,?,?,?,'paciente')",
        (nome, cpf, sus or None, tel or None, email, db.gerar_hash(senha)))
    return {"id_usuario": cur.lastrowid, "mensagem": "Cadastro realizado com sucesso!"}


def autenticar(con, d):
    """RF02.  RN03."""
    email, senha = texto(d, "email").lower(), str(d.get("senha") or "")
    if not email or not senha:
        raise ErroNegocio("Informe e-mail e senha.")
    u = con.execute("SELECT * FROM usuario WHERE email=?", (email,)).fetchone()
    if not u or not db.conferir_senha(senha, u["senha"]):
        raise ErroNegocio("E-mail ou senha incorretos.", 401)
    token = secrets.token_urlsafe(32)
    SESSOES[token] = u["id_usuario"]
    return {"token": token, "usuario": publico(u)}


def publico(u):
    return {"id_usuario": u["id_usuario"], "nome": u["nome"], "email": u["email"], "perfil": u["perfil"]}


SQL_HORARIOS = """
SELECT h.id_horario, h.data_hora, h.disponivel, p.id_profissional, p.nome AS profissional,
       e.nome AS especialidade, e.id_especialidade, un.nome AS unidade, un.id_unidade
FROM horario h
JOIN profissional p ON p.id_profissional = h.id_profissional
JOIN especialidade e ON e.id_especialidade = p.id_especialidade
JOIN unidade un ON un.id_unidade = p.id_unidade
"""


def pesquisar_horarios(con, q):
    """RF03 / Algoritmo 2: somente horários livres e futuros."""
    sql, args = SQL_HORARIOS + " WHERE h.disponivel = 1 AND h.data_hora >= ?", [datetime.now().strftime("%Y-%m-%d %H:%M:00")]
    for campo, coluna in (("especialidade", "e.id_especialidade"), ("unidade", "un.id_unidade")):
        if q.get(campo):
            sql += f" AND {coluna} = ?"
            args.append(q[campo][0])
    if q.get("data"):
        sql += " AND date(h.data_hora) = ?"
        args.append(q["data"][0])
    sql += " ORDER BY h.data_hora LIMIT 200"
    return [dict(r) for r in con.execute(sql, args)]


def agendar(con, usuario, d):
    """RF04 / Algoritmo 3.  RN04: um horário nunca é reservado para duas pessoas."""
    try:
        id_horario = int(d.get("id_horario"))
    except (TypeError, ValueError):
        raise ErroNegocio("Horário inválido.")
    con.execute("BEGIN IMMEDIATE")  # trava de escrita: verificação + gravação na mesma transação
    try:
        h = con.execute("SELECT * FROM horario WHERE id_horario=?", (id_horario,)).fetchone()
        if not h:
            raise ErroNegocio("Horário inválido.", 404)
        if not h["disponivel"]:
            raise ErroNegocio("Horário já ocupado. Escolha outro.", 409)
        if h["data_hora"] < datetime.now().strftime("%Y-%m-%d %H:%M:00"):
            raise ErroNegocio("Não é possível agendar em um horário que já passou.")
        cur = con.execute(
            "INSERT INTO consulta (data_agendamento,status,id_usuario,id_horario) VALUES (?,'Agendada',?,?)",
            (date.today().isoformat(), usuario["id_usuario"], id_horario))
        con.execute("UPDATE horario SET disponivel=0 WHERE id_horario=?", (id_horario,))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return {"id_consulta": cur.lastrowid, "mensagem": "Consulta agendada com sucesso!"}


SQL_CONSULTAS = """
SELECT c.id_consulta, c.status, c.data_agendamento, h.data_hora, h.id_horario,
       u.id_usuario, u.nome AS paciente, u.cpf, p.nome AS profissional,
       e.nome AS especialidade, un.nome AS unidade
FROM consulta c
JOIN usuario u ON u.id_usuario = c.id_usuario
JOIN horario h ON h.id_horario = c.id_horario
JOIN profissional p ON p.id_profissional = h.id_profissional
JOIN especialidade e ON e.id_especialidade = p.id_especialidade
JOIN unidade un ON un.id_unidade = p.id_unidade
"""


def listar_consultas(con, usuario, q):
    """RF05: paciente vê as suas; equipe vê todas (filtro por data/status/nome)."""
    sql, args = SQL_CONSULTAS + " WHERE 1=1", []
    if usuario["perfil"] == "paciente":
        sql += " AND c.id_usuario = ?"
        args.append(usuario["id_usuario"])
    else:
        if q.get("data"):
            sql += " AND date(h.data_hora) = ?"
            args.append(q["data"][0])
        if q.get("status"):
            sql += " AND c.status = ?"
            args.append(q["status"][0])
        if q.get("nome"):
            sql += " AND u.nome LIKE ?"
            args.append(f"%{q['nome'][0]}%")
    sql += " ORDER BY h.data_hora" + (" DESC" if usuario["perfil"] == "paciente" else "")
    return [dict(r) for r in con.execute(sql, args)]


def cancelar(con, usuario, id_consulta):
    """RF06 / Algoritmo 4.  RN07 (status) e RN08 (paciente só cancela as suas)."""
    con.execute("BEGIN IMMEDIATE")
    try:
        c = con.execute("SELECT * FROM consulta WHERE id_consulta=?", (id_consulta,)).fetchone()
        if not c:
            raise ErroNegocio("Consulta não encontrada.", 404)
        if usuario["perfil"] == "paciente" and c["id_usuario"] != usuario["id_usuario"]:  # RN08
            raise ErroNegocio("Você não pode cancelar a consulta de outro paciente.", 403)
        if c["status"] in ("Cancelada", "Realizada", "Faltou"):                             # RN07
            raise ErroNegocio("Não é possível cancelar esta consulta.", 409)
        con.execute("UPDATE consulta SET status='Cancelada' WHERE id_consulta=?", (id_consulta,))
        con.execute("UPDATE horario SET disponivel=1 WHERE id_horario=?", (c["id_horario"],))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return {"mensagem": "Consulta cancelada com sucesso. O horário foi liberado."}


def registrar_status(con, id_consulta, d):
    """RF09: equipe confirma, registra comparecimento ou falta.  RN09."""
    novo = texto(d, "status")
    if novo not in ("Confirmada", "Realizada", "Faltou"):
        raise ErroNegocio("Status inválido.")
    c = con.execute("SELECT status FROM consulta WHERE id_consulta=?", (id_consulta,)).fetchone()
    if not c:
        raise ErroNegocio("Consulta não encontrada.", 404)
    if c["status"] == "Cancelada":                                                        # RN09
        raise ErroNegocio("Consulta cancelada não pode ter o status alterado.", 409)
    con.execute("UPDATE consulta SET status=? WHERE id_consulta=?", (novo, id_consulta))
    return {"mensagem": f"Status atualizado para {novo}."}


def cadastrar_horario(con, d):
    """RF08: equipe cadastra horários."""
    try:
        id_prof = int(d.get("id_profissional"))
    except (TypeError, ValueError):
        raise ErroNegocio("Selecione o profissional.")
    data, hora = texto(d, "data"), texto(d, "hora")
    if not data or not hora:
        raise ErroNegocio("Informe data e hora.")
    try:
        quando = datetime.strptime(f"{data} {hora}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise ErroNegocio("Data ou hora inválida.")
    if quando < datetime.now():
        raise ErroNegocio("Não é possível cadastrar horário no passado.")
    if not con.execute("SELECT 1 FROM profissional WHERE id_profissional=?", (id_prof,)).fetchone():
        raise ErroNegocio("Profissional não encontrado.", 404)
    try:
        con.execute("INSERT INTO horario (data_hora,disponivel,id_profissional) VALUES (?,1,?)",
                    (quando.strftime("%Y-%m-%d %H:%M:00"), id_prof))
    except sqlite3.IntegrityError:
        raise ErroNegocio("Esse profissional já possui um horário nessa data e hora.", 409)
    return {"mensagem": "Horário cadastrado com sucesso!"}


def cadastrar_profissional(con, d):
    """RF08: equipe cadastra profissionais."""
    nome = texto(d, "nome")
    if not nome:
        raise ErroNegocio("Informe o nome do profissional.")
    try:
        con.execute("INSERT INTO profissional (nome,id_especialidade,id_unidade) VALUES (?,?,?)",
                    (nome, int(d.get("id_especialidade")), int(d.get("id_unidade"))))
    except (TypeError, ValueError):
        raise ErroNegocio("Selecione especialidade e unidade.")
    except sqlite3.IntegrityError:
        raise ErroNegocio("Especialidade ou unidade inexistente.")
    return {"mensagem": "Profissional cadastrado com sucesso!"}


def relatorio(con, q):
    """RF10: consultas e faltas por período (somente gestor)."""
    ini = (q.get("inicio") or [""])[0]
    fim = (q.get("fim") or [""])[0]
    if not ini or not fim:
        raise ErroNegocio("Informe a data inicial e a final.")
    if ini > fim:
        raise ErroNegocio("A data inicial não pode ser maior que a final.")
    linhas = [dict(r) for r in con.execute(
        "SELECT c.status, COUNT(*) AS total FROM consulta c JOIN horario h ON h.id_horario=c.id_horario "
        "WHERE date(h.data_hora) BETWEEN ? AND ? GROUP BY c.status", (ini, fim))]
    por_status = {l["status"]: l["total"] for l in linhas}
    total = sum(por_status.values())
    base = por_status.get("Realizada", 0) + por_status.get("Faltou", 0)
    por_esp = [dict(r) for r in con.execute(
        "SELECT e.nome AS especialidade, COUNT(*) AS total, SUM(c.status='Faltou') AS faltas "
        "FROM consulta c JOIN horario h ON h.id_horario=c.id_horario "
        "JOIN profissional p ON p.id_profissional=h.id_profissional "
        "JOIN especialidade e ON e.id_especialidade=p.id_especialidade "
        "WHERE date(h.data_hora) BETWEEN ? AND ? GROUP BY e.nome ORDER BY total DESC", (ini, fim))]
    return {"periodo": {"inicio": ini, "fim": fim}, "total": total, "por_status": por_status,
            "taxa_faltas": round(100 * por_status.get("Faltou", 0) / base, 1) if base else 0,
            "por_especialidade": por_esp}


def resumo_painel(con):
    hoje = date.today().isoformat()
    r = con.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(c.status='Faltou'),0) AS faltas "
        "FROM consulta c JOIN horario h ON h.id_horario=c.id_horario "
        "WHERE date(h.data_hora)=? AND c.status<>'Cancelada'", (hoje,)).fetchone()
    return {"consultas_hoje": r["total"], "faltas_hoje": r["faltas"], "data": hoje}


# ------------------------- HTTP -------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "SaudeFacil/1.0"

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def _json(self, codigo, corpo):
        dados = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _usuario(self, con):
        token = self.headers.get("Authorization", "").replace("Bearer ", "")
        uid = SESSOES.get(token)
        if not uid:
            raise ErroNegocio("Faça login para continuar.", 401)          # RN03/RN10
        u = con.execute("SELECT * FROM usuario WHERE id_usuario=?", (uid,)).fetchone()
        if not u:
            raise ErroNegocio("Sessão inválida.", 401)
        return u

    @staticmethod
    def _exigir(u, *perfis):
        if u["perfil"] not in perfis:                                       # RN10
            raise ErroNegocio("Você não tem permissão para esta ação.", 403)

    def _corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n))
        except json.JSONDecodeError:
            raise ErroNegocio("JSON inválido.")

    def _api(self, metodo):
        url = urlparse(self.path)
        rota, q = url.path.rstrip("/"), parse_qs(url.query)
        con = db.conectar()
        try:
            publicas_post = {"/api/login": autenticar, "/api/cadastro": cadastrar_usuario}
            if metodo == "POST" and rota in publicas_post:
                resp = publicas_post[rota](con, self._corpo())
                return self._json(201 if rota.endswith("cadastro") else 200, resp)
            if metodo == "GET" and rota in ("/api/unidades", "/api/especialidades"):
                tabela = {"/api/unidades": "unidade", "/api/especialidades": "especialidade"}[rota]
                return self._json(200, [dict(r) for r in con.execute(f"SELECT * FROM {tabela} ORDER BY nome")])

            u = self._usuario(con)       # tudo abaixo exige autenticação
            m = re.match(r"^/api/consultas/(\d+)/(cancelar|status)$", rota)

            if metodo == "GET" and rota == "/api/me":
                return self._json(200, publico(u))
            if metodo == "POST" and rota == "/api/logout":
                SESSOES.pop(self.headers.get("Authorization", "").replace("Bearer ", ""), None)
                return self._json(200, {"mensagem": "Sessão encerrada."})
            if metodo == "GET" and rota == "/api/horarios":
                return self._json(200, pesquisar_horarios(con, q))
            if metodo == "GET" and rota == "/api/consultas":
                return self._json(200, listar_consultas(con, u, q))
            if metodo == "POST" and rota == "/api/consultas":
                self._exigir(u, "paciente")
                return self._json(201, agendar(con, u, self._corpo()))
            if metodo == "POST" and m and m.group(2) == "cancelar":
                return self._json(200, cancelar(con, u, int(m.group(1))))
            if metodo == "POST" and m and m.group(2) == "status":
                self._exigir(u, "atendente", "gestor")
                return self._json(200, registrar_status(con, int(m.group(1)), self._corpo()))

            # --- somente equipe ---
            if metodo == "GET" and rota == "/api/painel":
                self._exigir(u, "atendente", "gestor")
                return self._json(200, resumo_painel(con))
            if metodo == "GET" and rota == "/api/profissionais":
                self._exigir(u, "atendente", "gestor")
                return self._json(200, [dict(r) for r in con.execute(
                    "SELECT p.id_profissional,p.nome,e.nome AS especialidade,un.nome AS unidade "
                    "FROM profissional p JOIN especialidade e USING(id_especialidade) "
                    "JOIN unidade un USING(id_unidade) ORDER BY p.nome")])
            if metodo == "POST" and rota == "/api/profissionais":
                self._exigir(u, "atendente", "gestor")
                return self._json(201, cadastrar_profissional(con, self._corpo()))
            if metodo == "POST" and rota == "/api/horarios":
                self._exigir(u, "atendente", "gestor")
                return self._json(201, cadastrar_horario(con, self._corpo()))
            if metodo == "GET" and rota == "/api/usuarios":
                self._exigir(u, "atendente", "gestor")
                busca = f"%{(q.get('nome') or [''])[0]}%"
                return self._json(200, [dict(r) for r in con.execute(
                    "SELECT id_usuario,nome,cpf,cartao_sus,telefone,email,perfil FROM usuario "
                    "WHERE nome LIKE ? ORDER BY nome", (busca,))])
            if metodo == "GET" and rota == "/api/relatorio":
                self._exigir(u, "gestor")
                return self._json(200, relatorio(con, q))
            raise ErroNegocio("Rota não encontrada.", 404)
        except ErroNegocio as e:
            self._json(e.codigo, {"erro": e.mensagem})
        except Exception as e:  # erro inesperado: não vaza detalhes ao usuário
            print("ERRO:", repr(e))
            self._json(500, {"erro": "Erro interno do servidor."})
        finally:
            con.close()

    def _estatico(self):
        caminho = urlparse(self.path).path
        if caminho == "/":
            caminho = "/index.html"
        arq = os.path.normpath(os.path.join(PUBLIC, caminho.lstrip("/")))
        if not arq.startswith(PUBLIC) or not os.path.isfile(arq):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 - Pagina nao encontrada")
            return
        with open(arq, "rb") as f:
            dados = f.read()
        self.send_response(200)
        self.send_header("Content-Type", TIPOS.get(os.path.splitext(arq)[1], "application/octet-stream"))
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        self._api("GET") if self.path.startswith("/api/") else self._estatico()

    def do_POST(self):
        self._api("POST")


def main():
    db.iniciar_banco()
    porta = int(os.environ.get("PORT", 8000))
    print(f"SaúdeFácil rodando em http://localhost:{porta}  (Ctrl+C para parar)")
    ThreadingHTTPServer(("127.0.0.1", porta), Handler).serve_forever()


if __name__ == "__main__":
    main()
