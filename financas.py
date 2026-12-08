#!/usr/bin/env python3
"""
Finanças Pessoais
-----------------
Programa em Python (sem dependências externas) para controlar
receitas e despesas pessoais.

- Cadastrar receitas e despesas (descrição, valor, categoria, data)
- Ver saldo, extrato e filtro por mês / categoria / tipo
- Editar e remover lançamentos
- Relatório mensal: totais, saldo do mês, gastos por categoria
- Metas de gasto por categoria, com alerta quando estoura
- Exportar lançamentos para CSV (abre no Excel / Google Sheets)
- Backup do banco (opção 13)

Os dados ficam salvos em SQLite (financas.db), na mesma pasta.

Como usar:
    python3 financas.py

Autor: Muse para Luciano Alves Bucci
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "financas.db"

CATEGORIAS_RECEITA = ["Salário", "Freelance", "Vendas", "Investimentos", "Outros"]
CATEGORIAS_DESPESA = [
    "Moradia", "Alimentação", "Mercado", "Transporte", "Saúde",
    "Lazer", "Educação", "Contas", "Roupas", "Outros",
]


# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------

def conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_banco(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS lancamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL CHECK (tipo IN ('receita', 'despesa')),
            descricao TEXT NOT NULL,
            valor REAL NOT NULL CHECK (valor > 0),
            categoria TEXT NOT NULL,
            data TEXT NOT NULL,
            criado_em TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS metas (
            categoria TEXT PRIMARY KEY,
            limite REAL NOT NULL CHECK (limite >= 0)
        );
        """
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def formatar_moeda(valor: float) -> str:
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sinal = "-" if valor < 0 else ""
    return f"{sinal}R$ {texto.lstrip('-')}" if sinal else f"R$ {texto}"


def ler_texto(prompt: str) -> str:
    while True:
        valor = input(prompt).strip()
        if valor:
            return valor
        print("  Esse campo é obrigatório.")


def ler_inteiro(prompt: str, minimo: int | None = None) -> int:
    while True:
        try:
            valor = int(input(prompt).strip())
        except ValueError:
            print("  Digite um número inteiro válido.")
            continue
        if minimo is not None and valor < minimo:
            print(f"  O valor precisa ser >= {minimo}.")
            continue
        return valor


def ler_decimal(prompt: str, minimo: float | None = None) -> float:
    while True:
        bruto = input(prompt).strip().replace("R$", "").strip().replace(",", ".")
        try:
            valor = float(bruto)
        except ValueError:
            print("  Digite um valor válido, ex.: 150,00")
            continue
        if minimo is not None and valor < minimo:
            print(f"  O valor precisa ser >= {minimo}.")
            continue
        return valor


def ler_data(prompt: str) -> str:
    """Lê uma data dd/mm/aaaa; Enter = hoje. Retorna aaaa-mm-dd."""
    bruto = input(prompt).strip()
    if not bruto:
        return date.today().isoformat()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(bruto, fmt).date().isoformat()
        except ValueError:
            pass
    print("  Data não entendida, usando a data de hoje.")
    return date.today().isoformat()


def confirmar(prompt: str = "Confirma? (s/n): ") -> bool:
    return input(prompt).strip().lower() in {"s", "sim", "y", "yes"}


def pausar() -> None:
    input("\nPressione Enter para voltar ao menu...")


def escolher_categoria(tipo: str) -> str:
    categorias = CATEGORIAS_RECEITA if tipo == "receita" else CATEGORIAS_DESPESA
    print("\nCategorias:")
    for i, cat in enumerate(categorias, 1):
        print(f"  {i} - {cat}")
    print("  0 - Outra (digitar)")
    opcao = ler_inteiro("Escolha a categoria: ", minimo=0)
    if opcao == 0 or opcao > len(categorias):
        return ler_texto("Nome da categoria: ")
    return categorias[opcao - 1]


# ---------------------------------------------------------------------------
# Lançamentos
# ---------------------------------------------------------------------------

