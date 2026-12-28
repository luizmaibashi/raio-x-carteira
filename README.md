# Raio-X da Carteira

**Para o prestador de serviço do Simples que vende para empresas: vale a pena recolher IBS/CBS por fora do DAS? A resposta sai cliente a cliente, e toda conta pode ser conferida.**

Uma designer do Simples fatura R$ 300 mil por ano, quase tudo com empresas. Se em 2027 ela recolher IBS/CBS por fora, perde R$ 5.026,00 por ano. A opção é semestral: a do 2º semestre de 2027 é feita em março de 2027. O Raio-X mostra isso em segundos e diz quanto do preço ela precisaria manter para a conta virar.

Hack Brasil 2026 · trilha Pagamentos e finanças

- **Demo:** https://raio-x-carteira.streamlit.app (abre com dados sintéticos, sem login e sem instalar nada)
- **Vídeo (menos de 3 min):** https://youtu.be/fA4TjPF1vAA (gravado em novembro, com a CBS de 11,3% estimada pelo TCU; os valores de hoje usam os 10,5% fixados pelo Senado)

![Tela do Raio-X no perfil sintético Designer: veredito, receita com crédito, preço a manter e entrada dos clientes](docs/tela_designer.png)

<details>
<summary><b>English summary</b></summary>

Starting in 2027, Brazil's consumption tax reform (IBS and CBS) creates a pricing dilemma for B2B service providers under *Simples Nacional* (over 70% of companies in the regime sell to other businesses, per IBPT 2025). If a provider stays in flat *Simples*, corporate buyers can only claim the small IBS/CBS slice inside the single tax bill. To give corporate buyers full tax credits, the provider can pay IBS/CBS separately, which increases their own tax bill. Early opt-ins for H1 2027 have until **December 20, 2026** to cancel.

