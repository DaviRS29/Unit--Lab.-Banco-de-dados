# Sintomas a rastrear

Cada item descreve um número estranho visto nos relatórios `clima_mensal` ou `selic_mensal`.
Para cada um, descubra:

1. **De qual execução** (E01 a E10) o problema veio.
2. **Qual é a causa** (o que aconteceu com o arquivo, a requisição ou a configuração).

Registre a hora de início e de fim na ficha (`ficha_rastreamento.csv`). Limite: 15 minutos por sintoma.
Os sintomas não estão em nenhuma ordem particular e podem existir outras anomalias nos dados que não estão nesta lista.

| Sintoma | O que aparece no relatório |
|---|---|
| S01 | Na Selic, os meses de julho a dezembro de 2021 aparecem com o dobro de dias (62 em julho). |
| S02 | Em dezembro de 2023, a temperatura média de Aracaju aparece como 50 °C e a umidade média como 27%. |
| S03 | Os meses de 2024 aparecem com o dobro de horas registradas (1.488 em julho) e não existe nenhum mês de 2025. |
| S04 | A carga da Selic planejada para 01/01/2024 a 31/10/2026 não aparece: não existe nenhum valor desse período. |
| S05 | Julho de 2020 tem 744 horas registradas, mas só 672 com temperatura. |
| S06 | Na Selic, faltam os meses de março a junho de 2021. |
| S07 | Não existe dezembro de 2022 e novembro de 2022 tem só 469 horas registradas. |
| S08 | Março de 2021 aparece com 768 horas registradas (o mês tem 744). |
| S09 | Na Selic, faltam os meses de julho a dezembro de 2023. |
| S10 | Agosto de 2024 não aparece no relatório de clima. |