def adicionar_lancamento(conn: sqlite3.Connection, tipo: str) -> None:
    rotulo = "receita" if tipo == "receita" else "despesa"
    print(f"\n--- Nova {rotulo} ---")
    descricao = ler_texto("Descrição: ")
    valor = ler_decimal("Valor (ex.: 150,00): ", minimo=0.01)
    categoria = escolher_categoria(tipo)
    data_lanc = ler_data("Data (dd/mm/aaaa, Enter = hoje): ")

    conn.execute(
        "INSERT INTO lancamentos (tipo, descricao, valor, categoria, data, criado_em) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (tipo, descricao, valor, categoria, data_lanc,
         datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    print(f"\n✅ {rotulo.capitalize()} de {formatar_moeda(valor)} lançada: {descricao} ({categoria})")


def mostrar_lancamentos(linhas: list[sqlite3.Row]) -> None:
    if not linhas:
        print("\nNenhum lançamento encontrado.")
        return
    print(f"\n{'ID':<4} {'Data':<11} {'Tipo':<8} {'Descrição':<28} {'Categoria':<14} {'Valor':>12}")
    print("-" * 82)
    for r in linhas:
        data_fmt = datetime.fromisoformat(r["data"]).strftime("%d/%m/%Y")
        valor = r["valor"] if r["tipo"] == "receita" else -r["valor"]
        print(f"{r['id']:<4} {data_fmt:<11} {r['tipo']:<8} {r['descricao'][:27]:<28} "
              f"{r['categoria'][:13]:<14} {formatar_moeda(valor):>12}")


def extrato(conn: sqlite3.Connection) -> None:
    linhas = conn.execute(
        "SELECT * FROM lancamentos ORDER BY data DESC, id DESC LIMIT 30"
    ).fetchall()
    print("\n--- Extrato (últimos 30) ---")
    mostrar_lancamentos(linhas)


def filtrar(conn: sqlite3.Connection) -> None:
    print("\nFiltrar por: [1] Mês/ano  [2] Categoria  [3] Tipo (receita/despesa)")
    opcao = ler_texto("Escolha: ")
    if opcao == "1":
        mes = ler_texto("Mês/ano (mm/aaaa): ")
        try:
            mm, aaaa = mes.split("/")
            prefixo = f"{int(aaaa):04d}-{int(mm):02d}"
        except Exception:
            print("Formato inválido. Use mm/aaaa, ex.: 12/2026")
            return
        linhas = conn.execute(
            "SELECT * FROM lancamentos WHERE substr(data,1,7) = ? ORDER BY data, id",
            (prefixo,),
        ).fetchall()
    elif opcao == "2":
        categoria = ler_texto("Categoria: ")
        linhas = conn.execute(
            "SELECT * FROM lancamentos WHERE categoria LIKE ? ORDER BY data, id",
            (f"%{categoria}%",),
        ).fetchall()
    elif opcao == "3":
        tipo = ler_texto("Tipo (receita/despesa): ").lower()
        if tipo not in {"receita", "despesa"}:
            print("Tipo inválido.")
            return
        linhas = conn.execute(
            "SELECT * FROM lancamentos WHERE tipo = ? ORDER BY data, id", (tipo,)
        ).fetchall()
    else:
        print("Opção inválida.")
        return
    mostrar_lancamentos(linhas)


def editar_lancamento(conn: sqlite3.Connection) -> None:
    extrato(conn)
    lanc_id = ler_inteiro("\nID do lançamento para editar (0 = voltar): ", minimo=0)
    if lanc_id == 0:
        return
    atual = conn.execute("SELECT * FROM lancamentos WHERE id = ?", (lanc_id,)).fetchone()
    if not atual:
        print("Lançamento não encontrado.")
        return
    print(f"\nEditando: {atual['descricao']} (Enter mantém)")
    nova_desc = input(f"Nova descrição [{atual['descricao']}]: ").strip() or atual["descricao"]
    bruto = input(f"Novo valor [{atual['valor']:.2f}]: ").strip()
    novo_valor = atual["valor"]
    if bruto:
        try:
            novo_valor = float(bruto.replace(",", "."))
        except ValueError:
            print("Valor inválido, mantendo o anterior.")
    nova_cat = input(f"Nova categoria [{atual['categoria']}]: ").strip() or atual["categoria"]
    conn.execute(
        "UPDATE lancamentos SET descricao = ?, valor = ?, categoria = ? WHERE id = ?",
        (nova_desc, novo_valor, nova_cat, lanc_id),
    )
    conn.commit()
    print("✅ Lançamento atualizado!")


def remover_lancamento(conn: sqlite3.Connection) -> None:
    extrato(conn)
    lanc_id = ler_inteiro("\nID do lançamento para remover (0 = voltar): ", minimo=0)
    if lanc_id == 0:
        return
    atual = conn.execute("SELECT * FROM lancamentos WHERE id = ?", (lanc_id,)).fetchone()
    if not atual:
        print("Lançamento não encontrado.")
        return
    if confirmar(f"Remover '{atual['descricao']}' de {formatar_moeda(atual['valor'])}? (s/n): "):
        conn.execute("DELETE FROM lancamentos WHERE id = ?", (lanc_id,))
        conn.commit()
        print("✅ Lançamento removido.")
    else:
        print("Cancelado.")


# ---------------------------------------------------------------------------
# Saldo e relatórios
# ---------------------------------------------------------------------------

def totais(conn: sqlite3.Connection, prefixo_mes: str | None = None) -> tuple[float, float]:
    cond = "WHERE substr(data,1,7) = ?" if prefixo_mes else ""
    args = (prefixo_mes,) if prefixo_mes else ()
    receitas = conn.execute(
        f"SELECT COALESCE(SUM(valor),0) FROM lancamentos {cond} "
        f"{'AND' if cond else 'WHERE'} tipo='receita'", args
    ).fetchone()[0]
    despesas = conn.execute(
        f"SELECT COALESCE(SUM(valor),0) FROM lancamentos {cond} "
        f"{'AND' if cond else 'WHERE'} tipo='despesa'", args
    ).fetchone()[0]
    return receitas, despesas


def ver_saldo(conn: sqlite3.Connection) -> None:
    receitas, despesas = totais(conn)
    print("\n========== SALDO GERAL ==========")
    print(f"Receitas totais : {formatar_moeda(receitas)}")
    print(f"Despesas totais : {formatar_moeda(despesas)}")
    print(f"Saldo           : {formatar_moeda(receitas - despesas)}")
    print("=================================")


def relatorio_mensal(conn: sqlite3.Connection) -> None:
    hoje = date.today()
    prefixo = f"{hoje.year:04d}-{hoje.month:02d}"
    receitas, despesas = totais(conn, prefixo)
    saldo_mes = receitas - despesas

    print(f"\n========== RELATÓRIO — {hoje.month:02d}/{hoje.year} ==========")
    print(f"Receitas do mês : {formatar_moeda(receitas)}")
    print(f"Despesas do mês : {formatar_moeda(despesas)}")
    print(f"Saldo do mês    : {formatar_moeda(saldo_mes)}")
    if receitas > 0:
        print(f"Você gastou     : {despesas / receitas * 100:.1f}% do que ganhou no mês")

    print("\n-- Despesas por categoria (mês) --")
    linhas = conn.execute(
        """
        SELECT categoria, SUM(valor) AS soma, COUNT(*) AS qtd
        FROM lancamentos
        WHERE tipo='despesa' AND substr(data,1,7) = ?
        GROUP BY categoria ORDER BY soma DESC
        """,
        (prefixo,),
    ).fetchall()
    if not linhas:
        print("Sem despesas neste mês.")
    metas = {r["categoria"]: r["limite"] for r in conn.execute("SELECT * FROM metas")}
    for r in linhas:
        extra = ""
        limite = metas.get(r["categoria"])
        if limite:
            pct = r["soma"] / limite * 100
            extra = f"  (meta: {formatar_moeda(limite)} — {pct:.0f}%{' ⚠️ ESTOUROU' if pct >= 100 else ''})"
        print(f"{r['categoria']:<16} {formatar_moeda(r['soma']):>12}  ({r['qtd']}x){extra}")

    print("\n-- Maiores despesas do mês --")
    maiores = conn.execute(
        """
        SELECT descricao, valor, data FROM lancamentos
        WHERE tipo='despesa' AND substr(data,1,7) = ?
        ORDER BY valor DESC LIMIT 5
        """,
        (prefixo,),
    ).fetchall()
    if not maiores:
        print("Sem despesas neste mês.")
    for r in maiores:
        data_fmt = datetime.fromisoformat(r["data"]).strftime("%d/%m")
        print(f"{data_fmt}  {r['descricao']:<28} {formatar_moeda(r['valor'])}")
    print("=======================================")


# ---------------------------------------------------------------------------
# Metas de gasto
# ---------------------------------------------------------------------------

def definir_meta(conn: sqlite3.Connection) -> None:
    print("\n--- Meta de gasto mensal por categoria ---")
    categoria = escolher_categoria("despesa")
    limite = ler_decimal(f"Limite mensal para {categoria} (ex.: 800,00): ", minimo=0)
    conn.execute(
        "INSERT INTO metas (categoria, limite) VALUES (?, ?) "
        "ON CONFLICT(categoria) DO UPDATE SET limite = excluded.limite",
        (categoria, limite),
    )
    conn.commit()
    print(f"✅ Meta definida: {categoria} até {formatar_moeda(limite)} por mês.")


def listar_metas(conn: sqlite3.Connection) -> None:
    metas = conn.execute("SELECT * FROM metas ORDER BY categoria").fetchall()
    if not metas:
        print("\nNenhuma meta definida ainda. Use a opção 11.")
        return
    print("\n--- Metas mensais ---")
    for m in metas:
        print(f"{m['categoria']:<16} até {formatar_moeda(m['limite'])}/mês")


# ---------------------------------------------------------------------------
# Exportar / backup / exemplo
# ---------------------------------------------------------------------------

def exportar_csv(conn: sqlite3.Connection) -> None:
    caminho = BASE_DIR / "lancamentos_exportados.csv"
    linhas = conn.execute("SELECT * FROM lancamentos ORDER BY data, id").fetchall()
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "data", "tipo", "descricao", "categoria", "valor"])
        for r in linhas:
            valor = r["valor"] if r["tipo"] == "receita" else -r["valor"]
            w.writerow([r["id"], r["data"], r["tipo"], r["descricao"], r["categoria"], f"{valor:.2f}"])
    print(f"\n✅ Arquivo gerado: {caminho}")


