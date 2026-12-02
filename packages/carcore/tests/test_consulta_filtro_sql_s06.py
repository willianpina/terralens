"""S06 Fase 3: Filtro fechado, SQL parametrizado, injeção e sem rede."""

from __future__ import annotations

import ast
import re
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from carcore.consulta.filtros import Filtro
from carcore.consulta.sql import montar_consulta

ROOT = Path(__file__).resolve().parents[3]


def test_filtro_campo_desconhecido_422() -> None:
    with pytest.raises(ValidationError):
        Filtro.model_validate({"campo_que_nao_existe": 1})


def test_filtro_validacoes_intervalos_e_limite() -> None:
    with pytest.raises(ValidationError):
        Filtro(condicao_alterada_de=date(2026, 12, 31), condicao_alterada_ate=date(2026, 1, 1))
    with pytest.raises(ValidationError):
        Filtro(modulos_fiscais_min=10, modulos_fiscais_max=1)
    with pytest.raises(ValidationError):
        Filtro.model_validate({"sobreposicao_origem": ["ORIGEM INVENTADA"]})
    with pytest.raises(ValidationError):
        Filtro(limite=1001)
    with pytest.raises(ValidationError):
        Filtro.model_validate({"condicao_wfs": ["RÓTULO INVENTADO"]})
    with pytest.raises(ValidationError):
        Filtro.model_validate({"campos": ["nome_do_dono"]})


def test_sql_injecao_nao_aparece_no_texto() -> None:
    malicioso = "'; DROP TABLE imovel; --"
    filtro = Filtro(uf="MT", adesao_pra=malicioso)
    texto, params, _explicada = montar_consulta(filtro)
    assert malicioso not in texto
    assert "DROP TABLE" not in texto
    assert malicioso in params


def test_sql_so_tabelas_e_colunas_fechadas() -> None:
    filtro = Filtro(
        cod_municipio_ibge=["5107925"],
        condicao_grupo="analisado_com_pendencias",
        sobreposicao_origem=["TERRAS DA UNIÃO"],
        tem_app_a_recompor=True,
        tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        campos=["cod_imovel", "area_ha"],
    )
    texto, _params, _explicada = montar_consulta(filtro)
    tabelas = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+)", texto))
    assert tabelas <= {
        "imovel",
        "imovel_temas",
        "sobreposicao",
        "app_recompor",
        "alerta_mapbiomas_imovel",
        "alerta_mapbiomas",
    }
    for proibida in ("cpf", "cnpj", "nome", "dono", "proprietario", "des_tad"):
        assert proibida not in texto.lower()


def test_sql_estavel_mesmo_filtro() -> None:
    filtro = Filtro(cod_municipio_ibge=["5107925"], uf="MT")
    a = montar_consulta(filtro)
    b = montar_consulta(filtro)
    assert a == b


def test_sem_rede_imports_proibidos() -> None:
    proibidos = {"httpx", "carcore.fontes.mapbiomas_alerta"}
    alvos = [
        ROOT / "packages/carcore/carcore/consulta/filtros.py",
        ROOT / "packages/carcore/carcore/consulta/sql.py",
        ROOT / "packages/carcore/carcore/consulta/executar.py",
        ROOT / "packages/carcore/carcore/fatos/r13_mapbiomas.py",
    ]
    for path in alvos:
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        importados: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                importados.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                importados.add(node.module)
        assert not (importados & proibidos), (path, importados & proibidos)
        assert not any("ClienteMapBiomas" in n for n in importados)
        texto = path.read_text(encoding="utf-8")
        assert "ClienteMapBiomas" not in texto
