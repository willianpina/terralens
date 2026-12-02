"""Motor de consulta Terralens (S06): filtro fechado e SQL parametrizado."""

from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro
from carcore.consulta.sql import FragmentosConsulta, montar_consulta, montar_fragmentos

__all__ = [
    "Filtro",
    "FragmentosConsulta",
    "consultar",
    "montar_consulta",
    "montar_fragmentos",
    "resumo_municipio",
]
