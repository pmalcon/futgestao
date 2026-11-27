// FutGestão - painel da equipe (menu lateral, formação, chamada, financeiro)
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const brl = (n) => Number(n).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const dataBr = (s) => new Date(s.replace(' ', 'T') + 'Z').toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
const hoje = () => new Date().toLocaleDateString('sv');
const TITULOS = { painel: 'Painel Geral', atletas: 'Atletas & Turmas', formacao: 'Formação do Time', chamada: 'Beira de Campo', financeiro: 'Financeiro', planos: 'Planos', mensagens: 'Mensagens' };

let token = sessionStorage.getItem('adminToken') || '';
let pedidos = [], planos = [], tab = 'painel';
let esc_ = { formacao: '4-3-3', titulares: {}, atletas: [] }, sel = null, marcas = {};

async function api(url, opts = {}) {
    const r = await fetch(url, { ...opts, headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token, ...(opts.headers || {}) } });
    let data = null;
    try { data = await r.json(); } catch (_) { /* sem corpo */ }
    if (r.status === 401 || r.status === 503) { sair(data && data.erro); throw { status: r.status, data }; }
    if (!r.ok) throw { status: r.status, data };
    return data;
}
function toast(msg) {
    const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), 2600);
}
const falha = (e) => toast((e.data && e.data.erro) || 'Erro inesperado.');
function sair(msg) {
    token = ''; sessionStorage.removeItem('adminToken');
    $('#painel').hidden = true; $('#login').hidden = false; $('#login-erro').textContent = msg || '';
}
const wa = (tel, msg) => window.open(`https://wa.me/${tel.length <= 11 ? '55' : ''}${tel.replace(/\D/g, '')}?text=${encodeURIComponent(msg)}`, '_blank', 'noopener');
const st = (s) => `<span class="st st-${esc(s)}">${esc(s)}</span>`;
const ativos = () => pedidos.filter((p) => p.status !== 'cancelado');
const planoOpts = (todas) => (todas ? '<option value="">Todas as turmas</option>' : '') + planos.map((p) => `<option value="${p.id}">${esc(p.nome)}</option>`).join('');

