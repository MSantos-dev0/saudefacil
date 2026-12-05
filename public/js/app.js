/* SaúdeFácil – front-end do MVP (HTML + CSS + JavaScript puro, sem frameworks). */
const app = document.getElementById("app");
const topo = document.getElementById("topo");
const menu = document.getElementById("menu");
let sessao = { token: sessionStorage.getItem("sf_token"), usuario: JSON.parse(sessionStorage.getItem("sf_user") || "null") };

/* ---------- utilitários ---------- */
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const hoje = () => new Date(new Date().getTime() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const dataBR = iso => iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(0, 4);
const quando = dh => `${dataBR(dh)} • ${dh.slice(11, 16)}`;
const cpfMask = c => c.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, "$1.$2.$3-$4");
const ehEquipe = () => sessao.usuario && sessao.usuario.perfil !== "paciente";

function aviso(msg, tipo = "ok") {
  const el = document.getElementById("aviso");
  el.textContent = msg; el.className = "aviso " + tipo; el.hidden = false;
  clearTimeout(aviso.t); aviso.t = setTimeout(() => el.hidden = true, 4500);
}

async function api(caminho, opcoes = {}) {
  const cab = { "Content-Type": "application/json" };
  if (sessao.token) cab.Authorization = "Bearer " + sessao.token;
  const r = await fetch("/api" + caminho, { ...opcoes, headers: cab, body: opcoes.body ? JSON.stringify(opcoes.body) : undefined });
  const dados = await r.json().catch(() => ({}));
  if (r.status === 401 && sessao.token) { sair(false); aviso("Sua sessão expirou. Entre novamente.", "erro"); }
  if (!r.ok) throw new Error(dados.erro || "Erro inesperado.");
  return dados;
}
const qs = o => "?" + new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString();

function sair(chamarApi = true) {
  if (chamarApi && sessao.token) api("/logout", { method: "POST" }).catch(() => {});
  sessionStorage.clear(); sessao = { token: null, usuario: null }; location.hash = "#/login";
}
document.getElementById("btnSair").onclick = () => sair();

/* ---------- roteador ---------- */
const rotas = {
  "login": { publica: true, tela: telaLogin },
  "cadastro": { publica: true, tela: telaCadastro },
  "inicio": { tela: telaInicio, rotulo: "Início" },
  "agendar": { perfis: ["paciente"], tela: telaAgendar, rotulo: "Agendar" },
  "consultas": { perfis: ["paciente"], tela: telaMinhasConsultas, rotulo: "Minhas consultas" },
  "agenda": { perfis: ["atendente", "gestor"], tela: telaAgendaDoDia, rotulo: "Agenda do dia" },
  "gerenciar": { perfis: ["atendente", "gestor"], tela: telaGerenciar, rotulo: "Horários e profissionais" },
  "pacientes": { perfis: ["atendente", "gestor"], tela: telaPacientes, rotulo: "Usuários" },
  "relatorio": { perfis: ["gestor"], tela: telaRelatorio, rotulo: "Relatórios" },
};

function navegar() {
  const nome = (location.hash.replace("#/", "") || "login");
  const rota = rotas[nome] || rotas.login;
  if (!rota.publica && !sessao.token) { location.hash = "#/login"; return; }       // RN10: só autenticados
  if (rota.publica && sessao.token) { location.hash = "#/inicio"; return; }
  if (rota.perfis && !rota.perfis.includes(sessao.usuario.perfil)) { location.hash = "#/inicio"; return; }
  topo.hidden = !sessao.token;
  if (sessao.token) montarMenu(nome);
  rota.tela().catch(e => aviso(e.message, "erro"));
}
function montarMenu(atual) {
  document.getElementById("nomeUsuario").textContent = `${sessao.usuario.nome} (${sessao.usuario.perfil})`;
  menu.innerHTML = Object.entries(rotas)
    .filter(([, r]) => r.rotulo && (!r.perfis || r.perfis.includes(sessao.usuario.perfil)))
    .map(([k, r]) => `<a href="#/${k}" class="${k === atual ? "ativo" : ""}">${r.rotulo}</a>`).join("");
}
window.addEventListener("hashchange", navegar);

