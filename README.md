# `export-gear`

Automação (Selenium + Python) para baixar, em lote, os arquivos anexados a solicitações do **GEAR** (Power Apps) armazenados no **SharePoint** da Sabesp. A ideia e a estrutura seguem o mesmo padrão do projeto `tcpo-sabesp`: um `export.py` que orquestra o fluxo e módulos em `utils/` com as ações de cada tela.

## Pré-requisitos

- Google Chrome e ChromeDriver compatível (gerenciado automaticamente pelo Selenium Manager a partir do Selenium 4.6+);
- Python 3 com as dependências de `requirements.txt`;
- Acesso (login corporativo/SSO) ao GEAR e ao SharePoint da Sabesp.

```powershell
pip install -r requirements.txt
```

## Como usar

1. Edite a lista `CODIGOS` em `export.py` com os números de solicitação que deseja baixar.
2. Rode `python export.py`.
3. Informe no terminal o caminho da pasta onde os `.zip` devem ser salvos (ela é criada automaticamente se não existir).
4. O Chrome abre no link do GEAR. Faça login (se solicitado) e navegue manualmente até a tela de listagem de Solicitações — a mesma tela onde aparece o campo **"Pesquisar Solicitação/Descrição"**. Pressione ENTER no terminal para confirmar.
5. A partir daí o robô assume o controle e repete, para cada código da lista: pesquisar → abrir Detalhes → abrir Detalhes (modal) → Acessar Pasta → trocar para a aba do SharePoint → Baixar → fechar a aba → voltar ao GEAR.

Ao final (ou se você interromper com `Ctrl+C`), pressione ENTER quando pedido para fechar o navegador.

## Fluxo detalhado

1. **Abrir o GEAR**: acessa a URL fixa do app Power Apps (`GEAR_URL` em `export.py`).
2. **Pausa para login/navegação manual**: como a autenticação é via SSO corporativo (sem usuário/senha no `.env`), o script pausa com `input()` e só continua quando o usuário confirmar que está na tela de busca.
3. **Busca do código**: localiza o campo de busca (`input[placeholder='Pesquisar Solicitação/Descrição']`) e digita o código atual da lista `CODIGOS`. Aguarda alguns segundos para o resultado único carregar.
4. **Abrir detalhes (2 cliques)**: clica no link **"Detalhes"** da linha do resultado (um `<div>` estilizado do canvas do Power Apps) e, em seguida, no botão **"Detalhes"** do modal com a linha do tempo que aparece (um `<button>` real, renderizado por um componente Fluent UI).
5. **Acessar Pasta**: na tela de detalhes da solicitação, clica em **"Acessar Pasta"**, o que abre uma nova aba do navegador com o SharePoint na pasta daquela solicitação.
6. **Baixar**: na aba do SharePoint, clica no botão **"Baixar"** da barra de comandos. Sem nenhum arquivo selecionado, o SharePoint baixa a pasta inteira (todos os arquivos daquela solicitação) como um único `.zip` nomeado com o próprio número da solicitação.
7. **Download automático, sem diálogo "Salvar como"**: o Selenium não consegue interagir com janelas nativas do Windows. Por isso o Chrome é configurado (`download.prompt_for_download = False` + `download.default_directory`) para salvar o arquivo automaticamente na pasta escolhida, com o nome padrão, sem exibir a janela "Salvar como". O resultado final é o mesmo descrito no passo a passo original (arquivo salvo na pasta certa, com o nome original), só sem o clique manual em "Salvar".
8. **Fechar aba e voltar**: fecha a aba do SharePoint, volta para a aba do GEAR e clica na seta de **voltar** (canto superior esquerdo) para retornar à tela de busca, pronta para o próximo código da lista.

## Resiliência / ações manuais

Assim como o `tcpo-sabesp`, este robô assume que o portal pode mudar de estrutura a qualquer momento (especialmente porque vários elementos do GEAR usam classes CSS geradas/hashadas pelo Fluent UI, que não são estáveis entre builds). Por isso, sempre que um passo automático falha (`clicar_voltar`, `clicar_baixar`, detecção da nova aba, detecção do fim do download), o script **pausa e pede para você fazer aquele passo manualmente** no navegador e confirmar com ENTER, em vez de travar ou lançar erro.

Se algum seletor parar de funcionar definitivamente, ajuste-o em:

- `utils/gear.py` — busca do código, "Detalhes" (linha e modal), "Acessar Pasta", seta de voltar;
- `utils/sharepoint.py` — botão "Baixar".

Os seletores priorizam **texto visível** (`"Detalhes"`, `"Acessar Pasta"`, `"Baixar"`) e atributos estáveis (placeholder, `data-icon-name`) em vez de classes hash, para serem o mais resistentes possível a mudanças visuais que não alterem os textos dos botões.

## Estrutura

```
export-gear/
├── export.py            # Orquestração do fluxo e lista CODIGOS
├── requirements.txt
└── utils/
    ├── browser.py        # Setup do Chrome (download automático) + busca em iframes
    ├── downloads.py      # Espera o download terminar na pasta de destino
    ├── gear.py            # Ações na tela do GEAR (Power Apps)
    └── sharepoint.py       # Ação "Baixar" no SharePoint
```
