#!/usr/bin/env python3
"""Gera um plano de manutenção .xlsx no layout padrão do PCM.

Layout (8 abas, nesta ordem):
  Leia-me · Parâmetros · Plano Mestre · Por Tópico · Por Periodicidade ·
  Cronograma 52 sem · Resumo · Referências

O Plano Mestre é a base única e editável; as demais visões são fórmulas
ligadas a ele. Uso:

  python3 gerar_plano.py dados.json saida.xlsx

O formato do JSON está descrito em .claude/skills/plano-manutencao/SKILL.md
e há um exemplo completo em planos-manutencao/manipulacao-lava-loucas/dados.json.
"""
import json
import math
import sys
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# ---------------------------------------------------------------- estilo
AZUL = "1F3864"
CINZA_TXT = "595959"
VERDE_ID = "E2EFDA"
CINZA_ROT = "F2F2F2"
AMARELO_IN = "FFFF99"
AMARELO_BANDA = "FFF2CC"
CF_SUGESTAO = "FFC7CE"   # atividade fora do manual
CF_SUGERIDA = "FFEB9C"   # frequência proposta pelo PCM
CF_X, CF_S, CF_D = "F4B183", "9DC3E6", "DDEBF7"

TOPICOS = [
    ("IMR", "1. Inspeção mecânica – máquina rodando"),
    ("IER", "2. Inspeção elétrica – máquina rodando"),
    ("IMP", "3. Inspeção mecânica – máquina parada"),
    ("IEP", "4. Inspeção elétrica – máquina parada"),
    ("LUB", "5. Lubrificação"),
    ("PM", "6. Preventiva mecânica – máquina parada"),
    ("PEL", "7. Preventiva elétrica – máquina parada"),
]
PREFIXO = {p: t for p, t in TOPICOS}

thin = Side(style="thin")
BORDA = Border(left=thin, right=thin, top=thin, bottom=thin)


def fill(cor):
    return PatternFill("solid", start_color=cor, end_color=cor)


def titulo(ws, t, sub):
    ws["A1"] = t
    ws["A1"].font = Font(bold=True, size=14, color=AZUL)
    ws["A2"] = sub
    ws["A2"].font = Font(size=9, color=CINZA_TXT)


def cabecalho(ws, linha, nomes, altura=30):
    for i, n in enumerate(nomes, 1):
        c = ws.cell(linha, i, n)
        c.fill = fill(AZUL)
        c.font = Font(bold=True, size=9, color="FFFFFF")
        c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        c.border = BORDA
    ws.row_dimensions[linha].height = altura


def corpo(c, centro=False, tam=9, wrap=True):
    c.font = Font(size=tam)
    c.alignment = Alignment(wrap_text=wrap, vertical="top",
                            horizontal="center" if centro else None)
    c.border = BORDA


def entrada(c):
    c.fill = fill(AMARELO_IN)
    c.font = Font(size=9, color="0000FF")


def larguras(ws, d):
    for col, w in d.items():
        ws.column_dimensions[col].width = w


def impressao(ws, titulo_linhas="$4:$4"):
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    if titulo_linhas:
        ws.print_title_rows = titulo_linhas
    ws.sheet_view.zoomScale = 90


def altura_linha(textos_larg, minimo=15):
    """textos_larg: lista de (texto, largura_coluna)."""
    linhas = 1
    for t, w in textos_larg:
        if t is None:
            continue
        t = str(t)
        cpl = max(1, int(w * 1.15))  # caracteres por linha em fonte 9
        n = sum(max(1, math.ceil(len(p) / cpl)) for p in t.split("\n"))
        linhas = max(linhas, n)
    return max(minimo, 12 * linhas + 3)


# ---------------------------------------------------------------- dados
def dias_equivalentes(a, horas_dia_ciclo, taxas):
    """Intervalo em dias (para decidir se entra no cronograma)."""
    g = a["gatilho"]
    if g == "Condição":
        return None
    if g == "Calendário":
        return a["intervalo_dias"]
    j = a["intervalo_uso"]
    if g == "Horas":
        d = j / horas_dia_ciclo
    else:
        d = j / (taxas[g] * horas_dia_ciclo)
    if a.get("intervalo_dias"):
        d = min(d, a["intervalo_dias"])
    return round(d, 2 if d < 7 else 0)