/* ---------- telas públicas ---------- */
async function telaLogin() {
  app.innerHTML = `
  <div class="centro cartao">
    <div class="marca-grande"><span style="color:var(--destaque)">✚</span> SaúdeFácil</div>
    <div class="sub">Sua consulta sem fila</div>
    <form id="f" novalidate>
      <label for="email">E-mail</label><input id="email" type="email" autocomplete="username">
      <label for="senha">Senha</label><input id="senha" type="password" autocomplete="current-password">
      <button class="btn btn-bloco">Entrar</button>
    </form>
    <p class="centro-texto">Não tem conta? <a href="#/cadastro">Criar conta</a></p>
    <details class="no-print"><summary style="cursor:pointer;color:var(--cinza);font-size:.85rem">Contas de demonstração</summary>
      <small>Paciente: maria@email.com / maria123<br>Atendente: carlos@ubs.gov.br / atendente123<br>Gestor: helena@ubs.gov.br / gestor123</small></details>
  </div>`;
  document.getElementById("f").onsubmit = async ev => {
    ev.preventDefault();
    const email = document.getElementById("email").value.trim(), senha = document.getElementById("senha").value;
    if (!email || !senha) return aviso("Informe e-mail e senha.", "erro");
    try {
      const r = await api("/login", { method: "POST", body: { email, senha } });
      sessao = { token: r.token, usuario: r.usuario };
      sessionStorage.setItem("sf_token", r.token); sessionStorage.setItem("sf_user", JSON.stringify(r.usuario));
      location.hash = "#/inicio"; aviso(`Bem-vindo(a), ${r.usuario.nome.split(" ")[0]}!`);
    } catch (e) { aviso(e.message, "erro"); }
  };
}

async function telaCadastro() {
  app.innerHTML = `
  <div class="centro cartao">
    <h1>Criar conta</h1>
    <form id="f" novalidate>
      <label for="nome">Nome completo *</label><input id="nome" autocomplete="name">
      <label for="cpf">CPF *</label><input id="cpf" inputmode="numeric" maxlength="14" placeholder="000.000.000-00">
      <label for="sus">Cartão SUS</label><input id="sus" inputmode="numeric" maxlength="15" placeholder="15 dígitos (opcional)">
      <label for="tel">Telefone</label><input id="tel" inputmode="tel" placeholder="(31) 99999-0000">
      <label for="email">E-mail *</label><input id="email" type="email" autocomplete="email">
      <label for="senha">Senha * (mínimo 6 caracteres)</label><input id="senha" type="password" autocomplete="new-password">
      <button class="btn btn-bloco">Cadastrar</button>
    </form>
    <p class="centro-texto">Já tem conta? <a href="#/login">Entrar</a></p>
  </div>`;
  const campo = id => document.getElementById(id).value.trim();
  document.getElementById("f").onsubmit = async ev => {
    ev.preventDefault();
    const d = { nome: campo("nome"), cpf: campo("cpf"), cartao_sus: campo("sus"), telefone: campo("tel"), email: campo("email"), senha: document.getElementById("senha").value };
    // validações imediatas no navegador (o servidor valida de novo – RN02, RN05, RN06)
    if (!d.nome || !d.cpf || !d.email || !d.senha) return aviso("Preencha todos os campos obrigatórios.", "erro");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email)) return aviso("E-mail inválido.", "erro");
    if (d.senha.length < 6) return aviso("A senha deve ter pelo menos 6 caracteres.", "erro");
    try {
      const r = await api("/cadastro", { method: "POST", body: d });
      aviso(r.mensagem); location.hash = "#/login";
    } catch (e) { aviso(e.message, "erro"); }
  };
}

