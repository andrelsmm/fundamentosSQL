# Certidão Negativa de Débitos Federais — automação

Duas formas de obter a Certidão Negativa (ou Positiva com Efeitos de
Negativa) de Débitos Relativos aos Tributos Federais e à Dívida Ativa da
União para uma lista de CNPJs.

## Opção 1 — `certidao_api_serpro.py` (recomendada, sem captcha)

Usa a API oficial **Consulta CND** da Serpro, autenticando com certificado
digital ICP-Brasil e-CNPJ (mTLS) + Consumer Key/Secret — sem captcha — e
envia os PDFs obtidos por e-mail via SMTP da **Brevo**.

### Pré-requisitos

- Contrato ativo do produto "Consulta CND" na
  [Loja Serpro](https://loja.serpro.gov.br/product/consultacnd), com
  Consumer Key e Consumer Secret.
- Certificado digital ICP-Brasil e-CNPJ (.pfx/.p12) — do próprio CNPJ ou de
  procurador com procuração eletrônica válida no e-CAC para cada CNPJ.
- Conta gratuita na [Brevo](https://www.brevo.com/) com uma chave SMTP
  (menu "SMTP & API" → "SMTP", free tier de 300 e-mails/dia).

### Uso

```bash
pip install -r requirements.txt
cp .env.exemplo .env               # preencha com suas credenciais
cp cnpjs.exemplo.txt cnpjs.txt     # liste os CNPJs, um por linha
python certidao_api_serpro.py
```

Os PDFs vão para `certidoes/` e, ao final, um e-mail com todas as certidões
anexadas é enviado para os endereços em `EMAIL_DESTINATARIOS` (no `.env`).

**Antes de rodar em produção** (o ambiente `producao` é cobrado por
chamada), rode primeiro com `SERPRO_AMBIENTE=trial` no `.env` e confirme na
documentação da Área do Cliente (apicenter.estaleiro.serpro.gov.br, atrás
de login com seu contrato) se o endpoint (`ENDPOINT_CONSULTA`), os
parâmetros da consulta e o nome do campo do PDF na resposta batem com o que
está no script — a documentação pública sem login não expõe esses detalhes
completos, então esses pontos foram montados com base nas informações
publicamente indexadas e podem precisar de ajuste fino. Se o formato da
resposta não bater, o script imprime o JSON bruto para facilitar o ajuste.

`.env` e `cnpjs.txt` nunca devem ser commitados (já estão no `.gitignore`)
por conterem segredos e o certificado aponta para um arquivo fora do repo.

## Opção 2 — `baixar_certidao_negativa_federal.py` (gratuita, com captcha manual)

Não exige certificado digital nem contrato pago. Abre o site público da
Receita Federal, preenche o CNPJ automaticamente e pausa para você resolver
o captcha manualmente antes de salvar o PDF. Veja os detalhes de uso nos
comentários do próprio script.

```bash
pip install -r requirements.txt
python baixar_certidao_negativa_federal.py
```

## Por que a Opção 1 não usa captcha

O site público da Receita Federal usa captcha porque não exige login. A
API Consulta CND da Serpro evita o captcha trocando essa proteção por uma
autenticação mais forte (certificado digital + contrato pago por chamada),
por isso é a via oficial e legítima para automatizar sem depender de
resolução manual do captcha.
