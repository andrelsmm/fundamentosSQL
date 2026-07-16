"""
Consulta a Certidão Negativa de Débitos Relativos aos Tributos Federais e à
Dívida Ativa da União (RFB/PGFN) via API oficial "Consulta CND" da Serpro —
autenticação por certificado digital e-CNPJ, sem captcha — para os CNPJs
listados em `cnpjs.txt`, e envia os PDFs obtidos por e-mail via SMTP (Brevo).

Pré-requisitos
---------------
- Contrato ativo do produto "Consulta CND" na Loja Serpro
  (https://loja.serpro.gov.br/product/consultacnd), com Consumer Key e
  Consumer Secret (disponíveis na Área do Cliente).
- Certificado digital ICP-Brasil e-CNPJ em formato .pfx/.p12 — do próprio
  CNPJ consultado, ou de um procurador com procuração eletrônica válida no
  e-CAC para cada CNPJ consultado.
- Conta gratuita na Brevo (https://www.brevo.com/) com uma chave SMTP
  (Menu "SMTP & API" > "SMTP").

Configuração
------------
1. Copie `.env.exemplo` para `.env` e preencha com suas credenciais reais.
   O `.env` nunca deve ser commitado (já está no .gitignore).
2. Copie `cnpjs.exemplo.txt` para `cnpjs.txt` e liste um CNPJ por linha.
3. Instale as dependências: pip install -r requirements.txt
4. Rode: python certidao_api_serpro.py

Sobre a chamada à API (leia antes de rodar em produção)
---------------------------------------------------------
A autenticação (mTLS com o certificado + Consumer Key/Secret) segue o
padrão documentado e usado por todas as APIs do barramento Serpro, via
POST para https://autenticacao.sapi.serpro.gov.br/authenticate.

Já os detalhes exatos do endpoint de consulta e do formato da resposta
(`ENDPOINT_CONSULTA`, os parâmetros em `consultar_certidao` e a chave do
PDF na resposta) foram montados com base na documentação pública indexável
da Serpro, mas essa documentação completa fica atrás de login na Área do
Cliente (apicenter.estaleiro.serpro.gov.br) — acessível só a quem já tem
contrato ativo, como é o seu caso. Antes de rodar contra o ambiente de
produção (que é cobrado por chamada), confirme nessa documentação:
  - o path exato do endpoint (`/v1/certidao` pode variar);
  - os nomes dos parâmetros de consulta (`niSujeitoPassivo`, `tipoDocumento`);
  - o nome do campo que traz o PDF na resposta.
Se algo não bater, o script imprime o JSON bruto da resposta para você
ajustar rapidamente. Recomendo testar primeiro com SERPRO_AMBIENTE=trial
no `.env` (ambiente de testes, normalmente sem custo) antes de ir para
produção.
"""

from __future__ import annotations

import base64
import os
import re
import smtplib
import sys
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import requests
from dotenv import load_dotenv
from requests_pkcs12 import Pkcs12Adapter

load_dotenv()

# ----------------------------------------------------------------------------
# Configuração — lida do .env e de cnpjs.txt. Nunca hardcode segredos aqui.
# ----------------------------------------------------------------------------

CONSUMER_KEY = os.environ["SERPRO_CONSUMER_KEY"]
CONSUMER_SECRET = os.environ["SERPRO_CONSUMER_SECRET"]
CERT_PATH = os.environ["SERPRO_CERT_PATH"]  # caminho do arquivo .pfx/.p12
CERT_PASSWORD = os.environ["SERPRO_CERT_PASSWORD"]
ROLE_TYPE = os.environ.get("SERPRO_ROLE_TYPE", "TERCEIROS")  # ou "CONTRIBUINTE"
AMBIENTE = os.environ.get("SERPRO_AMBIENTE", "trial")  # "trial" ou "producao"

PASTA_SCRIPT = Path(__file__).parent
ARQUIVO_CNPJS = PASTA_SCRIPT / "cnpjs.txt"
PASTA_SAIDA = PASTA_SCRIPT / "certidoes"

URL_AUTENTICACAO = "https://autenticacao.sapi.serpro.gov.br/authenticate"
URL_BASE = (
    "https://gateway.apiserpro.serpro.gov.br/consulta-cnd-trial"
    if AMBIENTE == "trial"
    else "https://gateway.apiserpro.serpro.gov.br/consulta-cnd"
)
ENDPOINT_CONSULTA = f"{URL_BASE}/v1/certidao"  # confirme na sua documentação

