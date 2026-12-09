#!/usr/bin/env python3
"""Testes do parser de pedidos de WhatsApp.

Roda o parser nas conversas sintéticas em tests/ e verifica os campos
extraídos. Uso:

    python test_parser.py
"""

import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
PARSER = BASE / "parser.py"

# (arquivo, verificações esperadas)
# Cada verificação é (caminho no JSON, valor esperado ou função de checagem).
CASOS = [
    (
        "tests/conversa_lanche.txt",
        "Pedido de lanche: 2 itens com preço, endereço, sem total explícito",
        [
            ("cliente", "Carlos"),
            ("itens", lambda itens: len(itens) == 2),
            ("itens", lambda itens: any(
                i["nome"].lower().startswith("x-burguer")
                and i["quantidade"] == 2
                and i["preco_unitario"] == 18.9
                and i["subtotal"] == 37.8 for i in itens)),
            ("itens", lambda itens: any(
                "batata frita" in i["nome"].lower()
                and i["quantidade"] == 1
                and i["preco_unitario"] == 15.0 for i in itens)),
            ("endereco", lambda e: e is not None
             and "Rua das Flores, 123" in e),
            # Total calculado a partir dos subtotais (37,80 + 15,00).
            ("total", 52.8),
        ],
    ),
    (
        "tests/conversa_pizza.txt",
        "Pedido de pizza: total explícito, cliente por nome",
        [
            ("cliente", "Ana Souza"),
            ("itens", lambda itens: len(itens) == 2),
            ("itens", lambda itens: any(
                "pizza de calabresa" in i["nome"].lower()
                and i["quantidade"] == 1
                and i["preco_unitario"] == 45.9 for i in itens)),
            ("itens", lambda itens: any(
                "refrigerante" in i["nome"].lower()
                and i["quantidade"] == 1 for i in itens)),
            ("endereco", lambda e: e is not None
             and "Av. Ville Roy, 456" in e),
            ("total", 55.9),
        ],
    ),
    (
        "tests/conversa_observacao.txt",
        "Pedido com observação e quantidade por extenso",
        [
            ("cliente", "João"),
            ("itens", lambda itens: len(itens) == 2),
            ("itens", lambda itens: any(
                "hambúrguer" in i["nome"].lower()
                and i["quantidade"] == 2 for i in itens)),
            ("itens", lambda itens: any(
                "coca-cola" in i["nome"].lower()
                and i["quantidade"] == 1 for i in itens)),
            ("endereco", lambda e: e is not None
             and "Rua Amazonas, 789" in e),
            ("total", None),
            ("observacoes", lambda o: o is not None
             and "sem cebola" in o.lower()),
        ],
    ),
]


def rodar_parser(arquivo):
    proc = subprocess.run(
        [sys.executable, str(PARSER), str(BASE / arquivo)],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"parser falhou em {arquivo}:\n{proc.stderr}")
    return json.loads(proc.stdout)


def main():
    passaram = 0
    falharam = 0
    for arquivo, descricao, checagens in CASOS:
        print(f"\n== {arquivo} — {descricao}")
        try:
            resultado = rodar_parser(arquivo)
        except Exception as exc:  # noqa: BLE001 - reporta e segue
            print(f"  ERRO ao rodar o parser: {exc}")
            falharam += len(checagens)
            continue
        print(f"  saída: {json.dumps(resultado, ensure_ascii=False)}")
        for campo, esperado in checagens:
            valor = resultado.get(campo)
            ok = esperado(valor) if callable(esperado) else valor == esperado
            detalhe = f"{campo} = {valor!r}"
            if ok:
                print(f"  PASS  {detalhe}")
                passaram += 1
            else:
                print(f"  FAIL  {detalhe} (esperado: {esperado!r})")
                falharam += 1

    print(f"\nResultado: {passaram} passaram, {falharam} falharam.")
    return 1 if falharam else 0


if __name__ == "__main__":
    raise SystemExit(main())
