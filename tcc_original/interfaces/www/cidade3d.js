/* Universo PicPay em 3D: a conta digital vista por dentro. A cidade fica sobre a tela inicial de um app,
   cada funcionalidade vira um prédio e cada janela é uma avaliação de até 3 estrelas.
   Usado pela apresentação e pelo Shiny. Precisa do three.min.js carregado antes. */
(function (global) {
  const NIVEIS = ["Alta", "Média", "Baixa"];
  const COR_NIVEL = [0xff4433, 0xffc845, 0x6f8a99];
  const COR_QUAD = {"Risco concentrado": "#f5a524", "Atrito de volume": "#4b95e6", "Monitorar": "#9aa9a2",
                    "Corrigir já": "#ff5a45", "Fora do mapa": "#6b7a80"};
  const POR_ANDAR = 16, LADO = 4, ANDAR = 1.0, ESPACO = 9;
  const NIVEL_TEXTO = ["dinheiro em risco", "não consegue usar", "incômodo"];
  const TITULO_NIVEL = ["Cliente com dinheiro em risco", "Cliente sem conseguir usar", "Cliente incomodado"];
  // nome de produto e ícone do telhado para cada tema do modelo
  const PRODUTO = {
    "Cartão / Crédito / Fatura": ["Cartão de crédito", "cartao"],
    "App / Acesso / Cadastro": ["Acesso ao app", "celular"],
    "Pix / Pagamentos / Transferências": ["Pix e transferências", "setas"],
    "Cofrinho / Investimentos / Rendimento": ["Cofrinho", "cofre"],
    "Segurança / Fraude relatada": ["Segurança e golpes", "escudo"],
    "Bloqueio / Encerramento da conta": ["Conta bloqueada", "cadeado"],
    "Suporte / Atendimento": ["Atendimento", "fone"],
    "Sem tema / fora do escopo": ["Outros assuntos", "balao"],
  };
  const produto = t => PRODUTO[t.tema] || [t.nome, "balao"];

  const CSS = `
  .cz{position:relative;width:100%;height:100%;display:flex;background:#08111d;color:#e8eef5;border-radius:18px;overflow:hidden;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif;text-align:left}
  .cz-palco{position:relative;flex:1;min-width:0;overflow:hidden}
  .cz-palco canvas{display:block;width:100%;height:100%;cursor:grab}
  .cz-palco canvas.cz-mao{cursor:pointer}
  .cz-topo{position:absolute;left:16px;top:14px;display:flex;gap:8px;z-index:2;flex-wrap:wrap}
  .cz-chip{border:1px solid rgba(255,255,255,.18);background:rgba(13,28,46,.82);color:#cfe0ee;border-radius:999px;padding:7px 14px;font-size:13px;font-weight:700;cursor:pointer;backdrop-filter:blur(6px)}
  .cz-chip.on{background:#11c76f;border-color:#11c76f;color:#04210f}
  .cz-botoes{position:absolute;right:14px;top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:8px;z-index:2}
  .cz-bt{width:38px;height:38px;border-radius:11px;border:1px solid rgba(255,255,255,.16);background:rgba(13,28,46,.85);color:#cfe0ee;font-size:16px;cursor:pointer}
  .cz-bt:hover,.cz-chip:hover{border-color:#11c76f}
  .cz-legenda{position:absolute;left:16px;bottom:12px;display:flex;gap:8px;z-index:2;flex-wrap:wrap}
  .cz-leg{background:rgba(13,28,46,.85);border:1px solid rgba(255,255,255,.12);border-radius:999px;padding:5px 12px;font-size:12.5px;color:#cfe0ee}
  .cz-leg i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
  .cz-rotulo{position:absolute;transform:translate(-50%,-100%);background:rgba(8,17,29,.86);border:1px solid rgba(255,255,255,.14);border-radius:10px;padding:5px 10px;font-size:12px;white-space:nowrap;pointer-events:auto;cursor:pointer;z-index:1;text-align:center;line-height:1.3}
  .cz-rotulo b{display:block;font-size:13.5px;color:#fff}
  .cz-rotulo span{color:#ff8a7a;font-weight:800}
  .cz-rotulo.sel{border-color:#11c76f;box-shadow:0 0 0 1px #11c76f}
  .cz-painel{width:330px;flex:none;background:linear-gradient(180deg,#0f2440,#0a1729);border-left:1px solid rgba(255,255,255,.08);padding:20px 20px 18px;overflow:auto;display:flex;flex-direction:column}
  .cz-k{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#7fe0ad;font-weight:800}
  .cz-h{font-size:23px;font-weight:850;margin-top:6px;line-height:1.15;color:#fff}
  .cz-sub{font-size:13px;color:#a9bccd;margin-top:6px;line-height:1.4}
  .cz-big{font-size:38px;font-weight:850;letter-spacing:-.02em;margin-top:12px}
  .cz-badge{display:inline-block;border-radius:999px;padding:4px 11px;font-size:12px;font-weight:800;margin-top:10px}
  .cz-grade{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
  .cz-caixa{border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:9px 11px}
  .cz-caixa small{display:block;font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:#8ea3b6;font-weight:800}
  .cz-caixa b{font-size:20px;color:#fff}
  .cz-texto{margin-top:14px;font-size:14px;line-height:1.5;color:#e8eef5;background:rgba(255,255,255,.05);border-radius:12px;padding:12px 13px}
  .cz-resp{margin-top:10px;font-size:12.5px;line-height:1.45;color:#b9c9d6;border:1px dashed rgba(255,255,255,.18);border-radius:12px;padding:10px 12px}
  .cz-resp b{display:block;color:#fff;font-size:11px;letter-spacing:.1em;text-transform:uppercase;margin-bottom:4px}
  .cz-dica{margin-top:auto;padding-top:14px;font-size:12px;color:#8ea3b6;line-height:1.4}
  .cz-acao{margin-top:12px;width:100%;border:0;border-radius:12px;padding:11px;background:#11c76f;color:#04210f;font-weight:800;font-size:14px;cursor:pointer}
  `;

  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]); }

  function criar(el, dados, opc) {
    opc = opc || {};
    if (!document.getElementById("cz-css")) {
      const s = document.createElement("style"); s.id = "cz-css"; s.textContent = CSS; document.head.appendChild(s);
    }
    el.innerHTML = `<div class="cz"><div class="cz-palco"><div class="cz-topo"></div><div class="cz-botoes">
      <button class="cz-bt" data-b="girar" title="Girar sozinho">⟳</button><button class="cz-bt" data-b="inicio" title="Voltar à vista geral">⌂</button>
      <button class="cz-bt" data-b="perto" title="Aproximar">+</button><button class="cz-bt" data-b="longe" title="Afastar">−</button></div>
      <div class="cz-legenda"></div></div><div class="cz-painel"></div></div>`;
    const palco = el.querySelector(".cz-palco"), painel = el.querySelector(".cz-painel");

    const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    renderer.setPixelRatio(Math.min(global.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    palco.insertBefore(renderer.domElement, palco.firstChild);

    const cena = new THREE.Scene();
    cena.background = new THREE.Color(0x08111d);
    cena.fog = new THREE.Fog(0x08111d, 90, 170);
    const camera = new THREE.PerspectiveCamera(34, 1, 0.5, 400);

    cena.add(new THREE.HemisphereLight(0xcfe3ff, 0x0b1626, 0.75));
    const sol = new THREE.DirectionalLight(0xffe6c8, 1.05);
    sol.position.set(30, 55, 35); sol.castShadow = true;
    sol.shadow.mapSize.set(2048, 2048);
    Object.assign(sol.shadow.camera, {left: -40, right: 40, top: 40, bottom: -40, near: 1, far: 160});
    cena.add(sol);

    const chao = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({color: 0x0a1626, roughness: 1}));
    chao.rotation.x = -Math.PI / 2; chao.position.y = -1.3; chao.receiveShadow = true; cena.add(chao);

    // o celular: corpo arredondado e a tela inicial desenhada num canvas
    const CEL_W = 44, CEL_D = 27, TELA_W = 41, TELA_D = 24;
    function retanguloArredondado(w, d, r) {
      const f = new THREE.Shape(), x = -w / 2, y = -d / 2;
      f.moveTo(x + r, y); f.lineTo(x + w - r, y); f.quadraticCurveTo(x + w, y, x + w, y + r);
      f.lineTo(x + w, y + d - r); f.quadraticCurveTo(x + w, y + d, x + w - r, y + d);
      f.lineTo(x + r, y + d); f.quadraticCurveTo(x, y + d, x, y + d - r);
      f.lineTo(x, y + r); f.quadraticCurveTo(x, y, x + r, y);
      return f;
    }
    const corpoCel = new THREE.Mesh(new THREE.ExtrudeGeometry(retanguloArredondado(CEL_W, CEL_D, 3.2), {depth: 1.2, bevelEnabled: true, bevelSize: 0.35, bevelThickness: 0.25, bevelSegments: 3}),
      new THREE.MeshStandardMaterial({color: 0x161d26, roughness: 0.35, metalness: 0.6}));
    corpoCel.rotation.x = -Math.PI / 2; corpoCel.position.y = -1.25; corpoCel.receiveShadow = true; cena.add(corpoCel);
    const telaCanvas = document.createElement("canvas"); telaCanvas.width = 2048; telaCanvas.height = Math.round(2048 * TELA_D / TELA_W);
    const telaTex = new THREE.CanvasTexture(telaCanvas);
    if ("colorSpace" in telaTex) telaTex.colorSpace = THREE.SRGBColorSpace; else telaTex.encoding = THREE.sRGBEncoding;
    telaTex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const tela3d = new THREE.Mesh(new THREE.PlaneGeometry(TELA_W, TELA_D),
      new THREE.MeshStandardMaterial({map: telaTex, emissive: 0xffffff, emissiveMap: telaTex, emissiveIntensity: 0.7, roughness: 0.6, transparent: true}));
    tela3d.rotation.x = -Math.PI / 2; tela3d.position.y = 0.2; tela3d.receiveShadow = true; cena.add(tela3d);

    function desenharTela(lugares) {
      const g = telaCanvas.getContext("2d"), W = telaCanvas.width, H = telaCanvas.height, px = W / TELA_W;
      const X = x => (x + TELA_W / 2) * px, Z = z => (z + TELA_D / 2) * px;
      g.clearRect(0, 0, W, H);
      g.save(); g.beginPath(); g.roundRect ? g.roundRect(0, 0, W, H, 2.2 * px) : g.rect(0, 0, W, H); g.clip();
      const fundo = g.createLinearGradient(0, 0, W, H); fundo.addColorStop(0, "#15603f"); fundo.addColorStop(0.55, "#12405a"); fundo.addColorStop(1, "#0e2c46");
      g.fillStyle = fundo; g.fillRect(0, 0, W, H);
      g.fillStyle = "rgba(255,255,255,.85)"; g.font = `600 ${0.62 * px}px -apple-system, Segoe UI, Arial, sans-serif`; g.textBaseline = "middle";
      g.fillText("9:41", 1.4 * px, 0.75 * px);
      g.textAlign = "right"; g.fillText("●●●  ▮▮▮", W - 1.4 * px, 0.75 * px); g.textAlign = "left";
      g.fillStyle = "#11c76f"; g.beginPath(); g.arc(2.0 * px, 2.55 * px, 0.7 * px, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#04210f"; g.font = `900 ${0.8 * px}px -apple-system, Segoe UI, Arial, sans-serif`; g.textAlign = "center"; g.fillText("P", 2.0 * px, 2.58 * px);
      g.textAlign = "left"; g.fillStyle = "#ffffff"; g.font = `700 ${0.85 * px}px -apple-system, Segoe UI, Arial, sans-serif`;
      g.fillText("Conta digital", 3.1 * px, 2.3 * px);
      g.fillStyle = "rgba(255,255,255,.7)"; g.font = `500 ${0.6 * px}px -apple-system, Segoe UI, Arial, sans-serif`;
      g.fillText("Saldo disponível  R$ •••••", 3.1 * px, 3.15 * px);
      g.textAlign = "right"; g.fillText("Funcionalidades da conta, do ponto de vista de quem avaliou", W - 1.4 * px, 2.7 * px);
      lugares.forEach(l => {
        const cx = X(l.x), cz = Z(l.z), lado = 6.2 * px;
        g.fillStyle = "rgba(255,255,255,.07)"; g.strokeStyle = "rgba(255,255,255,.22)"; g.lineWidth = 0.06 * px;
        g.beginPath(); g.roundRect ? g.roundRect(cx - lado / 2, cz - lado / 2, lado, lado, 1.3 * px) : g.rect(cx - lado / 2, cz - lado / 2, lado, lado); g.fill(); g.stroke();
        g.fillStyle = "#ffffff"; g.textAlign = "center"; g.font = `700 ${0.72 * px}px -apple-system, Segoe UI, Arial, sans-serif`;
        g.fillText(l.nome, cx, cz + lado / 2 + 0.65 * px);
      });
      g.fillStyle = "rgba(255,255,255,.55)"; g.beginPath(); g.roundRect ? g.roundRect(W / 2 - 4 * px, H - 0.8 * px, 8 * px, 0.28 * px, 0.14 * px) : g.rect(W / 2 - 4 * px, H - 0.8 * px, 8 * px, 0.28 * px); g.fill();
      g.restore();
      telaTex.needsUpdate = true;
    }

    // ícones simples no telhado, sem marca de ninguém
    function icone(tipo, mat) {
      const g = new THREE.Group(), escuro = new THREE.MeshStandardMaterial({color: 0x13202e, roughness: 0.5});
      const add = (geo, m, x, y, z, rx, ry, rz) => { const o = new THREE.Mesh(geo, m); o.position.set(x || 0, y || 0, z || 0); o.rotation.set(rx || 0, ry || 0, rz || 0); o.castShadow = true; g.add(o); return o; };
      if (tipo === "cartao") { add(new THREE.BoxGeometry(2.6, 1.65, 0.14), mat, 0, 1.05); add(new THREE.BoxGeometry(2.6, 0.3, 0.16), escuro, 0, 1.4); add(new THREE.BoxGeometry(0.5, 0.36, 0.17), new THREE.MeshStandardMaterial({color: 0xe7c46a, metalness: 0.6, roughness: 0.3}), -0.75, 0.85); }
      if (tipo === "celular") { add(new THREE.BoxGeometry(1.25, 2.3, 0.2), escuro, 0, 1.25); add(new THREE.BoxGeometry(1.05, 1.95, 0.05), mat, 0, 1.27, 0.11); }
      if (tipo === "setas") {
        add(new THREE.CylinderGeometry(0.16, 0.16, 1.8, 16), mat, -0.2, 1.4, 0, 0, 0, Math.PI / 2); add(new THREE.ConeGeometry(0.42, 0.7, 20), mat, 0.95, 1.4, 0, 0, 0, -Math.PI / 2);
        add(new THREE.CylinderGeometry(0.16, 0.16, 1.8, 16), mat, 0.2, 0.7, 0, 0, 0, Math.PI / 2); add(new THREE.ConeGeometry(0.42, 0.7, 20), mat, -0.95, 0.7, 0, 0, 0, Math.PI / 2);
      }
      if (tipo === "cofre") {
        const c = add(new THREE.SphereGeometry(0.95, 32, 20), mat, 0, 1.1); c.scale.set(1.25, 1, 1);
        add(new THREE.CylinderGeometry(0.32, 0.32, 0.3, 20), mat, 1.25, 1.12, 0, 0, 0, Math.PI / 2);
        [[-0.6, 0.4], [0.6, 0.4], [-0.6, -0.4], [0.6, -0.4]].forEach(([x, z]) => add(new THREE.CylinderGeometry(0.15, 0.15, 0.45, 12), mat, x, 0.3, z));
        add(new THREE.BoxGeometry(0.6, 0.06, 0.14), escuro, 0, 2.03); add(new THREE.CylinderGeometry(0.34, 0.34, 0.08, 24), new THREE.MeshStandardMaterial({color: 0xe7c46a, metalness: 0.6, roughness: 0.3}), 0, 2.3, 0, Math.PI / 2);
      }
      if (tipo === "escudo") {
        const f = new THREE.Shape(); f.moveTo(0, -1.15); f.quadraticCurveTo(1.1, -0.5, 1.0, 0.85); f.lineTo(0, 1.15); f.lineTo(-1.0, 0.85); f.quadraticCurveTo(-1.1, -0.5, 0, -1.15);
        add(new THREE.ExtrudeGeometry(f, {depth: 0.3, bevelEnabled: true, bevelSize: 0.06, bevelThickness: 0.06, bevelSegments: 2}), mat, 0, 1.3, -0.15);
        add(new THREE.BoxGeometry(0.22, 0.9, 0.1), escuro, 0, 1.3, 0.24); add(new THREE.BoxGeometry(0.9, 0.22, 0.1), escuro, 0, 1.45, 0.24);
      }
      if (tipo === "cadeado") { add(new THREE.BoxGeometry(1.7, 1.3, 0.7), mat, 0, 0.8); add(new THREE.TorusGeometry(0.55, 0.14, 12, 32, Math.PI), new THREE.MeshStandardMaterial({color: 0xc9d3dc, metalness: 0.7, roughness: 0.3}), 0, 1.45); add(new THREE.CylinderGeometry(0.16, 0.16, 0.1, 16), escuro, 0, 0.85, 0.36, Math.PI / 2); }
      if (tipo === "fone") {
        add(new THREE.TorusGeometry(0.9, 0.14, 12, 40, Math.PI), mat, 0, 1.2);
        add(new THREE.CylinderGeometry(0.42, 0.42, 0.35, 24), mat, -0.9, 1.0, 0, 0, 0, Math.PI / 2); add(new THREE.CylinderGeometry(0.42, 0.42, 0.35, 24), mat, 0.9, 1.0, 0, 0, 0, Math.PI / 2);
      }
      if (tipo === "balao") {
        const b = add(new THREE.SphereGeometry(1.0, 32, 20), mat, 0, 1.35); b.scale.set(1.3, 0.85, 0.5);
        add(new THREE.ConeGeometry(0.3, 0.7, 16), mat, -0.6, 0.55, 0, 0, 0, 0.6);
        [-0.45, 0, 0.45].forEach(x => add(new THREE.SphereGeometry(0.13, 12, 8), escuro, x, 1.35, 0.45));
      }
      return g;
    }

    let predios = [], selecionada = null, filtro = "todas", temaFoco = null;
    const corpoMat = new THREE.MeshStandardMaterial({color: 0xe7e1d6, roughness: 0.85});
    const lajeMat = new THREE.MeshStandardMaterial({color: 0xc8c0b2, roughness: 0.9});
    const janelaGeo = new THREE.BoxGeometry(0.62, 0.66, 0.08);
    const apagada = new THREE.Color(0x1a2b3d), cor = new THREE.Color();

    // destaque: a faixa do andar e a moldura da janela escolhida
    const faixa = new THREE.Mesh(new THREE.BoxGeometry(LADO + 0.5, ANDAR * 0.96, LADO + 0.5),
      new THREE.MeshBasicMaterial({color: 0xffffff, transparent: true, opacity: 0.16, depthWrite: false}));
    const faixaBorda = new THREE.LineSegments(new THREE.EdgesGeometry(faixa.geometry), new THREE.LineBasicMaterial({color: 0xffffff, transparent: true, opacity: 0.8}));
    faixa.add(faixaBorda);
    const moldura = new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.9, 0.04), new THREE.MeshBasicMaterial({color: 0xffffff}));
    faixa.visible = moldura.visible = false; cena.add(faixa); cena.add(moldura);

    const fantasmaMat = new THREE.MeshStandardMaterial({color: 0x9fb3c8, transparent: true, opacity: 0.05, depthWrite: false});
    let isolado = null;
    function fantasmas(k) {
      isolado = k;
      predios.forEach(p => {
        const some = k !== null && p.k !== k;
        p.corpo.material = some ? fantasmaMat : corpoMat;
        p.lajes.material = some ? fantasmaMat : lajeMat;
        p.teto.visible = !some;
        p.janelas.visible = !some;
        p.corpo.castShadow = p.lajes.castShadow = !some;
        p.rotulo.style.opacity = some ? "0" : "1";
      });
    }

    function lugarJanela(i) {
      const andar = Math.floor(i / POR_ANDAR), r = i % POR_ANDAR, face = Math.floor(r / 4), slot = r % 4;
      const u = -LADO / 2 + 0.55 + slot * ((LADO - 1.1) / 3), y = andar * ANDAR + 0.55, d = LADO / 2 + 0.03;
      if (face === 0) return {x: u, y, z: d, rot: 0};
      if (face === 1) return {x: d, y, z: -u, rot: Math.PI / 2};
      if (face === 2) return {x: -u, y, z: -d, rot: Math.PI};
      return {x: -d, y, z: u, rot: -Math.PI / 2};
    }

    function montar() {
      predios.forEach(p => { cena.remove(p.grupo); p.rotulo.remove(); });
      predios = [];
      const mat = new THREE.Matrix4(), q = new THREE.Quaternion(), eixo = new THREE.Vector3(0, 1, 0);
      // os temas com mais avaliações ficam na fileira de trás, para não esconder os baixos
      const ordem = dados.temas.map((t, k) => k).sort((a, b) => dados.temas[b].total - dados.temas[a].total);
      const lugares = [];
      dados.temas.forEach((t, k) => {
        const lista = [];
        dados.janelas.forEach((j, idx) => { if (j[0] === k) lista.push(idx); });
        const andares = Math.max(2, Math.ceil(lista.length / POR_ANDAR)), altura = andares * ANDAR + 0.4;
        const lugar = ordem.indexOf(k), col = lugar % 4, lin = Math.floor(lugar / 4);
        const grupo = new THREE.Group();
        grupo.position.set((col - 1.5) * ESPACO, 0.2, (lin - 0.5) * ESPACO * 1.15 + 0.8);
        lugares.push({x: grupo.position.x, z: grupo.position.z, nome: produto(t)[0]});
        const corpo = new THREE.Mesh(new THREE.BoxGeometry(LADO, altura, LADO), corpoMat);
        corpo.position.y = altura / 2; corpo.castShadow = corpo.receiveShadow = true; corpo.userData.tema = k;
        grupo.add(corpo);
        const lajes = new THREE.InstancedMesh(new THREE.BoxGeometry(LADO + 0.22, 0.09, LADO + 0.22), lajeMat, andares + 1);
        for (let a = 0; a <= andares; a++) { mat.makeTranslation(0, a * ANDAR + (a === andares ? 0.4 : 0), 0); lajes.setMatrixAt(a, mat); }
        lajes.castShadow = true; grupo.add(lajes);
        const tetoMat = new THREE.MeshStandardMaterial({color: new THREE.Color(COR_QUAD[t.quadrante] || "#6b7a80"), roughness: 0.45});
        const teto = icone(produto(t)[1], tetoMat);
        teto.position.y = altura + 0.15; grupo.add(teto);
        const vagas = andares * POR_ANDAR;
        const janelas = new THREE.InstancedMesh(janelaGeo, new THREE.MeshBasicMaterial({color: 0xffffff}), vagas);
        for (let i = 0; i < vagas; i++) {
          const l = lugarJanela(i);
          q.setFromAxisAngle(eixo, l.rot); mat.compose(new THREE.Vector3(l.x, l.y, l.z), q, new THREE.Vector3(1, 1, 1));
          janelas.setMatrixAt(i, mat); janelas.setColorAt(i, apagada);
        }
        janelas.userData = {tema: k, lista};
        grupo.add(janelas);
        cena.add(grupo);
        const rotulo = document.createElement("div");
        rotulo.className = "cz-rotulo";
        rotulo.innerHTML = `<b>${esc(produto(t)[0])}</b><span>${t.alta} Alta</span> · ${Math.round(t.pct_alta)}%`;
        rotulo.title = `${t.alta} previstas Alta de ${t.total} avaliações até 3★`;
        rotulo.onclick = () => escolherTema(k, true);
        palco.appendChild(rotulo);
        predios.push({grupo, corpo, lajes, teto, tetoMat, janelas, lista, altura, rotulo, tema: t, k});
      });
      desenharTela(lugares);
      pintar();
    }

    function passa(j) {
      if (filtro === "alta") return j[1] === 0;
      if (filtro === "cache") return j[8] === "limpe o cache";
      if (filtro === "espera") return j[9] === 1;
      if (filtro === "saida") return j[11] === 1;
      return true;
    }

    function pintar() {
      predios.forEach(p => {
        p.lista.forEach((idx, i) => {
          const j = dados.janelas[idx];
          cor.setHex(COR_NIVEL[j[1]]);
          if (!passa(j)) cor.lerp(apagada, 0.82);
          p.janelas.setColorAt(i, cor);
        });
        p.janelas.instanceColor.needsUpdate = true;
        p.rotulo.classList.toggle("sel", temaFoco === p.k);
      });
    }

    // câmera em órbita, sem dependência extra
    const alvo = new THREE.Vector3(0, 14, 0), alvoDest = alvo.clone();
    let teta = 0.55, fi = 1.05, raio = 86, raioDest = raio, tetaDest = null, fiDest = null, girando = !!opc.girar;
    function posCamera() {
      camera.position.set(alvo.x + raio * Math.sin(fi) * Math.sin(teta), alvo.y + raio * Math.cos(fi), alvo.z + raio * Math.sin(fi) * Math.cos(teta));
      camera.lookAt(alvo);
    }
    let arrastando = false, x0 = 0, y0 = 0, moveu = 0;
    const tela = renderer.domElement;
    tela.addEventListener("pointerdown", e => { tetaDest = fiDest = null; arrastando = true; x0 = e.clientX; y0 = e.clientY; moveu = 0; girando = false; tela.setPointerCapture(e.pointerId); });
    tela.addEventListener("pointermove", e => {
      if (arrastando) {
        const dx = e.clientX - x0, dy = e.clientY - y0; moveu += Math.abs(dx) + Math.abs(dy); x0 = e.clientX; y0 = e.clientY;
        teta -= dx * 0.006; fi = Math.min(1.42, Math.max(0.35, fi - dy * 0.005));
      } else {
        tela.classList.toggle("cz-mao", !!acerto(e));
      }
    });
    tela.addEventListener("pointerup", e => { arrastando = false; if (moveu < 6) clique(e); });
    tela.addEventListener("wheel", e => { e.preventDefault(); raioDest = Math.min(110, Math.max(14, raioDest * (e.deltaY > 0 ? 1.1 : 0.9))); girando = false; }, {passive: false});

    const raycaster = new THREE.Raycaster(), ponteiro = new THREE.Vector2();
    function acerto(e) {
      const r = tela.getBoundingClientRect();
      ponteiro.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      raycaster.setFromCamera(ponteiro, camera);
      const alvos = [];
      predios.forEach(p => { if (isolado === null || p.k === isolado) alvos.push(p.janelas, p.corpo); });
      const h = raycaster.intersectObjects(alvos, false)[0];
      if (!h) return null;
      if (h.object.isInstancedMesh) {
        const p = predios[h.object.userData.tema], idx = p.lista[h.instanceId];
        return idx === undefined ? {tema: p.k} : {tema: p.k, janela: idx, pos: h.instanceId};
      }
      return {tema: h.object.userData.tema};
    }
    function clique(e) {
      const a = acerto(e);
      if (!a) return;
      if (a.janela !== undefined) escolherJanela(a.janela, a.tema, a.pos);
      else escolherTema(a.tema, true);
    }

    function focar(k) {
      if (k === null) { alvoDest.set(0, 14, 0); raioDest = 86; fiDest = 1.05; return; }
      const p = predios[k];
      alvoDest.set(p.grupo.position.x, Math.min(p.altura * 0.55, 10), p.grupo.position.z);
      raioDest = Math.max(22, p.altura * 1.5 + 12);
    }

    function escolherTema(k, mexerCamera) {
      temaFoco = k; selecionada = null; faixa.visible = moldura.visible = false; fantasmas(null);
      if (mexerCamera) focar(k);
      pintar(); painelTema(k);
      if (opc.aoEscolherTema) opc.aoEscolherTema(dados.temas[k].tema);
    }

    function escolherJanela(idx, k, pos) {
      selecionada = idx; temaFoco = k;
      const p = predios[k], l = lugarJanela(pos), andar = Math.floor(pos / POR_ANDAR);
      faixa.position.set(p.grupo.position.x, andar * ANDAR + 0.5, p.grupo.position.z); faixa.visible = true;
      const ex = new THREE.Vector3(l.x, l.y, l.z).add(p.grupo.position);
      moldura.position.copy(ex); moldura.rotation.y = l.rot;
      moldura.position.x -= Math.sin(l.rot) * 0.02; moldura.position.z -= Math.cos(l.rot) * 0.02;
      moldura.visible = true;
      // a câmera vai até a janela, de frente para a fachada dela
      alvoDest.set(ex.x, ex.y, ex.z); raioDest = 24; tetaDest = l.rot; fiDest = 1.22; girando = false;
      fantasmas(k);
      pintar(); painelJanela(idx);
      if (opc.aoEscolherJanela) opc.aoEscolherJanela(dados.janelas[idx]);
    }

    function painelGeral() {
      const t = dados.temas, alta = t.reduce((s, x) => s + x.alta, 0), total = t.reduce((s, x) => s + x.total, 0);
      painel.innerHTML = `<div class="cz-k">Conta digital PicPay · por dentro</div><div class="cz-h">Cada janela é um cliente que avaliou</div>
        <div class="cz-sub">Cada prédio sobe de uma funcionalidade da conta, na tela inicial do app. São ${total.toLocaleString("pt-BR")} avaliações de até 3 estrelas, uma por janela, na cor da criticidade prevista pelo modelo.</div>
        <div class="cz-big" style="color:#ff8a7a">${alta}</div><div class="cz-sub" style="margin-top:2px">clientes com dinheiro em risco (previstos como Alta)</div>
        <div class="cz-dica">Clique num prédio para ver a funcionalidade, ou numa janela para ler o que o cliente escreveu. Arraste para girar; role para aproximar.</div>`;
    }
    function painelTema(k) {
      const t = dados.temas[k];
      painel.innerHTML = `<div class="cz-k">Funcionalidade da conta</div><div class="cz-h">${esc(produto(t)[0])}</div>
        <div class="cz-sub">Tema do modelo: ${esc(t.tema)}</div>
        <span class="cz-badge" style="background:${COR_QUAD[t.quadrante]}22;color:${COR_QUAD[t.quadrante]};border:1px solid ${COR_QUAD[t.quadrante]}66">${esc(t.quadrante)}</span>
        <div class="cz-grade"><div class="cz-caixa"><small>Previstas Alta</small><b>${t.alta}</b></div><div class="cz-caixa"><small>Do tema</small><b>${Math.round(t.pct_alta)}%</b></div>
        <div class="cz-caixa"><small>Clientes que avaliaram até 3★</small><b>${t.total}</b></div><div class="cz-caixa"><small>Tendência</small><b>${esc(t.tendencia)}</b></div>
        <div class="cz-caixa"><small>Alta esperando</small><b>${t.espera}</b></div><div class="cz-caixa"><small>Alta com “cache”</small><b>${t.cache}</b></div>
        <div class="cz-caixa" style="grid-column:1 / -1"><small>Dizem que vão sair (revisado à mão)</small><b>${t.saida || 0}</b></div></div>
        ${opc.textoAcao ? `<button class="cz-acao">${esc(opc.textoAcao)}</button>` : ""}
        <div class="cz-dica">Clique numa janela vermelha para ler um cliente com dinheiro em risco.</div>`;
      const b = painel.querySelector(".cz-acao"); if (b && opc.aoAcao) b.onclick = () => opc.aoAcao(t.tema);
    }
    function painelJanela(idx) {
      const j = dados.janelas[idx], nivel = NIVEIS[j[1]], c = "#" + COR_NIVEL[j[1]].toString(16).padStart(6, "0");
      const resp = j[7] >= 0 ? esc(dados.respostas[j[7]]) : j[7] === -2 ? "Não disponível na fonte pública da App Store." : "Sem resposta da empresa.";
      painel.innerHTML = `<div class="cz-k">${esc(produto(dados.temas[j[0]])[0])} · ${j[4] ? "App Store" : "Play Store"}</div>
        <div class="cz-h">${TITULO_NIVEL[j[1]]}</div>
        <div class="cz-sub"><span style="color:#ffc845">${"★".repeat(j[3])}</span><span style="color:#38506a">${"★".repeat(5 - j[3])}</span> · ${esc(j[5])}${j[9] ? " · relata espera" : ""}</div>
        ${j[11] ? `<span class="cz-badge" style="background:#ff8a7a22;color:#ffb3a8;border:1px solid #ff8a7a66;margin-right:6px">Diz que vai sair</span>` : ""}
        <span class="cz-badge" style="background:${c}22;color:${c};border:1px solid ${c}66">Prevista: ${nivel} · ${NIVEL_TEXTO[j[1]]}</span>
        <div class="cz-big" style="color:${c}">${j[2]}%</div><div class="cz-sub" style="margin-top:2px">chance de ser grave</div>
        <div class="cz-texto"><small style="display:block;font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:#8ea3b6;font-weight:800;margin-bottom:4px">O que o cliente escreveu</small>“${esc(j[6])}”</div>
        <div class="cz-resp"><b>Resposta recebida${j[8] && j[7] >= 0 ? " · " + esc(j[8]) : ""}</b>${resp}</div>
        <div class="cz-dica">Previsão do modelo, não confirmação: quem decide é o atendente.</div>`;
    }

    const filtros = [["todas", "Todas"], ["alta", "Só Alta"], ["cache", "Recebeu “limpe o cache”"], ["espera", "Relata espera"], ["saida", "Diz que vai sair"]];
    el.querySelector(".cz-topo").innerHTML = filtros.map(([f, t]) => `<button class="cz-chip${f === filtro ? " on" : ""}" data-f="${f}">${t}</button>`).join("");
    el.querySelectorAll(".cz-chip").forEach(b => b.onclick = () => { filtro = b.dataset.f; el.querySelectorAll(".cz-chip").forEach(x => x.classList.toggle("on", x === b)); pintar(); });
    function legenda() {
      const n = [0, 0, 0]; dados.janelas.forEach(j => n[j[1]]++);
      el.querySelector(".cz-legenda").innerHTML = NIVEIS.map((nv, i) => `<span class="cz-leg"><i style="background:#${COR_NIVEL[i].toString(16).padStart(6, "0")}"></i>${nv} · ${NIVEL_TEXTO[i]} <b>${n[i]}</b></span>`).join("");
    }
    el.querySelectorAll(".cz-bt").forEach(b => b.onclick = () => {
      if (b.dataset.b === "girar") girando = !girando;
      if (b.dataset.b === "inicio") { temaFoco = null; selecionada = null; faixa.visible = moldura.visible = false; fantasmas(null); focar(null); pintar(); painelGeral(); }
      if (b.dataset.b === "perto") raioDest = Math.max(14, raioDest * 0.8);
      if (b.dataset.b === "longe") raioDest = Math.min(110, raioDest * 1.25);
    });

    function tamanho() {
      const w = palco.clientWidth, h = palco.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
    }
    const obs = global.ResizeObserver ? new ResizeObserver(tamanho) : null;
    if (obs) obs.observe(palco); else global.addEventListener("resize", tamanho);

    // os prédios sobem na primeira vez que a cidade aparece
    let subida = 0, ativo = opc.ativo !== false, ultimo = performance.now(), parado = false;
    const v = new THREE.Vector3();
    function quadro(agora) {
      if (parado) return;
      requestAnimationFrame(quadro);
      const dt = Math.min(0.05, (agora - ultimo) / 1000); ultimo = agora;
      if (!ativo) return;
      if (subida < 1) { subida = Math.min(1, subida + dt / 1.4); const s = 1 - Math.pow(1 - subida, 3); predios.forEach(p => p.grupo.scale.y = Math.max(0.001, s)); }
      if (girando) teta += dt * 0.12;
      predios.forEach(p => { p.teto.rotation.y += dt * 0.5; });
      if (tetaDest !== null) { const d = Math.atan2(Math.sin(tetaDest - teta), Math.cos(tetaDest - teta)); teta += d * 0.08; if (Math.abs(d) < 0.002) tetaDest = null; }
      if (fiDest !== null) { fi += (fiDest - fi) * 0.08; if (Math.abs(fiDest - fi) < 0.002) fiDest = null; }
      alvo.lerp(alvoDest, 0.08); raio += (raioDest - raio) * 0.08;
      posCamera(); renderer.render(cena, camera);
      const r = tela.getBoundingClientRect(), box = palco.getBoundingClientRect(), esc2 = box.width / (palco.offsetWidth || box.width);
      predios.forEach(p => {
        v.set(p.grupo.position.x, p.altura * p.grupo.scale.y + 3.2, p.grupo.position.z).project(camera);
        const vis = v.z < 1 && subida > 0.6;
        p.rotulo.style.display = vis ? "" : "none";
        p.rotulo.style.left = ((v.x + 1) / 2 * r.width / esc2) + "px";
        p.rotulo.style.top = ((1 - v.y) / 2 * r.height / esc2) + "px";
      });
    }

    montar(); legenda(); painelGeral(); tamanho(); posCamera();
    requestAnimationFrame(quadro);

    return {
      ativar(sim) { ativo = sim; if (sim) { tamanho(); } },
      reiniciarSubida() { subida = 0; },
      filtrar(f) { const b = el.querySelector(`.cz-chip[data-f="${f}"]`); if (b) b.click(); },
      escolherTema(nome) { const k = dados.temas.findIndex(t => t.tema === nome || t.nome === nome || produto(t)[0] === nome); if (k >= 0) escolherTema(k, true); },
      escolherJanela(idx) { const j = dados.janelas[idx]; if (!j) return; const p = predios[j[0]]; escolherJanela(idx, j[0], p.lista.indexOf(idx)); },
      atualizar(novos) { dados = novos; isolado = null; temaFoco = null; selecionada = null; faixa.visible = moldura.visible = false; montar(); legenda(); painelGeral(); subida = 0; },
      destruir() { parado = true; if (obs) obs.disconnect(); renderer.dispose(); el.innerHTML = ""; },
    };
  }

  global.CidadePicPay = {criar};
})(window);
