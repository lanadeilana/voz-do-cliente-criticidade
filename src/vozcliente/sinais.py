"""Sinais por palavra-chave que entram na fila junto com o modelo.

As expressões foram escritas para português do Brasil, a partir do que aparece em avaliações de banco
digital. Para outro setor, vale revisar a lista antes de usar.
"""

import re

from .texto import norm

# quem conta que está esperando ganha um empurrão na fila
ESPERA = (r"desde (ontem|segunda|terca|quarta|quinta|sexta|sabado|domingo|o dia|dia \d)|"
          r"\d+\s*(dias|semanas|meses|horas)|(ha|faz|a) (dias|semanas|meses|um mes|uma semana)|"
          r"ninguem (responde|atende|resolve)|sem resposta|nao (me )?respond|aguardando|esperando|"
          r"ate (hoje|agora) nada")

# candidatos a intenção de sair; no TCC os 100 candidatos foram lidos um a um e 75 ficaram
SAIDA = (r"cancel|encerr|fechar (a |minha )?conta|exclu\w* (a |minha )?conta|desinstal|"
         r"(mudar|trocar|migrar) de (banco|app|conta)|outro banco|vou sair|nunca mais (uso|vou usar|usar)")


def relata_espera(texto):
    return bool(re.search(ESPERA, norm(texto)))


def fala_em_sair(texto):
    return bool(re.search(SAIDA, norm(texto)))
