# Formato do plano.json

Veja um arquivo completo em `assets/exemplo.json`. Blocos:

## maquina
`nome` (obrigatório, ex.: "Seladora SX-200 (NS 1234)"), `fabricante`, `empresa`, `linha`, `elaborado_por` (padrão "PCM – Manutenção"), `revisao` (ex.: "Rev. 00").

## regime
`horas_dia`, `dias_semana`, `fracao_efetiva` (0 a 1, padrão 1), `data_inicio` ("AAAA-MM-DD", segunda-feira), `obs` (de onde veio: "Informado pelo usuário em ..." ou "Premissa a confirmar"), `fracao_obs`.

## producao e contadores
Só se o manual usa ciclos ou horas de um componente. `producao` são os dados de entrada (`id`, `nome`, `valor`, `obs`). `contadores` são calculados **por dia corrido** (`id`, `nome`, `formula`, `obs`).

```json
"producao":   [{"id": "caixas_h", "nome": "Caixas por hora", "valor": 300, "obs": "Informado pelo usuário"}],
"contadores": [{"id": "ciclos", "nome": "Ciclos por dia corrido", "formula": "caixas_h*horas"}]
```

A fórmula aceita `+ - * / ( )`, números, os ids já definidos e estes prontos: `horas_dia`, `dias_semana`, `horas_dia_corrido` (média com os dias parados), `horas` (a anterior × fração efetiva). A id usa letras minúsculas, números e `_`.

## leia_me
Textos obrigatórios: `objetivo` (documentos usados), `configuracao` (o que está instalado e como foi identificado), `materiais` (de onde vêm os códigos e o que falta), `lubrificantes`, `seguranca`. Opcional: `extras`, lista de `[título, texto]`, por exemplo a explicação da condição de reserva.

## atividades
| Campo | Conteúdo |
|---|---|
| `chave` | apelido único, letras minúsculas/números/`_`. Obrigatória na prática para o que vem do manual, pois a cobertura aponta para ela |
| `topico` | IMR, IER, IMP, IEP, LUB, PM ou PEL |
| `sistema` | conjunto da máquina |
| `atividade` | o que fazer e em quais pontos |
| `padrao` | critério de aceitação, com valor |
| `acao` | o que fazer se fora do padrão. Se o tempo é do manual, escrever "Tempo do manual: 00:10" aqui (é assim que o Resumo conta) |
| `periodicidade` | ver abaixo |
| `origem` | `manual`, `frequencia_sugerida` ou `sugestao` |
| `origem_detalhe` | texto entre parênteses: "4.4.1 – 200 h de automático", "2.6 pede sem frequência", "linha 24/7" |
| `condicao` | Rodando, Energizada, Parada ou Parada (modo manual) |
| `executante` | Operador, Mecânico, Eletricista, Lubrificador |
| `tempo_min` | homem-minutos, inteiro |
| `materiais` | peças com descrição e código, lubrificantes, ferramentas especiais |
| `seguranca` | bloqueio e riscos daquela tarefa |
| `ref` | seção, tabela ou página |
| `semana_inicial` | opcional, 1 a 52, para escalonar no cronograma |

O ID (IMP-03, PM-01...) é gerado pelo script. Para citar outra atividade no texto, escreva a chave entre chaves: "Com desgaste: trocar ({troca_corrente})". O script põe o ID certo.

### periodicidade
Texto: `Diário`, `A cada 2 dias` a `A cada 6 dias`, `Semanal`, `Quinzenal`, `A cada 3 semanas`, `Mensal`, `A cada 6 semanas`, `Bimestral`, `Trimestral`, `Quadrimestral`, `Semestral`, `A cada 9 meses`, `Anual`, `A cada 18 meses`, `A cada 2 anos` a `A cada 5 anos`, `Diário em operação`, `Por condição`.

Com contador do manual:
```json
{"contador": 2600, "unidade": "cortes", "base": "ciclos"}
{"contador": 90000, "unidade": "ciclos", "base": "ciclos", "teto": "Anual"}
{"contador": 200, "unidade": "h"}
```
`base` é a id do contador diário (sem ela, usa `horas`). O script escolhe o maior período que cabe, com 5% de tolerância, e escreve "Quinzenal (2.600 cortes)". `teto` limita o período. `periodo` força um valor, e o script avisa se o contador vencer antes.

## cobertura
Um registro por item de manutenção encontrado nos documentos:
```json
{"item": "Tab. 7.2 – lubrificar guia linear (500 h)", "ref": "7.2, p. 41", "atividades": ["lub_guia"]}
{"item": "Prensor pneumático", "ref": "3.6", "atividades": [], "motivo": "Opcional não instalado (catálogo do NS não lista)"}
```
Itens iguais em seções diferentes podem apontar para a mesma atividade.

## referencias
Lista de seções da aba Referências: `titulo`, `colunas` (até 4, opcional) e `linhas` (lista de células, ou texto corrido). Inclua: tabelas de manutenção do manual, lubrificantes, peças de primeira necessidade, componentes com código, **divergências e lacunas** e regras gerais de segurança. A cobertura é acrescentada sozinha. `referencias_fonte` é o subtítulo da aba.