/* ---------- painel, atletas, financeiro ---------- */
async function carregarResumo() {
    const r = await api('/api/resumo'), n = ativos().length;
    const m = [['Atletas ativos', n, 'user-graduate'], ['Receita (pagos)', brl(r.receita), 'money-bill-wave'],
        ['Mensalidades pendentes', n ? Math.round((r.pendentes / n) * 100) + '%' : '0%', 'circle-exclamation'], ['Mensagens', r.contatos, 'envelope']];
    $('#metricas').innerHTML = m.map(([t, v, i]) => `<div class="card metric metric-card"><div><h3>${t}</h3><div class="num">${esc(v)}</div></div><div class="metric-icon"><i class="fa-solid fa-${i}"></i></div></div>`).join('');
    $('#tb-resumo').innerHTML = r.por_plano.map((p) => `<tr><td>${esc(p.plano)}</td><td>${p.pedidos_pagos}</td><td>${brl(p.receita)}</td></tr>`).join('');
    $('#tb-ultimas').innerHTML = pedidos.slice(0, 5).map((p) => `<tr><td>${esc(p.nome_atleta)}</td><td>${esc(p.plano)}</td><td>${brl(p.total)}</td><td>${st(p.status)}</td></tr>`).join('');
}
function renderAtletas() {
    const q = $('#busca').value.toLowerCase(), pl = $('#filtro-plano').value, s = $('#filtro-status').value;
    const l = pedidos.filter((p) => (!pl || p.plano_id == pl) && (!s || p.status === s) &&
        (p.nome_atleta + ' ' + p.responsavel).toLowerCase().includes(q));
    $('#tb-atletas').innerHTML = l.length ? l.map((p) => `<tr>
        <td><strong>${esc(p.nome_atleta)}</strong></td><td>${esc(p.plano)}</td>
        <td>${esc(p.responsavel)}<br><small class="muted">${esc(p.email)}</small></td><td>${esc(p.telefone)}</td><td>${st(p.status)}</td>
        <td><div class="actions">
            <button class="btn btn-outline btn-sm" data-act="zap" data-id="${p.id}"><i class="fa-brands fa-whatsapp" style="color:#25D366"></i> WhatsApp</button>
            ${p.status !== 'cancelado' ? `<button class="btn btn-outline btn-sm" data-act="cancelado" data-id="${p.id}">Cancelar</button>` : `<button class="btn btn-danger btn-sm" data-act="excluir" data-id="${p.id}">Excluir</button>`}
        </div></td></tr>`).join('') : '<tr><td colspan="6" class="muted">Nenhum atleta.</td></tr>';
}
function renderFin() {
    $('#tb-fin').innerHTML = ativos().map((p) => `<tr>
        <td><strong>${esc(p.nome_atleta)}</strong><br><small class="muted">${esc(p.plano)}</small></td><td>${esc(p.responsavel)}</td>
        <td>${dataBr(p.data)}</td><td>${brl(p.total)}</td><td>${st(p.status)}</td>
        <td>${p.status === 'pendente' ? `<div class="actions"><button class="btn btn-primary btn-sm" data-act="pago" data-id="${p.id}">Marcar pago</button>
            <button class="btn btn-outline btn-sm" data-act="cobrar" data-id="${p.id}"><i class="fa-brands fa-whatsapp" style="color:#25D366"></i> Cobrar</button></div>` : '<span class="muted small">Em dia</span>'}</td></tr>`).join('')
        || '<tr><td colspan="6" class="muted">Sem mensalidades.</td></tr>';
}
async function carregarPlanos() {
    planos = await api('/api/admin/planos');
    ['#filtro-plano'].forEach((s) => { const v = $(s).value; $(s).innerHTML = planoOpts(true); $(s).value = v; });
    ['#f-plano', '#c-plano', '#a-plano'].forEach((s) => { const v = $(s).value; $(s).innerHTML = planoOpts(false); if (v) $(s).value = v; });
    $('#tb-planos').innerHTML = planos.map((p) => `<tr data-id="${p.id}"><td><strong>${esc(p.nome)}</strong></td><td>${esc(p.categoria)}</td>
        <td><input type="number" step="0.01" min="0.01" value="${p.preco_mensal}" data-f="preco" aria-label="Preço"></td>
        <td><input type="number" min="0" value="${p.vagas}" data-f="vagas" aria-label="Vagas"></td>
        <td><input type="checkbox" ${p.disponivel ? 'checked' : ''} data-f="disp" aria-label="Disponível" style="width:auto"></td>
        <td><div class="actions"><button class="btn btn-primary btn-sm" data-act="salvar-plano">Salvar</button><button class="btn btn-danger btn-sm" data-act="excluir-plano">Excluir</button></div></td></tr>`).join('');
}
async function carregarContatos() {
    const l = await api('/api/contatos');
    $('#tb-contatos').innerHTML = l.length ? l.map((c) => `<tr><td>${dataBr(c.criado_em)}</td><td>${esc(c.nome)}</td><td>${esc(c.email)}</td><td>${esc(c.mensagem)}</td>
        <td><button class="btn btn-danger btn-sm" data-act="excluir-contato" data-id="${c.id}">Excluir</button></td></tr>`).join('') : '<tr><td colspan="5" class="muted">Nenhuma mensagem.</td></tr>';
}
async function tudo() {
    [pedidos] = await Promise.all([api('/api/pedidos'), carregarPlanos(), carregarContatos()]);
    await carregarResumo(); renderAtletas(); renderFin();
    if (tab === 'formacao') await carregarFormacao();
    if (tab === 'chamada') await carregarChamada();
}