def formula_k(r, unidades):
    """Intervalo equivalente (dias) – mesma lógica do modelo."""
    H, I, J = f"H{r}", f"I{r}", f"J{r}"
    hr = "Parâmetros!$B$11"
    if unidades:
        inner = f"J{r}/(Parâmetros!$B${unidades[-1][1]}*{hr})"
        for nome, lin in reversed(unidades[:-1]):
            inner = f'IF({H}="{nome}",{J}/(Parâmetros!$B${lin}*{hr}),{inner})'
        inner = f'IF({H}="Horas",{J}/{hr},{inner})'
    else:
        inner = f"{J}/{hr}"
    cap = f"IF(ISNUMBER({I}),MIN({inner},{I}),{inner})"
    return (f'=IF({H}="Condição","—",IF({H}="Calendário",{I},'
            f"ROUND({cap},IF({cap}<7,2,0))))")


# ---------------------------------------------------------------- abas
def aba_leiame(wb, d):
    ws = wb.active
    ws.title = "Leia-me"
    titulo(ws, d["titulo"], d["subtitulo"])
    larguras(ws, {"A": 26, "B": 120})
    for i, (rot, txt) in enumerate(d["leia_me"], 4):
        a, b = ws.cell(i, 1, rot), ws.cell(i, 2, txt)
        corpo(a)
        a.fill = fill(CINZA_ROT)
        a.font = Font(bold=True, size=9)
        corpo(b)
        ws.row_dimensions[i].height = altura_linha([(txt, 120), (rot, 26)])
    impressao(ws, None)


def aba_parametros(wb, d):
    ws = wb.create_sheet("Parâmetros")
    titulo(ws, "Parâmetros de operação", "Fonte azul em fundo amarelo = entrada editável")
    larguras(ws, {"A": 46, "B": 14, "C": 80})
    cabecalho(ws, 3, ["Parâmetro", "Valor", "Observação"])
    p = d["parametros"]
    ini = p["data_inicio"]
    ini = datetime.strptime(ini, "%Y-%m-%d") if isinstance(ini, str) else ini
    base = [
        ("Horas de operação por dia", p["horas_dia"], p.get("obs_horas_dia", ""), True),
        ("Dias de operação por semana", p["dias_semana"], p.get("obs_dias_semana", ""), True),
        ("Horas de operação por semana", "=B4*B5", "Calculado.", False),
        ("Horas de operação por dia corrido", "=B6/7", "Calculado.", False),
        ("Data de início do cronograma (segunda-feira)", ini, "Editável – usar uma segunda-feira.", True),
        ("Horas de operação por ano", "=B7*365", "Calculado.", False),
        ("Fração do tempo em ciclo automático", p.get("fracao_ciclo", 1),
         p.get("obs_fracao", "100% = mais conservador; ajustar pela eficiência real (ex.: 0,85)."), True),
        ("Horas de ciclo automático por dia corrido", "=B7*B10",
         "Calculado – base das atividades em horas e ciclos.", False),
        ("Horas de ciclo automático por semana", "=B11*7", "Calculado.", False),
    ]
    extras = p.get("extras", [])
    linhas = base + [(e["nome"], e["valor"], e.get("obs", ""), e.get("entrada", True)) for e in extras]
    dv_dec = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0")
    ws.add_data_validation(dv_dec)
    for i, (n, v, o, inp) in enumerate(linhas, 4):
        for col, val in enumerate((n, v, o), 1):
            c = ws.cell(i, col, val)
            corpo(c)
        if inp:
            entrada(ws.cell(i, 2))
            if i != 8:
                dv_dec.add(f"B{i}")
        if i == 8:
            ws.cell(i, 2).number_format = "dd/mm/yyyy"
    dv_data = DataValidation(type="date", operator="greaterThan", formula1="36526")
    ws.add_data_validation(dv_data)
    dv_data.add("B8")
    # unidades de ciclo: gatilho -> linha do parâmetro "por hora"
    unidades = []
    for u in p.get("unidades_ciclo", []):
        lin = 13 + [e["nome"] for e in extras].index(u["parametro"])
        unidades.append((u["gatilho"], lin))
    impressao(ws, None)
    # valores numéricos para o Python decidir o cronograma
    horas_dia_ciclo = p["horas_dia"] * p["dias_semana"] / 7 * p.get("fracao_ciclo", 1)
    taxas = {u["gatilho"]: u["valor_por_hora"] for u in p.get("unidades_ciclo", [])}
    return unidades, horas_dia_ciclo, taxas


