# 💰 Finanças Pessoais

Programa em Python para controlar receitas e despesas pessoais. Sem dependências externas — só precisa de Python 3.

## Como rodar

```bash
cd financas-pessoais
python3 financas.py
```

## O que ele faz

**Lançamentos**
- Nova receita e nova despesa (descrição, valor, categoria, data)
- Extrato com os últimos 30 lançamentos
- Filtrar por mês/ano, categoria ou tipo
- Editar e remover lançamentos

**Visão geral**
- Saldo geral (receitas − despesas)
- Relatório do mês: totais, % gasto do que ganhou, despesas por categoria e maiores despesas
- Exportar lançamentos para CSV (abre no Excel / Google Sheets)

**Metas**
- Definir limite mensal de gasto por categoria
- O relatório mostra o % da meta usado e alerta quando estoura

**Segurança dos dados**
- Tudo salvo em `financas.db` (SQLite), na mesma pasta
- Opção 13 faz backup com data e hora em `backups/`

## Testar rápido

Na primeira vez, use a opção **12** do menu para inserir 8 lançamentos de exemplo:
receitas de R$ 4.100,00, despesas de R$ 2.526,30 e saldo de R$ 1.573,70.

Para começar do zero, apague o arquivo `financas.db`.

## Estrutura

- `financas.py` — programa completo
- `financas.db` — banco de dados (criado automaticamente ao rodar)
- `lancamentos_exportados.csv` — gerado pela opção 9
- `backups/` — backups gerados pela opção 13