/* ---------- formação do time ---------- */
async function carregarFormacao() {
    const id = $('#f-plano').value; if (!id) return;
    esc_ = await api(`/api/escalacao/${id}`); sel = null;
    $('#f-formacao').value = esc_.formacao; desenharTime();
}
function desenharTime() {
    const linhas = [1, ...$('#f-formacao').value.split('-').map(Number)], tit = esc_.titulares, porId = Object.fromEntries(esc_.atletas.map((a) => [a.id, a]));
    let i = 0, html = '';
    linhas.forEach((m, r) => {
        for (let k = 0; k < m; k++, i++) {
            const a = porId[tit[i]], cls = (a ? 'cheio ' : '') + (sel && sel.slot === i ? 'sel' : '');
            html += `<button class="slot ${cls}" data-slot="${i}" style="left:${((k + 1) / (m + 1)) * 100}%;top:${92 - r * (84 / (linhas.length - 1))}%" aria-label="Posição ${i + 1}">
                <span class="dot">${a ? esc(a.nome[0]) : '+'}</span><span class="nm">${a ? esc(a.nome.split(' ')[0]) : ''}</span></button>`;
        }
    });
    $('#campo').innerHTML = html;
    const noTime = new Set(Object.values(tit)), res = esc_.atletas.filter((a) => !noTime.has(a.id));
    $('#f-cont').textContent = `${noTime.size} titulares · ${res.length} reservas`;
    $('#f-reservas').innerHTML = res.map((a) => `<button class="chip ${a.status === 'pendente' ? 'pend' : ''} ${sel && sel.atleta === a.id ? 'sel' : ''}" data-atleta="${a.id}">${esc(a.nome)}</button>`).join('')
        || '<span class="muted small">Sem atletas nesta turma.</span>';
}
function atribuir(slot, id) {
    for (const k in esc_.titulares) if (esc_.titulares[k] === id) delete esc_.titulares[k];
    esc_.titulares[slot] = id; sel = null;
}
function cliqueSlot(s) {
    const t = esc_.titulares;
    if (sel && sel.atleta) atribuir(s, sel.atleta);
    else if (sel && sel.slot !== undefined) {
        if (sel.slot === s) delete t[s];
        else { const a = t[sel.slot], b = t[s]; delete t[sel.slot]; delete t[s]; if (b) t[sel.slot] = b; if (a) t[s] = a; }
        sel = null;
    } else sel = { slot: s };
    desenharTime();
}
function cliqueAtleta(id) {
    if (sel && sel.slot !== undefined) atribuir(sel.slot, id);
    else sel = sel && sel.atleta === id ? null : { atleta: id };
    desenharTime();
}

/* ---------- chamada ---------- */
async function carregarChamada() {
    const id = $('#c-plano').value, data = $('#c-data').value; if (!id || !data) return;
    marcas = await api(`/api/presencas?data=${data}`);
    const l = ativos().filter((p) => p.plano_id == id).sort((a, b) => a.nome_atleta.localeCompare(b.nome_atleta));
    $('#c-lista').innerHTML = l.length ? l.map((p) => `<div class="att-item"><strong>${esc(p.nome_atleta)}</strong>
        <div class="actions"><button class="btn btn-outline btn-sm ${marcas[p.id] === true ? 'on-p' : ''}" data-act="presente" data-id="${p.id}"><i class="fa-solid fa-check"></i> Presente</button>
        <button class="btn btn-outline btn-sm ${marcas[p.id] === false ? 'on-a' : ''}" data-act="faltou" data-id="${p.id}"><i class="fa-solid fa-xmark"></i> Faltou</button></div></div>`).join('')
        : '<p class="muted">Nenhum atleta nesta turma.</p>';
}

/* ---------- navegação e eventos ---------- */
async function ir(t) {
    tab = t; $$('#menu button').forEach((b) => b.classList.toggle('active', b.dataset.tab === t));
    $$('.tab').forEach((s) => s.classList.toggle('active', s.id === `tab-${t}`)); $('#titulo').textContent = TITULOS[t];
    try { if (t === 'formacao') await carregarFormacao(); if (t === 'chamada') await carregarChamada(); } catch (e) { falha(e); }
}
document.addEventListener('click', async (e) => {
    const m = e.target.closest('#menu button'); if (m) return ir(m.dataset.tab);
    const sl = e.target.closest('[data-slot]'); if (sl) return cliqueSlot(+sl.dataset.slot);
    const ch = e.target.closest('[data-atleta]'); if (ch) return cliqueAtleta(+ch.dataset.atleta);
    const b = e.target.closest('[data-act]'); if (!b) return;
    const act = b.dataset.act, id = +b.dataset.id, ped = pedidos.find((p) => p.id === id);
    try {
        if (act === 'fechar') return ($('#modal').hidden = true);
        if (act === 'zap') return wa(ped.telefone, `Olá, ${ped.responsavel}! Aqui é da escolinha CT Craques do Futuro sobre o atleta ${ped.nome_atleta}.`);
        if (act === 'cobrar') return wa(ped.telefone, `Olá, ${ped.responsavel}! A mensalidade de ${ped.nome_atleta} (${ped.plano}), no valor de ${brl(ped.total)}, está pendente. Responda esta mensagem para receber a chave PIX.`);
        if (act === 'presente' || act === 'faltou') { marcas[id] = act === 'presente'; return carregarChamadaVisual(); }
        if (act === 'pago' || act === 'cancelado') { await api(`/api/pedidos/${id}`, { method: 'PATCH', body: JSON.stringify({ status: act }) }); toast('Status atualizado.'); }
        else if (act === 'excluir') { if (!confirm('Excluir este pedido cancelado?')) return; await api(`/api/pedidos/${id}`, { method: 'DELETE' }); toast('Pedido excluído.'); }
        else if (act === 'excluir-contato') { if (!confirm('Excluir esta mensagem?')) return; await api(`/api/contatos/${id}`, { method: 'DELETE' }); toast('Mensagem excluída.'); }
        else if (act === 'salvar-plano' || act === 'excluir-plano') {
            const tr = b.closest('tr'), pid = tr.dataset.id;
            if (act === 'excluir-plano') { if (!confirm('Excluir este plano?')) return; await api(`/api/planos/${pid}`, { method: 'DELETE' }); toast('Plano excluído.'); }
            else { await api(`/api/planos/${pid}`, { method: 'PUT', body: JSON.stringify({ preco_mensal: $('[data-f=preco]', tr).value, vagas: $('[data-f=vagas]', tr).value, disponivel: $('[data-f=disp]', tr).checked ? 1 : 0 }) }); toast('Plano atualizado.'); }
        }
        await tudo();
    } catch (err) { falha(err); }
});
function carregarChamadaVisual() { $$('#c-lista [data-act]').forEach((el) => { const v = marcas[el.dataset.id]; el.classList.toggle('on-p', el.dataset.act === 'presente' && v === true); el.classList.toggle('on-a', el.dataset.act === 'faltou' && v === false); }); }

