#!/usr/bin/env python3
"""WhatsApp order parser (pt-BR).

Takes a chat in text form (file, stdin or --text), extracts the order
data and prints structured JSON:

    {"cliente": "...", "itens": [{"nome": "...", "quantidade": 2,
      "preco_unitario": null, "subtotal": null}], "endereco": "...",
     "total": 12.5, "observacoes": "..."}

Usage:
    python parser.py conversa.txt
    python parser.py --text "quero 2x hamburguer..."
    cat conversa.txt | python parser.py

No integration with real WhatsApp and no OCR: the input is plain text.
"""

import argparse
import json
import re
import sys

# Spelled-out quantities (pt-BR). The regex alternation lists the
# longest form first ("uma" before "um") so it does not match just the prefix.
NUMEROS_EXTENSO = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "três": 3,
    "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
    "nove": 9, "dez": 10, "onze": 11, "doze": 12,
}

# Regex alternation with the longest form first ("uma" before "um")
# so it does not match just the word prefix.
NUM_EXTENSO_RE = "|".join(sorted(NUMEROS_EXTENSO, key=len, reverse=True))

# Words indicating the line is about an order item.
PEDIDO_PREFIXOS = (
    "quero", "vou querer", "me ve", "me vê", "pode ser", "pode trazer",
    "manda", "pedido", "anota", "coloca", "adiciona", "mais",
)

# Words indicating the line is NOT an item (greeting, delivery, etc.).
NAO_ITEM = (
    "bom dia", "boa tarde", "boa noite", "oi", "ola", "olá", "tudo bem",
    "obrigado", "obrigada", "valeu", "beleza", "ok", "certo",
    "endereco", "endereço", "entrega", "total", "troco", "pagamento",
    "pix", "cartao", "cartão", "dinheiro", "obs", "observacao", "observação",
)

# Words indicating a delivery address.
ENDERECO_MARCADORES = (
    "endereco", "endereço", "entrega", "rua", "avenida", "av.", "travessa",
    "alameda", "bairro", "numero", "número", "nº", "casa", "apartamento",
    "apto", "cep",
)

# Words indicating an order note.
OBS_MARCADORES = (
    "obs", "observacao", "observação", "sem ", "sem cebola", "sem gelo",
    "sem pimenta", "bem passado", "mal passado", "ao ponto", "capricha",
    "por favor", "favor", "troco para", "troco de",
)


def _contem_marcador(texto, marcadores):
    """Checks whether the text contains a marker as a whole word/phrase.

    Uses word boundaries (not a plain substring) to avoid confusion,
    e.g. "oi" inside "dois" or "ola" inside "coca-cola".
    """
    return any(
        re.search(r"(?<!\w)" + re.escape(m.strip()) + r"(?!\w)", texto)
        for m in marcadores
    )


def _limpar_texto(texto):
    """Removes the timestamp/sender marks typical of a WhatsApp export.

    E.g. "[09:15, 09/12/2026] Maria: oi" -> ("Maria", "oi")
    """
    linhas = []
    remetente = None
    padrao = re.compile(
        r"^\s*(?:\[\d{1,2}:\d{2}(?:,\s*\d{1,2}/\d{1,2}/\d{2,4})?\]\s*)?"
        r"(?:([^:\[\]]{1,40}):\s*)?(.*)$"
    )
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        m = padrao.match(linha)
        if m:
            nome, conteudo = m.group(1), m.group(2).strip()
            # The prefix is only a sender if it looks like a name (no digits).
            # If it has digits ("quero 2x hamburguer. Endereço: ..."), the
            # whole line is content — the ":" was in the middle of the sentence.
            if nome and any(c.isdigit() for c in nome):
                linhas.append(linha)
            else:
                if nome and remetente is None:
                    remetente = nome.strip()
                if conteudo:
                    linhas.append(conteudo)
        else:
            linhas.append(linha)
    return remetente, linhas


def _parse_valor(texto):
    """Extracts a monetary value (R$ 12,50 / 12.50 / 12,50) as a float."""
    m = re.search(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}|\d+\.\d{2}|\d+)",
                  texto)
    if not m:
        return None
    valor = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(valor)
    except ValueError:
        return None


