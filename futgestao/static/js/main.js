// FutGestão - site público
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const brl = (n) => Number(n).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

async function api(url, opts = {}) {
    const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opts });
    let data = null;
    try { data = await r.json(); } catch (_) { /* resposta sem corpo */ }
    if (!r.ok) throw { status: r.status, data };
    return data;
}

/* ---------- menu mobile ---------- */
const nav = $('#main-nav');
$('#menu-toggle').addEventListener('click', (e) => {
    const aberto = nav.classList.toggle('open');
    e.currentTarget.setAttribute('aria-expanded', aberto);
});
nav.addEventListener('click', (e) => { if (e.target.tagName === 'A') nav.classList.remove('open'); });

/* ---------- planos ---------- */
let planos = [];
let filtro = 'Todos';

function renderFiltros() {
    const cats = ['Todos', ...new Set(planos.map((p) => p.categoria))];
    $('#filtros').innerHTML = cats
        .map((c) => `<button type="button" class="chip ${c === filtro ? 'active' : ''}" data-cat="${esc(c)}">${esc(c)}</button>`)
        .join('');
}

function renderPlanos() {
    const lista = planos.filter((p) => filtro === 'Todos' || p.categoria === filtro);
    $('#lista-planos').innerHTML = lista.length
        ? lista.map((p) => {
            const esgotado = p.vagas < 1;
            const aviso = esgotado ? 'Esgotado' : p.vagas <= 3 ? `Últimas ${p.vagas} vagas` : `${p.vagas} vagas`;
            return `
            <article class="card plan">
                <span class="badge badge-info">${esc(p.categoria)}</span>
                <h3>${esc(p.nome)}</h3>
                <p>${esc(p.descricao)}</p>
                <div class="price">${brl(p.preco_mensal)}<small>/mês</small></div>
                <div class="vagas ${p.vagas <= 3 ? 'low' : ''}">${aviso}</div>
                <button class="btn btn-primary btn-block" data-plano="${p.id}" ${esgotado ? 'disabled' : ''}>Quero este plano</button>
            </article>`;
        }).join('')
        : '<p class="muted">Nenhum plano nesta categoria.</p>';
}

function renderSelect() {
    $('#p-plano').innerHTML = planos
        .map((p) => `<option value="${p.id}" ${p.vagas < 1 ? 'disabled' : ''}>${esc(p.nome)} - ${brl(p.preco_mensal)}/mês</option>`)
        .join('');
    atualizarTotal();
}

function atualizarTotal() {
    const p = planos.find((x) => x.id === Number($('#p-plano').value));
    const q = Math.min(12, Math.max(1, Number($('#p-qtd').value) || 1));
    $('#total-estimado').textContent = brl(p ? p.preco_mensal * q : 0);
}

async function carregarPlanos() {
    try {
        planos = await api('/api/planos');
        renderFiltros(); renderPlanos(); renderSelect();
    } catch (_) {
        $('#lista-planos').innerHTML = '<p class="muted">Não foi possível carregar os planos agora.</p>';
    }
}

$('#filtros').addEventListener('click', (e) => {
    const b = e.target.closest('[data-cat]');
    if (!b) return;
    filtro = b.dataset.cat; renderFiltros(); renderPlanos();
});
$('#lista-planos').addEventListener('click', (e) => {
    const b = e.target.closest('[data-plano]');
    if (!b) return;
    $('#p-plano').value = b.dataset.plano; atualizarTotal();
    $('#matricula').scrollIntoView({ behavior: 'smooth' });
    $('#p-nome').focus({ preventScroll: true });
});
$('#p-plano').addEventListener('change', atualizarTotal);
$('#p-qtd').addEventListener('input', atualizarTotal);

/* ---------- formulários ---------- */
function mostrarErros(form, erros = {}) {
    form.querySelectorAll('[data-erro]').forEach((el) => { el.textContent = erros[el.dataset.erro] || ''; });
}

function ligarFormulario(form, feedback, url, montar, sucesso) {
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        mostrarErros(form);
        feedback.className = 'form-feedback';
        feedback.textContent = '';
        const btn = form.querySelector('button[type=submit]');
        btn.disabled = true;
        try {
            const res = await api(url, { method: 'POST', body: JSON.stringify(montar(new FormData(form))) });
            feedback.classList.add('ok');
            feedback.textContent = sucesso(res);
            form.reset();
            if (url === '/api/pedidos') { await carregarPlanos(); }
        } catch (err) {
            mostrarErros(form, err.data && err.data.erros);
            feedback.classList.add('err');
            feedback.textContent = (err.data && err.data.erro) || 'Não foi possível enviar. Tente novamente.';
        } finally {
            btn.disabled = false;
        }
    });
}

ligarFormulario($('#form-pedido'), $('#feedback-pedido'), '/api/pedidos',
    (fd) => ({
        nome: fd.get('nome'), email: fd.get('email'), telefone: fd.get('telefone'),
        nome_atleta: fd.get('nome_atleta'), plano_id: Number(fd.get('plano_id')), quantidade: Number(fd.get('quantidade')),
    }),
    (r) => `Pedido #${r.id} registrado (${r.plano}, ${brl(r.total)}). Entraremos em contato!`);

ligarFormulario($('#form-contato'), $('#feedback-contato'), '/api/contatos',
    (fd) => ({ nome: fd.get('nome'), email: fd.get('email'), mensagem: fd.get('mensagem') }),
    () => 'Mensagem enviada! Responderemos em breve.');

/* ---------- chatbot ---------- */
const chat = $('#chat');
const corpo = $('#chat-body');
const historico = [];
let chatIniciado = false;

function addMsg(papel, texto) {
    const div = document.createElement('div');
    div.className = `msg ${papel}`;
    div.textContent = texto; // textContent: nunca interpreta HTML
    corpo.appendChild(div);
    corpo.scrollTop = corpo.scrollHeight;
    return div;
}

function abrirChat(abrir) {
    chat.hidden = !abrir;
    $('#chat-fab').hidden = abrir;
    if (abrir) {
        if (!chatIniciado) {
            chatIniciado = true;
            addMsg('bot', 'Fala, craque! Eu sou o Léo, o Capitão da CT Craques do Futuro. Posso ajudar com planos, preços, horários e matrícula. O que você quer saber?');
        }
        $('#chat-input').focus();
    }
}

async function enviar(texto) {
    addMsg('user', texto);
    const espera = addMsg('bot typing', 'Léo está digitando...');
    $('#chat-chips').hidden = true;
    try {
        const r = await api('/api/chat', { method: 'POST', body: JSON.stringify({ mensagem: texto, historico }) });
        espera.className = 'msg bot';
        espera.textContent = r.resposta;
        historico.push({ papel: 'user', texto }, { papel: 'bot', texto: r.resposta });
        $('#chat-modo').textContent = r.origem === 'gemini' ? 'Assistente com IA (Gemini)' : 'Assistente (modo offline)';
    } catch (err) {
        espera.className = 'msg bot';
        espera.textContent = err.status === 429 ? 'Calma, craque! Aguarde um instante e tente de novo.' : 'Tive um problema para responder agora. Tente pelo formulário de contato.';
    }
    corpo.scrollTop = corpo.scrollHeight;
}

$('#chat-fab').addEventListener('click', () => abrirChat(true));
$('#chat-close').addEventListener('click', () => abrirChat(false));
$('#chat-chips').addEventListener('click', (e) => { if (e.target.tagName === 'BUTTON') enviar(e.target.textContent); });
$('#chat-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const input = $('#chat-input');
    const t = input.value.trim();
    if (!t) return;
    input.value = '';
    enviar(t);
});

carregarPlanos();
