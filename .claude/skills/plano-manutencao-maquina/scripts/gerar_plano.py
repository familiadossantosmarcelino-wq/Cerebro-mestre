#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera a planilha do plano de manutenção (8 abas) a partir de um arquivo JSON.

Uso:
  python3 gerar_plano.py plano.json Plano_Manutencao_X.xlsx
  python3 gerar_plano.py plano.json --validar      (só confere os dados)

O formato do JSON está em references/formato-json.md.
Depende de openpyxl. Se houver LibreOffice, recalcula as fórmulas e confere erros.
"""
import ast
import datetime
import json
import math
import operator
import os
import re
import shutil
import subprocess
import sys
import tempfile

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as CL
from openpyxl.worksheet.datavalidation import DataValidation

# ------------------------------------------------------------------ constantes
TOPICOS = {
    "IMR": ("1. Inspeção mecânica – máquina rodando", "E2EFDA"),
    "IER": ("2. Inspeção elétrica – máquina rodando", "FFF2CC"),
    "IMP": ("3. Inspeção mecânica – máquina parada", "DDEBF7"),
    "IEP": ("4. Inspeção elétrica – máquina parada", "FCE4D6"),
    "LUB": ("5. Lubrificação", "EDE7F6"),
    "PM": ("6. Preventiva mecânica – máquina parada", "D9E1F2"),
    "PEL": ("7. Preventiva elétrica – máquina parada", "F8CBAD"),
}
CONDICOES = ["Rodando", "Energizada", "Parada", "Parada (modo manual)"]
CONDICOES_OK = {
    "IMR": {"Rodando"}, "IER": {"Rodando", "Energizada"},
    "IMP": {"Parada", "Parada (modo manual)"}, "IEP": {"Parada"},
    "LUB": set(CONDICOES), "PM": {"Parada", "Parada (modo manual)"}, "PEL": {"Parada", "Energizada"},
}
# Meses e anos em múltiplos de 7 dias, para caírem certo no cronograma semanal.
PERIODOS = {
    "Diário": 1, "A cada 2 dias": 2, "A cada 3 dias": 3, "A cada 4 dias": 4, "A cada 5 dias": 5,
    "A cada 6 dias": 6, "Semanal": 7, "Quinzenal": 14, "A cada 3 semanas": 21, "Mensal": 28,
    "A cada 6 semanas": 42, "Bimestral": 56, "Trimestral": 91, "Quadrimestral": 119, "Semestral": 182,
    "A cada 9 meses": 273, "Anual": 364, "A cada 18 meses": 546, "A cada 2 anos": 728,
    "A cada 3 anos": 1092, "A cada 4 anos": 1456, "A cada 5 anos": 1820,
}
# Arredondar para semanas inteiras pode passar um pouco do contador (ex.: 13,5 dias → quinzenal).
TOLERANCIA = 1.05
POR_CONDICAO = ["Diário em operação", "Por condição"]  # fora do cronograma
ORIGENS = {
    "manual": "Manual ({})",
    "frequencia_sugerida": "Sugerida PCM ({})",
    "sugestao": "Sugestão PCM – atividade não prevista no manual ({})",
}
OBRIGATORIOS = ["topico", "sistema", "atividade", "padrao", "acao", "periodicidade", "origem",
                "origem_detalhe", "condicao", "executante", "tempo_min", "seguranca", "ref"]
NAVY, AMARELO, VERMELHO = "1F3864", "FFEB9C", "FFC7CE"
MESTRE, PARAM, CRONO = "'Plano Mestre'", "'Parâmetros'", "'Cronograma 52 sem'"

# ------------------------------------------------------------------ parâmetros
FIXOS = {"horas_dia": "$B$4", "dias_semana": "$B$5", "horas_dia_corrido": "$B$7", "horas": "$B$11"}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


class ErroPlano(Exception):
    pass


def calcular(expr, valores):
    """Avalia + - * / e parênteses sobre nomes conhecidos (nada além disso)."""
    def v(n):
        if isinstance(n, ast.Expression):
            return v(n.body)
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](v(n.left), v(n.right))
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name) and n.id in valores:
            return valores[n.id]
        raise ErroPlano(f"fórmula inválida ou nome desconhecido: {expr!r}")
    return v(ast.parse(expr, mode="eval"))


def montar_parametros(d):
    """Devolve (linhas da aba, valores por id, célula por id)."""
    rg = d["regime"]
    hd, ds, fr = float(rg["horas_dia"]), float(rg["dias_semana"]), float(rg.get("fracao_efetiva", 1))
    if not (0 < hd <= 24 and 0 < ds <= 7 and 0 < fr <= 1):
        raise ErroPlano("regime: horas_dia 0–24, dias_semana 0–7 e fracao_efetiva 0–1")
    ini = datetime.datetime.strptime(rg["data_inicio"], "%Y-%m-%d")
    if ini.weekday() != 0:
        raise ErroPlano(f"regime.data_inicio {rg['data_inicio']} não é segunda-feira")
    fonte = rg.get("obs", "Informar a fonte.")
    num = lambda x: int(x) if float(x).is_integer() else x
    linhas = [
        ("Horas de operação por dia", num(hd), fonte),
        ("Dias de operação por semana", num(ds), fonte),
        ("Horas de operação por semana", "=B4*B5", "Calculado."),
        ("Horas de operação por dia corrido", "=B6/7", "Calculado."),
        ("Data de início do cronograma (segunda-feira)", ini, "Editável – usar uma segunda-feira."),
        ("Horas de operação por ano", "=B7*365", "Calculado."),
        ("Fração do tempo em funcionamento efetivo", num(fr),
         rg.get("fracao_obs", "100% = mais conservador; ajustar pela eficiência real (ex.: 0,85).")),
        ("Horas efetivas por dia corrido", "=B7*B10", "Calculado – base das atividades em horas."),
    ]
    valores = {"horas_dia": hd, "dias_semana": ds, "horas_dia_corrido": hd * ds / 7, "horas": hd * ds / 7 * fr}
    celulas = dict(FIXOS)
    for p in d.get("producao", []) + d.get("contadores", []):
        i = p["id"]
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", i) or i in valores:
            raise ErroPlano(f"id de parâmetro inválido ou repetido: {i}")
        if "formula" in p:
            valores[i] = calcular(p["formula"], valores)
            conteudo = "=" + re.sub(r"[a-z_][a-z0-9_]*", lambda m: celulas[m.group()], p["formula"])
        else:
            valores[i], conteudo = p["valor"], p["valor"]
        if valores[i] <= 0:
            raise ErroPlano(f"parâmetro {i} precisa ser maior que zero")
        linhas.append((p["nome"], conteudo, p.get("obs", "Calculado." if "formula" in p else "")))
        celulas[i] = f"$B${3 + len(linhas)}"
    return linhas, valores, celulas


# --------------------------------------------------------------- periodicidade
def milhar(n):
    return f"{n:,.0f}".replace(",", ".") if float(n).is_integer() else str(n).replace(".", ",")


def resolver_periodo(p, valores):
    """Devolve dict: rotulo, grupo, gatilho, dias, contador, base, avisos."""
    r = dict(contador=None, base=None, avisos=[])
    if isinstance(p, str):
        if p in POR_CONDICAO:
            return dict(r, rotulo=p, grupo=p, gatilho="Condição", dias=None)
        if p in PERIODOS:
            return dict(r, rotulo=p, grupo=p, gatilho="Calendário", dias=PERIODOS[p])
        raise ErroPlano(f"periodicidade desconhecida: {p!r}. Use {', '.join([*PERIODOS, *POR_CONDICAO])} "
                        "ou um objeto com contador")
    base = p.get("base", "horas")
    if base not in valores:
        raise ErroPlano(f"base de contador desconhecida: {base!r}")
    n = p["contador"]
    if not isinstance(n, (int, float)) or n <= 0:
        raise ErroPlano(f"contador inválido: {n!r}")
    ate = n / valores[base]
    grupo = p.get("periodo")
    if grupo is None:
        cabem = [k for k, dd in PERIODOS.items() if dd <= ate * TOLERANCIA]
        grupo = cabem[-1] if cabem else "Diário"
        teto = p.get("teto")
        if teto is not None:
            if teto not in PERIODOS:
                raise ErroPlano(f"teto desconhecido: {teto!r}")
            if PERIODOS[teto] < PERIODOS[grupo]:
                grupo = teto
    elif grupo not in PERIODOS:
        raise ErroPlano(f"periodo desconhecido: {grupo!r}")
    if PERIODOS[grupo] > ate * TOLERANCIA:
        r["avisos"].append(f"{milhar(n)} {p['unidade']} vence em {ate:.1f} dia(s), antes do período "
                           f"adotado ({grupo}). Encurtar o período ou executar mais de uma vez por dia")
    return dict(r, rotulo=f"{grupo} ({milhar(n)} {p['unidade']})", grupo=grupo, gatilho="Calendário",
                dias=PERIODOS[grupo], contador=n, base=base)


# ------------------------------------------------------------------- validação
def preparar(d):
    """Valida, ordena, numera e resolve referências. Devolve (atividades, erros, avisos)."""
    erros, avisos = [], []
    _, valores, _ = montar_parametros(d)
    ats, chaves = [], {}
    for i, a in enumerate(d["atividades"], 1):
        nome = f"atividade {i} ({str(a.get('atividade', '?'))[:50]})"
        falta = [c for c in OBRIGATORIOS if a.get(c) in (None, "")]
        if falta:
            erros.append(f"{nome}: falta {', '.join(falta)}")
            continue
        if a["topico"] not in TOPICOS or a["origem"] not in ORIGENS or a["condicao"] not in CONDICOES:
            erros.append(f"{nome}: tópico, origem ou condição inválidos "
                         f"({a['topico']}, {a['origem']}, {a['condicao']})")
            continue
        if not isinstance(a["tempo_min"], int) or a["tempo_min"] < 1:
            erros.append(f"{nome}: tempo_min precisa ser inteiro ≥ 1")
            continue
        try:
            per = resolver_periodo(a["periodicidade"], valores)
        except (ErroPlano, KeyError) as e:
            erros.append(f"{nome}: {e}")
            continue
        avisos += [f"{nome}: {x}" for x in per["avisos"]]
        if a["condicao"] not in CONDICOES_OK[a["topico"]]:
            avisos.append(f"{nome}: condição {a['condicao']!r} não combina com o tópico {a['topico']}")
        if per["contador"] and a["origem"] == "sugestao":
            avisos.append(f"{nome}: tem contador, mas está como sugestão. Se o contador é do manual, a origem é 'manual'")
        if a["topico"] in ("PM", "PEL") and not re.search(r"\d", str(a.get("materiais", ""))):
            avisos.append(f"{nome}: preventiva sem código de material. Conferir o catálogo ou dizer que o código não consta")
        b = dict(a, per=per, materiais=a.get("materiais") or "—",
                 origem_txt=ORIGENS[a["origem"]].format(a["origem_detalhe"]))
        if a.get("chave"):
            if a["chave"] in chaves:
                erros.append(f"{nome}: chave repetida {a['chave']!r}")
            chaves[a["chave"]] = b
        ats.append(b)
    ordem = list(TOPICOS)
    ats.sort(key=lambda x: (ordem.index(x["topico"]), x["per"]["dias"] or 10**6,
                            POR_CONDICAO.index(x["per"]["grupo"]) if not x["per"]["dias"] else 0,
                            x["per"]["contador"] or 0))
    cont = {}
    for a in ats:
        cont[a["topico"]] = cont.get(a["topico"], 0) + 1
        a["id"] = f"{a['topico']}-{cont[a['topico']]:02d}"

    def trocar(m):
        if m.group(1) not in chaves:
            erros.append(f"referência a chave inexistente: {{{m.group(1)}}}")
            return m.group()
        return chaves[m.group(1)]["id"]
    for a in ats:
        for c in ("atividade", "padrao", "acao", "seguranca", "materiais", "origem_txt"):
            a[c] = re.sub(r"\{([a-z0-9_]+)\}", trocar, str(a[c]))

    cobertas = set()
    cob = d.get("cobertura", [])
    if not cob:
        erros.append("cobertura vazia: listar cada item de manutenção do manual e a atividade que o atende")
    for c in cob:
        ks = c.get("atividades", [])
        for k in ks:
            if k not in chaves:
                erros.append(f"cobertura {c['item']!r}: chave inexistente {k!r}")
        cobertas.update(ks)
        if not ks and not c.get("motivo"):
            erros.append(f"cobertura {c['item']!r}: sem atividade e sem motivo. O item do manual ficou fora do plano")
    for a in ats:
        if a["origem"] != "sugestao" and a.get("chave") not in cobertas:
            avisos.append(f"{a['id']} vem do manual, mas não aparece na cobertura")
    d["_ids"] = {k: v["id"] for k, v in chaves.items()}
    return ats, erros, avisos


# ---------------------------------------------------------------------- estilo
def F(**k):
    return Font(name="Arial", size=k.pop("size", 9), **k)


def fill(c):
    return PatternFill("solid", fgColor=c)


_l = Side(style="thin", color="BFBFBF")
BRD = Border(left=_l, right=_l, top=_l, bottom=_l)
WR = Alignment(wrap_text=True, vertical="top")
WRC = Alignment(wrap_text=True, vertical="center", horizontal="center")
TOPC = Alignment(wrap_text=True, vertical="top", horizontal="center")


def cabecalho(ws, row, labels, height=30):
    for i, l in enumerate(labels, 1):
        c = ws.cell(row, i, l)
        c.font, c.fill, c.alignment, c.border = F(b=True, color="FFFFFF"), fill(NAVY), WRC, BRD
    ws.row_dimensions[row].height = height


def titulo(ws, t, sub):
    ws["A1"], ws["A2"] = t, sub
    ws["A1"].font, ws["A2"].font = F(b=True, size=14, color=NAVY), F(color="595959")


def altura(textos, larguras):
    n = 1
    for t, w in zip(textos, larguras):
        if t is None or str(t).startswith("="):
            continue
        n = max(n, sum(max(1, math.ceil(len(p) / max(1, w * 1.05))) for p in str(t).split("\n")))
    return min(409, n * 12 + 3)  # 409 é o máximo do Excel


def larguras(ws, ws_w):
    for i, w in enumerate(ws_w, 1):
        ws.column_dimensions[CL(i)].width = w


def impressao(ws, linhas=None):
    ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", 9
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    if linhas:
        ws.print_title_rows = linhas


def entrada(c):
    c.font, c.fill = F(color="0000FF"), fill("FFFF99")


def cor_origem(ws, faixa, cel):
    ws.conditional_formatting.add(faixa, FormulaRule(formula=[f'LEFT({cel},8)="Sugestão"'], fill=fill(VERMELHO)))
    ws.conditional_formatting.add(faixa, FormulaRule(formula=[f'LEFT({cel},8)="Sugerida"'], fill=fill(AMARELO)))


# ------------------------------------------------------------------------ abas
def aba_leia_me(wb, d, ats):
    ws = wb.active
    ws.title = "Leia-me"
    m, lm = d["maquina"], d["leia_me"]
    partes = [m.get("fabricante"), m.get("empresa"), m.get("linha"),
              f"Elaborado por {m.get('elaborado_por', 'PCM – Manutenção')}",
              f"{m.get('revisao', 'Rev. 00')} – {datetime.date.today():%d/%m/%Y}"]
    titulo(ws, f"Plano de manutenção – {m['nome']}", " · ".join(p for p in partes if p))
    larguras(ws, [26, 120])
    n = {o: sum(a["origem"] == o for a in ats) for o in ORIGENS}
    info = [
        ("Objetivo", lm["objetivo"]),
        ("Configuração identificada", lm["configuracao"]),
        ("Abas", "Parâmetros · Plano Mestre (base única e editável) · Por Tópico e Por Periodicidade (visões ligadas por "
                 "fórmula ao Plano Mestre) · Cronograma 52 sem · Resumo · Referências (tabelas do manual, lubrificantes, "
                 "componentes com código, cobertura do manual e divergências)."),
        ("Tópicos", " · ".join(f"{t} ({k})" for k, (t, _) in TOPICOS.items()) +
         ". O pneumático entra na parte mecânica. Testes de segurança com a máquina energizada ficam na inspeção elétrica rodando."),
        ("Origem – o que é do manual e o que é sugestão",
         f"“Manual (…)” = atividade e frequência escritas no manual (fundo branco) – {n['manual']} atividades.\n"
         f"“Sugerida PCM (…)” = a ATIVIDADE está no manual, mas sem frequência; a frequência foi proposta pelo PCM "
         f"(fundo amarelo) – {n['frequencia_sugerida']} atividades.\n"
         f"“Sugestão PCM – atividade não prevista no manual (…)” = atividade proposta pelo PCM (fundo vermelho-claro) – "
         f"{n['sugestao']} atividades. Pode ser excluída sem descumprir o fabricante."),
        ("Periodicidade em calendário", "Todas as atividades programáveis estão em período de calendário. Quando o manual dá o "
         "intervalo em horas, ciclos ou rotações, o contador aparece entre parênteses (ex.: \"Quinzenal (2.600 cortes)\") e na "
         "coluna J do Plano Mestre. O período é o maior que cabe no contador, com a produção da aba Parâmetros e tolerância de 5% para fechar em semanas inteiras. Se a "
         "produção mudar, a tabela de conversão dessa aba mostra \"REVER\" nos períodos que precisam ser encurtados."),
        ("Tempo estimado", "Homem-minutos por execução, incluindo preparação, bloqueio e registro. Quando o manual informa o tempo, "
         "está escrito \"Tempo do manual\" na coluna F (com 2 pessoas, multiplicado por 2). Nas demais é estimativa do PCM, a "
         "calibrar com as primeiras execuções."),
        ("Por condição", "Atividades disparadas por evento (desgaste encontrado, peça trocada, parada longa, falha). \"Diário em "
         "operação\" vale só nos dias em que a máquina roda. Não entram no cronograma; abrir OS quando o gatilho ocorrer."),
        ("Materiais e códigos", lm["materiais"]),
        ("Lubrificantes", lm["lubrificantes"]),
        ("Cronograma", "D = diária, S = intervalo de 2 a 7 dias, X = intervalo maior que 7 dias. A coluna BJ dá as execuções por "
         "marca. A semana inicial (coluna H, amarela) pode ser editada para escalonar. Atividades com intervalo acima de 1 ano "
         "só ganham marca se a semana inicial for de 1 a 52."),
        ("Células editáveis", "Fonte azul em fundo amarelo: parâmetros, tempo estimado (Plano Mestre, coluna O) e semana inicial "
         "(Cronograma, coluna H). Os demais campos do Plano Mestre podem ser editados; as visões se atualizam."),
        ("Segurança", lm["seguranca"]),
    ] + [tuple(x) for x in lm.get("extras", [])]
    for i, (k, v) in enumerate(info, 4):
        ws.cell(i, 1, k).font, ws.cell(i, 2, v).font = F(b=True), F()
        for c in (ws.cell(i, 1), ws.cell(i, 2)):
            c.alignment, c.border = WR, BRD
        ws.cell(i, 1).fill = fill("F2F2F2")
        ws.row_dimensions[i].height = altura([k, v], [26, 120])
    impressao(ws)


def aba_parametros(wb, linhas, celulas, ats):
    ws = wb.create_sheet("Parâmetros")
    titulo(ws, "Parâmetros de operação", "Fonte azul em fundo amarelo = entrada editável")
    cabecalho(ws, 3, ["Parâmetro", "Valor", "Observação"])
    larguras(ws, [50, 16, 80])
    for i, (k, v, o) in enumerate(linhas, 4):
        for c, x in enumerate((k, v, o), 1):
            cel = ws.cell(i, c, x)
            cel.font, cel.border, cel.alignment = F(), BRD, WR
        if isinstance(v, str):
            ws.cell(i, 2).number_format = "#,##0.##"
        else:
            entrada(ws.cell(i, 2))
        ws.row_dimensions[i].height = altura((k, None, o), (50, 16, 80))
    ws["B8"].number_format = "dd/mm/yyyy"
    regras = [("B4", 1, 24, "decimal"), ("B5", 1, 7, "decimal"), ("B10", 0.01, 1, "decimal")]
    for cel, a, b, tipo in regras:
        dv = DataValidation(type=tipo, operator="between", formula1=str(a), formula2=str(b),
                            showErrorMessage=True, error=f"Entre {a} e {b}")
        ws.add_data_validation(dv)
        dv.add(cel)
    conv = {}
    for a in ats:
        if a["per"]["contador"]:
            conv[(a["per"]["rotulo"], a["per"]["base"])] = a["per"]
    if conv:
        r = 4 + len(linhas) + 1
        ws.cell(r, 1, "Conversão contador do manual → calendário").font = F(b=True, color=NAVY)
        r += 1
        cabecalho(ws, r, ["Periodicidade adotada", "Dias até o contador", "Situação com a produção atual"])
        ini = r + 1
        for (rot, base), p in sorted(conv.items(), key=lambda x: (x[1]["dias"], x[1]["contador"])):
            r += 1
            ws.cell(r, 1, rot)
            ws.cell(r, 2, f"={p['contador']}/{celulas[base]}").number_format = "#,##0.0"
            ws.cell(r, 3, f'=IF({p["dias"]}<=B{r}*{TOLERANCIA},"OK – adotado {p["dias"]} dias",'
                          f'"REVER – adotado {p["dias"]} dias, o contador vence antes")')
            for c in range(1, 4):
                ws.cell(r, c).font, ws.cell(r, c).border, ws.cell(r, c).alignment = F(), BRD, WR
        ws.conditional_formatting.add(f"C{ini}:C{r}", FormulaRule(formula=[f'LEFT($C{ini},5)="REVER"'], fill=fill(VERMELHO)))
    impressao(ws)


def aba_mestre(wb, d, ats):
    ws = wb.create_sheet("Plano Mestre")
    titulo(ws, f"Plano Mestre – {d['maquina']['nome']}",
           "Base única e editável. Tempo (coluna O) em homem-minutos por execução. Coluna Origem: amarelo = frequência "
           "sugerida pelo PCM; vermelho-claro = atividade sugerida pelo PCM (fora do manual).")
    H = ["ID", "Tópico", "Sistema / conjunto", "Atividade", "Padrão / critério de aceitação",
         "Ação se fora do padrão / observações", "Periodicidade", "Gatilho", "Intervalo (dias)",
         "Contador do manual (h / ciclos)", "Intervalo equivalente (dias)", "Origem da periodicidade / atividade",
         "Condição da máquina", "Executante", "Tempo estimado (min)", "Materiais / peças", "Segurança", "Ref. manual"]
    W = [9, 20, 24, 40, 32, 46, 15, 11, 9, 12, 11, 30, 12, 12, 10, 36, 30, 18]
    cabecalho(ws, 4, H, 42)
    larguras(ws, W)
    ws["O4"].comment = Comment("Homem-minutos por execução, incluindo preparação e bloqueio.", "PCM")
    ult = 4 + len(ats)
    for r, a in enumerate(ats, 5):
        p = a["per"]
        vals = [a["id"], TOPICOS[a["topico"]][0], a["sistema"], a["atividade"], a["padrao"], a["acao"], p["rotulo"],
                p["gatilho"], p["dias"], p["contador"], f'=IF(H{r}="Condição","—",I{r})', a["origem_txt"], a["condicao"],
                a["executante"], a["tempo_min"], a["materiais"], a["seguranca"], a["ref"]]
        for c, v in enumerate(vals, 1):
            cel = ws.cell(r, c, v)
            cel.font, cel.border = F(), BRD
            cel.alignment = TOPC if c in (1, 7, 8, 9, 10, 11, 13, 14, 15) else WR
        ws.cell(r, 10).number_format = "#,##0"
        for c in (1, 2):
            ws.cell(r, c).fill = fill(TOPICOS[a["topico"]][1])
        entrada(ws.cell(r, 15))
        ws.row_dimensions[r].height = altura(vals, W)
    ws.freeze_panes, ws.auto_filter.ref = "D5", f"A4:R{ult}"
    cor_origem(ws, f"L5:L{ult}", "$L5")
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="10000",
                        showErrorMessage=True, error="Minutos (inteiro)")
    ws.add_data_validation(dv)
    dv.add(f"O5:O{ult}")
    impressao(ws, "$4:$4")
    return ult


def soma_grupo(func, ult, crit, extra=""):
    """Conta ou soma o período exato e o período com contador entre parênteses."""
    g = f"{MESTRE}!$G$5:$G${ult}"
    if func == "COUNT":
        return "+".join(f"COUNTIFS({g},{c}{extra})" for c in (crit, f'{crit}&" (*"'))
    o = f"{MESTRE}!$O$5:$O${ult}"
    return "+".join(f"SUMIFS({o},{g},{c}{extra})" for c in (crit, f'{crit}&" (*"'))


def abas_visoes(wb, ats, grupos, ult):
    VH = ["ID", "Sistema", "Atividade", "Padrão", "Ação", "Condição", "Executante", "Tempo (min)", "Origem", "Ref."]
    VW = [9, 24, 40, 32, 46, 12, 12, 9, 30, 18]
    SRC = "ACDEFMNOLR"

    def faixa(ws, r, txt, cor, fonte="000000"):
        for c in range(1, 11):
            ws.cell(r, c).fill, ws.cell(r, c).border = fill(cor), BRD
        ws.cell(r, 1, txt).font = F(b=True, color=fonte)

    def linha(ws, r, k):
        a = ats[k]
        for c, s in enumerate(SRC, 1):
            cel = ws.cell(r, c, f"={MESTRE}!{s}{k + 5}" + ("" if s == "O" else '&""'))
            cel.font, cel.alignment, cel.border = F(), WR, BRD
        ws.row_dimensions[r].height = altura(
            [a["id"], a["sistema"], a["atividade"], a["padrao"], a["acao"], a["condicao"], a["executante"], None,
             a["origem_txt"], a["ref"]], VW)

    tops = [t for t in TOPICOS if any(a["topico"] == t for a in ats)]
    for nome, sub in (("Por Tópico", "Visão ligada ao Plano Mestre (fórmulas). Editar sempre no Plano Mestre."),
                      ("Por Periodicidade", "Visão ligada ao Plano Mestre (fórmulas). Tempo do grupo = soma dos tempos por execução.")):
        ws = wb.create_sheet(nome)
        titulo(ws, "Plano " + nome.lower(), sub)
        cabecalho(ws, 4, VH)
        larguras(ws, VW)
        r = 5
        topico = nome == "Por Tópico"
        for x in (tops if topico else grupos):
            if topico:
                t = TOPICOS[x][0]
                txt = f'="{t} – "&COUNTIF({MESTRE}!$B$5:$B${ult},"{t}")&" atividades"'
            else:
                q = f'"{x}"'
                txt = (f'="{x} – "&({soma_grupo("COUNT", ult, q)})&" atividades – "&({soma_grupo("SUM", ult, q)})'
                       f'&" min por execução"')
            faixa(ws, r, txt, NAVY, "FFFFFF")
            r += 1
            for y in (grupos if topico else tops):
                t, g = (x, y) if topico else (y, x)
                ks = [k for k, a in enumerate(ats) if a["topico"] == t and a["per"]["grupo"] == g]
                if not ks:
                    continue
                faixa(ws, r, g if topico else TOPICOS[t][0], TOPICOS[t][1])
                r += 1
                for k in ks:
                    linha(ws, r, k)
                    r += 1
        cor_origem(ws, f"I5:I{r}", "$I5")
        ws.freeze_panes = "A5"
        impressao(ws, "$4:$4")


def aba_cronograma(wb, ats):
    ws = wb.create_sheet("Cronograma 52 sem")
    titulo(ws, "Cronograma de 52 semanas – atividades programáveis",
           "D = diária · S = 2 a 7 dias · X = maior que 7 dias. Semana inicial (H) editável para escalonar. Atividades por "
           "condição ficam fora. BJ = execuções por marca.")
    cabecalho(ws, 4, ["ID", "Tópico", "Sistema", "Periodicidade", "Tempo (min)", "Interv. equiv. (dias)",
                      "Interv. (semanas)", "Semana inicial", "Qtd. no ano", *range(1, 53), "Exec. por marca"])
    larguras(ws, [9, 22, 26, 16, 8, 9, 9, 9, 8] + [3.2] * 52 + [9])
    ws.cell(3, 1, "Data (segunda-feira) →").font = F(b=True)
    ws.row_dimensions[3].height = 36
    for c in range(10, 62):
        x = ws.cell(3, c, f"={PARAM}!$B$8+({CL(c)}$4-1)*7")
        x.number_format, x.font = "dd/mm", F(size=7)
        x.alignment = Alignment(text_rotation=90, horizontal="center")
    prog = [k for k, a in enumerate(ats) if a["per"]["dias"]]
    r = 4
    for r, k in enumerate(prog, 5):
        p = k + 5
        f = [f'={MESTRE}!{s}{p}&""' for s in "ABCG"] + [
            f"={MESTRE}!O{p}", f"={MESTRE}!K{p}", f"=MAX(1,ROUND(F{r}/7,0))",
            ats[k].get("semana_inicial") or f"=IF(F{r}<=7,1,G{r})", f'=ROUND(COUNTIF(J{r}:BI{r},"?*")*BJ{r},0)']
        for c, v in enumerate(f, 1):
            cel = ws.cell(r, c, v)
            cel.font, cel.border, cel.alignment = F(size=8), BRD, Alignment(vertical="top", wrap_text=c in (2, 3, 4))
        entrada(ws.cell(r, 8))
        for c in range(10, 62):
            L = CL(c)
            cel = ws.cell(r, c, f'=IF(AND({L}$4>=$H{r},MOD({L}$4-$H{r},$G{r})=0),IF($F{r}<=1,"D",IF($F{r}<=7,"S","X")),"")')
            cel.font, cel.alignment, cel.border = F(size=7), Alignment(horizontal="center"), BRD
        cel = ws.cell(r, 62, f"=IF(F{r}>=7,1,IF(F{r}<=1,{PARAM}!$B$5,7/F{r}))")
        cel.number_format, cel.font, cel.border = "0.0", F(size=8), BRD
        ws.row_dimensions[r].height = 24
    ult = r
    faixa = f"J5:BI{ult}"
    for m, cor in (("X", "F4B183"), ("S", "9DC3E6"), ("D", "DDEBF7")):
        ws.conditional_formatting.add(faixa, CellIsRule(operator="equal", formula=[f'"{m}"'], fill=fill(cor)))
    t = ult + 2
    for i, x in enumerate(["Total de marcas X no ano", "Quantidade de X por semana",
                           "Carga programada por semana (h) – marcas × execuções por marca × tempo",
                           "Total de horas programadas no ano"]):
        ws.cell(t + i, 1, x).font = F(b=True)
    ws.cell(t, 9, f'=COUNTIF({faixa},"X")').font = F(b=True)
    for c in range(10, 62):
        L = CL(c)
        ws.cell(t + 1, c, f'=COUNTIF({L}5:{L}{ult},"X")').font = F(size=7)
        x = ws.cell(t + 2, c, f'=SUMPRODUCT(({L}5:{L}{ult}<>"")*$BJ$5:$BJ${ult}*$E$5:$E${ult})/60')
        x.font, x.number_format, x.alignment = F(size=7), "0.0", Alignment(text_rotation=90)
    ws.row_dimensions[t + 2].height = 30
    x = ws.cell(t + 3, 9, f"=SUM(J{t + 2}:BI{t + 2})")
    x.font, x.number_format = F(b=True), "0"
    ws.freeze_panes = "J5"
    impressao(ws, "$3:$4")
    return f"{CRONO}!$I${t + 3}", len(prog), ult


def aba_resumo(wb, ats, grupos, ult, total_h, n_prog, crono_ult):
    ws = wb.create_sheet("Resumo")
    titulo(ws, "Resumo do plano", "Contagens e cargas calculadas por fórmula a partir do Plano Mestre.")
    n = len(grupos)
    cabecalho(ws, 4, ["Tópico", *grupos, "Total"], 42)
    larguras(ws, [54] + [11] * (n + 1))
    tb = f"{MESTRE}!$B$5:$B${ult}"
    for r, (t, cor) in enumerate(TOPICOS.values(), 5):
        ws.cell(r, 1, t).fill = fill(cor)
        for j in range(n):
            ws.cell(r, j + 2, "=" + soma_grupo("COUNT", ult, f"{CL(j + 2)}$4", f",{tb},$A{r}"))
        ws.cell(r, n + 2, f"=SUM(B{r}:{CL(n + 1)}{r})")
    ws.cell(12, 1, "Total")
    for j in range(2, n + 3):
        ws.cell(12, j, f"=SUM({CL(j)}5:{CL(j)}11)")
    for row in ws.iter_rows(min_row=5, max_row=12, max_col=n + 2):
        for c in row:
            c.border, c.font = BRD, F(b=c.row == 12)
            if c.column > 1:
                c.alignment = Alignment(horizontal="center")

    def col(L):
        return f"{MESTRE}!${L}$5:${L}${ult}"
    blocos = [
        ("Origem da periodicidade / atividade", "Qtd.", [
            ("Manual (atividade e frequência do manual)", f'=COUNTIF({col("L")},"Manual*")'),
            ("Sugerida PCM (atividade do manual, frequência do PCM)", f'=COUNTIF({col("L")},"Sugerida*")'),
            ("Sugestão PCM (atividade fora do manual)", f'=COUNTIF({col("L")},"Sugestão*")')]),
        ("Condição da máquina", "Qtd.", [(c, f'=COUNTIF({col("M")},"{c}")') for c in CONDICOES
                                         if any(a["condicao"] == c for a in ats)]),
        ("Fonte do tempo estimado", "Qtd.", [
            ("Tempo baseado no manual", f'=COUNTIF({col("F")},"*Tempo do manual*")'),
            ("Estimativa PCM (a calibrar)", f'=COUNTA({col("A")})-COUNTIF({col("F")},"*Tempo do manual*")')]),
        ("Tempo por execução, por tópico (min)", "Minutos",
         [(t, f'=SUMIFS({col("O")},{col("B")},"{t}")') for t, _ in TOPICOS.values()] + [("Total", f'=SUM({col("O")})')]),
        ("Carga programada", "Valor", [
            ("Horas programadas no ano (Cronograma 52 sem)", f"={total_h}"),
            ("Atividades programáveis no cronograma", f"=COUNTA({CRONO}!$A$5:$A${crono_ult})" if n_prog else 0),
            ("Atividades por condição (fora do cronograma)", f'=COUNTIF({col("H")},"Condição")'),
            ("Atividades com contador do manual convertido em calendário", f'=COUNT({col("J")})')]),
    ]
    r = 14
    for a, b, itens in blocos:
        for c, v in ((1, a), (2, b)):
            x = ws.cell(r, c, v)
            x.font, x.fill, x.border = F(b=True, color="FFFFFF"), fill(NAVY), BRD
        for k, v in itens:
            r += 1
            for c, z in ((1, k), (2, v)):
                x = ws.cell(r, c, z)
                x.font, x.border, x.number_format = F(b=k == "Total"), BRD, "#,##0"
        r += 2
    impressao(ws)


def aba_referencias(wb, d):
    ws = wb.create_sheet("Referências")
    titulo(ws, "Referências do manual", d.get("referencias_fonte", "Tabelas extraídas dos documentos do fabricante."))
    W = [38, 34, 40, 44]
    larguras(ws, W)
    ids = d["_ids"]
    cob = [[c["item"], c.get("ref", "—"), ", ".join(ids[k] for k in c.get("atividades", [])) or "Fora do plano",
            c.get("motivo", "—")] for c in d["cobertura"]]
    secoes = list(d.get("referencias", [])) + [
        {"titulo": "Cobertura do manual (cada item de manutenção do manual e onde ele está no plano)",
         "colunas": ["Item do manual", "Ref.", "Atividade do plano", "Observação"], "linhas": cob}]
    r = 4
    for s in secoes:
        ws.cell(r, 1, s["titulo"]).font = F(b=True, size=11, color=NAVY)
        r += 1
        if s.get("colunas"):
            cabecalho(ws, r, s["colunas"], 20)
            r += 1
        for l in s["linhas"]:
            if isinstance(l, str):
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
                ws.cell(r, 1, l).font = F()
                ws.cell(r, 1).alignment = WR
                ws.row_dimensions[r].height = altura([l], [156])
            else:
                for c, v in enumerate(l, 1):
                    x = ws.cell(r, c, v)
                    x.font, x.alignment, x.border = F(), WR, BRD
                ws.row_dimensions[r].height = altura(l, W)
            r += 1
        r += 1
    impressao(ws)


# ----------------------------------------------------------------- recalcular
def recalcular(caminho):
    """Recalcula no LibreOffice (grava os valores) e devolve a lista de erros; None se não houver LibreOffice."""
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        ent, sai = os.path.join(tmp, "e.xlsx"), os.path.join(tmp, "s")
        shutil.copy(caminho, ent)
        try:
            subprocess.run([exe, "--headless", f"-env:UserInstallation=file://{tmp}/perfil", "--convert-to", "xlsx",
                            "--outdir", sai, ent], check=True, capture_output=True, timeout=180)
            novo = os.path.join(sai, "e.xlsx")
            wb = load_workbook(novo, data_only=True)
        except (subprocess.SubprocessError, OSError):
            return None
        ruins = [f"{ws.title}!{c.coordinate}: {c.value}" for ws in wb for row in ws.iter_rows() for c in row
                 if isinstance(c.value, str) and re.match(r"#(REF|NAME|VALUE|DIV|N/A|NUM|NULL)", c.value)]
        shutil.copy(novo, caminho)
        rs = wb["Resumo"]
        ano = next((rs.cell(r, 2).value for r in range(14, rs.max_row + 1)
                    if str(rs.cell(r, 1).value).startswith("Horas programadas")), None)
        if ano is not None:
            print(f"Carga programada: {ano:.0f} h por ano")
        return ruins


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        d = json.load(f)
    try:
        ats, erros, avisos = preparar(d)
        linhas, _, celulas = montar_parametros(d)
    except (ErroPlano, KeyError, ValueError) as e:
        sys.exit(f"ERRO nos dados: {e!r}")
    for a in avisos:
        print("AVISO:", a)
    if erros:
        sys.exit("\n".join("ERRO: " + e for e in erros))
    if not ats:
        sys.exit("ERRO: nenhuma atividade")
    print(f"{len(ats)} atividades: " + ", ".join(
        f"{sum(a['origem'] == o for a in ats)} {n}" for o, n in
        (("manual", "do manual"), ("frequencia_sugerida", "com frequência sugerida"), ("sugestao", "sugeridas pelo PCM"))))
    print("Por tópico: " + ", ".join(f"{t} {sum(a['topico'] == t for a in ats)}" for t in TOPICOS))
    if sys.argv[2] == "--validar":
        return
    grupos = [g for g in [*PERIODOS, *POR_CONDICAO] if any(a["per"]["grupo"] == g for a in ats)]
    wb = Workbook()
    aba_leia_me(wb, d, ats)
    aba_parametros(wb, linhas, celulas, ats)
    ult = aba_mestre(wb, d, ats)
    abas_visoes(wb, ats, grupos, ult)
    total_h, n_prog, crono_ult = aba_cronograma(wb, ats)
    aba_resumo(wb, ats, grupos, ult, total_h, n_prog, crono_ult)
    aba_referencias(wb, d)
    for ws in wb:
        ws.sheet_view.zoomScale = 90
    wb.save(sys.argv[2])
    ruins = recalcular(sys.argv[2])
    if ruins is None:
        print("AVISO: LibreOffice indisponível; as fórmulas serão calculadas ao abrir no Excel")
    elif ruins:
        sys.exit("ERRO em fórmulas:\n" + "\n".join(ruins[:30]))
    else:
        print("Fórmulas conferidas: nenhum erro")
    print("Gerado:", sys.argv[2])


if __name__ == "__main__":
    main()