COLS_PM = ["ID", "Tópico", "Sistema / conjunto", "Atividade", "Padrão / critério de aceitação",
           "Ação se fora do padrão / observações", "Periodicidade", "Gatilho",
           "Intervalo (dias) / teto", "Intervalo (horas de ciclo ou ciclos)",
           "Intervalo equivalente (dias)", "Origem da periodicidade / atividade",
           "Condição da máquina", "Executante", "Tempo estimado (min)", "Materiais / peças",
           "Segurança", "Ref. manual"]
LARG_PM = dict(zip("ABCDEFGHIJKLMNOPQR", [9, 20, 24, 40, 32, 46, 13, 11, 9, 12, 11, 30, 12, 12, 10, 36, 30, 18]))


def aba_plano_mestre(wb, d, ativs, unidades):
    ws = wb.create_sheet("Plano Mestre")
    titulo(ws, f"Plano Mestre – {d['equipamento']}",
           "Base única e editável. Tempo estimado (coluna O) em minutos por execução, 1 executante. "
           "Fonte azul/amarelo = entrada. Coluna Origem: amarelo = frequência sugerida pelo PCM; "
           "vermelho-claro = atividade sugerida pelo PCM (fora do manual).")
    larguras(ws, LARG_PM)
    cols = list(COLS_PM)
    if d.get("rotulo_intervalo_uso"):
        cols[9] = d["rotulo_intervalo_uso"]
    cabecalho(ws, 4, cols, 42)
    for k, a in enumerate(ativs):
        r = 5 + k
        vals = [a["id"], a["topico"], a["sistema"], a["atividade"], a["padrao"], a["acao"],
                a["periodicidade"], a["gatilho"], a.get("intervalo_dias"), a.get("intervalo_uso"),
                formula_k(r, unidades), a["origem"], a["condicao"], a["executante"], a["tempo_min"],
                a.get("materiais", "—"), a.get("seguranca", "—"), a.get("ref", "")]
        for col, v in enumerate(vals, 1):
            c = ws.cell(r, col, v)
            corpo(c, centro=col in (1, 7, 8, 9, 10, 11, 13, 14, 15))
        for col in (1, 2):
            ws.cell(r, col).fill = fill(VERDE_ID)
        ws.cell(r, 9).number_format = "0.##"
        ws.cell(r, 11).number_format = "0.##"
        ws.row_dimensions[r].height = altura_linha(
            [(vals[i], LARG_PM[get_column_letter(i + 1)]) for i in (2, 3, 4, 5, 11, 15, 16)])
    last = 4 + len(ativs)
    ws.conditional_formatting.add(f"L5:L{last}", FormulaRule(
        formula=['LEFT($L5,8)="Sugestão"'], fill=fill(CF_SUGESTAO)))
    ws.conditional_formatting.add(f"L5:L{last}", FormulaRule(
        formula=['LEFT($L5,8)="Sugerida"'], fill=fill(CF_SUGERIDA)))
    dv = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="1")
    ws.add_data_validation(dv)
    dv.add(f"O5:O{last}")
    ws.freeze_panes = "D5"
    ws.auto_filter.ref = f"A4:R{last}"
    impressao(ws)
    return last


VIS_COLS = ["ID", "Sistema", "Atividade", "Padrão", "Ação", "Condição", "Executante",
            "Tempo (min)", "Origem", "Ref."]
VIS_LARG = dict(zip("ABCDEFGHIJ", [9, 24, 40, 32, 46, 12, 12, 9, 30, 18]))
VIS_MAP = ["A", "C", "D", "E", "F", "M", "N", "O", "L", "R"]  # colunas do Plano Mestre


