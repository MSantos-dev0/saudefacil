"""Testes automatizados das regras de negócio (usa um banco temporário).
Execução:  python -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SAUDEFACIL_DB"] = os.path.join(tempfile.mkdtemp(), "teste.db")
import database as db  # noqa: E402
import server  # noqa: E402


def chamar(base, metodo, caminho, corpo=None, token=None):
    req = urllib.request.Request(base + caminho, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class TestSaudeFacil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.iniciar_banco()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def login(self, email, senha):
        st, r = chamar(self.base, "POST", "/api/login", {"email": email, "senha": senha})
        self.assertEqual(st, 200)
        return r["token"]

    novo = {"nome": "Joana Teste", "cpf": "168.995.350-09", "email": "joana@teste.com", "senha": "abc123"}

    # --- RN02 / RN05 / RN06 / RN01
    def test_01_cadastro_validacoes(self):
        c = lambda **kw: chamar(self.base, "POST", "/api/cadastro", {**self.novo, **kw})[0]
        self.assertEqual(c(nome=""), 400)                       # RN02 campo vazio
        self.assertEqual(c(email="sem-arroba"), 400)            # e-mail inválido
        self.assertEqual(c(cpf="111.111.111-11"), 400)          # RN05 CPF inválido
        self.assertEqual(c(senha="123"), 400)                   # RN06 senha curta
        self.assertEqual(c(cpf="390.533.447-05", email="joana2@teste.com"), 409)  # CPF já existente
        self.assertEqual(c(), 201)                              # cadastro válido
        self.assertEqual(c(cpf="987.654.321-00"), 409)          # RN01 e-mail duplicado

    # --- RN03
    def test_02_login(self):
        self.assertEqual(chamar(self.base, "POST", "/api/login", {"email": "maria@email.com", "senha": "errada"})[0], 401)
        self.assertEqual(chamar(self.base, "POST", "/api/login", {"email": "naoexiste@x.com", "senha": "123456"})[0], 401)
        self.assertTrue(self.login("maria@email.com", "maria123"))

    # --- RN10
    def test_03_acesso_somente_autenticado_e_por_perfil(self):
        self.assertEqual(chamar(self.base, "GET", "/api/consultas")[0], 401)
        t = self.login("maria@email.com", "maria123")
        self.assertEqual(chamar(self.base, "GET", "/api/relatorio?inicio=2026-01-01&fim=2026-12-31", token=t)[0], 403)
        self.assertEqual(chamar(self.base, "GET", "/api/usuarios", token=t)[0], 403)

    # --- RN04, RN07, RN08 + ciclo agendar/cancelar
    def test_04_agendar_cancelar(self):
        maria = self.login("maria@email.com", "maria123")
        chamar(self.base, "POST", "/api/cadastro", {"nome": "Pedro", "cpf": "123.456.789-09", "email": "pedro@teste.com", "senha": "abc123"})
        pedro = self.login("pedro@teste.com", "abc123")
        st, hs = chamar(self.base, "GET", "/api/horarios", token=maria)
        hid = hs[5]["id_horario"]
        st, r = chamar(self.base, "POST", "/api/consultas", {"id_horario": hid}, maria)
        self.assertEqual(st, 201)
        cid = r["id_consulta"]
        self.assertEqual(chamar(self.base, "POST", "/api/consultas", {"id_horario": hid}, pedro)[0], 409)  # RN04
        self.assertEqual(chamar(self.base, "POST", "/api/consultas", {"id_horario": 99999}, pedro)[0], 404)
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/cancelar", token=pedro)[0], 403)  # RN08
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/cancelar", token=maria)[0], 200)
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/cancelar", token=maria)[0], 409)  # RN07
        # horário liberado volta a aparecer e pode ser reagendado
        self.assertEqual(chamar(self.base, "POST", "/api/consultas", {"id_horario": hid}, pedro)[0], 201)

    # --- RN09 + RF09/RF10
    def test_05_equipe_status_e_relatorio(self):
        maria = self.login("maria@email.com", "maria123")
        atend = self.login("carlos@ubs.gov.br", "atendente123")
        gestor = self.login("helena@ubs.gov.br", "gestor123")
        st, hs = chamar(self.base, "GET", "/api/horarios", token=maria)
        st, r = chamar(self.base, "POST", "/api/consultas", {"id_horario": hs[20]["id_horario"]}, maria)
        cid = r["id_consulta"]
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/status", {"status": "Faltou"}, maria)[0], 403)
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/status", {"status": "Faltou"}, atend)[0], 200)
        self.assertEqual(chamar(self.base, "POST", f"/api/consultas/{cid}/status", {"status": "Inventado"}, atend)[0], 400)
        hoje = date.today()
        st, rel = chamar(self.base, "GET", f"/api/relatorio?inicio={hoje}&fim={hoje + timedelta(days=30)}", token=gestor)
        self.assertEqual(st, 200)
        self.assertGreaterEqual(rel["por_status"].get("Faltou", 0), 1)
        self.assertEqual(chamar(self.base, "GET", f"/api/relatorio?inicio={hoje + timedelta(days=5)}&fim={hoje}", token=gestor)[0], 400)

    def test_07_listas_publicas(self):
        st, u = chamar(self.base, "GET", "/api/unidades")
        self.assertEqual((st, len(u)), (200, 2))
        st, e = chamar(self.base, "GET", "/api/especialidades")
        self.assertEqual((st, len(e)), (200, 3))

    # --- RF08
    def test_06_cadastro_de_horario(self):
        atend = self.login("carlos@ubs.gov.br", "atendente123")
        amanha = (date.today() + timedelta(days=1)).isoformat()
        corpo = {"id_profissional": 1, "data": amanha, "hora": "18:30"}
        self.assertEqual(chamar(self.base, "POST", "/api/horarios", corpo, atend)[0], 201)
        self.assertEqual(chamar(self.base, "POST", "/api/horarios", corpo, atend)[0], 409)   # duplicado
        self.assertEqual(chamar(self.base, "POST", "/api/horarios", {**corpo, "data": "2020-01-01"}, atend)[0], 400)  # passado


if __name__ == "__main__":
    unittest.main()
