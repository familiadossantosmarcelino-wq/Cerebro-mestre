---
name: plano-manutencao
description: Revisa os planos de manutenção ANTIGOS feitos em dados.json (layout PCM de 8 abas, gerador ferramentas/plano-manutencao/gerar_plano.py) e guarda os padrões de redação do PCM (Atividade "Como:", ação NC, segurança, termômetro IR). Para plano NOVO de qualquer ativo, usar a skill plano-manutencao-maquina.
---

# Plano de manutenção – layout padrão do PCM

> **Plano novo:** usar a skill `plano-manutencao-maquina` (padrão desde 22/12/2026).
> Esta skill fica para revisar os planos antigos em `dados.json` e como guia dos
> padrões de redação (Atividade "Como:", ação NC, segurança, IR), que valem para as duas.

Todo plano de manutenção sai neste layout, gerado por
`ferramentas/plano-manutencao/gerar_plano.py` a partir de um `dados.json`.
Não montar planilha "na mão" nem mudar a estrutura sem o usuário pedir.

**Por que o layout é fixo:** o plano é importado no ERP Sankhya. Não acrescentar, remover,
renomear nem reordenar abas ou colunas do Plano Mestre sem pedido expresso do usuário.
Folhas de rota de campo (ex.: modelo "SENSITIVA RAUMAK": uma aba por condição/especialidade,
colunas O que fazer / Como / Padrão / Rodando-Parado / Tempo / Pessoas / Frequência) servem só
como referência de conteúdo e redação, não de layout. Ao aproveitar uma delas:
"O que fazer" + "Como" → coluna D (Atividade); "Padrão" → E; "Rodando/Parado" → M;
tempo → O (se mais de 1 pessoa, citar no texto e somar o esforço: min × pessoas);
frequência → G/H/I, uma por linha (nunca herdar frequência de célula mesclada).
Não copiar métodos de toque em painel/carcaça como inspeção rodando: trocar por termômetro IR.

Exemplo completo: `planos-manutencao/manipulacao-lava-loucas/dados.json` →
`Plano_Manutencao_Manipulacao_LavaLoucas.xlsx`.

Planos de referência do layout (feitos pelo usuário – abrir antes de montar um plano novo
para copiar o nível de detalhe, a redação e as seções de Referências):
`planos-manutencao/referencias-layout/` – Paletizador FORCE EVO, Envolvedora ROTOPLAT 3000 HD,
Empacotadora TC 300 W e Posicionador de frascos PFT 15000.

Variações aceitas entre os planos de referência (manter o resto igual):
- Título da coluna J conforme o contador do manual: "Intervalo (horas de ciclo ou ciclos)",
  "Intervalo (horas de trabalho)", "Intervalo (horas de serviço)",
  "Contador do manual (h / ciclos / rotações)" – no JSON: `"rotulo_intervalo_uso"`.
- Linhas extras no Leia-me quando o manual pede: "A cada turno", "Atividades de 10 h",
  "Horas de serviço", "Periodicidade em calendário", "Células editáveis".
- Seções de Referências conforme os documentos recebidos (tabela de lubrificantes,
  tabelas de manutenção ordinária/TPM, funções de segurança do fabricante, dados técnicos e
  valores de regulagem, peças de 1ª necessidade, componentes com código, divergências e lacunas).
- Revisão no subtítulo ("Rev. 03 – dd/mm/aaaa (motivo)") quando o plano é reemitido.

## Fluxo

1. Ler TODOS os documentos recebidos (manual técnico, diagrama de lubrificação,
   catálogo de peças, lista de materiais/DGR, diagrama pneumático, fotos, vídeo).
   Pesquisar normas e bibliografia para o que o manual não cobre.
2. Identificar a configuração real do equipamento (o que está instalado e o que
   o manual genérico traz mas não existe na máquina – isso fica FORA e vai para
   "Divergências e premissas").
3. Preencher `planos-manutencao/<equipamento>/dados.json`.
4. Gerar: `python3 ferramentas/plano-manutencao/gerar_plano.py dados.json Plano_Manutencao_<Equipamento>_<ID>.xlsx`
5. Recalcular no LibreOffice e conferir zero erros `#`:
   `soffice --headless --calc --convert-to xlsx --outdir <tmp> <arquivo>` e ler com `data_only=True`.
6. Entregar o arquivo e dizer no chat: nº de atividades, quantas são do manual /
   sugeridas / sugestão, premissas que precisam de confirmação.

