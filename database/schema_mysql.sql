-- Script original da Atividade 2 (MySQL) + ajuste para reaproveitar horários.
CREATE DATABASE IF NOT EXISTS saudefacil;
USE saudefacil;

CREATE TABLE unidade (
 id_unidade INT PRIMARY KEY AUTO_INCREMENT,
 nome VARCHAR(100) NOT NULL,
 endereco VARCHAR(150) NOT NULL
);
CREATE TABLE especialidade (
 id_especialidade INT PRIMARY KEY AUTO_INCREMENT,
 nome VARCHAR(60) NOT NULL UNIQUE
);
CREATE TABLE usuario (
 id_usuario INT PRIMARY KEY AUTO_INCREMENT,
 nome VARCHAR(100) NOT NULL,
 cpf CHAR(11) NOT NULL UNIQUE,
 cartao_sus VARCHAR(15),
 telefone VARCHAR(15),
 email VARCHAR(100) NOT NULL UNIQUE,
 senha VARCHAR(255) NOT NULL,
 perfil VARCHAR(20) NOT NULL DEFAULT 'paciente'
);
CREATE TABLE profissional (
 id_profissional INT PRIMARY KEY AUTO_INCREMENT,
 nome VARCHAR(100) NOT NULL,
 id_especialidade INT NOT NULL,
 id_unidade INT NOT NULL,
 FOREIGN KEY (id_especialidade) REFERENCES especialidade(id_especialidade),
 FOREIGN KEY (id_unidade) REFERENCES unidade(id_unidade)
);
CREATE TABLE horario (
 id_horario INT PRIMARY KEY AUTO_INCREMENT,
 data_hora DATETIME NOT NULL,
 disponivel BOOLEAN NOT NULL DEFAULT TRUE,
 id_profissional INT NOT NULL,
 FOREIGN KEY (id_profissional) REFERENCES profissional(id_profissional)
);
-- ATENÇÃO: na Atividade 2 havia "id_horario INT NOT NULL UNIQUE" em consulta.
-- Isso impede reagendar um horário depois de cancelado (o registro cancelado
-- continuaria ocupando o UNIQUE). No MVP removemos o UNIQUE simples e a regra
-- "um horário = no máximo uma consulta ativa" é garantida pela transação do
-- servidor (e, no SQLite, por um índice parcial único).
CREATE TABLE consulta (
 id_consulta INT PRIMARY KEY AUTO_INCREMENT,
 data_agendamento DATE NOT NULL,
 status VARCHAR(20) NOT NULL DEFAULT 'Agendada',
 id_usuario INT NOT NULL,
 id_horario INT NOT NULL,
 FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
 FOREIGN KEY (id_horario) REFERENCES horario(id_horario)
);
