"""Motor de consulta Terralens (S06): filtro fechado e SQL parametrizado."""

from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro
from carcore.consulta.sql import montar_consulta

__all__ = ["Filtro", "consultar", "montar_consulta", "resumo_municipio"]
