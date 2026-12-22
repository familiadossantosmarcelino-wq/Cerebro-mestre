# Critérios técnicos

## Frequência
- Copie a frequência do manual quando ela existe, mesmo que pareça exagerada. Se discordar, comente na coluna de observações.
- "Frequentemente", "regularmente", "quando necessário" ou uma lista de "inspeções de rotina" sem prazo: origem `frequencia_sugerida`, citando a expressão usada.
- O manual dá faixa ou gráfico (óleo conforme a temperatura): adote o valor conservador e explique.
- Contador do manual com teto seu (90.000 ciclos levariam 15 meses e você adota anual): a origem continua `manual`, e o detalhe diz "teto de calendário do PCM".

## Converter contador em calendário
1. Descubra o que o manual conta: horas de automático da máquina, horas de funcionamento de um componente, ciclos, voltas. São bases diferentes.
2. Relacione cada uma com a produção real. Exemplo: 8 paletes/h × 24 h = 192 paletes/dia; com 7 camadas por palete, 1.344 camadas/dia; com 2 min de envolvimento por palete, o componente trabalha 6,4 h/dia, e não 24 h.
3. Crie um `contador` por base e deixe o script escolher o período. Registre na `obs` a relação usada ("1 palete = 1 corte").
4. Intervalo menor que 1 dia: o script avisa. Escreva na atividade quantas vezes por turno.
5. Se a máquina tem contadores de manutenção na IHM, diga nas observações que o alarme antecipa a tarefa e que é preciso zerar o contador depois.
6. Borracha, correia, graxa, óleo e filtro envelhecem parados: use `teto`.

## Máquina reserva (roda pouco)
O objetivo muda: garantir que ela funcione no dia em que precisarem dela.
- Use a fração de uso real no regime (ou a premissa declarada). Todo contador recebe `teto` de calendário, porque sozinho pode levar anos.
- Atividades diárias do manual viram `Diário em operação`.
- Acrescente como `sugestao` uma rotina mensal de prontidão: lubrificação de retorno, conservação (pó, oxidação, umidade), drenagem do filtro de ar, teste funcional em automático e testes de segurança. Combine tudo em uma parada.
- Semestral: conferir as peças de primeira necessidade no almoxarifado.
- Falha no teste: a máquina deixa de contar como reserva disponível até o reparo.
- Explique essa lógica em `leia_me.extras`.

## Tempo
- Homem-minutos: tempo do manual × número de pessoas. Escreva "Tempo do manual: 00:30 com 2 pessoas" na coluna de ação.
- Sem tempo no manual: estime incluindo bloqueio, preparação e registro. Referência: observação de rotina 3 a 5 min; inspeção com abertura de proteção 15 a 30 min; troca de componente 30 a 120 min.

## Lubrificação
- Uma linha por combinação de lubrificante, frequência e conjunto. Liste os pontos e a quantidade, se o manual informar.
- Lubrificante exatamente como no manual (tipo, NLGI, viscosidade, marca de referência). Não sugira equivalente sem comparar base, espessante, faixa de temperatura e exigência alimentícia; mudança de graxa exige purga e teste de compatibilidade.
- Óleo de redutor: os manuais costumam se contradizer (troca periódica em um capítulo, lubrificação permanente em outro). Coloque verificação de nível, a troca conforme o manual e peça a conferência da placa. Mineral e sintético não se misturam.

## Onde classificar
- Pneumático (filtro, cilindro, válvula, vazamento) fica na mecânica. Bobina e sensor, na elétrica.
- Teste de emergência, porta e cortina de segurança: IER, condição Energizada.
- Limpeza de sensor e espelho: IEP. Limpeza geral: IMP.
- Ajuste em modo manual com proteção aberta: Parada (modo manual), com o risco escrito.

## Segurança
Escreva na linha o que aquela tarefa exige: bloqueio e etiquetagem da energia elétrica e do ar (LOTO), despressurização, calço de partes suspensas, espera de resfriamento, descarga dos inversores. Serviço elétrico só por profissional habilitado (NR-10); proteções e dispositivos de segurança conforme NR-12. Inspeção com a máquina rodando é feita por fora das proteções. Use os números de seção do manual quando ele descreve o procedimento.

## Divergências
Registre na aba Referências, numeradas: o que cada documento diz, o que foi adotado e como confirmar. Casos comuns: quantidade de mancais ou carros diferente entre manual e catálogo, opcional descrito no manual e ausente no catálogo, óleo diferente entre capítulos, peça no desenho sem descrição.
