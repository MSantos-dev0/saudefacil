# ✚ SaúdeFácil — Sua consulta sem fila

Sistema web para **agendar e acompanhar consultas em Unidades Básicas de Saúde (UBS)**.
Esta é a versão **MVP (Atividade Prática 3)**, construída sobre os requisitos (Atividade 1)
e o banco de dados/algoritmos (Atividade 2).

## Execução rápida

Pré-requisito: **Python 3.9+** (nenhuma biblioteca externa é necessária).

```bash
git clone <URL-DO-SEU-REPOSITORIO>
cd saudefacil
python server.py        # no Windows pode ser: py server.py
```

Abra **http://localhost:8000** no navegador. O banco (`saudefacil.db`) é criado
automaticamente na primeira execução, já com dados de exemplo.

| Perfil    | E-mail              | Senha          |
|-----------|---------------------|----------------|
| Paciente  | maria@email.com     | maria123       |
| Atendente | carlos@ubs.gov.br   | atendente123   |
| Gestor    | helena@ubs.gov.br   | gestor123      |

Rodar os testes automatizados: `python -m unittest discover -s tests -v`

## Documentação completa
Veja [`docs/DOCUMENTACAO.md`](docs/DOCUMENTACAO.md) (tecnologias, estrutura, regras de negócio,
configuração do banco, evidências).
