# Documentação Técnica — SaúdeFácil (MVP)

## 1. Descrição do projeto
- **Nome:** SaúdeFácil — sistema web para agendar e acompanhar consultas em UBS.
- **Problema resolvido:** o agendamento presencial/telefônico gera filas e vagas perdidas por faltas sem aviso.
- **Objetivo:** permitir que o paciente agende, acompanhe e cancele consultas pela internet em até 3 minutos e que a unidade gerencie a agenda digitalmente.
- **Público-alvo:** pacientes da UBS, atendentes da recepção e gestores.

## 2. Tecnologias utilizadas
| Tecnologia | Finalidade |
|---|---|
| HTML5 | Estrutura da interface (`public/index.html`) |
| CSS3 | Estilização conforme o guia de estilo da Atividade 1 (verde-azulado `#0F766E`, âmbar `#F59E0B`) |
| JavaScript (puro) | Lógica da interface, navegação entre telas (SPA por `#/rota`), chamadas à API |
| Python 3 (`http.server`) | Servidor web + API REST em JSON (`server.py`), somente biblioteca padrão |
| SQLite 3 | Banco de dados (modelo da Atividade 2 adaptado) |
| `unittest` | Testes automatizados das regras de negócio |
| Git / GitHub | Controle de versão e hospedagem |

> **Por que SQLite?** É um dos bancos sugeridos na atividade, não exige instalação e o arquivo do banco
> acompanha o projeto. O script MySQL original da Atividade 2 foi mantido em `database/schema_mysql.sql`.

## 3. Estrutura do sistema
```
saudefacil/
├── server.py              # servidor HTTP, rotas da API e regras de negócio
├── database.py            # conexão, hash de senha e carga inicial de dados
├── database/
│   ├── schema.sql         # tabelas (SQLite) – baseado na Atividade 2
│   └── schema_mysql.sql   # script MySQL da Atividade 2 (referência)
├── public/                # front-end
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
├── tests/test_api.py      # testes automatizados (7 testes)
├── docs/                  # documentação e capturas de tela
├── README.md
└── .gitignore
```
**Arquitetura (3 camadas):** *Interface* (HTML/CSS/JS) → *API/regras de negócio* (Python) → *Banco de dados* (SQLite).
O navegador nunca acessa o banco diretamente; toda validação é feita **no servidor** (e repetida no navegador
apenas para dar resposta imediata ao usuário).

## 4. Instruções de execução
**Pré-requisitos:** Python 3.9 ou superior e um navegador atualizado (Chrome, Firefox ou Edge).

```bash
git clone <URL-DO-REPOSITORIO>
cd saudefacil
python server.py
```
Acesse `http://localhost:8000`. Para zerar os dados, pare o servidor, apague `saudefacil.db` e inicie novamente.

### Configuração do banco
- **Nome/arquivo:** `saudefacil.db` (criado automaticamente; pode ser alterado pela variável `SAUDEFACIL_DB`).
- **Script SQL:** `database/schema.sql` (executado por `database.iniciar_banco()`).
- **Usuário/permissões:** não se aplicam ao SQLite (basta permissão de escrita na pasta do projeto).
- **Usando MySQL:** execute `database/schema_mysql.sql` e adapte a camada `database.py`.

### Contas de demonstração
Paciente `maria@email.com / maria123` · Atendente `carlos@ubs.gov.br / atendente123` · Gestor `helena@ubs.gov.br / gestor123`.

## 5. Requisitos atendidos (Atividade 1)
| Requisito | Onde |
|---|---|
| RF01 Cadastro | Tela *Criar conta* → `POST /api/cadastro` |
| RF02 Login | Tela de login → `POST /api/login` |
| RF03 Consultar especialidades/datas/horários | Tela *Agendar* (filtros) → `GET /api/horarios` |
| RF04 Agendar | `POST /api/consultas` |
| RF05 Ver consultas e status | Tela *Minhas consultas* → `GET /api/consultas` |
| RF06 Cancelar | `POST /api/consultas/{id}/cancelar` (*remarcar* = cancelar + agendar novo; botão dedicado fica para a próxima versão) |
| RF08 Cadastrar horários/profissionais | Tela *Horários e profissionais* |
| RF09 Registrar presença/falta | Tela *Agenda* (botões Presente / Falta) |
| RF10 Relatórios | Tela *Relatórios* (gestor) → `GET /api/relatorio` |
| RF07 Lembretes por e-mail/SMS | **Fora do MVP** (depende de serviço externo) |
| RNF01 Segurança | Senhas com PBKDF2-SHA256 + salt; sessão por token; sem SQL concatenado (consultas parametrizadas) |
| RNF03/RNF05 Usabilidade/compatibilidade | Layout responsivo, uma ação principal por tela |

