---
name: plano-manutencao-maquina
description: Cria o plano de manutenção de uma máquina industrial em Excel (8 abas, com cronograma de 52 semanas) a partir do manual do fabricante, catálogo de peças e diagramas. Use sempre que o usuário enviar um manual de máquina ou equipamento e pedir plano de manutenção, plano preventivo, plano de inspeção ou lubrificação, cronograma de manutenção ou PCM, mesmo que não diga "skill" nem "Excel". Use também para revisar um plano feito por ela (mudou a produção, a máquina virou reserva, converter ciclos ou horas em calendário). Para ficha técnica, checklist operacional ou matriz de falhas isolados, não é esta skill.
---

# Plano de manutenção a partir do manual da máquina

O resultado é uma planilha `Plano_Manutencao_<Maquina>_<Modelo ou NS>.xlsx`, um arquivo por máquina, em português do Brasil. Você lê os documentos e escreve as atividades em um JSON; o script `scripts/gerar_plano.py` monta as 8 abas, numera, converte contadores em calendário e confere as fórmulas. Não monte a planilha à mão: o formato já foi aprovado em uso real.

## As regras que definem este plano

1. **Tudo o que o manual manda fazer de manutenção entra no plano.** Quem usa o plano deixa de abrir o manual, então um item esquecido deixa de ser feito. A lista `cobertura` do JSON existe para provar isso, item por item.
2. **O que é sugestão aparece como sugestão.** O usuário precisa saber o que pode cortar sem descumprir o fabricante. São três origens:
   - `manual`: atividade e frequência estão escritas no manual;
   - `frequencia_sugerida`: a atividade está no manual, mas sem frequência ("periodicamente", "regularmente"), e a frequência é sua;
   - `sugestao`: a atividade não está no manual.
   Na dúvida entre duas, escolha a que atribui menos ao manual.
3. **Toda atividade cita a referência** (seção, tabela ou página). Nunca invente código, valor, torque, lubrificante ou referência. Se não consta, escreva que não consta e registre como lacuna.
4. **Material com descrição e código do fabricante.** Se a atividade envolve peça que está no catálogo ou na lista de materiais do diagrama elétrico ou pneumático, coloque a descrição e o código.
5. **Periodicidade sempre em calendário**, com o contador do manual entre parênteses: "Quinzenal (2.600 cortes)". Equipe de manutenção programa por data; "35.000 ciclos" sozinho não diz quando fazer.

## Passo 1 – Entender a operação

Procure as respostas no pedido e nos arquivos. Pergunte só o que faltar, de uma vez:

- Qual é a máquina (modelo, número de série) e quais documentos existem: manual, catálogo de peças, diagrama elétrico, pneumático, de lubrificação, manual de telas, troubleshooting?
- Quantas horas por dia e dias por semana ela roda? É titular ou **reserva**?
- Qual é a produção real, se o manual usa ciclos: peças, caixas ou paletes por hora, e quantos ciclos cada um gera?

Não pare o trabalho esperando resposta. Sem o regime, adote 24 h × 7 dias; sem a produção, use a cadência nominal do manual. As duas premissas são conservadoras. Escreva-as na aba Parâmetros como "premissa a confirmar" e avise na entrega. Confirme a unidade da produção quando ela parecer estranha ("8 paletes por hora" ou "por turno" muda tudo).

## Passo 2 – Ler todos os documentos

Leia por inteiro, não só o capítulo de manutenção. Há manutenção escondida em segurança (testes de emergência), instalação (reaperto após as primeiras horas), operação (limpeza no fim do turno), solução de falhas, lista de peças de primeira necessidade e manuais de componentes.

