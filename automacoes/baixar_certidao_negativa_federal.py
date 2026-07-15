"""
Baixa automaticamente a Certidão Negativa (ou Positiva com Efeitos de Negativa)
de Débitos Relativos aos Tributos Federais e à Dívida Ativa da União, para uma
lista de CNPJs, a partir do serviço oficial da Receita Federal:

    https://solucoes.receita.fazenda.gov.br/Servicos/certidaointernet/PJ/Emitir

Como funciona
-------------
1. Para cada CNPJ da lista `CNPJS`, abre a página oficial em um navegador
   Chrome controlado via Selenium.
2. Preenche o campo do CNPJ automaticamente.
3. Como o serviço exige a resolução de um captcha (e contornar o captcha via
   robô violaria os termos de uso do site), o script pausa e pede para você
   resolvê-lo manualmente na janela do navegador que foi aberta.
4. Após a consulta, salva o resultado (a certidão exibida na tela) como PDF
   na pasta `certidoes/`.

Atenção
-------
Os seletores HTML (IDs dos campos/botões) usados abaixo foram definidos com
base no padrão histórico do formulário da Receita Federal, mas o site pode
mudar sua estrutura a qualquer momento. Se o script não encontrar algum
elemento, abra a página no navegador, use o Inspecionar Elemento (F12) e
ajuste as constantes `SELETOR_*` no topo do arquivo.

Requisitos
----------
    pip install -r requirements.txt

O Google Chrome e o chromedriver compatível precisam estar instalados
(o Selenium Manager, incluso no Selenium >= 4.6, normalmente baixa o
driver correto automaticamente).
"""

from __future__ import annotations

import base64
import csv
import os
import re
from datetime import datetime

from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# ----------------------------------------------------------------------------
# Configuração — ajuste os CNPJs desejados aqui
# ----------------------------------------------------------------------------

CNPJS = [
    "00.000.000/0001-91",
    "11111111000199",
]

URL_EMISSAO = "https://solucoes.receita.fazenda.gov.br/Servicos/certidaointernet/PJ/Emitir"
PASTA_SAIDA = "certidoes"
ARQUIVO_LOG = os.path.join(PASTA_SAIDA, "log_certidoes.csv")
TIMEOUT_SEGUNDOS = 60

# Seletores do formulário — ajuste se a Receita Federal alterar o HTML.
SELETOR_CAMPO_CNPJ = (By.ID, "NI")
SELETOR_BOTAO_CONSULTAR = (By.ID, "btnConsultar")
SELETOR_RESULTADO = (By.ID, "certidao")


def formatar_cnpj(cnpj: str) -> str:
    digitos = re.sub(r"\D", "", cnpj)
    if len(digitos) != 14:
        raise ValueError(f"CNPJ inválido (esperado 14 dígitos): {cnpj!r}")
    return digitos


def montar_driver() -> webdriver.Chrome:
    opcoes = webdriver.ChromeOptions()
    opcoes.add_argument("--start-maximized")
    return webdriver.Chrome(options=opcoes)


def salvar_pagina_como_pdf(driver: webdriver.Chrome, caminho: str) -> None:
    resultado = driver.execute_cdp_cmd("Page.printToPDF", {"printBackground": True})
    with open(caminho, "wb") as arquivo_pdf:
        arquivo_pdf.write(base64.b64decode(resultado["data"]))


def baixar_certidao(driver: webdriver.Chrome, cnpj_original: str) -> str:
    cnpj = formatar_cnpj(cnpj_original)
    driver.get(URL_EMISSAO)

    campo_cnpj = WebDriverWait(driver, TIMEOUT_SEGUNDOS).until(
        EC.presence_of_element_located(SELETOR_CAMPO_CNPJ)
    )
    campo_cnpj.clear()
    campo_cnpj.send_keys(cnpj)

    input(
        f"\nCNPJ {cnpj}: resolva o captcha na janela do navegador e pressione "
        "ENTER aqui para continuar..."
    )

    driver.find_element(*SELETOR_BOTAO_CONSULTAR).click()

    WebDriverWait(driver, TIMEOUT_SEGUNDOS).until(
        EC.presence_of_element_located(SELETOR_RESULTADO)
    )

    os.makedirs(PASTA_SAIDA, exist_ok=True)
    data_hora = datetime.now().strftime("%Y%m%d_%H%M%S")
    caminho_pdf = os.path.join(PASTA_SAIDA, f"certidao_{cnpj}_{data_hora}.pdf")
    salvar_pagina_como_pdf(driver, caminho_pdf)
    return caminho_pdf


def registrar_log(linhas: list[dict[str, str]]) -> None:
    os.makedirs(PASTA_SAIDA, exist_ok=True)
    novo_arquivo = not os.path.exists(ARQUIVO_LOG)
    with open(ARQUIVO_LOG, "a", newline="", encoding="utf-8") as arquivo:
        campos = ["cnpj", "status", "arquivo", "data_hora"]
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        if novo_arquivo:
            escritor.writeheader()
        escritor.writerows(linhas)


def main() -> None:
    driver = montar_driver()
    resultados: list[dict[str, str]] = []
    try:
        for cnpj in CNPJS:
            data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                caminho_pdf = baixar_certidao(driver, cnpj)
                print(f"[OK] {cnpj}: certidão salva em {caminho_pdf}")
                resultados.append(
                    {
                        "cnpj": cnpj,
                        "status": "sucesso",
                        "arquivo": caminho_pdf,
                        "data_hora": data_hora,
                    }
                )
            except (TimeoutException, NoSuchElementException, ValueError) as erro:
                print(f"[FALHA] {cnpj}: {erro}")
                resultados.append(
                    {
                        "cnpj": cnpj,
                        "status": f"falha: {erro}",
                        "arquivo": "",
                        "data_hora": data_hora,
                    }
                )
    finally:
        driver.quit()
        if resultados:
            registrar_log(resultados)
            print(f"\nLog atualizado em: {ARQUIVO_LOG}")


if __name__ == "__main__":
    main()
