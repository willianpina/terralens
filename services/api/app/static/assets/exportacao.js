/* Terralens · exportação de um único arquivo por ação.
   O modal confirma o formato e o recorte; o download só ocorre no
   clique de "Baixar arquivo", sempre um arquivo por ação. */
(function (global) {
  "use strict";

  var emCurso = false;
  var ultimoFim = 0;
  var toastTimer = 0;
  var ESPERA_DUPLO_CLIQUE_MS = 500;
  var modalEstado = null;
  var focoAnterior = null;
  var FORMATOS = [
    {
      id: "csv",
      titulo: "CSV",
      selo: "Planilha",
      descricao: "Planilha tabular para conferência e cruzamento.",
    },
    {
      id: "json",
      titulo: "JSON",
      selo: "API",
      descricao: "Dados estruturados com metadados, fontes e avisos.",
    },
    {
      id: "zip",
      titulo: "Pacote ZIP",
      selo: "CSV+JSON",
      descricao: "CSV e JSON juntos em um único arquivo, sem vários downloads.",
    },
  ];
  var TABELA_CRC = (function () {
    var tabela = new Uint32Array(256);
    var n;
    var c;
    var k;
    for (n = 0; n < 256; n += 1) {
      c = n;
      for (k = 0; k < 8; k += 1) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
      tabela[n] = c >>> 0;
    }
    return tabela;
  })();

  function crc32(bytes) {
    var c = 0xffffffff;
    var i;
    for (i = 0; i < bytes.length; i += 1) {
      c = TABELA_CRC[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  function u16(valor) {
    return new Uint8Array([valor & 0xff, (valor >>> 8) & 0xff]);
  }

  function u32(valor) {
    return new Uint8Array([
      valor & 0xff,
      (valor >>> 8) & 0xff,
      (valor >>> 16) & 0xff,
      (valor >>> 24) & 0xff,
    ]);
  }

  function concatenar(partes) {
    var total = 0;
    var i;
    var saida;
    var offset = 0;
    for (i = 0; i < partes.length; i += 1) total += partes[i].length;
    saida = new Uint8Array(total);
    for (i = 0; i < partes.length; i += 1) {
      saida.set(partes[i], offset);
      offset += partes[i].length;
    }
    return saida;
  }

  function textoUtf8(texto) {
    return new TextEncoder().encode(texto);
  }

  function garantirToast() {
    var caixa = document.getElementById("exportacao-toast");
    if (caixa) return caixa;
    caixa = document.createElement("div");
    caixa.id = "exportacao-toast";
    caixa.className = "exportacao-toast";
    caixa.setAttribute("role", "status");
    caixa.setAttribute("aria-live", "polite");
    caixa.hidden = true;
    document.body.appendChild(caixa);
    return caixa;
  }

  function mostrarToast(texto, tipo) {
    var caixa = garantirToast();
    caixa.hidden = false;
    caixa.dataset.tipo = tipo || "ok";
    caixa.textContent = texto;
    if (toastTimer) global.clearTimeout(toastTimer);
    toastTimer = global.setTimeout(function () {
      caixa.hidden = true;
    }, 4200);
  }

  function mimeDe(nome) {
    if (/\.csv$/i.test(nome)) return "text/csv";
    if (/\.json$/i.test(nome)) return "application/json";
    if (/\.zip$/i.test(nome)) return "application/zip";
    return "application/octet-stream";
  }

  function extensaoDe(nome) {
    var ponto = nome.lastIndexOf(".");
    return ponto >= 0 ? nome.slice(ponto) : "";
  }

  function pedirDestino(nome) {
    var mime = mimeDe(nome);
    var ext = extensaoDe(nome);
    var aceitar = {};
    if (typeof global.showSaveFilePicker !== "function") return null;
    aceitar[mime] = ext ? [ext] : [];
    try {
      return global.showSaveFilePicker({
        suggestedName: nome,
        types: [{ description: nome, accept: aceitar }],
      });
    } catch (e) {
      return null;
    }
  }

  function baixarBlobUnico(blob, nome) {
    var endereco = URL.createObjectURL(blob);
    var ligacao = document.createElement("a");
    ligacao.href = endereco;
    ligacao.download = nome;
    ligacao.rel = "noopener";
    ligacao.style.display = "none";
    document.body.appendChild(ligacao);
    ligacao.click();
    ligacao.remove();
    global.setTimeout(function () {
      URL.revokeObjectURL(endereco);
    }, 1500);
  }

  async function guardar(blob, nome, destinoPromessa) {
    if (destinoPromessa) {
      try {
        var destino = await destinoPromessa;
        var escrita = await destino.createWritable();
        await escrita.write(blob);
        await escrita.close();
        return;
      } catch (e) {
        if (e && e.name === "AbortError") throw e;
      }
    }
    baixarBlobUnico(blob, nome);
  }

  async function blobDeParte(parte) {
    if (parte.blob) return parte.blob;
    if (parte.texto != null) {
      return new Blob([parte.texto], { type: "text/plain;charset=utf-8" });
    }
    return new Blob([]);
  }

  async function empacotarZip(partes) {
    var agora = new Date();
    var hora =
      ((agora.getHours() & 0x1f) << 11) |
      ((agora.getMinutes() & 0x3f) << 5) |
      (Math.floor(agora.getSeconds() / 2) & 0x1f);
    var data =
      (((agora.getFullYear() - 1980) & 0x7f) << 9) |
      (((agora.getMonth() + 1) & 0xf) << 5) |
      (agora.getDate() & 0x1f);
    var locais = [];
    var centrais = [];
    var offset = 0;
    var i;
    for (i = 0; i < partes.length; i += 1) {
      var nomeBytes = textoUtf8(partes[i].nome);
      var blob = await blobDeParte(partes[i]);
      var dados = new Uint8Array(await blob.arrayBuffer());
      var crc = crc32(dados);
      var local = concatenar([
        u32(0x04034b50),
        u16(20),
        u16(0x0800),
        u16(0),
        u16(hora),
        u16(data),
        u32(crc),
        u32(dados.length),
        u32(dados.length),
        u16(nomeBytes.length),
        u16(0),
        nomeBytes,
        dados,
      ]);
      var central = concatenar([
        u32(0x02014b50),
        u16(20),
        u16(20),
        u16(0x0800),
        u16(0),
        u16(hora),
        u16(data),
        u32(crc),
        u32(dados.length),
        u32(dados.length),
        u16(nomeBytes.length),
        u16(0),
        u16(0),
        u16(0),
        u16(0),
        u32(0),
        u32(offset),
        nomeBytes,
      ]);
      locais.push(local);
      centrais.push(central);
      offset += local.length;
    }
    var diretorio = concatenar(centrais);
    var fim = concatenar([
      u32(0x06054b50),
      u16(0),
      u16(0),
      u16(partes.length),
      u16(partes.length),
      u32(diretorio.length),
      u32(offset),
      u16(0),
    ]);
    return new Blob([concatenar(locais.concat([diretorio, fim]))], {
      type: "application/zip",
    });
  }

  function botoesDe(ids) {
    return (ids || [])
      .map(function (id) {
        return document.getElementById(id);
      })
      .filter(Boolean);
  }

  function marcarOcupado(ids, ocupado, reabilitar) {
    botoesDe(ids).forEach(function (botao) {
      if (ocupado) {
        botao.dataset.exportacaoAntes = botao.disabled ? "1" : "0";
        botao.disabled = true;
        botao.setAttribute("aria-busy", "true");
      } else {
        var antes = botao.dataset.exportacaoAntes === "1";
        botao.disabled = typeof reabilitar === "function" ? !reabilitar() : antes;
        botao.removeAttribute("aria-busy");
        delete botao.dataset.exportacaoAntes;
      }
    });
    document.querySelectorAll(".exportacao").forEach(function (grupo) {
      grupo.classList.toggle("ocupada", ocupado);
    });
    var baixar = document.getElementById("exportacao-baixar");
    if (baixar) {
      baixar.disabled = ocupado;
      if (ocupado) baixar.setAttribute("aria-busy", "true");
      else baixar.removeAttribute("aria-busy");
    }
  }

  function executar(opcoes) {
    var destino;
    var agora = Date.now();
    if (emCurso) return Promise.resolve({ ok: false, ocupado: true });
    if (agora - ultimoFim < ESPERA_DUPLO_CLIQUE_MS) {
      return Promise.resolve({ ok: false, ocupado: true });
    }
    emCurso = true;
    destino = pedirDestino(opcoes.nome);
    marcarOcupado(opcoes.botoes, true);
    mostrarToast(opcoes.preparando || "Preparando o arquivo…", "curso");
    return Promise.resolve()
      .then(function () {
        return opcoes.obter();
      })
      .then(function (blob) {
        return guardar(blob, opcoes.nome, destino);
      })
      .then(function () {
        var texto = opcoes.sucesso || "Arquivo salvo: " + opcoes.nome;
        mostrarToast(texto, "ok");
        return { ok: true, nome: opcoes.nome };
      })
      .catch(function (erro) {
        if (erro && erro.name === "AbortError") {
          mostrarToast("Exportação cancelada.", "curso");
          return { ok: false, cancelado: true };
        }
        mostrarToast(
          opcoes.erro || "Não consegui gerar o arquivo. Tente de novo.",
          "erro"
        );
        return { ok: false, erro: true };
      })
      .then(function (resultado) {
        emCurso = false;
        ultimoFim = Date.now();
        global.setTimeout(function () {
          marcarOcupado(opcoes.botoes, false, opcoes.reabilitar);
        }, ESPERA_DUPLO_CLIQUE_MS);
        return resultado;
      });
  }

  function nomeDoFormato(prefixo, formato) {
    return prefixo + "." + formato;
  }

  function focaveis(raiz) {
    return Array.prototype.slice
      .call(
        raiz.querySelectorAll(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      )
      .filter(function (el) {
        return !el.hidden && el.getClientRects().length > 0;
      });
  }

  function garantirModal() {
    var raiz = document.getElementById("exportacao-modal");
    if (raiz) return raiz;
    raiz = document.createElement("div");
    raiz.id = "exportacao-modal";
    raiz.className = "exportacao-modal";
    raiz.hidden = true;
    raiz.innerHTML =
      '<div class="exportacao-modal-fundo" data-exportacao-fechar></div>' +
      '<div class="exportacao-modal-caixa" role="dialog" aria-modal="true" aria-labelledby="exportacao-modal-titulo">' +
      '<header class="exportacao-modal-topo">' +
      "<div>" +
      '<p class="exportacao-modal-kicker">Exportar dados</p>' +
      '<h2 id="exportacao-modal-titulo">Recorte pronto para arquivo</h2>' +
      "</div>" +
      '<button type="button" class="secundario exportacao-modal-fechar" data-exportacao-fechar aria-label="Fechar exportação">×</button>' +
      "</header>" +
      '<section class="exportacao-modal-bloco">' +
      "<h3>Recorte e rastreabilidade</h3>" +
      '<dl class="exportacao-modal-grade" id="exportacao-modal-meta"></dl>' +
      '<div class="exportacao-modal-fontes" id="exportacao-modal-fontes"></div>' +
      "</section>" +
      '<section class="exportacao-modal-bloco">' +
      "<h3>Seleção de formato</h3>" +
      '<div class="exportacao-modal-formatos" id="exportacao-modal-formatos" role="radiogroup" aria-label="Formato do arquivo"></div>' +
      "</section>" +
      '<p class="exportacao-modal-estado" id="exportacao-modal-estado" hidden></p>' +
      '<footer class="exportacao-modal-acoes">' +
      '<button type="button" class="secundario exportacao-modal-cancelar" data-exportacao-fechar>Cancelar</button>' +
      '<button type="button" class="exportacao-modal-baixar" id="exportacao-baixar">Baixar arquivo</button>' +
      "</footer>" +
      "</div>";
    document.body.appendChild(raiz);
    raiz.addEventListener("click", function (evento) {
      if (evento.target && evento.target.hasAttribute("data-exportacao-fechar")) {
        fecharModal();
      }
    });
    document.getElementById("exportacao-baixar").addEventListener("click", baixarDoModal);
    raiz.addEventListener("keydown", aoTecladoModal);
    return raiz;
  }

  function fontesDaMeta(meta) {
    if (!meta || !Array.isArray(meta.fontes)) return [];
    return meta.fontes.map(function (f) {
      return {
        nome: (f && f.nome) || "fonte",
        coletado_em: (f && f.coletado_em) || "",
        versao_do_dado: (f && f.versao_do_dado) || "",
      };
    });
  }

  function preencherFontes(lista) {
    var caixa = document.getElementById("exportacao-modal-fontes");
    if (!caixa) return;
    caixa.innerHTML = "";
    if (!lista.length) {
      var vazio = document.createElement("p");
      vazio.className = "exportacao-fontes-vazio";
      vazio.textContent = "Fontes não informadas neste recorte.";
      caixa.appendChild(vazio);
      return;
    }
    var detalhe = document.createElement("details");
    detalhe.className = "exportacao-fontes-detalhe";
    var resumo = document.createElement("summary");
    resumo.textContent =
      lista.length === 1
        ? "1 fonte no recorte · abrir tabela"
        : lista.length + " fontes no recorte · abrir tabela";
    var rolagem = document.createElement("div");
    rolagem.className = "exportacao-fontes-scroll";
    var tabela = document.createElement("table");
    tabela.className = "exportacao-fontes-tabela";
    var thead = document.createElement("thead");
    var cab = document.createElement("tr");
    ["Fonte", "Coletado em", "Versão do dado"].forEach(function (rotulo) {
      var th = document.createElement("th");
      th.scope = "col";
      th.textContent = rotulo;
      cab.appendChild(th);
    });
    thead.appendChild(cab);
    var tbody = document.createElement("tbody");
    lista.forEach(function (fonte) {
      var tr = document.createElement("tr");
      [fonte.nome, fonte.coletado_em || "não informado", fonte.versao_do_dado || "não informado"].forEach(
        function (texto, indice) {
          var td = document.createElement("td");
          if (indice === 0) td.className = "fonte-nome";
          td.textContent = texto;
          tr.appendChild(td);
        }
      );
      tbody.appendChild(tr);
    });
    tabela.appendChild(thead);
    tabela.appendChild(tbody);
    rolagem.appendChild(tabela);
    detalhe.appendChild(resumo);
    detalhe.appendChild(rolagem);
    caixa.appendChild(detalhe);
  }

  function preencherMeta(meta, nome) {
    var grade = document.getElementById("exportacao-modal-meta");
    var linhas = [["Registros", meta.registos || "não informado"]];
    if (meta.filtros) {
      linhas.push(["Filtros", meta.filtros]);
    }
    linhas.push(["Arquivo", nome]);
    grade.innerHTML = "";
    linhas.forEach(function (par) {
      var bloco = document.createElement("div");
      if (par[0] === "Arquivo") bloco.className = "exportacao-meta-larga";
      var dt = document.createElement("dt");
      var dd = document.createElement("dd");
      dt.textContent = par[0];
      dd.textContent = par[1];
      if (par[0] === "Arquivo") dd.id = "exportacao-modal-arquivo";
      bloco.appendChild(dt);
      bloco.appendChild(dd);
      grade.appendChild(bloco);
    });
    preencherFontes(fontesDaMeta(meta));
  }

  function desenharFormatos(formatoAtual) {
    var caixa = document.getElementById("exportacao-modal-formatos");
    caixa.innerHTML = "";
    FORMATOS.forEach(function (item) {
      var botao = document.createElement("button");
      botao.type = "button";
      botao.className = "secundario exportacao-formato";
      botao.setAttribute("role", "radio");
      botao.setAttribute("aria-checked", item.id === formatoAtual ? "true" : "false");
      botao.dataset.formato = item.id;
      botao.innerHTML =
        '<span class="exportacao-formato-topo"><b></b><small></small></span><span class="exportacao-formato-desc"></span>';
      botao.querySelector("b").textContent = item.titulo;
      botao.querySelector("small").textContent = item.selo;
      botao.querySelector(".exportacao-formato-desc").textContent = item.descricao;
      botao.addEventListener("click", function () {
        selecionarFormato(item.id);
      });
      caixa.appendChild(botao);
    });
  }

  function selecionarFormato(formato) {
    if (!modalEstado) return;
    modalEstado.formato = formato;
    document.querySelectorAll("#exportacao-modal-formatos .exportacao-formato").forEach(function (botao) {
      botao.setAttribute("aria-checked", botao.dataset.formato === formato ? "true" : "false");
    });
    var arquivo = document.getElementById("exportacao-modal-arquivo");
    if (arquivo) arquivo.textContent = nomeDoFormato(modalEstado.prefixo, formato);
  }

  function mostrarEstadoModal(texto, tipo) {
    var caixa = document.getElementById("exportacao-modal-estado");
    if (!caixa) return;
    caixa.hidden = !texto;
    caixa.dataset.tipo = tipo || "ok";
    caixa.textContent = texto || "";
  }

  function aoTecladoModal(evento) {
    var raiz = document.getElementById("exportacao-modal");
    var lista;
    var atual;
    var proximo;
    if (!raiz || raiz.hidden) return;
    if (evento.key === "Escape") {
      evento.preventDefault();
      fecharModal();
      return;
    }
    if (evento.key === "ArrowRight" || evento.key === "ArrowLeft" || evento.key === "ArrowDown" || evento.key === "ArrowUp") {
      if (!modalEstado) return;
      evento.preventDefault();
      proximo =
        evento.key === "ArrowRight" || evento.key === "ArrowDown"
          ? FORMATOS[(FORMATOS.findIndex(function (f) { return f.id === modalEstado.formato; }) + 1) % FORMATOS.length]
          : FORMATOS[(FORMATOS.findIndex(function (f) { return f.id === modalEstado.formato; }) + FORMATOS.length - 1) % FORMATOS.length];
      selecionarFormato(proximo.id);
      lista = raiz.querySelector('.exportacao-formato[data-formato="' + proximo.id + '"]');
      if (lista) lista.focus();
      return;
    }
    if (evento.key !== "Tab") return;
    lista = focaveis(raiz.querySelector(".exportacao-modal-caixa"));
    if (!lista.length) return;
    atual = lista.indexOf(document.activeElement);
    if (evento.shiftKey && (atual <= 0)) {
      evento.preventDefault();
      lista[lista.length - 1].focus();
    } else if (!evento.shiftKey && atual === lista.length - 1) {
      evento.preventDefault();
      lista[0].focus();
    }
  }

  function abrirModal(opcoes) {
    var raiz = garantirModal();
    var formato = opcoes.formato || "csv";
    var meta = typeof opcoes.meta === "function" ? opcoes.meta() : opcoes.meta || {};
    focoAnterior = document.activeElement;
    modalEstado = {
      prefixo: opcoes.prefixo,
      formato: formato,
      obter: opcoes.obter,
      empacotar: opcoes.empacotar,
      botoes: opcoes.botoes || [],
      reabilitar: opcoes.reabilitar,
      erro: opcoes.erro,
    };
    document.getElementById("exportacao-modal-titulo").textContent =
      opcoes.titulo || "Recorte pronto para arquivo";
    preencherMeta(meta, nomeDoFormato(opcoes.prefixo, formato));
    desenharFormatos(formato);
    mostrarEstadoModal("", "ok");
    raiz.hidden = false;
    document.body.classList.add("exportacao-modal-aberta");
    var escolhido = raiz.querySelector('.exportacao-formato[data-formato="' + formato + '"]');
    (escolhido || document.getElementById("exportacao-baixar")).focus();
  }

  function fecharModal() {
    var raiz = document.getElementById("exportacao-modal");
    if (!raiz || raiz.hidden) return;
    if (emCurso) return;
    raiz.hidden = true;
    document.body.classList.remove("exportacao-modal-aberta");
    modalEstado = null;
    if (focoAnterior && typeof focoAnterior.focus === "function") focoAnterior.focus();
  }

  function baixarDoModal() {
    var estado = modalEstado;
    var formato;
    var nome;
    if (!estado) return;
    formato = estado.formato;
    nome = nomeDoFormato(estado.prefixo, formato);
    mostrarEstadoModal("Preparando " + nome + "…", "curso");
    executar({
      nome: nome,
      botoes: estado.botoes,
      reabilitar: estado.reabilitar,
      preparando: "Preparando " + nome + "…",
      sucesso: "Arquivo salvo: " + nome,
      erro: estado.erro || "Não consegui gerar o arquivo. Tente de novo.",
      obter: function () {
        if (formato === "zip") return estado.empacotar();
        return estado.obter(formato);
      },
    }).then(function (resultado) {
      if (!modalEstado) return;
      if (resultado && resultado.ok) {
        mostrarEstadoModal("Arquivo salvo: " + nome, "ok");
        global.setTimeout(fecharModal, 900);
        return;
      }
      if (resultado && resultado.cancelado) {
        mostrarEstadoModal("Exportação cancelada.", "curso");
        return;
      }
      if (resultado && resultado.ocupado) return;
      mostrarEstadoModal(estado.erro || "Não consegui gerar o arquivo. Tente de novo.", "erro");
    });
  }

  global.TerralensExportacao = {
    executar: executar,
    empacotarZip: empacotarZip,
    mostrarToast: mostrarToast,
    abrirModal: abrirModal,
    fecharModal: fecharModal,
    emCurso: function () {
      return emCurso;
    },
  };
})(window);
