-- SaúdeFácil - Esquema do banco (SQLite)
-- Adaptação do script MySQL da Atividade 2 (veja database/schema_mysql.sql).
-- Diferenças: AUTO_INCREMENT -> AUTOINCREMENT, BOOLEAN -> INTEGER (0/1),
-- DATETIME/DATE -> TEXT (formato ISO 8601).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS unidade (
  id_unidade INTEGER PRIMARY KEY AUTOINCREMENT,
  nome       VARCHAR(100) NOT NULL,
  endereco   VARCHAR(150) NOT NULL
);

CREATE TABLE IF NOT EXISTS especialidade (
  id_especialidade INTEGER PRIMARY KEY AUTOINCREMENT,
  nome             VARCHAR(60) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS usuario (
  id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
  nome       VARCHAR(100) NOT NULL,
  cpf        CHAR(11) NOT NULL UNIQUE,
  cartao_sus VARCHAR(15),
  telefone   VARCHAR(15),
  email      VARCHAR(100) NOT NULL UNIQUE,
  senha      VARCHAR(255) NOT NULL,
  perfil     VARCHAR(20) NOT NULL DEFAULT 'paciente'
             CHECK (perfil IN ('paciente','atendente','gestor'))
);

CREATE TABLE IF NOT EXISTS profissional (
  id_profissional  INTEGER PRIMARY KEY AUTOINCREMENT,
  nome             VARCHAR(100) NOT NULL,
  id_especialidade INTEGER NOT NULL,
  id_unidade       INTEGER NOT NULL,
  FOREIGN KEY (id_especialidade) REFERENCES especialidade(id_especialidade),
  FOREIGN KEY (id_unidade)       REFERENCES unidade(id_unidade)
);

CREATE TABLE IF NOT EXISTS horario (
  id_horario      INTEGER PRIMARY KEY AUTOINCREMENT,
  data_hora       TEXT NOT NULL,              -- 'AAAA-MM-DD HH:MM:SS'
  disponivel      INTEGER NOT NULL DEFAULT 1, -- 1 = livre, 0 = ocupado
  id_profissional INTEGER NOT NULL,
  FOREIGN KEY (id_profissional) REFERENCES profissional(id_profissional),
  UNIQUE (id_profissional, data_hora)
);

CREATE TABLE IF NOT EXISTS consulta (
  id_consulta      INTEGER PRIMARY KEY AUTOINCREMENT,
  data_agendamento TEXT NOT NULL,
  status           VARCHAR(20) NOT NULL DEFAULT 'Agendada'
                   CHECK (status IN ('Agendada','Confirmada','Cancelada','Realizada','Faltou')),
  id_usuario       INTEGER NOT NULL,
  id_horario       INTEGER NOT NULL,
  FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
  FOREIGN KEY (id_horario) REFERENCES horario(id_horario)
);

-- Um horário só pode ter UMA consulta ativa (a Atividade 2 usava UNIQUE em
-- id_horario; aqui o índice parcial permite reaproveitar o horário após um
-- cancelamento, como exige o Algoritmo 4).
CREATE UNIQUE INDEX IF NOT EXISTS ux_consulta_horario_ativa
  ON consulta(id_horario) WHERE status <> 'Cancelada';