def _linha_visao(ws, r, pm_row, a):
    for i, col in enumerate(VIS_MAP, 1):
        f = f"='Plano Mestre'!{col}{pm_row}" + ("" if col == "O" else '&""')
        c = ws.cell(r, i, f)
        corpo(c, centro=i in (1, 6, 7, 8))
    ws.row_dimensions[r].height = altura_linha(
        [(a["sistema"], 24), (a["atividade"], 40), (a["padrao"], 32), (a["acao"], 46), (a["origem"], 30)])


def _grupo(ws, r, texto, nivel):
    for i in range(1, 11):
        c = ws.cell(r, i)
        c.border = BORDA
        if nivel == 1:
            c.fill = fill(AZUL)
        else:
            c.fill = fill(VERDE_ID)
    c = ws.cell(r, 1, texto)
    c.font = Font(bold=True, size=9, color="FFFFFF" if nivel == 1 else "000000")


def ordem_periodicidades(ativs, dias):
    vistos = {}
    for a, dd in zip(ativs, dias):
        p = a["periodicidade"]
        chave = (1, 0) if dd is None else (0, dd)
        if p not in vistos or chave < vistos[p]:
            vistos[p] = chave
    return sorted(vistos, key=lambda p: vistos[p])


def aba_por_topico(wb, ativs, dias, last, ordem_p):
    ws = wb.create_sheet("Por Tópico")
    titulo(ws, "Plano por tópico", "Visão ligada ao Plano Mestre (fórmulas). Editar sempre no Plano Mestre.")
    larguras(ws, VIS_LARG)
    cabecalho(ws, 4, VIS_COLS)
    r = 5
    for _, top in TOPICOS:
        idx = [i for i, a in enumerate(ativs) if a["topico"] == top]
        if not idx:
            continue
        _grupo(ws, r, f'="{top} – "&COUNTIF(\'Plano Mestre\'!$B$5:$B${last},"{top}")&" atividades"', 1)
        r += 1
        for p in ordem_p:
            sub = [i for i in idx if ativs[i]["periodicidade"] == p]
            if not sub:
                continue
            _grupo(ws, r, p, 2)
            r += 1
            for i in sub:
                _linha_visao(ws, r, 5 + i, ativs[i])
                r += 1
    ws.conditional_formatting.add(f"I5:I{r}", FormulaRule(formula=['LEFT($I5,8)="Sugestão"'], fill=fill(CF_SUGESTAO)))
    ws.conditional_formatting.add(f"I5:I{r}", FormulaRule(formula=['LEFT($I5,8)="Sugerida"'], fill=fill(CF_SUGERIDA)))
    ws.freeze_panes = "A5"
    impressao(ws)


def aba_por_periodicidade(wb, ativs, last, ordem_p):
    ws = wb.create_sheet("Por Periodicidade")
    titulo(ws, "Plano por periodicidade",
           "Visão ligada ao Plano Mestre (fórmulas). Tempo do grupo = soma do tempo estimado por execução.")
    larguras(ws, VIS_LARG)
    cabecalho(ws, 4, VIS_COLS)
    r = 5
    for p in ordem_p:
        idx = [i for i, a in enumerate(ativs) if a["periodicidade"] == p]
        _grupo(ws, r, f'="{p} – "&COUNTIF(\'Plano Mestre\'!$G$5:$G${last},"{p}")&" atividades – "'
                      f'&SUMIFS(\'Plano Mestre\'!$O$5:$O${last},\'Plano Mestre\'!$G$5:$G${last},"{p}")'
                      f'&" min por execução"', 1)
        r += 1
        for _, top in TOPICOS:
            sub = [i for i in idx if ativs[i]["topico"] == top]
            if not sub:
                continue
            _grupo(ws, r, top, 2)
            r += 1
            for i in sub:
                _linha_visao(ws, r, 5 + i, ativs[i])
                r += 1
    ws.conditional_formatting.add(f"I5:I{r}", FormulaRule(formula=['LEFT($I5,8)="Sugestão"'], fill=fill(CF_SUGESTAO)))
    ws.conditional_formatting.add(f"I5:I{r}", FormulaRule(formula=['LEFT($I5,8)="Sugerida"'], fill=fill(CF_SUGERIDA)))
    ws.freeze_panes = "A5"
    impressao(ws)