- Extraia o texto com `pdftotext -layout`. Página sem texto ou com tabela em imagem: converta em imagem (`pdftoppm -r 110 -png`) e olhe.
- Sempre olhe as figuras de lubrificação e as tabelas de manutenção programada: a posição dos pontos e as células mescladas se perdem no texto.
- Vá montando a lista de itens de manutenção com a referência. Ela vira a `cobertura`.
- Identifique a **configuração real** da máquina. Manuais costumam ser genéricos e trazer opcionais. Cruze com o catálogo e o diagrama do número de série. Opcional que não consta: deixe "Por condição – se instalado" ou fora do plano, com o motivo na cobertura.
- Anote divergências entre documentos, sem escolher um lado em silêncio.

Se o documento está em outro idioma, traduza as atividades e mantenha os códigos como estão.

## Passo 3 – Escrever as atividades

Leia `references/formato-json.md` (campos) e `references/criterios-tecnicos.md` (como classificar, converter, tratar máquina reserva, tempos e lubrificação). `assets/exemplo.json` é um plano fictício completo que serve de modelo.

Os sete tópicos, nesta ordem. Use só os que tiverem atividade:

| Prefixo | Tópico | O que entra |
|---|---|---|
| IMR | Inspeção mecânica – máquina rodando | ruído, vibração, vazamento, pressão, qualidade do produto |
| IER | Inspeção elétrica – máquina rodando | testes de segurança energizados, sensores, alarmes, corrente, temperatura |
| IMP | Inspeção mecânica – máquina parada | desgaste, folga, tensão, alinhamento, limpeza, filtros |
| IEP | Inspeção elétrica – máquina parada | painel, cabos, conectores, limpeza de sensores |
| LUB | Lubrificação | graxa, óleo, nível, com a máquina rodando ou parada |
| PM | Preventiva mecânica – máquina parada | em geral, troca de peça |
| PEL | Preventiva elétrica – máquina parada | reaperto, troca de componente, isolamento, backup |

Cada atividade precisa ser executável por quem nunca abriu o manual: o que fazer e em quais pontos, qual é o critério de aceitação (com valor, quando houver) e o que fazer se estiver fora dele. "Verificar corrente" não basta; "Verificar a tensão da corrente de levantamento; flecha de 10 a 15 mm no meio do vão; fora disso, esticar pelo parafuso X" serve.

Uma inspeção que pode terminar em troca gera duas linhas: a inspeção com periodicidade e a troca (PM) "Por condição", ligadas uma à outra.

Complete com sugestões suas onde o manual é omisso e o risco é real (vazamentos de ar, reaperto do painel, termografia, backup do CLP). Poucas e boas: sugestão demais esconde o que o fabricante exige.

## Passo 4 – Gerar

```bash
python3 scripts/gerar_plano.py plano.json --validar
python3 scripts/gerar_plano.py plano.json Plano_Manutencao_<Maquina>_<Modelo>.xlsx
```

ERRO impede a geração: corrija os dados. AVISO pede julgamento: corrija ou saiba explicar. Se faltar `openpyxl`, instale com `pip install openpyxl`.

## Passo 5 – Conferir

- Volte ao manual e compare com a cobertura: capítulo de manutenção, lubrificação, segurança e peças de primeira necessidade. Nada pode ter ficado de fora sem motivo escrito.
- Sorteie cerca de dez atividades e confira valor, código e referência na página de origem.
- Olhe a aba Resumo: a carga anual em horas faz sentido para a equipe? Atividades diárias somam minutos que cabem no turno?
- Abra a planilha como imagem (`soffice --headless --convert-to pdf`, depois `pdftoppm`) e veja se há texto cortado.

## Passo 6 – Entregar

Envie a planilha com um resumo curto: número de atividades e quantas de cada origem, carga em horas por ano, premissas adotadas, o que conferir em campo (placas de redutores, opcionais, divergências) e códigos que faltaram. Guarde o `plano.json`: é nele que se faz a revisão. Para revisar um plano, altere o JSON, suba `revisao` e gere de novo. Se só houver a planilha, reconstrua o JSON a partir dela antes de mudar.
