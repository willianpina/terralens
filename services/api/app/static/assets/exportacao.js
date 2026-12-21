/* Terralens · exportação de um único arquivo por ação.
   Evita o pedido nativo do navegador para "baixar vários arquivos":
   cada clique gera no máximo um download, cliques simultâneos são
   ignorados e CSV+JSON saem juntos só dentro de um ZIP. */
(function (global) {
  "use strict";

  var emCurso = false;
  var ultimoFim = 0;
  var toastTimer = 0;
  var ESPERA_DUPLO_CLIQUE_MS = 500;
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
        /* Sem permissão de escrita: cai no download único do navegador. */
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
      ((Math.floor(agora.getSeconds() / 2) & 0x1f));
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
    var grupo = document.querySelector(".exportacao");
    if (grupo) grupo.classList.toggle("ocupada", ocupado);
  }

  function executar(opcoes) {
    var destino;
    var agora = Date.now();
    if (emCurso) return;
    if (agora - ultimoFim < ESPERA_DUPLO_CLIQUE_MS) return;
    emCurso = true;
    destino = pedirDestino(opcoes.nome);
    marcarOcupado(opcoes.botoes, true);
    mostrarToast(opcoes.preparando || "Preparando o arquivo…", "curso");
    Promise.resolve()
      .then(function () {
        return opcoes.obter();
      })
      .then(function (blob) {
        return guardar(blob, opcoes.nome, destino);
      })
      .then(function () {
        mostrarToast(opcoes.sucesso || "Arquivo transferido.", "ok");
      })
      .catch(function (erro) {
        if (erro && erro.name === "AbortError") {
          mostrarToast("Exportação cancelada.", "curso");
          return;
        }
        mostrarToast(
          opcoes.erro || "Não consegui gerar o arquivo. Tente de novo.",
          "erro"
        );
      })
      .then(function () {
        emCurso = false;
        ultimoFim = Date.now();
        global.setTimeout(function () {
          marcarOcupado(opcoes.botoes, false, opcoes.reabilitar);
        }, ESPERA_DUPLO_CLIQUE_MS);
      });
  }

  global.TerralensExportacao = {
    executar: executar,
    empacotarZip: empacotarZip,
    mostrarToast: mostrarToast,
    emCurso: function () {
      return emCurso;
    },
  };
})(window);
