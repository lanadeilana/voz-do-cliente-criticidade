"""Limpeza leve de texto de cliente."""

import re
import unicodedata

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_TELEFONE = re.compile(r"(\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}")
_CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
_ARROBA = re.compile(r"@\w{3,}")


def norm(texto):
    """Minúsculas e sem acento: review de loja vem com e sem acento misturado."""
    texto = unicodedata.normalize("NFKD", str(texto).lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def mascarar(texto):
    """Troca e-mail, CPF, telefone e @perfil por marcadores antes de publicar qualquer amostra."""
    texto = _EMAIL.sub("[email]", str(texto))
    texto = _CPF.sub("[cpf]", texto)
    texto = _TELEFONE.sub("[telefone]", texto)
    return _ARROBA.sub("[perfil]", texto)