def fazer_backup(conn: sqlite3.Connection) -> None:
    pasta = BASE_DIR / "backups"
    pasta.mkdir(exist_ok=True)
    destino = pasta / f"financas_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    backup_conn = sqlite3.connect(destino)
    try:
        conn.backup(backup_conn)
    finally:
        backup_conn.close()
    print(f"\n✅ Backup criado: {destino}")
    print("Para restaurar: feche o programa e copie esse arquivo por cima de financas.db")


def dados_de_exemplo(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0] > 0:
        print("\nJá existem lançamentos, exemplo não inserido.")
        return
    hoje = date.today().isoformat()
    agora = datetime.now().isoformat(timespec="seconds")
    exemplos = [
        ("receita", "Salário do mês", 3500.00, "Salário", hoje),
        ("receita", "Trabalho freelance", 600.00, "Freelance", hoje),
        ("despesa", "Aluguel", 1200.00, "Moradia", hoje),
        ("despesa", "Compras do mês", 780.50, "Mercado", hoje),
        ("despesa", "Conta de luz", 145.90, "Contas", hoje),
        ("despesa", "Combustível", 250.00, "Transporte", hoje),
        ("despesa", "Restaurante", 89.90, "Alimentação", hoje),
        ("despesa", "Cinema", 60.00, "Lazer", hoje),
    ]
    conn.executemany(
        "INSERT INTO lancamentos (tipo, descricao, valor, categoria, data, criado_em) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(*e, agora) for e in exemplos],
    )
    conn.execute(
        "INSERT OR IGNORE INTO metas (categoria, limite) VALUES ('Mercado', 900.00)"
    )
    conn.commit()
    print("\n✅ 8 lançamentos de exemplo inseridos! Use as opções 7, 8 e 9 para ver.")


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------

