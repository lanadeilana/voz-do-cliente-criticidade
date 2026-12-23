# Voz do cliente: do texto à fila de atendimento

Modelo que lê o que o cliente escreve, separa o caso grave do incômodo e coloca o grave na frente da fila de uma pessoa. Junto vêm duas matrizes: uma diz onde o problema é grande e onde é grave, a outra liga a gravidade à intenção de ir embora.

Fiz isso no meu Capstone da pós em Ciência de Dados (PADS) do Insper, usando 10.500 avaliações públicas do app do PicPay nas lojas. O código está aqui para qualquer pessoa usar com os próprios textos de cliente: avaliações, chat, tickets, e-mail.

> Projeto acadêmico, sem vínculo com o PicPay. Os dados são públicos, e e-mails, telefones, CPFs e @perfis foram mascarados.

## O problema

Na Play Store, o PicPay responde 99% das avaliações. Só que nas 1.423 respostas para quem deu 1 ou 2 estrelas aparecem só 12 textos diferentes. Quem perdeu 850 reais recebe "limpe o cache", igual a quem reclamou de propaganda. A resposta segue a estrela, não o que a pessoa contou.

A ideia foi não deixar o grave se perder no volume.

## O que o código faz

1. **Lê e pesa cada texto.** O modelo dá um nível de criticidade a partir de três perguntas, nessa ordem ([codebook](docs/codebook.md)):
   - Tem dinheiro em risco? Então é **Alta**.
   - Se não, a pessoa está impedida de fazer algo? Então é **Média**.
   - Se não, é incômodo ou sugestão: **Baixa**.
2. **Monta a fila.** A ordem é a chance de ser Alta, com um empurrão para quem conta que está esperando. O modelo só ordena: quem responde é uma pessoa.
3. **Gera as duas matrizes**, descritas abaixo.

O modelo é simples de propósito: TF-IDF por palavras e por pedaços de palavra (texto de cliente vem cheio de erro de digitação), mais uma regressão logística com classes balanceadas. Roda em qualquer computador, sem API e sem mandar o texto do cliente para fora da empresa.

## Resultados no caso PicPay

O gabarito tem 300 avaliações que eu marquei à mão, sem ver a sugestão de nenhum modelo. Destas, 288 foram usadas; as outras 12 não se aplicavam. Separei 58 para teste antes de qualquer ajuste.

| Forma de separar o grave | Acha os graves (recall) | Quando diz grave, acerta (precisão) |
| --- | --- | --- |
| Só pelo tema | 50% | 50% |
| Regra de palavras-chave | 59% | 57% |
| **Este modelo** | **86%** (19 de 22) | **66%** |
| Gemini, só com as regras | 91% (20 de 22) | 71% |

- Com mais casos (validação cruzada 5×5 nas 288), o modelo acha **77%** dos graves.
- Os 3 graves que escaparam caíram em Média, nenhum em Baixa: atrasam, mas não somem.
- O Gemini não viu exemplo nenhum, só as regras. A diferença para o modelo foi de 1 caso grave.

`python pipeline.py` reproduz esses números a partir da pasta [`exemplos/picpay`](exemplos/picpay), e o teste automático confere isso.

### Matriz 1: volume × gravidade por tema

![Matriz volume x gravidade](exemplos/picpay/resultados/matriz_volume_gravidade.png)

App e Cartão aparecem muito, mas são pouco graves: é assunto de UX. Cofrinho, Suporte, Pix e Segurança aparecem menos, mas metade ou mais é grave. Priorizar só por volume esconde o risco.

### Matriz 2: gravidade × intenção de sair

![Gravidade x intenção de sair](exemplos/picpay/resultados/matriz_gravidade_saida.png)

Quem tem dinheiro em risco fala quase 5 vezes mais em ir embora (7,2% contra 1,5%; qui-quadrado, p ≈ 0,0001). As 75 falas de saída foram lidas uma a uma.

Isso é intenção declarada, não cancelamento medido. É uma pista para um modelo de churn com dados internos, não uma prova.

## Como rodar

Precisa de Python 3.11.

```bash
git clone https://github.com/lanadeilana/voz-do-cliente-criticidade.git
cd voz-do-cliente-criticidade
pip install -r requirements.txt

python pipeline.py --rotulos exemplos/picpay/rotulados_300.csv --base exemplos/picpay/amostra_avaliacoes.csv \
  --nota nota --tema tema --saida-revisada fala_em_sair_revisado \
  --ignorar-temas "Sem tema específico" "Fora do escopo / Ininteligível" --saida resultados

pytest -q
```

Na pasta `resultados/` ficam:

- `metricas.json`: teste, validação cruzada e erros na operação;
- `fila_priorizada.csv`: a fila do atendimento;
- as duas matrizes, em CSV e em PNG;
- o modelo treinado.

## Usando com os seus dados

Você precisa de dois CSVs:

| Arquivo | Colunas | Dica |
| --- | --- | --- |
| Rótulos (`--rotulos`) | texto + `criticidade` (Alta, Média ou Baixa) | 300 textos marcados à mão já dão um bom começo. Marque sem olhar sugestão de modelo. |
| Base (`--base`) | texto; opcionais: tema, nota | O tema pode vir de qualquer classificador de tema ou sentimento que você já usa. |

- Os nomes das colunas são ajustáveis (`--texto`, `--rotulo`, `--tema`, `--nota`).
- Sem nota, como em chat e ticket, é só não passar `--nota`.
- Sem `--saida-revisada`, a intenção de sair vem de palavras-chave (`src/vozcliente/sinais.py`). Vale ler os casos marcados antes de tirar conclusão.

**Para ir além das lojas:** a mesma lógica serve para conversas de chatbot e da central de atendimento. Com dados internos, dá para cruzar a criticidade do que o cliente relatou com o que ele fez depois (cancelou, parou de usar, atrasou a fatura). Aí a matriz 2 vira uma matriz de propensão a churn de verdade.

## Estrutura

```
pipeline.py               roda tudo pela linha de comando
src/vozcliente/
  modelo.py               TF-IDF + regressão logística, teste separado e validação cruzada
  fila.py                 fila priorizada
  matrizes.py             as duas matrizes e os gráficos
  sinais.py               palavras-chave de espera e de intenção de sair
  texto.py                normalização e máscara de dados pessoais
exemplos/picpay/          rótulos, amostra de 1.685 avaliações de até 3★ e resultados
docs/codebook.md          as regras de criticidade
tcc_original/             o código do Capstone como foi entregue (precisa da base completa)
tests/                    testes, incluindo a reprodução dos números do TCC
```

## Limites

- O gabarito foi feito por uma pessoa só (eu). O próximo passo é uma segunda pessoa marcar uma amostra para medir a concordância.
- O teste tem 58 casos. Por isso também reporto a validação cruzada.
- Quem avalia na loja escolheu avaliar: os números falam de quem escreve, não de todos os clientes.
- As palavras-chave e o codebook foram escritos para português e para banco digital. Para outro setor, revise.
- O impacto em tempo de atendimento e em churn não foi medido. O que proponho é um piloto com grupo de comparação.

## Autoria

Ilana García · Capstone PADS, Insper, 2026 · [github.com/lanadeilana](https://github.com/lanadeilana)

Licença MIT: pode usar, adaptar e citar.