def aba_cronograma(wb, d, ativs, dias):
    ws = wb.create_sheet("Cronograma 52 sem")
    titulo(ws, "Cronograma de 52 semanas – atividades programáveis",
           "D = diária · S = 2 a 7 dias · X = maior que 7 dias. Semana inicial (H) editável para escalonar. "
           "Atividades por condição e acima de 1 ano ficam fora. BJ = execuções por marca "
           "(7 ÷ intervalo em dias quando menor que 7)." + d.get("nota_cronograma", ""))
    larguras(ws, {"A": 9, "B": 22, "C": 26, "D": 13, "E": 8, "F": 9, "G": 9, "H": 9, "I": 8, "BJ": 9})
    for k in range(52):
        ws.column_dimensions[get_column_letter(10 + k)].width = 3.2
    ws["A3"] = "Data (segunda-feira) →"
    ws["A3"].font = Font(bold=True, size=9)
    ws.row_dimensions[3].height = 36
    nomes = ["ID", "Tópico", "Sistema", "Periodicidade", "Tempo (min)", "Interv. equiv. (dias)",
             "Interv. (semanas)", "Semana inicial", "Qtd. no ano"] + list(range(1, 53)) + ["Exec. por marca"]
    cabecalho(ws, 4, nomes)
    for k in range(52):
        col = get_column_letter(10 + k)
        c = ws.cell(3, 10 + k, f"='Parâmetros'!$B$8+({col}$4-1)*7")
        c.number_format = "dd/mm"
        c.font = Font(size=7)
        c.alignment = Alignment(text_rotation=90, horizontal="center")
    prog = [i for i, dd in enumerate(dias) if dd is not None and dd <= 364]
    r = 5
    for i in prog:
        pm = 5 + i
        base = [f"='Plano Mestre'!A{pm}&\"\"", f"='Plano Mestre'!B{pm}&\"\"", f"='Plano Mestre'!C{pm}&\"\"",
                f"='Plano Mestre'!G{pm}&\"\"", f"='Plano Mestre'!O{pm}", f"='Plano Mestre'!K{pm}",
                f"=MAX(1,ROUND(F{r}/7,0))", f"=IF(F{r}<=7,1,G{r})",
                f'=ROUND(COUNTIF(J{r}:BI{r},"?*")*BJ{r},0)']
        for col, v in enumerate(base, 1):
            c = ws.cell(r, col, v)
            corpo(c, tam=8, wrap=col in (2, 3))
        entrada(ws.cell(r, 8))
        for k in range(52):
            col = get_column_letter(10 + k)
            c = ws.cell(r, 10 + k, f'=IF(AND({col}$4>=$H{r},MOD({col}$4-$H{r},$G{r})=0),'
                                    f'IF($F{r}<=1,"D",IF($F{r}<=7,"S","X")),"")')
            c.font = Font(size=7)
            c.alignment = Alignment(horizontal="center")
            c.border = BORDA
        c = ws.cell(r, 62, f"=IF(F{r}>=7,1,IF(F{r}<=1,'Parâmetros'!$B$5/F{r},7/F{r}))")
        corpo(c, centro=True, tam=8)
        c.number_format = "0.##"
        ws.row_dimensions[r].height = 24
        r += 1
    last = r - 1
    rng = f"J5:BI{last}"
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"X"'], fill=fill(CF_X)))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"S"'], fill=fill(CF_S)))
    ws.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"D"'], fill=fill(CF_D)))
    t = last + 2
    ws.cell(t, 1, "Total de marcas X no ano").font = Font(bold=True, size=9)
    ws.cell(t, 9, f'=COUNTIF(J5:BI{last},"X")')
    ws.cell(t + 1, 1, "Quantidade de X por semana").font = Font(bold=True, size=9)
    ws.cell(t + 2, 1, "Carga programada por semana (h) – marcas × execuções por marca (BJ) × tempo").font = Font(bold=True, size=9)
    ws.cell(t + 3, 1, "Total de horas programadas no ano").font = Font(bold=True, size=9)
    for k in range(52):
        col = get_column_letter(10 + k)
        ws.cell(t + 1, 10 + k, f'=COUNTIF({col}5:{col}{last},"X")').font = Font(size=7)
        c = ws.cell(t + 2, 10 + k, f'=SUMPRODUCT(({col}5:{col}{last}<>"")*$BJ$5:$BJ${last}*$E$5:$E${last})/60')
        c.font = Font(size=7)
        c.number_format = "0.0"
    ws.cell(t + 3, 9, f"=SUM(J{t + 2}:BI{t + 2})").number_format = "0.0"
    ws.freeze_panes = "J5"
    impressao(ws)
    return last, t + 3, len([dd for dd in dias if dd is not None and dd > 364])