## Abas (ordem fixa)

| Aba | Conteúdo |
|---|---|
| Leia-me | Título, subtítulo (cliente/linha · regime · "Elaborado por PCM – Manutenção · Rev. NN – data") e linhas rótulo/texto: Objetivo, Configuração identificada, Abas, Tópicos, Origem, Horas e ciclos → calendário, Tempo estimado, Por condição, Materiais e códigos, Lubrificantes, Cronograma, Segurança |
| Parâmetros | B4 h/dia · B5 dias/sem · B6 h/sem · B7 h/dia corrido · B8 data início (segunda-feira) · B9 h/ano · B10 fração em ciclo automático · B11 h de ciclo/dia · B12 h de ciclo/sem · B13+ parâmetros extras (produção: paletes/h, lotes/dia…). Entradas em fonte azul e fundo amarelo |
| Plano Mestre | Base única e editável, colunas A–R abaixo. Congelado em D5 |
| Por Tópico | Fórmulas ligadas ao Plano Mestre, agrupadas tópico → periodicidade |
| Por Periodicidade | Fórmulas, agrupadas periodicidade → tópico, com contagem e minutos por grupo |
| Cronograma 52 sem | Só atividades programáveis (sem "Condição" e até 1 ano). Marcas D/S/X por fórmula, semana inicial (H) editável, BJ = execuções por marca, totais e carga em horas |
| Resumo | Matriz tópico × periodicidade (COUNTIFS), origem, condição da máquina, fonte do tempo, minutos por tópico, carga programada |
| Referências | Seções com tabela: conversão horas/ciclos → calendário, diagrama de lubrificação, tabelas TPM do manual, peças de reposição, componentes elétricos/segurança, e "Divergências e premissas" (texto) |

## Plano Mestre – colunas

A ID · B Tópico · C Sistema / conjunto · D Atividade · E Padrão / critério de aceitação ·
F Ação se fora do padrão / observações · G Periodicidade · H Gatilho ·
I Intervalo (dias) / teto · J Intervalo (horas de ciclo ou ciclos) ·
K Intervalo equivalente (dias) – fórmula · L Origem da periodicidade / atividade ·
M Condição da máquina · N Executante · O Tempo estimado (min) · P Materiais / peças ·
Q Segurança · R Ref. manual

## Regras de preenchimento

**Tópicos e prefixo do ID** (numeração por tópico: IMR-01, IMR-02…):
1. IMR – Inspeção mecânica – máquina rodando
2. IER – Inspeção elétrica – máquina rodando (inclui testes de segurança/funcionais com a máquina energizada)
3. IMP – Inspeção mecânica – máquina parada
4. IEP – Inspeção elétrica – máquina parada
5. LUB – Lubrificação
6. PM – Preventiva mecânica – máquina parada
7. PEL – Preventiva elétrica – máquina parada

O pneumático entra na parte mecânica.

**Origem (coluna L) – sempre começar com um destes três textos:**
- `Manual (item do manual – …)` – atividade E frequência escritas no manual. Fundo branco.
- `Sugerida PCM (…)` – atividade está no manual, mas sem frequência; frequência proposta pelo PCM. Fundo amarelo (formatação condicional).
- `Sugestão PCM – atividade não prevista no manual (motivo/norma)` – proposta do PCM. Fundo vermelho-claro. Pode ser excluída sem descumprir o fabricante.

Nunca marcar como "Manual" algo que não foi lido no manual. Sem manual em mãos, nada é "Manual".

**Gatilho (H) e intervalos:**
- `Calendário` → I = dias (1, 7, 30, 60, 91, 182, 364…).
- `Horas` → J = horas de ciclo do manual; I opcional = teto em dias.
- `Ciclos <unidade>` (ex.: `Ciclos camada`, `Ciclos palete`, `Ciclos lote`) → J = nº de ciclos; a unidade aponta para um parâmetro "por hora" na aba Parâmetros (`unidades_ciclo` no JSON).
- `Condição` → sem intervalo; fica fora do cronograma.

**Periodicidade (G)** – texto que aparece nas visões e no Resumo: `Diário`, `Semanal`,
`Mensal`, `Trimestral`, `Semestral`, `Anual`, `Por condição`. Quando o manual dá horas ou
ciclos, converter para calendário com a produção real e mostrar o valor do manual entre
parênteses: `1 semana (200 h)`, `4 semanas (35.000 ciclos – camadas)`,
`Anual (90.000 ciclos – paletes; teto PCM)`. Arredondar para a semana/mês inteiro mais
próximo sem passar mais de 10% do prazo exato (senão, para baixo). Acima de 1 ano: teto
anual do PCM. Registrar a tabela de conversão em Referências.

