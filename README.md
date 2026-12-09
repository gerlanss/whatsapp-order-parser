# whatsapp-order-parser

**[☕ Support on Ko-fi](https://ko-fi.com/otimitare)**

WhatsApp order parser (pt-BR) — extract food-delivery orders from WhatsApp chat text into structured JSON.

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![stdlib only](https://img.shields.io/badge/deps-stdlib%20only-green)

WhatsApp order parser for pt-BR. It takes a chat in plain text (a `.txt`
file, a `--text` argument or `stdin`), extracts the order data and prints
structured JSON.

> **Scope:** the parser works only with text. There is no integration with
> real WhatsApp, no OCR, and no message sending.

## How to run

Requires Python 3.8+ (standard library only, no dependencies).

```bash
# From a conversation file
python parser.py tests/conversa_lanche.txt

# Passing the conversation directly as an argument
python parser.py --text "quero 2x hamburguer e 1 coca. Endereço: Rua A, 10"

# Via stdin
cat tests/conversa_pizza.txt | python parser.py

# Indented JSON (more readable)
python parser.py --pretty tests/conversa_lanche.txt
```

## Output format

```json
{
  "cliente": "Carlos",
  "itens": [
    {
      "nome": "X-Burguer",
      "quantidade": 2,
      "preco_unitario": 18.9,
      "subtotal": 37.8
    }
  ],
  "endereco": "Rua das Flores, 123, Centro, Boa Vista",
  "total": 52.8,
  "observacoes": null
}
```

| Field | Description |
|---|---|
| `cliente` | Customer name, when identifiable (`meu nome é ...`, `sou o/a ...` or the conversation sender). `null` if it cannot be identified. |
| `itens` | List of items, each with `nome`, `quantidade`, `preco_unitario` (in R$, or `null`) and `subtotal` (`quantidade × preco_unitario`, or `null`). |
| `endereco` | Delivery address, when provided. `null` otherwise. |
| `total` | Order total in R$: the explicit value from the conversation (`total R$ ...`), or the sum of the subtotals when every item has a price. `null` if it cannot be calculated. |
| `observacoes` | Order notes (`obs: ...`, `sem cebola`, etc.), joined with `; `. `null` if there are none. |

## What the parser understands

- Lines in the WhatsApp export format (`[09:15, 09/12/2026] Maria: ...`)
  or plain text.
- Quantities as numbers (`2x hamburguer`, `2 hamburguer`) and spelled out
  (`dois hamburgueres`, `uma pizza`).
- Prices in `R$ 18,90`, with subtotal calculation.
- Addresses marked by `endereço:`, `entrega`, `rua`, `av.`, `bairro`, etc.
- Notes marked by `obs:`, `sem ...`, `por favor`, etc.

## Tests

```bash
python test_parser.py
```

The script runs the parser on the 3 synthetic conversations in `tests/`
and checks the extracted fields:

| File | Scenario |
|---|---|
| `tests/conversa_lanche.txt` | Snack order with 2 items and an address (total computed from the subtotals) |
| `tests/conversa_pizza.txt` | Pizza order with an explicit total and the customer name |
| `tests/conversa_observacao.txt` | Order with a note and a spelled-out quantity |

## Limitations

- Heuristic parser, based on regular expressions: conversations outside
  the covered patterns may have items, address or total extracted
  partially or incorrectly.
- It cannot tell who is the customer and who is the attendant when the
  conversation does not include the name explicitly — it uses the first
  sender as the customer.
- It does not understand photos, audio, stickers or voice messages.
- Prices without `R$` are not always recognized as prices.