def aba_resumo(wb, ativs, last, ordem_p, crono_last, crono_total_row, acima_ano):
    ws = wb.create_sheet("Resumo")
    titulo(ws, "Resumo do plano", "Contagens e cargas calculadas por fórmula a partir do Plano Mestre.")
    ws.column_dimensions["A"].width = 44
    for k in range(len(ordem_p)):
        ws.column_dimensions[get_column_letter(2 + k)].width = 10
    cabecalho(ws, 4, ["Tópico"] + ordem_p, 42)
    tops = [t for _, t in TOPICOS]
    PM = "'Plano Mestre'"

    def rot(r, txt, k):
        c = ws.cell(r, 1, txt)
        corpo(c, wrap=False)
        c.fill = fill(VERDE_ID if k % 2 == 0 else AMARELO_BANDA)

    for k, top in enumerate(tops):
        r = 5 + k
        rot(r, top, k)
        for j in range(len(ordem_p)):
            col = get_column_letter(2 + j)
            c = ws.cell(r, 2 + j, f"=COUNTIFS({PM}!$B$5:$B${last},$A{r},{PM}!$G$5:$G${last},{col}$4)")
            corpo(c, centro=True)
    rt = 5 + len(tops)
    c = ws.cell(rt, 1, "Total")
    corpo(c)
    c.font = Font(bold=True, size=9)
    for j in range(len(ordem_p)):
        col = get_column_letter(2 + j)
        c = ws.cell(rt, 2 + j, f"=SUM({col}5:{col}{rt - 1})")
        corpo(c, centro=True)
        c.font = Font(bold=True, size=9)

    def secao(r, titulo_s, cab2, linhas):
        cabecalho(ws, r, [titulo_s, cab2], 18)
        for k, (txt, f) in enumerate(linhas, 1):
            rot(r + k, txt, k - 1)
            c = ws.cell(r + k, 2, f)
            corpo(c, centro=True)
        return r + len(linhas) + 2

    r = rt + 2
    r = secao(r, "Origem da periodicidade / atividade", "Qtd.", [
        ("Manual (atividade e frequência do manual)", f'=COUNTIF({PM}!$L$5:$L${last},"Manual*")'),
        ("Sugerida PCM (atividade do manual, frequência do PCM)", f'=COUNTIF({PM}!$L$5:$L${last},"Sugerida*")'),
        ("Sugestão PCM (atividade fora do manual)", f'=COUNTIF({PM}!$L$5:$L${last},"Sugestão*")'),
    ])
    conds = sorted({a["condicao"] for a in ativs})
    r = secao(r, "Condição da máquina", "Qtd.",
              [(cnd, f'=COUNTIF({PM}!$M$5:$M${last},"{cnd}")') for cnd in conds])
    r = secao(r, "Fonte do tempo estimado", "Qtd.", [
        ("Tempo do manual (tabelas TPM)", f'=COUNTIF({PM}!$R$5:$R${last},"*t. manual*")'),
        ("Estimativa PCM (a calibrar)", f'=COUNTA({PM}!$A$5:$A${last})-COUNTIF({PM}!$R$5:$R${last},"*t. manual*")'),
    ])
    lin = [(t, f'=SUMIFS({PM}!$O$5:$O${last},{PM}!$B$5:$B${last},"{t}")') for t in tops]
    ini = r
    r = secao(r, "Tempo por execução, por tópico (min)", "Minutos", lin + [("Total", f"=SUM(B{ini + 1}:B{ini + len(tops)})")])
    secao(r, "Carga programada", "Valor", [
        ("Horas programadas no ano (Cronograma 52 sem)", f"='Cronograma 52 sem'!$I${crono_total_row}"),
        ("Atividades programáveis no cronograma", f"=COUNTA('Cronograma 52 sem'!$A$5:$A${crono_last})"),
        ("Atividades por condição (fora do cronograma)", f'=COUNTIF({PM}!$H$5:$H${last},"Condição")'),
        ("Atividades acima de 1 ano (fora do cronograma)", acima_ano),
    ])
    impressao(ws)