['#busca', '#filtro-plano', '#filtro-status'].forEach((s) => $(s).addEventListener('input', renderAtletas));
$('#f-plano').addEventListener('change', () => carregarFormacao().catch(falha));
$('#f-formacao').addEventListener('change', () => { sel = null; desenharTime(); });
$('#f-limpar').addEventListener('click', () => { esc_.titulares = {}; sel = null; desenharTime(); });
$('#f-salvar').addEventListener('click', () => api(`/api/escalacao/${$('#f-plano').value}`, { method: 'PUT', body: JSON.stringify({ formacao: $('#f-formacao').value, titulares: esc_.titulares }) }).then(() => toast('Formação salva.')).catch(falha));
$('#c-plano').addEventListener('change', () => carregarChamada().catch(falha));
$('#c-data').addEventListener('change', () => carregarChamada().catch(falha));
$('#c-data').value = hoje();
$('#c-salvar').addEventListener('click', () => {
    const ids = new Set(ativos().filter((p) => p.plano_id == $('#c-plano').value).map((p) => String(p.id)));
    const out = Object.fromEntries(Object.entries(marcas).filter(([k]) => ids.has(k)));
    api('/api/presencas', { method: 'PUT', body: JSON.stringify({ data: $('#c-data').value, marcas: out }) }).then(() => toast('Chamada salva.')).catch(falha);
});
$('#btn-novo').addEventListener('click', () => { $('#a-erro').textContent = ''; $('#modal').hidden = false; });
$('#form-atleta').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
        await api('/api/pedidos', { method: 'POST', body: JSON.stringify({ ...Object.fromEntries(new FormData(e.target)), quantidade: 1 }) });
        e.target.reset(); $('#modal').hidden = true; toast('Atleta cadastrado (pendente).'); await tudo();
    } catch (err) { $('#a-erro').textContent = [(err.data && err.data.erro) || 'Erro.', ...Object.values((err.data && err.data.erros) || {})].join(' '); }
});
$('#form-plano').addEventListener('submit', async (e) => {
    e.preventDefault();
    try { await api('/api/planos', { method: 'POST', body: JSON.stringify(Object.fromEntries(new FormData(e.target))) }); e.target.reset(); toast('Plano cadastrado.'); await tudo(); }
    catch (err) { toast(((err.data && err.data.erro) || 'Erro.') + ' ' + Object.values((err.data && err.data.erros) || {}).join(' ')); }
});
$('#login-form').addEventListener('submit', async (e) => {
    e.preventDefault(); token = $('#token').value; $('#login-erro').textContent = '';
    try { await api('/api/resumo'); sessionStorage.setItem('adminToken', token); $('#login').hidden = true; $('#painel').hidden = false; $('#token').value = ''; await tudo(); }
    catch (err) { if (!$('#login-erro').textContent) $('#login-erro').textContent = 'Não foi possível entrar.'; }
});
$('#sair').addEventListener('click', () => sair());
if (token) api('/api/resumo').then(() => { $('#login').hidden = true; $('#painel').hidden = false; return tudo(); }).catch(() => {});