/* ---------- telas do paciente ---------- */
async function telaInicio() {
  const nome = sessao.usuario.nome.split(" ")[0];
  if (ehEquipe()) {
    const p = await api("/painel");
    app.innerHTML = `<h1>Painel da unidade</h1>
      <div class="numeros">
        <div class="numero"><b>${p.consultas_hoje}</b>Consultas hoje</div>
        <div class="numero alerta"><b>${p.faltas_hoje}</b>Faltas hoje</div>
      </div>
      <div class="cartao"><h3>Atalhos</h3><div class="acoes">
        <a class="btn" href="#/agenda">Agenda do dia</a>
        <a class="btn btn-contorno" href="#/gerenciar">Gerenciar agenda</a>
        ${sessao.usuario.perfil === "gestor" ? '<a class="btn btn-contorno" href="#/relatorio">Gerar relatório</a>' : ""}
      </div></div>`;
    return;
  }
  const lista = await api("/consultas");
  const agora = new Date().toISOString().slice(0, 10);
  const proxima = lista.filter(c => ["Agendada", "Confirmada"].includes(c.status) && c.data_hora.slice(0, 10) >= agora)
    .sort((a, b) => a.data_hora.localeCompare(b.data_hora))[0];
  app.innerHTML = `<h1>Olá, ${esc(nome)}</h1>
    <div class="cartao destaque-card">
      ${proxima ? `<small>Próxima consulta</small><h2>${esc(proxima.especialidade)}</h2>
        <div>${quando(proxima.data_hora)} · ${esc(proxima.profissional)}<br><small>${esc(proxima.unidade)}</small></div>
        <div style="margin-top:.5rem"><span class="selo ${proxima.status}">${proxima.status}</span></div>`
        : `<h2>Você não tem consultas marcadas</h2><small>Agende em menos de 3 minutos.</small>`}
      <div><a class="btn" href="#/agendar">Agendar consulta</a></div>
    </div>
    <div class="cartao"><h3>Avisos da unidade</h3><p>Campanha de vacinação até 15/12 <span class="selo" style="background:var(--destaque);color:#1f1300">Novo</span></p></div>`;
}

async function telaAgendar() {
  const [unidades, esps] = await Promise.all([api("/unidades"), api("/especialidades")]);
  app.innerHTML = `<h1>Agendar consulta</h1>
    <div class="cartao">
      <div class="linha">
        <div><label for="un">Unidade de saúde</label><select id="un"><option value="">Todas</option>${unidades.map(u => `<option value="${u.id_unidade}">${esc(u.nome)}</option>`).join("")}</select></div>
        <div><label for="esp">Especialidade</label><select id="esp"><option value="">Todas</option>${esps.map(e => `<option value="${e.id_especialidade}">${esc(e.nome)}</option>`).join("")}</select></div>
        <div><label for="data">Data</label><input id="data" type="date" min="${hoje()}"></div>
      </div>
      <h3 style="margin-top:1rem">Horários disponíveis</h3>
      <div id="lista" class="horarios"></div>
      <button class="btn btn-bloco" id="confirmar" disabled>Confirmar agendamento</button>
    </div>`;
  let escolhido = null;
  const confirmar = document.getElementById("confirmar");
  async function carregar() {
    escolhido = null; confirmar.disabled = true;
    const h = await api("/horarios" + qs({ unidade: un.value, especialidade: esp.value, data: data.value }));
    const lista = document.getElementById("lista");
    if (!h.length) { lista.innerHTML = `<div class="vazio">Nenhum horário disponível para este filtro.</div>`; return; }
    lista.innerHTML = h.map(x => `<button class="hora" data-id="${x.id_horario}"><span>${quando(x.data_hora)}</span><small>${esc(x.especialidade)} · ${esc(x.profissional)}<br>${esc(x.unidade)}</small></button>`).join("");
    lista.querySelectorAll(".hora").forEach(b => b.onclick = () => {
      lista.querySelectorAll(".hora").forEach(o => o.classList.remove("sel"));
      b.classList.add("sel"); escolhido = b.dataset.id; confirmar.disabled = false;
    });
  }
  [un, esp, data].forEach(el => el.onchange = () => carregar().catch(e => aviso(e.message, "erro")));
  confirmar.onclick = async () => {
    try { const r = await api("/consultas", { method: "POST", body: { id_horario: escolhido } }); aviso(r.mensagem); location.hash = "#/consultas"; }
    catch (e) { aviso(e.message, "erro"); carregar(); }     // se alguém pegou o horário antes, atualiza a lista
  };
  await carregar();
}

async function telaMinhasConsultas() {
  const lista = await api("/consultas");
  app.innerHTML = `<h1>Minhas consultas</h1>` + (lista.length ? lista.map(c => `
    <div class="item ${c.status}">
      <div class="info"><b>${esc(c.especialidade)}</b> <span class="selo ${c.status}">${c.status}</span>
        <small>${quando(c.data_hora)} · ${esc(c.profissional)} · ${esc(c.unidade)}</small></div>
      <div class="acoes">${["Agendada", "Confirmada"].includes(c.status) ? `<button class="btn btn-perigo btn-sm" data-cancelar="${c.id_consulta}">Cancelar</button>` : ""}</div>
    </div>`).join("") : `<div class="cartao vazio">Você ainda não tem consultas. <a href="#/agendar">Agende agora</a>.</div>`);
  app.querySelectorAll("[data-cancelar]").forEach(b => b.onclick = async () => {
    if (!confirm("Deseja realmente cancelar esta consulta?")) return;
    try { const r = await api(`/consultas/${b.dataset.cancelar}/cancelar`, { method: "POST" }); aviso(r.mensagem); telaMinhasConsultas(); }
    catch (e) { aviso(e.message, "erro"); }
  });
}