## 6. Regras de negócio implementadas
| Código | Regra de Negócio | Onde é aplicada |
|---|---|---|
| RN01 | Não permitir cadastro com e-mail ou CPF duplicado | `cadastrar_usuario` |
| RN02 | Não permitir campos obrigatórios vazios (nome, CPF, e-mail, senha) | `cadastrar_usuario` + formulário |
| RN03 | Acesso somente com e-mail e senha corretos (senha comparada pelo hash) | `autenticar` |
| RN04 | Um horário nunca pode ser reservado para duas pessoas (verificação e gravação na mesma transação `BEGIN IMMEDIATE`); não agenda horário passado | `agendar` |
| RN05 | CPF deve ser válido (dígitos verificadores) | `cpf_valido` |
| RN06 | Senha com no mínimo 6 caracteres | `cadastrar_usuario` |
| RN07 | Só é possível cancelar consultas que **não** estejam Canceladas, Realizadas ou Faltou; ao cancelar, o horário é liberado automaticamente | `cancelar` |
| RN08 | O paciente só cancela as próprias consultas | `cancelar` |
| RN09 | Consulta cancelada não pode ter o status alterado pela equipe | `registrar_status` |
| RN10 | Telas e rotas só para usuários autenticados; relatórios apenas para o gestor; agenda/horários apenas para equipe | `Handler._usuario` / `_exigir` e roteador do front-end |

## 7. Verificação com o banco de dados
- **Inserção:** `INSERT INTO usuario …` (cadastro), `INSERT INTO consulta …` (agendamento), `INSERT INTO horario …` (equipe).
- **Consulta:** `SELECT` com `JOIN` de consulta × usuario × horario × profissional × especialidade × unidade (ver `SQL_CONSULTAS` em `server.py`).
- **Atualização:** `UPDATE consulta SET status …` e `UPDATE horario SET disponivel …`.
- **Estatística:** `GROUP BY status` e `GROUP BY especialidade` no relatório.

Evidência: `docs/img/10_banco_de_dados.png` (registros reais após testes pela interface).

### Ajuste feito no modelo da Atividade 2
Na Atividade 2, `consulta.id_horario` era `UNIQUE`. Isso impede reagendar um horário depois de ele ser cancelado
(a consulta cancelada continuaria ocupando o horário). No MVP a unicidade vale **apenas para consultas não canceladas**
(índice parcial `ux_consulta_horario_ativa`). Também foi adicionado `UNIQUE (id_profissional, data_hora)` em `horario`
e `CHECK` nos campos `perfil` e `status`.

## 8. Testes
`python -m unittest discover -s tests -v` — 7 testes cobrem cadastro (RN01, RN02, RN05, RN06), login (RN03),
permissões (RN10), agendamento concorrente/cancelamento (RN04, RN07, RN08), status e relatório (RN09, RF10) e cadastro de horários.

## 9. Telas (capturas)
| | |
|---|---|
| Login | ![](img/01_login.png) |
| Validação do cadastro | ![](img/02_cadastro_validacao.png) |
| Início do paciente | ![](img/03_inicio_paciente.png) |
| Agendamento | ![](img/04_agendar.png) |
| Minhas consultas | ![](img/05_minhas_consultas.png) |
| Agenda do atendente | ![](img/06_agenda_atendente.png) |
| Relatório do gestor | ![](img/07_relatorio_gestor.png) |
| Usuários | ![](img/08_usuarios.png) |
| Erro de login | ![](img/09_login_erro.png) |

## 10. Limitações e próximos passos
Lembretes por e-mail/SMS (RF07), botão de remarcar (RF06), recuperação de senha, sessões persistentes
(hoje ficam em memória), HTTPS e publicação em servidor.
