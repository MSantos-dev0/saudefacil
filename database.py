"""Camada de banco de dados do SaúdeFácil (SQLite) + carga de dados iniciais."""
import hashlib
import hmac
import os
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SAUDEFACIL_DB", os.path.join(BASE_DIR, "saudefacil.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")


def conectar():
    con = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)  # transações manuais
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


# ---- Senhas (RNF01: armazenar com criptografia) ----
def gerar_hash(senha: str) -> str:
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt, 200_000)
    return f"pbkdf2${salt.hex()}${h.hex()}"


def conferir_senha(senha: str, armazenado: str) -> bool:
    try:
        _, salt, h = armazenado.split("$")
        novo = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(salt), 200_000)
        return hmac.compare_digest(novo.hex(), h)
    except ValueError:
        return False


def iniciar_banco():
    """Cria as tabelas e, se o banco estiver vazio, insere dados de exemplo."""
    con = conectar()
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        con.executescript(f.read())
    if con.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0:
        _carga_inicial(con)
    con.close()


def _carga_inicial(con):
    con.execute("BEGIN")
    con.executemany("INSERT INTO unidade (nome, endereco) VALUES (?,?)", [
        ("UBS Centro", "Rua das Flores, 100"),
        ("UBS Vila Nova", "Av. Brasil, 450"),
    ])
    con.executemany("INSERT INTO especialidade (nome) VALUES (?)",
                    [("Clínico Geral",), ("Odontologia",), ("Pediatria",)])
    con.executemany(
        "INSERT INTO usuario (nome,cpf,cartao_sus,telefone,email,senha,perfil) VALUES (?,?,?,?,?,?,?)", [
            ("Maria Silva", "52998224725", "898001234567890", "31999990000",
             "maria@email.com", gerar_hash("maria123"), "paciente"),
            ("Carlos Souza", "11144477735", None, "31988887777",
             "carlos@ubs.gov.br", gerar_hash("atendente123"), "atendente"),
            ("Helena Gestora", "39053344705", None, "31977776666",
             "helena@ubs.gov.br", gerar_hash("gestor123"), "gestor"),
        ])
    con.executemany("INSERT INTO profissional (nome,id_especialidade,id_unidade) VALUES (?,?,?)", [
        ("Dr. Paulo Lima", 1, 1), ("Dra. Ana Costa", 2, 1),
        ("Dra. Beatriz Rocha", 3, 1), ("Dr. Renato Alves", 1, 2),
    ])
    # Horários dos próximos 14 dias úteis (08:00 às 11:00 e 14:00 às 16:00)
    hoje = date.today()
    horas = ["08:00", "09:00", "10:00", "11:00", "14:00", "15:00", "16:00"]
    for prof in range(1, 5):
        d, dias = hoje, 0
        while dias < 14:
            if d.weekday() < 5 and d >= hoje:
                for h in horas:
                    con.execute("INSERT INTO horario (data_hora,disponivel,id_profissional) VALUES (?,1,?)",
                                (f"{d.isoformat()} {h}:00", prof))
                dias += 1
            d += timedelta(days=1)
    # Uma consulta de exemplo para a Maria
    hid = con.execute("SELECT id_horario FROM horario WHERE id_profissional=1 ORDER BY data_hora LIMIT 1").fetchone()[0]
    con.execute("UPDATE horario SET disponivel=0 WHERE id_horario=?", (hid,))
    con.execute("INSERT INTO consulta (data_agendamento,status,id_usuario,id_horario) VALUES (?,?,?,?)",
                (hoje.isoformat(), "Confirmada", 1, hid))
    con.execute("COMMIT")