/* ---------- telas da equipe ---------- */
async function telaAgendaDoDia() {
  app.innerHTML = `<h1>Agenda</h1>
    <div class="cartao"><div class="linha">
      <div><label for="d">Data</label><input id="d" type="date" value="${hoje()}"></div>
      <div><label for="n">Paciente (nome)</label><input id="n" placeholder="Buscar por nome"></div>
      <div><label for="s">Status</label><select id="s"><option value="">Todos</option>${["Agendada", "Confirmada", "Realizada", "Faltou", "Cancelada"].map(s => `<option>${s}</option>`).join("")}</select></div>
    </div></div><div id="lista"></div>`;
  async function carregar() {
    const l = await api("/consultas" + qs({ data: d.value, nome: n.value.trim(), status: s.value }));
    document.getElementById("lista").innerHTML = l.length ? l.map(c => `
      <div class="item ${c.status}">
        <div class="info"><b>${c.data_hora.slice(11, 16)} · ${esc(c.paciente)}</b> <span class="selo ${c.status}">${c.status}</span>
          <small>${esc(c.especialidade)} · ${esc(c.profissional)} · CPF ${cpfMask(c.cpf)}</small></div>
        <div class="acoes">${c.status === "Cancelada" ? "" : `
          ${c.status === "Agendada" ? `<button class="btn btn-contorno btn-sm" data-st="Confirmada" data-id="${c.id_consulta}">Confirmar</button>` : ""}
          <button class="btn btn-sm" data-st="Realizada" data-id="${c.id_consulta}">Presente</button>
          <button class="btn btn-perigo btn-sm" data-st="Faltou" data-id="${c.id_consulta}">Falta</button>`}</div>
      </div>`).join("") : `<div class="cartao vazio">Nenhuma consulta encontrada.</div>`;
    document.querySelectorAll("[data-st]").forEach(b => b.onclick = async () => {
      try { const r = await api(`/consultas/${b.dataset.id}/status`, { method: "POST", body: { status: b.dataset.st } }); aviso(r.mensagem); carregar(); }
      catch (e) { aviso(e.message, "erro"); }
    });
  }
  [d, n, s].forEach(el => el.oninput = () => carregar().catch(e => aviso(e.message, "erro")));
  await carregar();
}

async function telaGerenciar() {
  const [profs, esps, unidades] = await Promise.all([api("/profissionais"), api("/especialidades"), api("/unidades")]);
  app.innerHTML = `<h1>Horários e profissionais</h1>
    <div class="cartao"><h3>Cadastrar horário</h3>
      <form id="fh" class="linha" novalidate>
        <div><label for="p">Profissional</label><select id="p">${profs.map(p => `<option value="${p.id_profissional}">${esc(p.nome)} – ${esc(p.especialidade)} (${esc(p.unidade)})</option>`).join("")}</select></div>
        <div><label for="dt">Data</label><input id="dt" type="date" min="${hoje()}"></div>
        <div><label for="hr">Hora</label><input id="hr" type="time"></div>
        <div><button class="btn">Adicionar horário</button></div>
      </form></div>
    <div class="cartao"><h3>Cadastrar profissional</h3>
      <form id="fp" class="linha" novalidate>
        <div><label for="pn">Nome</label><input id="pn"></div>
        <div><label for="pe">Especialidade</label><select id="pe">${esps.map(e => `<option value="${e.id_especialidade}">${esc(e.nome)}</option>`).join("")}</select></div>
        <div><label for="pu">Unidade</label><select id="pu">${unidades.map(u => `<option value="${u.id_unidade}">${esc(u.nome)}</option>`).join("")}</select></div>
        <div><button class="btn">Adicionar profissional</button></div>
      </form></div>
    <div class="cartao"><h3>Profissionais cadastrados</h3><div class="tabela-rolagem"><table>
      <tr><th>Nome</th><th>Especialidade</th><th>Unidade</th></tr>
      ${profs.map(p => `<tr><td>${esc(p.nome)}</td><td>${esc(p.especialidade)}</td><td>${esc(p.unidade)}</td></tr>`).join("")}</table></div></div>`;
  document.getElementById("fh").onsubmit = async ev => {
    ev.preventDefault();
    try { const r = await api("/horarios", { method: "POST", body: { id_profissional: p.value, data: dt.value, hora: hr.value } }); aviso(r.mensagem); }
    catch (e) { aviso(e.message, "erro"); }
  };
  document.getElementById("fp").onsubmit = async ev => {
    ev.preventDefault();
    try { const r = await api("/profissionais", { method: "POST", body: { nome: pn.value, id_especialidade: pe.value, id_unidade: pu.value } }); aviso(r.mensagem); telaGerenciar(); }
    catch (e) { aviso(e.message, "erro"); }
  };
}

