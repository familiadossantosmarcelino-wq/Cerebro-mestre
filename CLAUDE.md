# Instruções para o Claude

## Planos de manutenção
**Padrão a partir de 22/12/2026:** todo plano NOVO de ativo (máquina, equipamento ou
componente) é feito com a skill `.claude/skills/plano-manutencao-maquina/`
(enviada pelo usuário): ler `SKILL.md`, `references/formato-json.md` e
`references/criterios-tecnicos.md`, escrever o `plano.json` e gerar com
`.claude/skills/plano-manutencao-maquina/scripts/gerar_plano.py` (primeiro `--validar`).
Guardar o `plano.json` junto da planilha, um plano por equipamento em subpastas
(ex.: `planos-manutencao/<area>/<equipamento>/`).

Continuam valendo os padrões de redação já combinados, que estão em
`.claude/skills/plano-manutencao/SKILL.md`: coluna Atividade "O que fazer. Como: …",
ação NC padronizada (TAG, evidência, OS, P1 ou D-6), inspeção rodando sem toque
(termômetro IR), nada de número inventado ("a levantar", "A DEFINIR").

Planos antigos (feitos com `dados.json`) são revisados com
`ferramentas/plano-manutencao/gerar_plano.py`, ou convertidos para `plano.json`
quando o usuário pedir.

O layout é fixo (8 abas, 18 colunas no Plano Mestre) porque o plano é importado no
Sankhya: não mudar abas e colunas sem pedido do usuário.