def _normalizar_nome_item(nome):
    """Cleans up an item name: strips trailing punctuation and extra spaces."""
    nome = nome.strip().strip("-–—•*\"'").strip()
    nome = re.sub(r"\s+", " ", nome)
    # Strips a leftover price at the end ("hamburguer 18,90").
    nome = re.sub(r"\s*(?:R\$\s*)?[\d.,]+\s*$", "", nome).strip()
    return nome


def _extrair_item(linha):
    """Tries to extract (quantity, name, preco_unitario) from a line.

    Returns None if the line does not look like an order item.
    """
    texto = linha.strip()
    baixo = texto.lower()

    # Greeting / address / total / payment lines are not items.
    if _contem_marcador(baixo, NAO_ITEM):
        return None

    preco = _parse_valor(texto)
    # Removes the price from the text before looking for quantity/name.
    sem_preco = re.sub(r"\s*[-–—]?\s*R\$\s*[\d.,]+", "", texto).strip()

    # "2x hamburguer", "2 x hamburguer", "2 hamburguer".
    m = re.match(r"^(\d+)\s*(?:x|un|unid\.?|unidades?)?\s+(.+)$",
                 sem_preco, re.IGNORECASE)
    if m:
        nome = _normalizar_nome_item(m.group(2))
        if nome and len(nome) >= 2:
            return int(m.group(1)), nome, preco

    # Spelled-out quantity: "dois hamburgueres", "uma pizza".
    m = re.match(r"^(" + NUM_EXTENSO_RE + r")\s+(.+)$",
                 sem_preco, re.IGNORECASE)
    if m:
        nome = _normalizar_nome_item(m.group(2))
        if nome and len(nome) >= 2:
            return NUMEROS_EXTENSO[m.group(1).lower()], nome, preco

    # Order continuation: "e uma coca-cola", "e 2 sucos", "mais um lanche".
    m = re.match(
        r"^(?:e|mais)\s+(\d+|" + NUM_EXTENSO_RE + r")\s*"
        r"(?:x\s*)?(.+)$", sem_preco, re.IGNORECASE)
    if m:
        qtd_txt = m.group(1).lower()
        qtd = int(qtd_txt) if qtd_txt.isdigit() else NUMEROS_EXTENSO[qtd_txt]
        nome = _normalizar_nome_item(m.group(2))
        if nome and len(nome) >= 2:
            return qtd, nome, preco

    # "quero um hamburguer", "vou querer dois hamburgueres".
    m = re.match(
        r"^(?:quero|vou querer|me v[eê]|pode ser|pode trazer|manda|anota|"
        r"coloca|adiciona)\s+(?:por favor,?\s*)?(.+)$",
        sem_preco, re.IGNORECASE)
    if m:
        resto = m.group(1).strip()
        qtd = 1
        # Quantity after the verb: "quero 2 hamburgueres",
        # "vou querer dois hamburgueres", "quero um suco".
        mq = re.match(r"^(\d+)\s*(?:x\s*)?(.+)$", resto)
        me = re.match(r"^(" + NUM_EXTENSO_RE + r")\s+(.+)$",
                      resto, re.IGNORECASE)
        if mq:
            qtd, resto = int(mq.group(1)), mq.group(2)
        elif me:
            qtd = NUMEROS_EXTENSO[me.group(1).lower()]
            resto = me.group(2)
        elif resto.lower().startswith(("um ", "uma ")):
            resto = resto.split(" ", 1)[1]
        nome = _normalizar_nome_item(resto)
        # Ignores orders that are too vague ("quero pedir", "quero um lanche").
        if nome and len(nome) >= 3 and nome.lower() not in ("pedir", "fazer um pedido"):
            return qtd, nome, preco

    # "hamburguer - R$ 18,90" (item with a price but no explicit quantity).
    if preco is not None:
        nome = _normalizar_nome_item(sem_preco)
        if nome and len(nome) >= 3:
            return 1, nome, preco

    return None


