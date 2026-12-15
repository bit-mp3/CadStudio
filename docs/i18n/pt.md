<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · **Português** · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Apresentação de desenhos e ventilação no AutoCAD para Windows x64

### [Baixar o CadStudio para Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guia de comandos](./commands-pt.md) · [Versões](https://github.com/bit-mp3/CadStudio/releases)

</div>

![Editor de carimbo com célula selecionada e lista de responsáveis](../images/pt/stamp.png)

Precisa alterar o sobrenome de quem fez a revisão em vinte folhas? Abra **Carimbos**, expanda **Folhas** e marque as folhas. Altere o sobrenome na prévia e clique em **Aplicar às folhas**. **Confira toda a linha antes de confirmar.** Campos em branco apagam os valores anteriores. [Campos da edição em lote (russo)](../commands.md#как-обновить-несколько-штампов)

## Idioma da interface

A partir do CadStudio 1.6, você pode escolher entre 11 idiomas ao abrir o programa pela primeira vez. Para mudar depois, use o seletor ao lado da busca na paleta. Reinicie o AutoCAD para atualizar o título nativo da paleta.

O botão do globo permite mudar o idioma durante o trabalho. A preferência fica salva no computador para a sua conta do Windows e funciona sem internet. Pesquise pelo nome traduzido, pelo nome em russo ou pelo código do comando do AutoCAD. A troca de idioma preserva o conteúdo dos carimbos e os nomes das camadas e blocos do DWG.

O instalador oferece russo, inglês, alemão, espanhol, francês, português do Brasil e árabe. A faixa de opções do AutoCAD (CUIX) e as solicitações do AutoLISP continuam em russo. Algumas mensagens podem aparecer em inglês ou russo.

## Norma e idioma do desenho

Em **Quadros** ou **Carimbos**, escolha a **Norma de desenho** e o **Idioma do desenho** separadamente. Você pode usar, por exemplo, os ajustes de papel do Brasil (NBR 16752) com textos em inglês. Os rótulos predefinidos, como “Projetou” e “Verificou”, aparecem no idioma escolhido na prévia e no DWG. Os nomes e os textos que você digitar ficam como foram escritos.

Em um rascunho novo e vazio, o modelo inicial depende do idioma da interface. O russo seleciona SPDS, o chinês usa um modelo baseado em GB/T e os demais idiomas usam o modelo internacional ISO. Para usar os ajustes brasileiros, selecione o Brasil. Os Estados Unidos também têm ajustes próprios. Vários países compartilham o modelo ISO. Confira se o modelo atende aos requisitos do projeto. [Normas e fontes (em russo)](../drawing-standards.md)

No AutoCAD 2021 ou posterior, os cabeçalhos traduzidos das tabelas internas do AutoLISP exigem o modo Unicode (`LISPSYS` em `1` ou `2`).

## Compatibilidade

Um só instalador atende à edição completa do AutoCAD no Windows 10 e 11 x64. Primeiro verifique se a sua versão do AutoCAD funciona no computador.

| AutoCAD | Como abrir o CadStudio |
| --- | --- |
| 2015-2027 | O instalador copia uma biblioteca para cada versão. Abra um DWG e procure a guia **Чертежи** na faixa de opções. |
| 2012-2014 | O AutoLISP abre o editor sobre o desenho. Se a guia não aparecer, carregue `Start.lsp` manualmente. |
| 2010-2011 | Carregue `Start.lsp` manualmente para ativar a paleta e a faixa de opções. |
| 2007-2009 | O carregamento manual disponibiliza a paleta e os comandos. Essas versões não têm a guia **Чертежи**. |

No AutoCAD 2027, testamos a conexão e os comandos no Core Console. Para 2007-2026, verificamos os componentes e a seleção de arquivos sem executar o AutoCAD. Ainda falta validar a instalação completa e a abertura das janelas no AutoCAD. [Testes por versão (russo)](../build.md#проверки)

O AutoCAD 2007-2024 exige o .NET Framework 4.8. Para textos em russo no AutoCAD 2007-2020, a página de códigos do sistema deve ser Windows-1251.

O programa não oferece suporte ao AutoCAD LT, macOS, navegadores, Windows de 32 bits ou versões do AutoCAD anteriores a 2007. [Interfaces da Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Instalação

1. Salve os desenhos, feche o AutoCAD e baixe [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). O arquivo não tem assinatura digital. Antes de executá-lo, compare a soma de verificação com o valor [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publicado.
2. Execute o EXE e clique em Instalar. Você precisará de permissões de administrador e do [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). O Python já está incluído. O CadStudio dispensa conta e assinatura.
3. Abra uma só instância do AutoCAD e trabalhe com uma cópia do DWG. Se a paleta estiver fechada, digite `CADSTUDIOPALETTE`.

### Carregamento manual

Digite `APPLOAD`, cole o caminho na caixa de seleção de arquivos e clique em Carregar.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Você também pode abrir a pasta em CadStudio no menu Iniciar do Windows. O carregador atende às versões de 2007 a 2020. Se o comando não for reconhecido em outro DWG, repita o carregamento nesse desenho. Mantenha as configurações globais de segurança.

## Criar a primeira folha

<img src="../images/pt/palette.png" align="right" width="270" alt="Paleta com busca de comandos">

Em **Apresentação**, abra **Quadros**. Escolha o tamanho e a orientação do papel. Para inserir somente a moldura, deixe **Inserir carimbo com o quadro** desmarcado.

Marque a opção para informar o nome da obra, a etapa e o número da folha. Na próxima folha, ative a transferência de dados e a numeração automática. Depois, basta alterar o título.

Em **Carimbos**, clique em uma célula da prévia. Edite as funções, reordene as linhas e salve grupos de responsáveis.

Digite parte do nome na busca, por exemplo **Numeração**. Se o AutoCAD estiver aguardando um ponto ou uma seleção de objetos, conclua a operação ou clique em **Cancelar comando**.

<br clear="right">

[Preparar uma folha (russo)](../commands.md#лист-с-рамкой) · [Editor de carimbo (russo)](../commands.md#редактор-штампа)

| Quadros | Índice de folhas |
| --- | --- |
| ![Tamanho, orientação e margens do papel](../images/pt/frame.png) | ![Conferência dos nomes e números das folhas](../images/pt/book.png) |

## Ventilação e áreas dos ambientes

Confira uma cota conhecida. Uma unidade no modelo deve corresponder a um milímetro. Em **Área do cômodo**, selecione o contorno interno, os eixos das paredes ou ambos os contornos. Compare a área útil com a área até os eixos e insira a indicação na planta.

Abra a ferramenta de medição diretamente em **Ventilação de apartamentos**. Preencha os dados dos apartamentos, salve a tabela em CSV e envie a vazão para **Dimensionar duto**.

Trace o eixo do duto com uma polilinha aberta ou segmentos de reta. Selecione o eixo, abra **Traçado por eixo** e clique em **Ler eixos**. Confira a seção, configure as saídas e clique em **Desenhar**.

### Grelhas diferentes no mesmo trecho

Escolha o estilo **Detalhado**, abra **Saídas** e clique em um número na prévia. Para cada saída, escolha um dos cinco símbolos ou um bloco do DWG atual. Ajuste a rotação e a escala. Os números aparecem apenas na prévia.

| Nós | Saídas |
| --- | --- |
| ![Cinco símbolos de ventilação](../images/pt/nodes.png) | ![Bloco do desenho na terceira saída](../images/pt/outlets.png) |

Se o bloco estiver em um arquivo separado, abra **Nós** e escolha **Arquivo DWG**. [Exemplo com três blocos (russo)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### Verificar o traçado

Abra **Verificar traçados**. Para dutos do CadStudio, escolha **Rede existente** e clique em **Verificar**. Para tubulações, selecione os eixos no espaço do modelo e escolha **Eixos escolhidos**. Use camadas diferentes para a ida e o retorno.

A lista mostra folgas, sobreposições e conexões em cotas diferentes. Indique a camada das paredes para verificar as travessias em planta. Selecione uma linha e clique em **Na planta** para aproximar a vista. Use **Vista anterior** para voltar.

![Folga de 12 mm selecionada nos resultados](../images/pt/check.png)

A verificação preserva a geometria. Confira as cotas e as aberturas nas paredes. Repita a verificação depois de editar o desenho. [Limites da verificação (russo)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### Medição e dimensionamento

| Área do cômodo | Ventilação de apartamentos | Traçado por eixo |
| --- | --- | --- |
| ![Dois contornos do mesmo ambiente](../images/pt/area.png) | ![Tabela de vazão por apartamento](../images/pt/air.png) | ![Parâmetros do traçado do duto](../images/pt/route.png) |

A vazão e a velocidade fornecem uma seção preliminar. Verifique à parte a perda de carga, o ruído e os requisitos do projeto. A axonometria automática da ventilação está desativada.

[Criar um duto a partir de uma polilinha (russo)](../commands.md#от-полилинии-до-воздуховода) · [Guia de ventilação (russo)](../../sheet-studio/Вентиляция.md)

## Visão geral das ferramentas

A faixa de opções tem 73 itens, incluindo o botão da paleta. Na busca da paleta, você encontra mais sete ferramentas de ventilação e medição. [Guia de comandos](./commands-pt.md)

- **Anotação e apresentação**. Copie com numeração, insira cotas, alinhe textos e crie molduras, carimbos, tabelas e listas.
- **Edição e utilitários**. Edite polilinhas, substitua blocos, transforme seleções e gerencie camadas, layouts e ordem de desenho.
- **Cálculos, produtos e desenhos**. Some comprimentos e áreas, calcule armaduras e telas, organize itens e especificações, insira eixos, níveis, linhas de chamada e janelas de visualização e imprima em PDF.

[Catálogo pessoal (russo)](../../sheet-studio/catalog/README.md)

## Atualizar ou desinstalar

### Central de atualizações

A versão 1.8.1 adapta os controles ao tamanho da janela e mostra a seção do duto com cotas. Para novas anotações, o CadStudio escolhe uma fonte instalada no Windows conforme o perfil do desenho e o sistema de escrita. O instalador não inclui fontes.

O **CadStudio 1.8.1** exige o instalador completo. Na versão 1.7.0, abra a Central de atualizações pela área de notificação do Windows. Nas versões anteriores, baixe o instalador completo pelo link no início da página. O ícone aparece na área de notificação quando você abre o editor no AutoCAD e continua disponível depois que você fecha o AutoCAD. Outra forma de abrir a central é pelo menu **Iniciar > CadStudio > CadStudio Central de atualizações**.

1. O CadStudio consulta o GitHub uma vez por dia sem enviar dados dos desenhos. Você pode desativar **Verificar diariamente** e clicar em **Buscar atualizações** quando quiser.
2. Escolha **Folhas e carimbos**, **Ventilação**, **Áreas dos cômodos** ou **Idiomas**. Clique em **Baixar** para salvar o instalador escolhido e usá-lo sem internet. Se houver mudanças nos componentes compartilhados, use o instalador completo.
3. Salve os desenhos, feche o AutoCAD e clique em **Instalar**. Conceda as permissões de administrador solicitadas pelo Windows e confirme a instalação.

O CadStudio verifica a assinatura RSA do manifesto e a soma de verificação SHA-256 de cada pacote. Os arquivos EXE não têm assinatura Authenticode.

### Versões anteriores, configurações e desinstalação

Ao atualizar a versão `1.1.2`, o instalador pode propor a criação de um backup da pasta anterior. Confirme a transferência para prosseguir. Se houver duas cópias, mova a excedente para fora de `ApplicationPlugins`.

Configurações e rascunhos ficam em `%LOCALAPPDATA%\SheetStudio`. O editor usa a porta local 8766. Se outra instância estiver usando a porta, salve o trabalho nela e feche-a.

Feche o AutoCAD e desinstale o CadStudio em Aplicativos instalados do Windows. Para descarregar uma faixa de opções carregada manualmente, use `CUIUNLOAD`.

## Ajuda

[Compilar o código-fonte (russo)](../build.md) · [Relatar um erro](https://github.com/bit-mp3/CadStudio/issues/new)

Informe a versão do AutoCAD, o número da atualização e a etapa em que ocorreu o erro. Remova os desenhos de trabalho e os dados pessoais dos exemplos.