Existing calculators compare tax regimes for the company as a whole. **Raio-X da Carteira** evaluates the portfolio **client by client** and models bargaining power (`r`, the share of today's price the provider keeps):

- **Verdict and price-retention threshold:** for the synthetic Designer profile (R$ 300k/year), paying IBS/CBS separately costs R$ 5,026.00/year at zero pass-through, even with 76.7% of revenue coming from credit-taking firms. Switching only pays off if she keeps at least 55% of her current price.
- **Deterministic tax engine, zero LLM math:** tax tables are parsed by script from the official text of the law (with SHA-256 verification). The Federal Revenue Service's open-source Java calculators confirm the invoice-level arithmetic in 19 recorded cases; they do not validate the percentages themselves.
- **Auditable AI guardrail:** Gemini (`gemini-3.1-flash-lite`) only writes plain-language summaries and client negotiation notes from pre-computed figures, receiving anonymized client IDs (`C1..Cn`). A numerical verifier checks every number in the text against the calculation and discards any invented figure. Judges can inspect, in the UI, the exact payload sent to the model and every number the verifier checked.
- **End-to-end B2B workflow:** accepts synthetic profiles, CSV, or national electronic service invoices (`NFS-e` XML in the official national layout, whose sample files validate against the official XSD; CPFs are discarded on read, and client tax regimes can optionally be suggested via public CNPJ lookup; when enabled, each corporate client's CNPJ is sent to BrasilAPI, a third-party service, capped at 15 lookups), and exports a Markdown brief for the company's accountant.

</details>

> Simulação educativa com dados sintéticos: não substitui a análise de um contador.

## Avalie em 2 minutos

1. Abra a [demo](https://raio-x-carteira.streamlit.app). Ela já carrega o perfil Designer, e o veredito está no topo.
2. Mova o controle **"Quanto do seu preço você consegue manter"** até 60%: o veredito vira, porque passa dos 55% de "Preço a manter".
3. Role até **"Cliente a cliente"**: azul é cliente que rende se ela recolher por fora, vermelho é cliente que custa.
4. Volte o controle para 0% e, em **"Em linguagem simples"**, veja a explicação da IA (fora do ar até ser regravada com a CBS de 10,5%) e abra **"Auditoria do verificador numérico"**: estão ali os números que a IA recebeu, com os clientes trocados por C1, C2…, e cada número que o texto dela cita, conferido contra o cálculo.
5. Clique em **"Baixar dossiê para o contador"** e, no fim da página, abra **"Conferir no motor oficial da Receita"**.

## O problema

A partir de 2027, quem contrata um prestador do Simples Nacional só aproveita como crédito a parte de IBS/CBS que está dentro do DAS, uma fatia pequena. Para dar crédito cheio ao cliente, o prestador pode recolher IBS/CBS por fora, pelo regime regular, sem sair do Simples. Só que aí ele paga mais imposto. A opção é semestral, e o cancelamento da opção do 1º semestre de 2027 encerrou em **20/12/2026**. Para o 2º semestre de 2027, a opção é em março, com cancelamento em maio de 2027.

Se compensa ou não, depende de quem são os clientes: empresa do regime regular usa o crédito; empresa do Simples puro e pessoa física, não. Mais de 70% das empresas do Simples vendem para outras empresas, segundo o estudo *Raio-X do Simples Nacional em 2025*, do IBPT ([InfoMoney, 28/08/2025](https://www.infomoney.com.br/business/reforma-tributaria-expoe-fragilidades-do-simples-nacional-no-modelo-b2b-diz-estudo/)). As calculadoras que existem comparam regimes para a empresa inteira. O Raio-X olha **cada cliente**.

## O que a demo mostra

Três prestadores sintéticos, com respostas diferentes (2027, sem repassar nada do imposto ao preço):

| Perfil | Faturamento | Receita de clientes que usam crédito | Resultado |
|---|---|---|---|
| Designer | R$ 300 mil | 76,7% (precisa de 98,8%) | Fica no Simples puro: por fora custaria **R$ 5.026,00/ano**. A conta vira se ela mantiver 55% do preço |
| Consultora de TI | R$ 420 mil | 100,0% | Por fora rende **R$ 502,91/ano**, mas depende de um cliente que responde por 42,9% da receita |
| Contador (redução de 30%) | R$ 312 mil | 96,2% (precisa de 98,1%) | Fica no Simples puro por **R$ 311,54/ano**; a conta vira mantendo 7% do preço |

Com a carteira na tela, o prestador consegue:

- **Decidir antes do prazo.** O veredito diz em uma frase qual regime deixa mais dinheiro com ele em 2027 e quanto, e mostra o prazo da opção por recolher por fora conforme a data.
- **Saber com quem negociar.** O gráfico cliente a cliente mostra quem rende e quem custa se ele recolher por fora: a indústria aproveita o crédito, a loja do Simples e a pessoa física não.
- **Chegar à negociação com um número.** "Preço a manter" é quanto do preço de hoje ele precisa segurar para a troca compensar. O controle de preço mostra o resultado de 0% a 100%.
- **Olhar além de 2027.** A linha do tempo vai até 2033, com a alíquota de 2028 em diante marcada como cenário.
- **Ver o que o cálculo não mede.** Pontos de atenção por regra fixa: receita concentrada num cliente, imposto que vence antes do recebimento, preço que depende de cláusula de repasse e redução de 30% que mudaria a resposta.
- **Entender em linguagem simples.** Uma explicação e o que dizer a cada cliente, escritas por IA, com cada número conferido contra o cálculo. A tela mostra o que a IA recebeu e o que foi conferido.
- **Levar ao contador.** O dossiê sai em 1 clique (`.md`): veredito, memória do DAS, tabela cliente a cliente e premissas legais.

A carteira entra de três formas: exemplo pronto, CSV ou os XMLs das notas fiscais de serviço (NFS-e, padrão nacional). O leitor segue o leiaute nacional 1.01: os XMLs de exemplo validam contra o XSD oficial ([`scripts/validar_nfse_xsd.py`](scripts/validar_nfse_xsd.py)). Na leitura, o CPF é descartado; para tomadores PJ, o usuário pode ativar a sugestão de regime pela base pública de CNPJ. **Ao ativar, o CNPJ de cada tomador PJ é enviado à [BrasilAPI](https://brasilapi.com.br), serviço de terceiro** (só o número, até 15 consultas por leitura); o resultado fica em memória e o documento não é gravado. Desligada por padrão.

## Por que dá para confiar nos números

1. **Nenhum número sai da IA.** Alíquota, imposto e resultado vêm de código determinístico. A IA só escreve texto: recebe os números já calculados, com os clientes trocados por C1, C2…, e [um verificador](raio_x/explicacao.py) confere cada número citado. Texto com número que não existe no cálculo é descartado.
2. **Tabelas da lei geradas por script.** [`scripts/gerar_anexos.py`](scripts/gerar_anexos.py) lê os Anexos III e V do Simples Nacional no texto oficial da lei (LC 214/2025 no Senado e a alteração da LC 227/2026 na Câmara) e grava URL, data e SHA-256 de cada fonte. O gerador falha se uma linha da partilha não somar 100%.
3. **Conferência com o motor oficial, com limite claro.** As [calculadoras de código aberto da Receita Federal](https://github.com/ReceitaFederal) (licença MIT), que rodam como serviço separado, confirmam a multiplicação do valor da nota pelos percentuais de CBS e IBS em 19 casos gravados. Elas **não** conferem os percentuais: esses vêm das tabelas da lei e de casos calculados à mão nos testes. Na nuvem, a tela mostra a conferência gravada.
4. **Toda regra cita uma premissa** (P01 a P23), com fonte legal, data de consulta e grau de certeza: [`docs/PREMISSAS.md`](docs/PREMISSAS.md). Nenhuma passou ainda por revisão profissional, e as de certeza média ou baixa estão marcadas para conferir.
5. **Fora do escopo dá erro, não número aproximado.** Exemplo: receita acima de R$ 3,6 milhões.
6. **Mais de 130 testes automatizados**, incluindo testes da tela, validação de XSD e auditoria do verificador.

## Arquitetura

```mermaid
flowchart LR
    subgraph ENT["Entrada"]
        EX["Perfil sintético"]
        CSV["CSV"]
        XML["XMLs de NFS-e<br/>CPF descartado"]
    end
    subgraph NUC["Cálculo determinístico, sem IA"]
        DAS["das.py<br/>alíquota do DAS"]
        MOD["modelo.py<br/>Simples puro × por fora<br/>cliente a cliente"]
        LAC["lacunas.py<br/>pontos de atenção"]
    end
    subgraph SAI["Saída"]
        TELA["Tela: veredito,<br/>preço a manter, gráficos"]
        DOS["Dossiê .md<br/>para o contador"]
        EXP["explicacao.py<br/>texto da IA com<br/>cada número conferido"]
    end
    ANX[("Tabelas da lei<br/>extraídas do Senado")] --> DAS
    EX & CSV & XML --> MOD
    DAS --> MOD --> LAC
    MOD --> TELA & DOS & EXP
    LAC --> TELA
    EXP --> TELA
    XML -. "só o CNPJ, se a pessoa marcar" .-> BR["BrasilAPI"]
    EXP -. "só números e clientes como C1, C2..." .-> GM["Gemini"]
    DAS -. "confere valores da nota" .-> RF["Motor aberto da Receita"]
```

Linhas tracejadas são serviços externos. Nome e faturamento dos clientes nunca saem da máquina. Visões detalhadas: [`docs/ARQUITETURA.md`](docs/ARQUITETURA.md).

| Módulo | O que faz |
|---|---|
| `scripts/gerar_anexos.py` → `dados/anexos_simples.json` | Tabelas do Simples (faixas e partilha de 2027 a 2033) extraídas do texto oficial |
| `raio_x/das.py` | Fator R, faixa, alíquota efetiva do DAS, parte de CBS/IBS dentro do DAS e teto do ISS |
| `raio_x/modelo.py` | Simples puro × IBS/CBS por fora, por cliente e na carteira; receita mínima com crédito para empatar; preço a manter |
| `raio_x/lacunas.py` | Pontos de atenção por regra (concentração P20, prazo de recebimento P21, repasse em contrato P09, redução de 30% P06) |
| `raio_x/explicacao.py` | Números que a IA recebe (Gemini), verificador que confere cada número citado e descarte após duas falhas |
| `raio_x/entrada.py`, `raio_x/nfse.py`, `raio_x/cnpj.py` | Carteira por CSV ou XML de NFS-e, com sugestão opcional de regime por CNPJ (consulta à BrasilAPI, desligada por padrão) |
| `raio_x/receita.py`, `scripts/gravar_conferencia.py` | Cliente HTTP do motor da Receita e conferência gravada |
| `app.py`, `raio_x/painel.py` | Tela em Streamlit, cenários, sensibilidade e exportação de dossiê para o contador |
| `scripts/gerar_exemplos_nfse.py`, `scripts/validar_nfse_xsd.py` | XMLs sintéticos de exemplo e validação contra o XSD oficial (esta precisa de `pip install xmlschema`, fora do `requirements.txt`) |
| `.github/workflows/manter_demo.yml` | Mantém a demo acordada no Streamlit Community Cloud |

Python 3.12, Streamlit, Altair, `google-genai`. Os textos da IA para os perfis de exemplo ficam gravados em `dados/explicacoes_ia.json` (o original da IA e a revisão humana), e a demo pública não chama a API.

## Rodar localmente

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest
.venv/bin/streamlit run app.py
.venv/bin/pytest
```

Os testes de integração com as calculadoras da Receita (portas 8080 e 8082) são pulados se elas não estiverem no ar. Para gerar explicações novas: `GEMINI_API_KEY=... python scripts/gerar_explicacoes.py`.

## Vigia de normas

A regra tributária muda durante a transição, e premissa velha dá número errado com cara de certo. [`scripts/vigiar_normas.py`](scripts/vigiar_normas.py) roda no GitHub Actions sob comando manual (o agendamento diário foi desligado em 21/12/2026), compara o que Senado, Receita, CGSN e Comitê Gestor do IBS publicaram com o que já foi visto e abre uma issue com as premissas que podem ter sido afetadas. Ele não usa IA e não altera cálculo: a decisão é de uma pessoa. Fonte que não responde, ou que muda de formato, vira aviso.

Para ver o que ele teria acusado desde uma data, sem gravar nada: `python scripts/vigiar_normas.py --simular-desde 2026-11-18`. Fica de fora o que essas fontes não listam, como atos de estados e municípios.

## Limites conhecidos

- A faixa do Simples não é recalculada quando o preço muda com o recolhimento por fora.
- O efeito no caixa do split payment e do prazo de recebimento aparece como alerta, não como número.
- A CBS de referência de 2027 é 10,5%, fixada pela Resolução do Senado nº 61, de 10/12/2026. Alíquotas de 2028 em diante são cenário, porque ainda não há alíquota oficial de IBS.
- O verificador da IA confere se cada número citado existe no cálculo, não o sentido da frase. Por isso os textos dos perfis de exemplo também foram revisados à mão.
- Cláusula de repasse e elegibilidade à redução de 30% (registro em conselho) aparecem como alerta: a tela não lê contratos nem consulta conselhos. Falta a revisão de um contador.

## Licença

MIT. As calculadoras da Receita Federal não estão copiadas aqui: rodam como serviço separado.