def _extrair_cliente(linhas, remetente):
    """Identifies the customer name, if any."""
    for linha in linhas:
        m = re.search(
            r"(?:meu nome [eé]|sou (?:o|a)|aqui [eé] (?:o|a)|me chamo)\s+"
            r"([A-ZÀ-Ú][a-zà-ú]+(?:\s+[A-ZÀ-Ú][a-zà-ú]+)?)",
            linha)
        if m:
            return m.group(1).strip()
    # No explicit name: uses the conversation sender, unless it is the business.
    if remetente and remetente.lower() not in (
            "loja", "lanchonete", "pizzaria", "restaurante", "atendente",
            "pedidos", "delivery"):
        return remetente
    return None


def parse_pedido(texto):
    """Extracts the order data from a chat in text form. Returns a dict."""
    remetente, linhas = _limpar_texto(texto)

    # A single line may join the order and the address/total
    # ("quero 2x hamburguer. Endereço: Rua A, 10"): splits at the period
    # when the following part starts with a known marker.
    linhas_quebradas = []
    for linha in linhas:
        partes = re.split(
            r"\.\s+(?=(?:endere[cç]o|entrega|total|obs|observa[cç][aã]o|"
            r"pagamento|troco|meu nome))", linha, flags=re.IGNORECASE)
        linhas_quebradas.extend(p.strip() for p in partes if p.strip())
    linhas = linhas_quebradas

    itens = []
    endereco = None
    total = None
    observacoes = []

    for linha in linhas:
        baixo = linha.lower()

        # Order total.
        if "total" in baixo:
            valor = _parse_valor(linha)
            if valor is not None:
                total = valor
                continue

        # Delivery address.
        if _contem_marcador(baixo, ENDERECO_MARCADORES):
            endereco = re.sub(
                r"^(?:endere[cç]o|entrega|para entrega|meu endere[cç]o)"
                r"[:\s]*", "", linha, flags=re.IGNORECASE).strip(" :")
            endereco = re.sub(r"^(?:na|no|em|para)\s+", "", endereco,
                              flags=re.IGNORECASE).strip() or None
            continue

        # Notes.
        if _contem_marcador(baixo, OBS_MARCADORES):
            obs = re.sub(r"^(?:obs|observa[cç][aã]o)[:\s]*", "",
                         linha, flags=re.IGNORECASE).strip()
            if obs:
                observacoes.append(obs)
            continue

        # Order items. One line may carry more than one item
        # ("quero 2x hamburguer e 1 coca"): tries splitting on " e ".
        itens_linha = []
        partes = re.split(r"\s+e\s+", linha)
        if len(partes) > 1:
            extraidos = [_extrair_item(p) for p in partes]
            if sum(1 for i in extraidos if i) >= 2:
                itens_linha = [i for i in extraidos if i]
        if not itens_linha:
            item = _extrair_item(linha)
            if item:
                itens_linha = [item]
        for qtd, nome, preco in itens_linha:
            itens.append({
                "nome": nome,
                "quantidade": qtd,
                "preco_unitario": preco,
                "subtotal": round(qtd * preco, 2) if preco is not None else None,
            })

    # If no explicit total was given, sums the known subtotals.
    if total is None and itens and all(i["subtotal"] is not None for i in itens):
        total = round(sum(i["subtotal"] for i in itens), 2)

    return {
        "cliente": _extrair_cliente(linhas, remetente),
        "itens": itens,
        "endereco": endereco,
        "total": total,
        "observacoes": "; ".join(observacoes) if observacoes else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="WhatsApp order parser (pt-BR). "
                    "Extracts items, address, total, customer and notes "
                    "from a chat in text form and prints JSON.")
    parser.add_argument("arquivo", nargs="?",
                        help=".txt file with the conversation")
    parser.add_argument("--text", dest="texto", default=None,
                        help="conversation passed directly as an argument")
    parser.add_argument("--pretty", action="store_true",
                        help="prints the JSON indented")
    args = parser.parse_args(argv)

    if args.texto is not None:
        texto = args.texto
    elif args.arquivo:
        with open(args.arquivo, encoding="utf-8") as f:
            texto = f.read()
    else:
        texto = sys.stdin.read()

    if not texto.strip():
        print("No conversation provided. Use a file, --text, or stdin.",
              file=sys.stderr)
        return 1

    resultado = parse_pedido(texto)
    print(json.dumps(resultado, ensure_ascii=False,
                     indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
