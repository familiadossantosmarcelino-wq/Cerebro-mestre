# Instruções para o Claude

## Planos de manutenção
Todo plano de manutenção segue o layout padrão do PCM descrito em
`.claude/skills/plano-manutencao/SKILL.md` e é gerado por
`ferramentas/plano-manutencao/gerar_plano.py` a partir de um `dados.json`
(exemplo: `planos-manutencao/manipulacao-lava-loucas/`; um plano por equipamento em subpastas, ex.: `manipulacao-lava-loucas/valvulas-automaticas/`). Não usar outro formato sem pedido do usuário: o plano é importado no Sankhya, então abas e colunas não mudam.