MENU = """
========================================
        FINANÇAS PESSOAIS
========================================
  LANÇAMENTOS
    1 - Nova receita
    2 - Nova despesa
    3 - Extrato (últimos 30)
    4 - Filtrar lançamentos
    5 - Editar lançamento
    6 - Remover lançamento

  VISÃO GERAL
    7 - Ver saldo geral
    8 - Relatório do mês
    9 - Exportar para CSV (Excel)

  METAS
   10 - Ver metas de gasto
   11 - Definir meta por categoria

   12 - Inserir dados de exemplo
   13 - Fazer backup do banco
    0 - Sair
========================================
"""


def main() -> None:
    conn = conectar()
    inicializar_banco(conn)
    acoes = {
        "1": lambda c: adicionar_lancamento(c, "receita"),
        "2": lambda c: adicionar_lancamento(c, "despesa"),
        "3": extrato,
        "4": filtrar,
        "5": editar_lancamento,
        "6": remover_lancamento,
        "7": ver_saldo,
        "8": relatorio_mensal,
        "9": exportar_csv,
        "10": listar_metas,
        "11": definir_meta,
        "12": dados_de_exemplo,
        "13": fazer_backup,
    }
    try:
        while True:
            print(MENU)
            opcao = input("Escolha uma opção: ").strip()
            if opcao == "0":
                print("\nAté logo! 👋")
                break
            acao = acoes.get(opcao)
            if acao is None:
                print("\nOpção inválida.")
                continue
            try:
                acao(conn)
            except Exception as erro:
                print(f"\n⚠️  Algo deu errado: {erro}")
            pausar()
    except (KeyboardInterrupt, EOFError):
        print("\n\nEncerrando...")
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