BREVO_SMTP_HOST = "smtp-relay.brevo.com"
BREVO_SMTP_PORT = 587
BREVO_SMTP_LOGIN = os.environ["BREVO_SMTP_LOGIN"]
BREVO_SMTP_KEY = os.environ["BREVO_SMTP_KEY"]
EMAIL_REMETENTE = os.environ["EMAIL_REMETENTE"]
EMAIL_DESTINATARIOS = [
    endereco.strip()
    for endereco in os.environ["EMAIL_DESTINATARIOS"].split(",")
    if endereco.strip()
]


def formatar_cnpj(cnpj: str) -> str:
    digitos = re.sub(r"\D", "", cnpj)
    if len(digitos) != 14:
        raise ValueError(f"CNPJ inválido (esperado 14 dígitos): {cnpj!r}")
    return digitos


def ler_cnpjs(caminho: Path) -> list[str]:
    if not caminho.exists():
        raise FileNotFoundError(
            f"Arquivo de CNPJs não encontrado: {caminho}. "
            "Copie cnpjs.exemplo.txt para cnpjs.txt e preencha."
        )
    cnpjs = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        cnpjs.append(formatar_cnpj(linha))
    return cnpjs


def montar_sessao_com_certificado() -> requests.Session:
    sessao = requests.Session()
    sessao.mount(
        "https://",
        Pkcs12Adapter(pkcs12_filename=CERT_PATH, pkcs12_password=CERT_PASSWORD),
    )
    return sessao


def autenticar(sessao: requests.Session) -> str:
    credenciais = base64.b64encode(f"{CONSUMER_KEY}:{CONSUMER_SECRET}".encode()).decode()
    resposta = sessao.post(
        URL_AUTENTICACAO,
        headers={
            "Authorization": f"Basic {credenciais}",
            "role-type": ROLE_TYPE,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={"grant_type": "client_credentials"},
        timeout=30,
    )
    resposta.raise_for_status()
    return resposta.json()["access_token"]


def consultar_certidao(sessao: requests.Session, token: str, cnpj: str) -> bytes:
    resposta = sessao.get(
        ENDPOINT_CONSULTA,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        params={"niSujeitoPassivo": cnpj, "tipoDocumento": "CNPJ"},
        timeout=60,
    )
    resposta.raise_for_status()
    corpo = resposta.json()

    pdf_base64 = corpo.get("pdf") or corpo.get("documentoPdf") or corpo.get("certidaoPdf")
    if not pdf_base64:
        raise RuntimeError(
            "Não encontrei o campo com o PDF na resposta da API — confirme o "
            f"nome do campo na documentação do seu contrato. Resposta recebida: {corpo}"
        )
    return base64.b64decode(pdf_base64)


def salvar_pdf(cnpj: str, conteudo: bytes) -> Path:
    PASTA_SAIDA.mkdir(parents=True, exist_ok=True)
    data_hora = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho = PASTA_SAIDA / f"certidao_{cnpj}_{data_hora}.pdf"
    caminho.write_bytes(conteudo)
    return caminho


def enviar_email(anexos: list[Path]) -> None:
    mensagem = EmailMessage()
    mensagem["Subject"] = "Certidões Negativas de Débitos Federais"
    mensagem["From"] = EMAIL_REMETENTE
    mensagem["To"] = ", ".join(EMAIL_DESTINATARIOS)
    mensagem.set_content(
        "Segue em anexo a(s) certidão(ões) negativa(s) de débitos federais "
        f"consultada(s) em {datetime.now().strftime('%d/%m/%Y %H:%M')}."
    )
    for caminho in anexos:
        mensagem.add_attachment(
            caminho.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=caminho.name,
        )

    with smtplib.SMTP(BREVO_SMTP_HOST, BREVO_SMTP_PORT) as smtp:
        smtp.starttls()
        smtp.login(BREVO_SMTP_LOGIN, BREVO_SMTP_KEY)
        smtp.send_message(mensagem)


def main() -> None:
    cnpjs = ler_cnpjs(ARQUIVO_CNPJS)
    sessao = montar_sessao_com_certificado()
    token = autenticar(sessao)

    anexos: list[Path] = []
    for cnpj in cnpjs:
        try:
            pdf = consultar_certidao(sessao, token, cnpj)
            caminho = salvar_pdf(cnpj, pdf)
            anexos.append(caminho)
            print(f"[OK] {cnpj}: {caminho}")
        except (requests.RequestException, RuntimeError, ValueError) as erro:
            print(f"[FALHA] {cnpj}: {erro}", file=sys.stderr)

    if not anexos:
        print("Nenhuma certidão obtida — e-mail não enviado.")
        return

    enviar_email(anexos)
    print(f"E-mail enviado para: {', '.join(EMAIL_DESTINATARIOS)}")


if __name__ == "__main__":
    main()