**Condição da máquina (M):** `Rodando`, `Energizada` ou `Parada`.

**Executante (N):** `Operador`, `Mecânico`, `Eletricista` (outros só se o usuário pedir).

**Tempo (O):** minutos por execução, 1 executante, inteiro ≥ 1. Se vier do manual (tabelas
TPM), escrever `t. manual hh:mm` na coluna R – o Resumo conta isso.

**Materiais (P):** descrição + código do fabricante do componente (Festo, SICK, Siemens,
SEW…) + código ERP do fornecedor da máquina. Sem código: "cód. a levantar".

**Segurança (Q):** texto padrão por condição:
- Rodando: observar de fora do cercado/proteções, não burlar portas, cortinas ou muting.
- Energizada: máquina fora de ciclo, ninguém na área de risco, só o executante comanda.
- Parada: LOTO na chave geral e na válvula de ar (garra multicadeado), NR-12; NR-10 para elétrica; NR-33/NR-35 quando aplicável.

**Ref. (R):** item do manual (ex.: `4.4.1; 4.4.2.1 (t. manual 00:05)`), diagrama, catálogo ou norma.

## Formato do dados.json

```json
{
  "titulo": "Plano de manutenção – <Equipamento> – <NS/TAG>",
  "subtitulo": "<Fabricante> · <Cliente – linha (regime)> · Elaborado por PCM – Manutenção · Rev. 00 – dd/mm/aaaa",
  "equipamento": "<Equipamento> – <NS/TAG>",
  "leia_me": [["Objetivo", "..."], ["Configuração identificada", "..."]],
  "parametros": {
    "horas_dia": 24, "dias_semana": 7, "data_inicio": "2027-01-04", "fracao_ciclo": 1,
    "obs_horas_dia": "...", "obs_dias_semana": "...",
    "extras": [{"nome": "Paletes por hora (produção real)", "valor": 8, "obs": "...", "entrada": true},
               {"nome": "Camadas por hora (ciclos de camada)", "valor": "=B13*B15", "obs": "Calculado", "entrada": false}],
    "unidades_ciclo": [{"gatilho": "Ciclos camada", "parametro": "Camadas por hora (ciclos de camada)", "valor_por_hora": 56}]
  },
  "nota_cronograma": " texto extra no subtítulo do cronograma (opcional)",
  "atividades": [{
    "id": "IMR-01", "topico": "1. Inspeção mecânica – máquina rodando",
    "sistema": "...", "atividade": "...", "padrao": "...", "acao": "...",
    "periodicidade": "Diário", "gatilho": "Calendário", "intervalo_dias": 1, "intervalo_uso": null,
    "origem": "Sugerida PCM (...)", "condicao": "Rodando", "executante": "Operador",
    "tempo_min": 2, "materiais": "...", "seguranca": "...", "ref": "..."
  }],
  "referencias": {"titulo": "Referências do manual", "subtitulo": "...", "secoes": [
    {"titulo": "...", "cabecalho": ["Col1", "Col2", "Col3", "Col4"], "linhas": [["...", "...", "...", "..."]]},
    {"titulo": "Divergências e premissas (confirmar no local ou com o fabricante)", "cabecalho": null, "linhas": ["1. ...", "2. ..."]}
  ]}
}
```

`valor_por_hora` é só para o gerador decidir quais itens entram no cronograma; a planilha
calcula com a fórmula do parâmetro. O gerador valida prefixo × tópico, origem, condição,
tempo e intervalos e para com erro se algo estiver fora do padrão.

## Visual (o gerador já aplica)

Título 14 negrito azul `1F3864`; subtítulo 9 cinza `595959`; cabeçalho fundo `1F3864`
fonte branca 9 negrito; corpo fonte 9 com borda fina; ID e Tópico fundo `E2EFDA`;
entradas fundo `FFFF99` fonte azul; origem amarela `FFEB9C` / vermelho-claro `FFC7CE`;
cronograma X `F4B183`, S `9DC3E6`, D `DDEBF7`; paisagem, ajustar à largura, linha 4
repetida na impressão, zoom 90%.
