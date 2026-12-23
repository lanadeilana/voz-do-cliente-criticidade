/* Fila de atendimento: a visão do atendente. Um caso por linha, do mais urgente para o menos urgente.
   Usada na apresentação e no Shiny: window.FilaAtendimento.criar(el, dados, opc).
   dados vem de criticidade.dados_fila_atendimento(); opc.aoCorrigir(caso, nivel) recebe as correções do atendente. */
(function () {
  const CSS = `
  .fa{display:flex;flex-direction:column;height:100%;min-height:0;background:#fff;border:1px solid #dce8e1;border-radius:20px;overflow:hidden;color:#0c1f17;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif;text-align:left}
  .fa *{box-sizing:border-box}
  .fa-top{display:flex;align-items:center;gap:18px;padding:14px 20px;border-bottom:1px solid #e6efe9;background:#f7fbf9}
  .fa-top .t b{display:block;font-size:19px}.fa-top .t span{font-size:13.5px;color:#71857b}
  .fa-kpis{margin-left:auto;display:flex;gap:10px}
  .fa-kpi{padding:7px 13px;border-radius:12px;background:#fff;border:1px solid #e1ebe5;font-size:13.5px;color:#3b5449;white-space:nowrap}
  .fa-kpi b{font-size:18px;color:#d93d2b;margin-right:4px}
  .fa-filtros{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:10px 20px;border-bottom:1px solid #e6efe9}
  .fa-filtros .rot{font-size:12px;font-weight:800;letter-spacing:.08em;color:#71857b;text-transform:uppercase;margin:0 2px 0 8px}
  .fa-filtros .rot:first-child{margin-left:0}
  .fa-chip{font:inherit;font-size:13.5px;font-weight:700;padding:6px 12px;border-radius:999px;border:1px solid #d3e2d9;background:#fff;color:#3b5449;cursor:pointer}
  .fa-chip.on{background:#0c1f17;border-color:#0c1f17;color:#fff}
  .fa-conta{margin-left:auto;font-size:13px;color:#71857b}
  .fa-corpo{flex:1;min-height:0;display:flex}
  .fa-lista{width:56%;overflow-y:auto;border-right:1px solid #e6efe9}
  .fa-item{display:grid;grid-template-columns:34px 104px 1fr;gap:12px;align-items:start;width:100%;padding:12px 18px;border:0;border-bottom:1px solid #eef3f0;background:#fff;text-align:left;font:inherit;color:inherit;cursor:pointer}
  .fa-item:hover{background:#f6faf8}.fa-item.on{background:#eef8f2;box-shadow:inset 4px 0 0 #11c76f}
  .fa-pos{font-size:15px;font-weight:800;color:#9aaba2;padding-top:3px;text-align:right}
  .fa-nivel{display:inline-flex;justify-content:center;padding:5px 0;border-radius:999px;font-size:13px;font-weight:800;width:100%}
  .fa-n-Alta{background:#fde6e2;color:#c0321f}.fa-n-Média{background:#fff0d8;color:#9a5a00}.fa-n-Baixa{background:#edf1ef;color:#56645d}
  .fa-meta{font-size:12.5px;color:#71857b;display:flex;gap:8px;flex-wrap:wrap;align-items:center}
  .fa-meta .est{color:#e3a008;letter-spacing:1px}
  .fa-trecho{font-size:14.5px;line-height:1.38;margin-top:3px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  .fa-selo{font-size:11.5px;font-weight:800;padding:2px 8px;border-radius:999px;background:#e4eefa;color:#2f78c4}
  .fa-selo.cache{background:#fde6e2;color:#c0321f}.fa-selo.sai{background:#0c1f17;color:#fff}.fa-selo.ok{background:#e2f7ea;color:#0a8f53}
  .fa-det{flex:1;min-width:0;overflow-y:auto;padding:16px 22px;display:flex;flex-direction:column;gap:10px}
  .fa-por{font-size:13.5px;color:#3b5449;background:#f7fbf9;border:1px solid #e1ebe5;border-radius:12px;padding:9px 12px;line-height:1.4}
  .fa-por b{color:#0c1f17}
  .fa-texto{font-size:16px;line-height:1.45}
  .fa-resp{border-radius:12px;background:#f3f6f4;padding:10px 13px;font-size:13.5px;line-height:1.45;color:#3b5449}
  .fa-resp b{display:block;font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:#71857b;margin-bottom:3px}
  .fa-passos{font-size:13.5px;color:#3b5449;line-height:1.5;padding-left:18px}
  .fa-acoes{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
  .fa-acao{font:inherit;font-size:13.5px;font-weight:800;padding:8px 13px;border-radius:10px;border:1px solid #cddbd3;background:#fff;color:#0c1f17;cursor:pointer}
  .fa-acao.ok{background:#11c76f;border-color:#11c76f;color:#04210f}
  .fa-reg{font-size:13px;color:#0a8f53;font-weight:700}
  .fa-vazio{padding:30px;color:#71857b;font-size:15px}
  .fa-sub{font-size:11.5px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#71857b}`;

  const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const est = n => "★".repeat(n) + `<span style="color:#d5ddd8">${"★".repeat(5 - n)}</span>`;
  const br = n => Number(n).toLocaleString("pt-BR");

  function criar(el, dados, opc = {}) {
    if (!document.getElementById("fa-css")) {
      const s = document.createElement("style"); s.id = "fa-css"; s.textContent = CSS; document.head.appendChild(s);
    }
    let D = dados;
    const estado = {nivel: "Alta", espera: false, tema: "Todos", sel: null};
    const correcoes = {};

    function filtrados() {
      return D.casos.filter(c => (estado.nivel === "Todas" || c.nivel === estado.nivel)
        && (!estado.espera || c.espera) && (estado.tema === "Todos" || c.tema === estado.tema));
    }

    function resposta(c) {
      if (c.resp === -2) return "Não disponível na fonte pública (App Store).";
      if (c.resp === -1) return "Sem resposta da empresa.";
      return D.respostas[c.resp];
    }

    function detalhe(c) {
      const det = el.querySelector(".fa-det");
      if (!c) { det.innerHTML = `<div class="fa-vazio">Nenhum caso neste filtro.</div>`; return; }
      const bonus = c.espera ? ` + <b>0,10</b> porque conta que está esperando` : "";
      const corr = correcoes[c.id];
      det.innerHTML = `
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span class="fa-nivel fa-n-${c.nivel}" style="width:auto;padding:6px 14px;font-size:15px">${c.nivel} prevista</span>
          ${c.espera ? `<span class="fa-selo">relata espera</span>` : ""}
          ${c.saida ? `<span class="fa-selo sai">diz que vai sair</span>` : ""}
          ${c.revisao ? `<span class="fa-selo ok">revisão humana: ${esc(c.revisao)}</span>` : ""}
        </div>
        <div class="fa-por">Por que está nesta posição: <b>${c.chance}%</b> de chance de ser grave${bonus}. Prioridade <b>${c.prioridade.toLocaleString("pt-BR")}</b>.</div>
        <div class="fa-meta"><span class="est">${est(c.nota)}</span><span>${esc(c.tema)}</span><span>${esc(c.loja)}</span><span>${esc(c.data)}</span></div>
        <div class="fa-texto">“${esc(c.texto)}”</div>
        <div class="fa-resp"><b>Resposta que recebeu${c.resp >= 0 ? ` · ${esc(c.tipo)}` : ""}</b>${esc(resposta(c))}</div>
        <div class="fa-sub">O que o atendente faz</div>
        <ol class="fa-passos"><li>Lê o relato e confere o nível.</li><li>Responde pelo caso, não pelo texto pronto; com dinheiro envolvido, procura o cliente.</li><li>Se discordar do modelo, corrige o nível. A correção fica registrada.</li></ol>
        <div class="fa-acoes">
          <button class="fa-acao ok" data-n="${c.nivel}">Confirmar ${c.nivel}</button>
          ${["Alta", "Média", "Baixa"].filter(n => n !== c.nivel).map(n => `<button class="fa-acao" data-n="${n}">É ${n}</button>`).join("")}
          <span class="fa-reg">${corr ? (corr === c.nivel ? "Nível confirmado e registrado." : `Correção registrada: ${c.nivel} → ${corr}.`) : ""}</span>
        </div>`;
      det.querySelectorAll(".fa-acao").forEach(b => b.onclick = () => {
        correcoes[c.id] = b.dataset.n;
        if (opc.aoCorrigir) opc.aoCorrigir(c, b.dataset.n);
        lista(); detalhe(c);
      });
    }

    function lista() {
      const f = filtrados();
      el.querySelector(".fa-conta").textContent = `${br(f.length)} casos neste filtro`;
      const L = el.querySelector(".fa-lista");
      L.innerHTML = f.slice(0, 150).map((c, i) => {
        const corr = correcoes[c.id];
        return `<button class="fa-item ${estado.sel === c.id ? "on" : ""}" data-id="${esc(c.id)}">
          <span class="fa-pos">${i + 1}</span>
          <span class="fa-nivel fa-n-${c.nivel}">${c.nivel} · ${c.chance}%</span>
          <span><span class="fa-meta"><span class="est">${est(c.nota)}</span><span>${esc(c.tema)}</span>
            ${c.espera ? `<span class="fa-selo">espera</span>` : ""}
            ${c.tipo === "limpe o cache" ? `<span class="fa-selo cache">recebeu “limpe o cache”</span>` : ""}
            ${c.saida ? `<span class="fa-selo sai">diz que vai sair</span>` : ""}
            ${corr ? `<span class="fa-selo ok">${corr === c.nivel ? "confirmado" : "corrigido: " + corr}</span>` : ""}</span>
          <span class="fa-trecho">${esc(c.texto)}</span></span></button>`;
      }).join("") || `<div class="fa-vazio">Nenhum caso neste filtro.</div>`;
      L.querySelectorAll(".fa-item").forEach(b => b.onclick = () => {
        estado.sel = b.dataset.id; lista(); detalhe(D.casos.find(c => c.id === estado.sel));
      });
      if (!f.some(c => c.id === estado.sel)) { estado.sel = f[0] ? f[0].id : null; if (f[0]) L.firstElementChild.classList.add("on"); detalhe(f[0]); }
    }

    function filtros() {
      const chips = (grupo, valores, atual) => valores.map(v =>
        `<button class="fa-chip ${v === atual ? "on" : ""}" data-g="${grupo}" data-v="${esc(v)}">${esc(v)}</button>`).join("");
      el.querySelector(".fa-filtros").innerHTML = `<span class="rot">Nível</span>${chips("nivel", ["Alta", "Todas"], estado.nivel)}
        <button class="fa-chip ${estado.espera ? "on" : ""}" data-g="espera">Só quem relata espera</button>
        <span class="rot">Tema</span>${chips("tema", ["Todos", ...D.temas], estado.tema)}<span class="fa-conta"></span>`;
      el.querySelectorAll(".fa-chip").forEach(b => b.onclick = () => {
        if (b.dataset.g === "espera") estado.espera = !estado.espera; else estado[b.dataset.g] = b.dataset.v;
        filtros(); lista();
      });
    }

    function montar() {
      const k = D.kpi;
      el.innerHTML = `<div class="fa">
        <div class="fa-top"><div class="t"><b>Fila de atendimento</b><span>Avaliações de até 3 estrelas, da mais urgente para a menos urgente</span></div>
          <div class="fa-kpis"><span class="fa-kpi"><b>${br(k.alta)}</b>previstas Alta</span><span class="fa-kpi"><b>${br(k.alta_espera)}</b>Alta relatando espera</span><span class="fa-kpi" style="color:#71857b">${br(k.total)} na fila</span></div></div>
        <div class="fa-filtros"></div>
        <div class="fa-corpo"><div class="fa-lista"></div><div class="fa-det"></div></div></div>`;
      filtros(); lista();
    }

    montar();
    return {
      atualizar(novos) { D = novos; estado.sel = null; montar(); },
      filtrar(mudancas) { Object.assign(estado, mudancas); filtros(); lista(); },
    };
  }

  window.FilaAtendimento = {criar};
})();
