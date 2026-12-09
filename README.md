# whatsapp-order-parser

**[☕ Apoie no Ko-fi](https://ko-fi.com/otimitare)**

WhatsApp order parser (pt-BR) — extract food-delivery orders from WhatsApp chat text into structured JSON. Parser de pedidos de WhatsApp em português: transforma conversa em texto em JSON com cliente, itens, endereço e total.

![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![stdlib only](https://img.shields.io/badge/deps-stdlib%20only-green)

Parser de pedidos de WhatsApp em pt-BR. Recebe uma conversa em texto puro
(arquivo `.txt`, argumento `--text` ou `stdin`), extrai os dados do pedido
e imprime um JSON estruturado.

> **Escopo:** o parser trabalha apenas com texto. Não há integração com o
> WhatsApp real, nem OCR, nem envio de mensagens.

## Como rodar

Requer Python 3.8+ (só biblioteca padrão, sem dependências).

```bash
# A partir de um arquivo de conversa
python parser.py tests/conversa_lanche.txt

# Passando a conversa direto como argumento
python parser.py --text "quero 2x hamburguer e 1 coca. Endereço: Rua A, 10"

# Via stdin
cat tests/conversa_pizza.txt | python parser.py

# JSON indentado (mais legível)
python parser.py --pretty tests/conversa_lanche.txt
```

## Formato de saída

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

| Campo | Descrição |
|---|---|
| `cliente` | Nome do cliente, quando identificável (`meu nome é ...`, `sou o/a ...` ou o remetente da conversa). `null` se não for possível identificar. |
| `itens` | Lista de itens, cada um com `nome`, `quantidade`, `preco_unitario` (em R$, ou `null`) e `subtotal` (`quantidade × preco_unitario`, ou `null`). |
| `endereco` | Endereço de entrega, quando informado. `null` caso contrário. |
| `total` | Total do pedido em R$: o valor explícito da conversa (`total R$ ...`), ou a soma dos subtotais quando todos os itens têm preço. `null` se não for possível calcular. |
| `observacoes` | Observações do pedido (`obs: ...`, `sem cebola`, etc.), unidas por `; `. `null` se não houver. |

## O que o parser entende

- Linhas no formato de exportação do WhatsApp (`[09:15, 09/12/2026] Maria: ...`)
  ou texto simples.
- Quantidades em número (`2x hamburguer`, `2 hamburguer`) e por extenso
  (`dois hamburgueres`, `uma pizza`).
- Preços em `R$ 18,90` e cálculo de subtotal.
- Endereço marcado por `endereço:`, `entrega`, `rua`, `av.`, `bairro`, etc.
- Observações marcadas por `obs:`, `sem ...`, `por favor`, etc.

## Testes

```bash
python test_parser.py
```

O script roda o parser nas 3 conversas sintéticas em `tests/` e verifica
os campos extraídos:

| Arquivo | Cenário |
|---|---|
| `tests/conversa_lanche.txt` | Pedido de lanche com 2 itens e endereço (total calculado dos subtotais) |
| `tests/conversa_pizza.txt` | Pedido de pizza com total explícito e nome do cliente |
| `tests/conversa_observacao.txt` | Pedido com observação e quantidade por extenso |

## Limitações

- Parser heurístico, baseado em expressões regulares: conversas fora dos
  padrões cobertos podem ter itens, endereço ou total extraídos de forma
  parcial ou incorreta.
- Não distingue quem é o cliente e quem é o atendente quando a conversa não
  traz o nome explícito — usa o primeiro remetente como cliente.
- Não entende fotos, áudios, figurinhas nem mensagens de voz.
- Preços sem `R$` nem sempre são reconhecidos como preço.
