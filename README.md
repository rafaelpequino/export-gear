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

1. Copie `codigos.example.json` para `codigos.json` e edite o arquivo privado: cada solicitação é associada a uma lista de imobilizados. Por exemplo, `"20260700003770": ["1240918", "1240919"]` gera `1240918_1240919.zip`. O arquivo `codigos.json` é ignorado pelo Git.
2. Rode `python export.py`.
3. Informe no terminal o caminho da pasta onde os `.zip` devem ser salvos (ela é criada automaticamente se não existir).
4. O Chrome abre no link do GEAR. Faça login (se solicitado) e navegue manualmente até a tela de listagem de Solicitações — a mesma tela onde aparece o campo **"Pesquisar Solicitação/Descrição"**. Pressione ENTER no terminal para confirmar.
5. A partir daí o robô assume o controle e repete, para cada solicitação configurada em `codigos.json`: pesquisar → abrir Detalhes → abrir Detalhes (modal) → Acessar Pasta → trocar para a aba do SharePoint → Baixar → fechar a aba → voltar ao GEAR.

Cada solicitação é baixada apenas uma vez, mesmo quando possui vários imobilizados. Os downloads ocorrem em paralelo; mantenha o programa e o Chrome abertos. Ao terminar a navegação, pressione ENTER quando todos os downloads tiverem sido concluídos. O programa extrai apenas os ZIPs baixados e renomeados nesta execução, cada um em uma pasta com o mesmo nome. Os ZIPs internos e outros ZIPs existentes na pasta de destino permanecem intactos. O ZIP principal é removido somente após a extração bem-sucedida. Ao final, o Chrome permanece aberto e pode ser fechado manualmente.

Se uma pasta de destino já existir ou ocorrer erro na extração, o programa não sobrescreve os arquivos e preserva o ZIP para verificação. Se interromper o programa, downloads pendentes permanecem nas pastas temporárias indicadas no terminal e precisam ser recuperados manualmente.

## Fluxo detalhado

1. **Abrir o GEAR**: acessa a URL fixa do app Power Apps (`GEAR_URL` em `export.py`).
2. **Pausa para login/navegação manual**: como a autenticação é via SSO corporativo (sem usuário/senha no `.env`), o script pausa com `input()` e só continua quando o usuário confirmar que está na tela de busca.
3. **Busca do código**: localiza o campo de busca (`input[placeholder='Pesquisar Solicitação/Descrição']`) e digita o código atual do mapeamento em `codigos.json`. Aguarda pelo menos 5 segundos e só continua quando o código aparece visivelmente no resultado (com timeout de 30 segundos).
4. **Abrir detalhes (2 cliques)**: clica no link **"Detalhes"** da linha do resultado (um `<div>` estilizado do canvas do Power Apps) e, em seguida, no botão **"Detalhes"** do modal com a linha do tempo que aparece (um `<button>` real, renderizado por um componente Fluent UI).
5. **Acessar Pasta**: na tela de detalhes da solicitação, clica em **"Acessar Pasta"**, o que abre uma nova aba do navegador com o SharePoint na pasta daquela solicitação.
6. **Baixar**: na aba do SharePoint, clica no botão **"Baixar"** da barra de comandos. Sem nenhum arquivo selecionado, o SharePoint baixa a pasta inteira (todos os arquivos daquela solicitação) como um único `.zip` nomeado com o próprio número da solicitação.
7. **Download automático, sem diálogo "Salvar como"**: o Chrome salva cada solicitação numa pasta temporária própria dentro da pasta escolhida, sem exibir a janela "Salvar como".
8. **Continuar sem esperar o download**: depois do clique em **Baixar**, o script aguarda até 2 minutos para confirmar que um ZIP ou arquivo temporário apareceu. Se não aparecer, clica novamente, até um total de 3 cliques. Se ainda não começar, pede verificação manual e continua aguardando após ENTER. Quando o download começa, mantém a aba do SharePoint aberta por mais 30 segundos antes de fechá-la e voltar ao GEAR; os próximos códigos são processados enquanto os downloads continuam.
9. **Renomear ZIPs**: quando cada download termina, o programa move o ZIP para a pasta escolhida usando os imobilizados separados por `_`. Quando houve mais de um clique, a movimentação espera a confirmação final do usuário para verificar possíveis downloads duplicados da mesma solicitação. Só são removidas cópias com os mesmos arquivos e conteúdos; se forem diferentes, todos são preservados na pasta temporária e a falha é informada. Arquivos existentes não são sobrescritos.
10. **Confirmar e descompactar**: depois de processar todos os códigos, o programa pede ENTER quando os downloads terminarem, aguarda eventuais renomeações pendentes e descompacta somente os ZIPs baixados nesta execução. Cada ZIP principal vira uma pasta de mesmo nome e é excluído após a extração; arquivos ZIP internos permanecem compactados.
11. **Manter o Chrome aberto**: ao terminar, o programa encerra a conexão do Selenium sem fechar o navegador.

## Resiliência / ações manuais

Assim como o `tcpo-sabesp`, este robô assume que o portal pode mudar de estrutura a qualquer momento (especialmente porque vários elementos do GEAR usam classes CSS geradas/hashadas pelo Fluent UI, que não são estáveis entre builds). Por isso, sempre que um passo automático falha (`clicar_voltar`, `clicar_baixar` ou detecção da nova aba), o script **pausa e pede para você fazer aquele passo manualmente** no navegador e confirmar com ENTER, em vez de travar ou lançar erro.

Se algum seletor parar de funcionar definitivamente, ajuste-o em:

- `utils/gear.py` — busca do código, "Detalhes" (linha e modal), "Acessar Pasta", seta de voltar;
- `utils/sharepoint.py` — botão "Baixar".

Os seletores priorizam **texto visível** (`"Detalhes"`, `"Acessar Pasta"`, `"Baixar"`) e atributos estáveis (`placeholder`, `data-icon-name`, `data-control-name`) em vez de classes hash, para serem o mais resistentes possível a mudanças visuais que não alterem os textos dos botões.

## Estrutura

```
export-gear/
├── export.py            # Orquestração
├── codigos.example.json # Modelo de configuração
├── codigos.json         # Configuração privada (ignorada pelo Git)
├── requirements.txt
└── utils/
    ├── browser.py        # Setup do Chrome (download automático) + busca em iframes
    ├── downloads.py      # Detecção de downloads e renomeação dos ZIPs
    ├── extracao.py       # Extração dos ZIPs principais
    ├── gear.py            # Ações na tela do GEAR (Power Apps)
    └── sharepoint.py       # Ação "Baixar" no SharePoint
```
