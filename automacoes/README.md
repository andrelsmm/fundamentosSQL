# Download automático da Certidão Negativa de Débitos Federais

Script para baixar a Certidão Negativa (ou Positiva com Efeitos de Negativa)
de Débitos Relativos aos Tributos Federais e à Dívida Ativa da União para uma
lista de CNPJs, direto do site oficial da Receita Federal.

## Uso

1. Instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

2. Tenha o Google Chrome instalado (o Selenium baixa o chromedriver
   compatível automaticamente a partir da versão 4.6).

3. Edite a lista `CNPJS` no início de `baixar_certidao_negativa_federal.py`
   com os CNPJs que deseja consultar.

4. Rode o script:

   ```bash
   python baixar_certidao_negativa_federal.py
   ```

5. Para cada CNPJ, uma janela do Chrome será aberta com o campo já
   preenchido. **Resolva o captcha manualmente** e, em seguida, volte ao
   terminal e pressione ENTER para o script continuar e salvar o PDF.

Os PDFs são salvos em `certidoes/`, junto com um log
(`certidoes/log_certidoes.csv`) indicando sucesso/falha por CNPJ.

## Por que o captcha não é resolvido automaticamente?

O serviço da Receita Federal exige a resolução de um captcha justamente para
impedir consultas automatizadas em massa. Contornar essa proteção
programaticamente violaria os termos de uso do site. Por isso, o script
automatiza tudo o que é possível (navegação, preenchimento do CNPJ, geração
e download do PDF) e deixa apenas a resolução do captcha a cargo do usuário.

## Ajustando os seletores do formulário

Sites governamentais mudam o HTML com alguma frequência. Se o script parar
de encontrar o campo do CNPJ, o botão de consulta ou o resultado, abra a
página em um navegador, use "Inspecionar elemento" (F12) e atualize as
constantes `SELETOR_*` no topo do script.
