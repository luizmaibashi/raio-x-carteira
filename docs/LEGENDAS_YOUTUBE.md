# Legendas do YouTube (PT e EN)

Como publicar em 2 minutos no YouTube Studio (`https://youtu.be/fA4TjPF1vAA`) sem alterar o link do vídeo:

1. Abra **YouTube Studio -> Legendas** no vídeo `Raio-X da Carteira | Hack Brasil 2026`.
2. Em **Português (idioma do vídeo)**, clique em **Adicionar -> Enviar arquivo -> Sem marcação de tempo** e cole o bloco 1 abaixo. O YouTube sincroniza os tempos automaticamente com o áudio de 2:42.
3. Depois que o Português estiver sincronizado, clique em **Adicionar idioma -> Inglês -> Legendas -> Traduzir automaticamente** e substitua cada trecho pelas frases revisadas do bloco 2 abaixo (que já explicam *Simples Nacional*, *DAS* e *IBS/CBS* para jurados estrangeiros).
4. Se quiser deixar o repositório ainda mais enxuto antes do `git merge --squash` na `main`, rode `git rm docs/LEGENDAS_YOUTUBE.md` antes do commit final.

## 1. Transcrição exata em Português (para sincronia automática)

```text
Esta designer fatura trezentos mil reais por ano, quase tudo com empresas. Se em 2027 ela recolher IBS e CBS por fora do Simples, perde cinco mil, quatrocentos e cinquenta reais por ano. E quem já optou tem até vinte de dezembro para desistir.

Antes da ferramenta, a regra em trinta segundos. Quando uma empresa do regime normal contrata um serviço, ela desconta do próprio imposto o IBS e a CBS que vieram na nota. Isso é o crédito. Se o prestador está no Simples, a nota traz só um pedacinho desses impostos, e o cliente desconta pouco. Se o prestador recolhe IBS e CBS por fora do Simples, o cliente desconta tudo, e pode aceitar um preço maior. Só que o prestador também paga mais imposto. Então tudo depende do cliente: uma indústria aproveita o crédito. Uma loja do Simples ou uma pessoa física, não. Por isso o Raio-X olha cliente a cliente.

Cada barra é um cliente. Azul rende mais por fora. Vermelho custa. Setenta e seis vírgula sete por cento da receita dela vem de quem usa crédito, e a troca só se paga a partir de noventa e oito vírgula nove. Então a pergunta certa é quanto do preço ela consegue manter. Com cinquenta e sete por cento, a conta vira. É esse o número que ela leva para a negociação.

Já esta consultora de TI só atende empresas grandes. Para ela, recolher por fora rende quinhentos e três reais a mais. Mas o Raio-X não para no veredito. A decisão depende de um único cliente, um banco, com quarenta e dois vírgula nove por cento da receita. Se ele deixar de usar o crédito, a conta vira. E, recebendo em sessenta dias, ela paga o imposto antes de o dinheiro entrar.

A inteligência artificial traduz o resultado para a língua do dono e prepara a conversa com cada cliente. Mas nenhum número vem da IA. Ela recebe só os números do cálculo, sem nome de cliente, e um verificador confere cada número do texto. Se aparecer um número que não existe no cálculo, o texto é descartado e nunca chega à tela.

E a conta se confere fora daqui. As tabelas do Simples saem por script, direto do texto da lei. No motor de código aberto da Receita Federal, dezenove de dezenove casos batem. Cada regra cita sua base legal, e mais de cem testes automatizados protegem o cálculo.

Segundo o IBPT, mais de setenta por cento das empresas do Simples vendem para outras empresas. Todas têm essa decisão pela frente, e ela pode ser revista a cada semestre. Próximo passo: ler contratos e acompanhar o caixa com o split payment. Raio-X da Carteira: decidir cliente a cliente, com uma conta que se confere.
```

## 2. Tradução revisada em Inglês (para jurados internacionais)

```text
This freelance designer bills R$ 300,000 a year, mostly to corporate clients. If in 2027 she pays Brazil's new VAT taxes (IBS and CBS) outside Simples Nacional, she loses R$ 5,450 a year. And businesses that already opted in have until December 20 to cancel.

Before the tool, here is the tax rule in thirty seconds. When a regular-regime company hires a service, it deducts the IBS and CBS shown on the invoice from its own tax bill. That is a tax credit. If the provider stays in Simples Nacional (Brazil's small-business flat regime), the invoice passes along only a tiny tax slice, so the corporate buyer gets very little credit. If the provider pays IBS and CBS separately outside Simples, the buyer gets the full credit and may accept a higher price. However, the provider also pays higher taxes. So everything depends on who the buyer is: a factory uses the credit. A small retail shop under Simples or an individual consumer does not. That is why Raio-X checks your portfolio client by client.

Each bar is one client. Blue earns more when paying separately. Red costs you money. Here, 76.7% of her revenue comes from buyers that use tax credits, while breaking even at zero pass-through requires 98.9%. So the real question is how much of her current price she can keep. At 57% price retention, the math flips in her favor. That is the exact number she brings to client negotiations.

Meanwhile, this IT consultant only serves large corporations. For her, paying separately yields R$ 503 more per year. Still, Raio-X goes beyond the headline verdict. Her outcome depends on a single client, a bank representing 42.9% of her revenue. If that client stops using the credit, the decision flips. And with 60-day payment terms, she owes the tax before the cash hits her account.

Artificial intelligence translates the result into plain business language and drafts talking points for each client. Yet zero numbers come from the AI. It receives only pre-computed figures, with client names stripped out, and a verifier checks every single number in the response. If a number does not exist in the deterministic calculation, the text is discarded and never reaches the screen.

And every figure can be verified externally. Simples tax tables are extracted by script directly from the official law text. Against the Federal Revenue Service's open-source tax engine, 19 out of 19 cases match. Every rule cites its legal basis, backed by over one hundred automated tests.

According to IBPT, over 70% of Simples Nacional businesses sell B2B. All of them face this choice, which can be revisited every six months. Next steps: contract clause analysis and split-payment cash flow tracking. Raio-X da Carteira: client-by-client tax decisions, backed by verifiable math.
```