def aba_referencias(wb, d):
    ws = wb.create_sheet("Referências")
    ref = d["referencias"]
    titulo(ws, ref.get("titulo", "Referências do manual"), ref.get("subtitulo", ""))
    larguras(ws, {"A": 38, "B": 34, "C": 40, "D": 44})
    r = 4
    for s in ref["secoes"]:
        c = ws.cell(r, 1, s["titulo"])
        c.font = Font(bold=True, size=11, color=AZUL)
        r += 1
        if s.get("cabecalho"):
            cabecalho(ws, r, s["cabecalho"], 18)
            r += 1
            for linha in s["linhas"]:
                for col, v in enumerate(linha, 1):
                    corpo(ws.cell(r, col, v))
                ws.row_dimensions[r].height = altura_linha(
                    [(v, [38, 34, 40, 44][i]) for i, v in enumerate(linha)])
                r += 1
        else:
            for linha in s["linhas"]:
                c = ws.cell(r, 1, linha)
                c.font = Font(size=9)
                r += 1
        r += 1


# ---------------------------------------------------------------- validação
def validar(d):
    erros = []
    ids = set()
    tops = {t for _, t in TOPICOS}
    for a in d["atividades"]:
        i = a.get("id", "?")
        if i in ids:
            erros.append(f"ID repetido: {i}")
        ids.add(i)
        pref = i.split("-")[0]
        if PREFIXO.get(pref) != a["topico"]:
            erros.append(f"{i}: prefixo não bate com o tópico '{a['topico']}'")
        if a["topico"] not in tops:
            erros.append(f"{i}: tópico inválido")
        g = a["gatilho"]
        if g == "Calendário" and not a.get("intervalo_dias"):
            erros.append(f"{i}: Calendário sem intervalo_dias")
        if g not in ("Calendário", "Condição") and not a.get("intervalo_uso"):
            erros.append(f"{i}: gatilho {g} sem intervalo_uso")
        if not str(a["origem"]).startswith(("Manual", "Sugerida PCM", "Sugestão PCM")):
            erros.append(f"{i}: origem deve começar com Manual / Sugerida PCM / Sugestão PCM")
        if a["condicao"] not in ("Rodando", "Energizada", "Parada"):
            erros.append(f"{i}: condição deve ser Rodando, Energizada ou Parada")
        if not isinstance(a.get("tempo_min"), int) or a["tempo_min"] < 1:
            erros.append(f"{i}: tempo_min inteiro ≥ 1")
    if erros:
        sys.exit("Erros nos dados:\n  " + "\n  ".join(erros))


def gerar(d, saida):
    validar(d)
    ordem_top = {t: k for k, (_, t) in enumerate(TOPICOS)}
    ativs = sorted(d["atividades"], key=lambda a: (ordem_top[a["topico"]], a["id"].split("-")[0],
                                                    int(a["id"].split("-")[1])))
    wb = Workbook()
    aba_leiame(wb, d)
    unidades, hdc, taxas = aba_parametros(wb, d)
    dias = [dias_equivalentes(a, hdc, taxas) for a in ativs]
    ordem_p = ordem_periodicidades(ativs, dias)
    last = aba_plano_mestre(wb, d, ativs, unidades)
    aba_por_topico(wb, ativs, dias, last, ordem_p)
    aba_por_periodicidade(wb, ativs, last, ordem_p)
    crono_last, crono_total, acima = aba_cronograma(wb, d, ativs, dias)
    aba_resumo(wb, ativs, last, ordem_p, crono_last, crono_total, acima)
    aba_referencias(wb, d)
    wb.save(saida)
    print(f"{saida}: {len(ativs)} atividades, {crono_last - 4} no cronograma")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        gerar(json.load(f), sys.argv[2])