async function telaPacientes() {
  app.innerHTML = `<h1>Usuários cadastrados</h1>
    <div class="cartao"><label for="busca">Pesquisar por nome</label><input id="busca" placeholder="Digite para filtrar…"></div>
    <div class="cartao tabela-rolagem"><table><thead><tr><th>Nome</th><th>CPF</th><th>Cartão SUS</th><th>Telefone</th><th>E-mail</th><th>Perfil</th></tr></thead><tbody id="corpo"></tbody></table></div>`;
  async function carregar() {
    const l = await api("/usuarios" + qs({ nome: busca.value.trim() }));
    document.getElementById("corpo").innerHTML = l.length ? l.map(u => `<tr><td>${esc(u.nome)}</td><td>${cpfMask(u.cpf)}</td><td>${esc(u.cartao_sus || "–")}</td><td>${esc(u.telefone || "–")}</td><td>${esc(u.email)}</td><td>${esc(u.perfil)}</td></tr>`).join("")
      : `<tr><td colspan="6" class="vazio">Nenhum usuário encontrado.</td></tr>`;
  }
  busca.oninput = () => carregar().catch(e => aviso(e.message, "erro"));
  await carregar();
}

async function telaRelatorio() {
  const d = new Date(), ini = new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10);
  const fimMes = new Date(d.getFullYear(), d.getMonth() + 1, 0).toISOString().slice(0, 10);
  app.innerHTML = `<h1>Relatório de consultas e faltas</h1>
    <div class="cartao no-print"><div class="linha">
      <div><label for="i">De</label><input id="i" type="date" value="${ini}"></div>
      <div><label for="f">Até</label><input id="f" type="date" value="${fimMes}"></div>
      <div><button class="btn" id="gerar">Gerar relatório</button></div>
      <div><button class="btn btn-contorno" id="imprimir">Imprimir / Salvar PDF</button></div>
    </div></div><div id="res"></div>`;
  document.getElementById("imprimir").onclick = () => window.print();
  document.getElementById("gerar").onclick = async () => {
    try {
      const r = await api("/relatorio" + qs({ inicio: i.value, fim: f.value }));
      const st = ["Agendada", "Confirmada", "Realizada", "Faltou", "Cancelada"];
      document.getElementById("res").innerHTML = `
        <div class="numeros">
          <div class="numero"><b>${r.total}</b>Consultas no período</div>
          <div class="numero"><b>${r.por_status.Realizada || 0}</b>Realizadas</div>
          <div class="numero alerta"><b>${r.por_status.Faltou || 0}</b>Faltas</div>
          <div class="numero alerta"><b>${r.taxa_faltas}%</b>Taxa de faltas</div>
        </div>
        <div class="cartao"><h3>Por status (${dataBR(r.periodo.inicio)} a ${dataBR(r.periodo.fim)})</h3>
          ${st.map(s => { const n = r.por_status[s] || 0, p = r.total ? n * 100 / r.total : 0; return `<div style="margin:.5rem 0"><div style="display:flex;justify-content:space-between"><span><span class="selo ${s}">${s}</span></span><b>${n}</b></div><div class="barra"><span style="width:${p}%"></span></div></div>`; }).join("")}</div>
        <div class="cartao tabela-rolagem"><h3>Por especialidade</h3><table><tr><th>Especialidade</th><th>Consultas</th><th>Faltas</th></tr>
          ${r.por_especialidade.length ? r.por_especialidade.map(e => `<tr><td>${esc(e.especialidade)}</td><td>${e.total}</td><td>${e.faltas}</td></tr>`).join("") : '<tr><td colspan="3" class="vazio">Sem dados no período.</td></tr>'}</table></div>`;
    } catch (e) { aviso(e.message, "erro"); }
  };
  document.getElementById("gerar").click();
}

navegar();
