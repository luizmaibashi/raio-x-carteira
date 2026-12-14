# Arquitetura do Raio-X da Carteira

Seis visões do mesmo sistema. Cada uma tem o diagrama, o que ele mostra e o que significa para o negócio. Os nomes de arquivo e função são os do código; as premissas (P01 a P23) estão em [`PREMISSAS.md`](PREMISSAS.md).

| Visão | Pergunta que responde |
|---|---|
| [1. A conta](#1-a-conta) | Como o prestador ganha ou perde com cada cliente? |
| [2. Fluxo de dados](#2-fluxo-de-dados) | Por onde passa um dado, da nota fiscal ao veredito? |
| [3. Módulos e dependências](#3-módulos-e-dependências) | Quem depende de quem no código? |
| [4. Fronteiras de confiança](#4-fronteiras-de-confiança) | O que sai da máquina, para onde e com que trava? |
| [5. Sequência ao mover o controle de preço](#5-sequência-ao-mover-o-controle-de-preço) | O que acontece em um clique? |
| [6. Decisões e o que cada uma protege](#6-decisões-e-o-que-cada-uma-protege) | Por que foi feito assim e quanto custaria mudar? |

## 1. A conta

Para cada cliente, o prestador compara quanto fica com ele em dois regimes. A diferença entre os dois é a resposta.

```mermaid
flowchart TB
    P["Preço de hoje P"] --> S["S: Simples puro<br/>fica com P × (1 − a)"]
    P --> Qe["Preço que deixa o cliente indiferente Q*<br/>com crédito: P × (1 − c)<br/>sem crédito: P ÷ (1 + t)"]
    Qe --> Q["Preço em H<br/>Q = Q* + r × (P − Q*)"]
    R["Poder de preço r<br/>0% a 100%"] --> Q
    Q --> H["H: IBS/CBS por fora<br/>fica com Q × (1 − a + c) + K"]
    S --> D{"H − S"}
    H --> D
    D -->|"positivo"| G["Recolher por fora rende"]
    D -->|"negativo"| F["Ficar no Simples puro"]
```

| Símbolo | O que é | De onde vem |
|---|---|---|
| `a` | Alíquota efetiva do DAS | `raio_x/das.py` (Fator R, anexo e faixa, P15 e P23) |
| `c` | Fatia de IBS/CBS dentro do DAS | Partilha do anexo (P14, P16) |
| `t` | IBS/CBS por fora (10,5% em 2027) | Resolução do Senado 61/2026 (P13); de 2028 em diante, cenário |
| `r` | Quanto do preço o prestador consegue manter | Controle na tela |
| `K` | Créditos de IBS/CBS das compras do prestador | Campo na tela |

**Para o negócio.** O cliente com crédito aceita pagar mais em H, porque desconta o imposto. O cliente sem crédito (loja do Simples, pessoa física) só aceita pagar o mesmo, então o preço sem imposto cai. `r` mede a força de negociação: em 0% o cliente dita o preço; em 100% o prestador mantém o preço de hoje. "Preço a manter" é o `r` em que `H − S` vira zero na carteira inteira (`poder_de_preco_indiferenca` em `raio_x/modelo.py`).

## 2. Fluxo de dados

```mermaid
flowchart LR
    subgraph Entrada
        EX["Perfil sintético"]
        CSV["CSV<br/>cliente; valor; regime"]
        XML["XMLs de NFS-e<br/>padrão nacional"]
    end
    XML --> NF["nfse.py<br/>soma por tomador<br/>descarta CPF"]
    NF -. "opcional, só CNPJ" .-> CN["cnpj.py<br/>sugere regime"]
    EX --> TAB["Tabela editável<br/>Sua carteira"]
    CSV --> TAB
    NF --> TAB
    CN --> TAB
    TAB --> ENT["entrada.py<br/>valida e vira lista de clientes"]
    ENT --> MOD["modelo.py<br/>S × H por cliente e carteira"]
    DAS["das.py<br/>a e c do DAS"] --> MOD
    ANX[("anexos_simples.json<br/>tabelas da lei")] --> DAS
    MOD --> LAC["lacunas.py<br/>pontos de atenção"]
    MOD --> PAI["painel.py<br/>tabelas, sensibilidade, dossiê"]
    MOD --> EXP["explicacao.py<br/>fatos para a IA e verificador"]
    LAC --> TELA["Tela"]
    PAI --> TELA
    EXP --> TELA
    PAI --> DOS["Dossiê .md<br/>para o contador"]
```

**Para o negócio.** O dado entra por três portas e converge numa tabela que a pessoa pode corrigir antes de qualquer conta. Depois disso há um caminho só: o cálculo sai de `modelo.py` e tudo o mais (tela, alertas, texto da IA, dossiê) lê desse resultado. Um número nunca é calculado duas vezes de jeitos diferentes, por isso a tela, o dossiê e o texto da IA não se contradizem.

## 3. Módulos e dependências

As setas apontam de quem usa para quem é usado. O núcleo de cálculo (`das.py` e `modelo.py`) não conhece a tela, a IA nem a internet.

```mermaid
flowchart TB
    APP["app.py<br/>tela Streamlit"]
    subgraph NUC["Núcleo de cálculo"]
        DAS["das.py"]
        MOD["modelo.py"]
    end
    subgraph ENTR["Entrada"]
        ENT["entrada.py"]
        NF["nfse.py"]
        CN["cnpj.py"]
    end
    subgraph SAI["Saída"]
        PAI["painel.py"]
        LAC["lacunas.py"]
        EXP["explicacao.py"]
    end
    REC["receita.py<br/>cliente do motor da Receita"]
    APP --> ENT & NF & CN & MOD & DAS & PAI & LAC & EXP & REC
    ENT --> MOD
    NF --> CN
    MOD --> DAS
    PAI --> MOD & DAS
    LAC --> MOD & PAI
    EXP --> MOD & DAS & PAI
    REC --> DAS
```

Fora da tela, quatro scripts preparam os dados que o app só lê:

```mermaid
flowchart LR
    SEN["Texto oficial da lei<br/>(Senado e Câmara)"] --> GA["scripts/gerar_anexos.py"] --> J1[("dados/anexos_simples.json")]
    MOT["Motor aberto da Receita<br/>rodando localmente"] --> GC["scripts/gravar_conferencia.py"] --> J2[("dados/conferencia_receita.json")]
    GEM["Gemini"] --> GE["scripts/gerar_explicacoes.py"] --> J3[("dados/explicacoes_ia.json")]
    GN["scripts/gerar_exemplos_nfse.py"] --> J4[("dados/exemplos/nfse/*.xml")]
```

**Para o negócio.** Separar o núcleo de cálculo do resto tem dois efeitos. O primeiro é custo baixo de mudança: trocar Streamlit por outra tela, ou o Gemini por outro modelo, não toca na conta. O segundo é confiança: o núcleo tem testes próprios e é conferido contra o motor da Receita sem depender de nada externo. Os arquivos em `dados/` são gerados uma vez e gravados, então a demo pública não depende do Senado, do motor da Receita nem do Gemini estarem no ar.

## 4. Fronteiras de confiança

O que fica na máquina e o que sai dela.

```mermaid
flowchart LR
    subgraph Local["Na máquina ou na hospedagem do app"]
        DADOS["Nomes e valores dos clientes"]
        CALC["Cálculo"]
        CPF["CPF<br/>lido e descartado"]
    end
    subgraph Fora["Serviços externos"]
        BR["BrasilAPI"]
        GM["Gemini"]
        RF["Motor da Receita"]
        SN["Senado"]
    end
    CALC -- "só números calculados e clientes como C1, C2...<br/>só se houver GEMINI_API_KEY; a demo pública não tem" --> GM
    DADOS -- "só o número do CNPJ<br/>caixa desmarcada por padrão, até 15 consultas" --> BR
    CALC -- "percentuais do DAS<br/>só se o motor rodar localmente" --> RF
    SN -- "texto da lei<br/>baixado pelo script, com SHA-256" --> CALC
```

| Serviço | O que recebe | Quando | Trava |
|---|---|---|---|
| Gemini | Números já calculados, clientes como C1, C2… | Só com `GEMINI_API_KEY`; na demo pública os textos vêm gravados de `dados/explicacoes_ia.json` | Verificador confere cada número; texto com número que não está no cálculo é descartado depois de duas tentativas |
| BrasilAPI | O número do CNPJ do tomador PJ, só com dígitos verificadores válidos | Só com a caixa "Sugerir regime pelo CNPJ" marcada | Limite de 15 consultas por leitura; aviso na tela; resultado fica em memória |
| Motor da Receita | Percentuais de CBS e IBS do DAS | Só se o motor rodar na mesma máquina; na nuvem a tela mostra a conferência gravada | Não recebe dado de cliente |
| Senado | Nada (o script só baixa) | Quando alguém roda `scripts/gerar_anexos.py` | SHA-256 da fonte gravado; falha se a partilha não somar 100% |

**Para o negócio.** O nome do cliente e o faturamento nunca saem para terceiros. Isso reduz o risco de LGPD a quase zero na demo e é o que permite, no futuro, usar carteira real sem reescrever o sistema. O único dado de cliente que pode sair é o CNPJ, que é público, e só com a caixa marcada pela pessoa.

## 5. Sequência ao mover o controle de preço

Streamlit roda o `app.py` inteiro de novo a cada interação. O que muda é o que já está guardado.

```mermaid
sequenceDiagram
    actor P as Pessoa
    participant A as app.py
    participant M as modelo.py e das.py
    participant L as lacunas.py
    participant E as explicacao.py
    participant G as explicacoes_ia.json
    P->>A: move "Quanto do seu preço você consegue manter"
    A->>M: avaliar_carteira com o novo r
    M-->>A: S, H, diferença por cliente, preço a manter
    A->>L: pontos de atenção
    A->>A: veredito, métricas, gráficos e dossiê
    A->>E: montar_fatos (números e clientes como C1, C2...)
    alt texto já gerado nesta sessão
        E-->>A: mostra o texto
    else cenário gravado em explicacoes_ia.json
        A->>G: busca pela chave do cenário
        A->>E: verificar o texto gravado
        alt todos os números estão no cálculo
            E-->>A: mostra o texto e a auditoria
        else algum número não está
            E-->>A: descarta e avisa
        end
    else há GEMINI_API_KEY
        A-->>P: botão "Escrever explicação com IA"
    else sem chave (demo pública)
        A-->>P: mostra o que a IA receberia neste cenário
    end
```

**Para o negócio.** O controle de preço é o centro da demo, e mexer nele nunca chama a IA nem a internet: o recálculo é local e instantâneo. A IA aparece só nos cenários já gravados e conferidos. Por isso a demo pública não tem custo de API, não tem fila e não pode mostrar número inventado.

## 6. Decisões e o que cada uma protege

| Decisão | Alternativa descartada | O que protege | Custo de reverter |
|---|---|---|---|
| Cálculo em código próprio, com os valores da nota conferidos no motor da Receita | Chamar o motor da Receita na demo | Demo no ar sem depender de serviço Java local | Baixo: `receita.py` já existe |
| IA só escreve texto, nunca calcula | IA explicando e calculando | Nenhum número inventado chega à tela | Nenhum motivo para reverter |
| Textos da IA gravados para os perfis de exemplo | Chamar o Gemini a cada visita | Custo zero, sem chave exposta, texto revisado à mão | Baixo: o botão de gerar ao vivo continua no código |
| Tabelas da lei extraídas por script, com SHA-256 | Digitar as tabelas | Erro de digitação; dá para provar a fonte | Médio: o parser depende do HTML do Senado e do DOCX da Câmara |
| Fora do escopo dá erro (ex.: receita acima de R$ 3,6 milhões) | Aproximar | Nenhum número errado com cara de certo | Alto se um dia cobrir o sublimite |
| Consulta de CNPJ desligada por padrão e limitada | Consultar sempre | Nada sai sem a pessoa pedir; tela não trava | Baixo |
| Dossiê em Markdown | PDF | Sem dependência nova no prazo do hackathon | Baixo: trocar o formato de saída em `painel.py` |

## Limites desta arquitetura

- **Estado só na sessão.** Fechar a aba perde a carteira. Guardar exigiria login e banco, com obrigações de LGPD.
- **Streamlit roda tudo de novo a cada clique.** Para cinco clientes é instantâneo; para centenas de notas, a leitura do XML vira o gargalo.
- **A faixa do Simples não é recalculada** quando o preço muda em H (limite do modelo, não da arquitetura).
- **Premissas sem revisão profissional.** A conta está conferida contra o motor oficial, mas a leitura da lei ainda não passou por um contador.
