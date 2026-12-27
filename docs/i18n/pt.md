<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · **Português** · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Pranchas e instalações prediais para AutoCAD e nanoCAD 25 no Windows x64

### [Baixar o CadStudio para Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Guia de comandos](./commands-pt.md) · [Versões](https://github.com/bit-mp3/CadStudio/releases) · [Guia ilustrado · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-PT.pdf)

</div>

O CadStudio 3.0 reúne ventilação, abastecimento de água, esgoto e aquecimento em um único modelo. Localize interferências, leve a vazão de ar dos ambientes ao cálculo de aquecimento e exporte uma lista consolidada de materiais. O nanoCAD 25 agora tem uma paleta própria.

> As capturas mostram o código atualizado com exemplos traduzidos. Os instaladores originais da versão 3.0.0 ainda exibem alguns textos em russo. Os nomes digitados no DWG permanecem como foram informados.

![Modelo de instalações · Interferências](../images/pt/model.png)

**Projeto → Modelo de instalações → Exemplo**

Em Projeto, abra Modelo de instalações e escolha Exemplo. Alterne entre planta e axonometria. Oculte um dos quatro sistemas para acompanhar os trechos nos dois ambientes.

Selecione a terceira interferência. A folga é de 13,98 mm para um mínimo de 50 mm. Os dois primeiros pares se sobrepõem. Nos tubos, acrescente ao raio a espessura da parede e do isolamento.

## Idioma da interface

Clique no globo ao lado da busca para escolher entre 11 idiomas. Reinicie o AutoCAD para atualizar o título da paleta.

A preferência fica salva no computador para a sua conta do Windows e funciona sem internet. Pesquise pelo nome traduzido, pelo nome em russo ou pelo código do comando do AutoCAD. A troca de idioma preserva o conteúdo dos carimbos e os nomes das camadas e blocos do DWG.

![Idioma da interface](../images/pt/languages.png)

O instalador oferece russo, inglês, alemão, espanhol, francês, português do Brasil e árabe. A faixa de opções do AutoCAD (CUIX) e as solicitações do AutoLISP continuam em russo. Algumas mensagens podem aparecer em inglês ou russo.

## Compatibilidade

Um só instalador atende à edição completa do AutoCAD no Windows 10 e 11 x64. Primeiro verifique se a sua versão do AutoCAD funciona no computador.

| CAD | Como abrir o CadStudio |
| --- | --- |
| AutoCAD 2015-2027 | O instalador escolhe a biblioteca adequada. Abra um DWG e digite `CADSTUDIOPALETTE`. |
| AutoCAD 2012-2014 | O AutoLISP abre o editor sobre o desenho. Se a guia não aparecer, carregue `Start.lsp` manualmente. |
| AutoCAD 2010-2011 | Carregue `Start.lsp` manualmente para ativar a paleta e a faixa de opções. |
| AutoCAD 2007-2009 | Carregue `Start.lsp` manualmente para usar a paleta e os comandos. Essas versões não têm uma guia do CadStudio na faixa de opções. |
| nanoCAD 25 x64 | Abra um DWG em uma única instância do nanoCAD 25 x64. No menu Iniciar do Windows, abra **CadStudio nanoCAD**. Selecione os objetos e leia-os novamente após alterações. A paleta requer .NET Framework 4.8. |

O AutoCAD 2007-2024 exige o .NET Framework 4.8. Para textos em russo no AutoCAD 2007-2020, a página de códigos do sistema deve ser Windows-1251.

O programa não oferece suporte ao AutoCAD LT, macOS, navegadores, Windows de 32 bits ou versões do AutoCAD anteriores a 2007. [Interfaces da Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Instalação

Atualize diretamente da versão 1.8.1 com o instalador completo. O núcleo compartilhado mudou. Salve o trabalho e feche os programas CAD e a paleta. Para instalar manualmente, saia do CadStudio na bandeja do sistema. Os quatro instaladores de módulos exigem um núcleo compatível.

1. Salve os desenhos, feche o AutoCAD e baixe [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). O arquivo não tem assinatura digital. Antes de executá-lo, compare a soma de verificação com o valor [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) publicado.
2. Execute o EXE e clique em Instalar. Você precisará de permissões de administrador e do [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). O Python já está incluído. O CadStudio dispensa conta e assinatura.
3. Abra uma só instância do AutoCAD e trabalhe com uma cópia do DWG. Se a paleta estiver fechada, digite `CADSTUDIOPALETTE`.

### Carregamento manual

Digite `APPLOAD`, cole o caminho na caixa de seleção de arquivos e clique em Carregar.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Você também pode abrir a pasta em CadStudio no menu Iniciar do Windows. O carregador atende às versões de 2007 a 2020. Se o comando não for reconhecido em outro DWG, repita o carregamento nesse desenho. Mantenha as configurações globais de segurança.

### nanoCAD 25 x64

Configurações e histórico são separados do AutoCAD. Transfira cálculos por JSON e leia a geometria de novo para vincular outro DWG. Prepare eixos e blocos no desenho. AutoLISP, a faixa de opções do AutoCAD, o traçado por pontos e bibliotecas externas de blocos DWG não estão disponíveis.

![nanoCAD 25 · Abastecimento de água](../images/pt/nano-water.png)

## Novidades desde a versão 1.8.1

### 3.0 · Modelo de instalações

Confira a associação dos terminais. Em Ambientes, selecione a sala e clique em Usar vazão. A mudança de 45 para 120 m³/h eleva a carga total de 2.173,05 para 3.278,55 W e o número de seções de 18 para 27. Verifique o ar externo e a recuperação de calor.

![Usar vazão](../images/pt/model-review.png)

Cada desenho mantém as dez últimas versões. A restauração cria uma nova versão. Insira a tabela consolidada no DWG ou exporte uma pasta de trabalho do Excel com sete planilhas. Salve uma cópia independente em JSON.

A verificação inclui trechos retos e corpos de radiadores. Confira paredes, estrutura, conexões e ramais dos radiadores à parte. Associe manualmente os pontos nos limites dos ambientes.

### 3.0 · CADBereit

Exporte o modelo exato em `.ap` ou uma cópia com plantas e axonometrias. Confira as transições e as cotas de fundo antes de confirmar. Importe `report.json` como novo modelo ou atualize só as vazões após conferir a geometria e as seções.

![CADBereit · AP](../images/pt/model-cadbereit.png)

Em S1, o diâmetro de N3-N4 passa de 160 para 180 mm. A transição fica a 450 mm do tê apenas na cópia exportada.

### 2.3 · Perdas de calor e radiadores

Delimite os ambientes. Verifique paredes, janelas, temperaturas e transmitâncias térmicas. Compare as perdas por transmissão e ventilação com a potência e o número de seções dos radiadores.

Confira as folgas dos radiadores e a perda de carga nos ramais paralelos. Insira os radiadores no DWG e exporte o relatório do Excel com seis planilhas.

| Perdas de calor e radiadores | Paredes e janelas |
| --- | --- |
| ![Perdas de calor e radiadores](../images/pt/heating.png) | ![Paredes e janelas](../images/pt/heat-wall.png) |

Antes de importar a vazão de ar, a sala de estar precisa de 11 elementos e o escritório de 7. Confira o total de 18 elementos acima da planta.

### 2.2 · Abastecimento de água

Nos sistemas V1, T3 e T4, confira entrada, cotas, quantidade de aparelhos, vazões de projeto, diâmetros internos e perdas. Identifique a vazão e a altura manométrica necessárias.

Compare o ponto de operação com a curva da bomba. Cole dados do Excel ou carregue um arquivo CSV ou TSV. Confirme as condições de uso e a curva do fabricante.

| Abastecimento de água | Curva da bomba |
| --- | --- |
| ![Abastecimento de água](../images/pt/water.png) | ![Curva da bomba](../images/pt/pump-curve.png) |

Para a vazão de 1,872 m³/h, o exemplo exige uma altura manométrica de 14,552 m. A curva indica 19,58 m. Confira a diferença de 5,028 m.

### 2.2 · Esgoto

Nos sistemas K1 e K2, confira declividades, cotas de fundo, lâmina de água, velocidades e desníveis. Verifique as prumadas à parte. Insira blocos de ligação e trace linhas de fundo em 3D com as declividades de projeto. Confira a axonometria.

| Esgoto | Axonometria |
| --- | --- |
| ![Esgoto](../images/pt/drain.png) | ![Esgoto · Axonometria](../images/pt/drain-axon.png) |

Siga a ligação do chuveiro de N9 (+3.194 m) até N1 (+0.000 m). As setas indicam o sentido do escoamento até o tubo de queda.

### 2.1 · Perdas e quantitativos

Leia os eixos selecionados. Defina a conexão e as vazões nas grelhas. Selecione dutos circulares ou retangulares. Siga o ramal crítico e confira velocidades, perdas por atrito, perdas localizadas e diferenças de pressão.

![Axonometria](../images/pt/axon.png)

Confira a axonometria, os comprimentos, as áreas de superfície, as curvas e os tês. Exporte a lista para Excel ou insira a tabela no desenho.

| Perdas e quantitativos | Lista de materiais |
| --- | --- |
| ![Perdas e quantitativos](../images/pt/network.png) | ![Lista de materiais](../images/pt/network-spec.png) |

Siga o caminho crítico de N1 a N8. Selecione um trecho para localizá-lo no esquema e conferir a perda de carga.

### 2.0 · Publicar folhas

Use `CADSTUDIOISSUE` para localizar lacunas, duplicatas e problemas de impressão nas folhas dos desenhos abertos. Confira a prévia do índice vinculado. As notas das folhas são preservadas. `CSTSHEETBOOK` continua abrindo a janela `PUBLISH` do AutoCAD.

![Publicar folhas](../images/pt/release.png)

Exporte os carimbos do DWG ativo para XLSX. Altere duas células, carregue a planilha e confira cada linha antes de aplicar.

![Rever alterações · Excel](../images/pt/excel-review.png)

Gere um PDF com marcadores ou PDFs separados em um ZIP. Após confirmar a primeira emissão, compare as páginas plotadas de novo e publique apenas as alteradas. Configure papel e plotadora PDF para cada folha. O limite é de 100 folhas e 96 MB por lote.

### 1.9 · Carimbos

Selecione várias folhas e marque apenas as colunas que deseja alterar. Para substituir um sobrenome, deixe assinaturas e datas desmarcadas. Compare os valores antes de gravar. Campos vazios são ignorados por padrão e a limpeza exige confirmação.

![Carimbos · Rever alterações](../images/pt/compare-stamps.png)

Marque os comandos frequentes com uma estrela. Eles continuam nos favoritos ao trocar o idioma. Rascunhos da renovação de ar são salvos por DWG. Reabra o desenho ou transfira o rascunho em JSON. Resolva conflitos antes de substituir alterações.

![Ventilação de apartamentos](../images/pt/air-draft.png)

### 3.0.0 · Verificações

Se o AutoCAD estiver ocupado, a paleta tenta a conexão de novo sem repetir edições. Ao mudar de guia, verifica o DWG e o layout. Fontes incorporadas geram menos diferenças falsas na reimpressão. A última edição é salva ao fechar a janela.

A versão 3.0.0 passou em 599 testes automatizados. As configurações foram preservadas e os 348 arquivos instalados coincidiram com o pacote. No AutoCAD 2027 e no nanoCAD 25 foram testados cálculos, carimbos, índices, Excel, impressão, salvamento e reabertura. Nas versões anteriores do AutoCAD foi verificada a seleção dos componentes.

> Trabalhe em uma cópia do DWG. Verifique se cada unidade corresponde a um milímetro. Use redes ramificadas sem anéis. Os cálculos são preliminares. Confira dados, equipamentos e resultados antes da emissão.

## Norma e idioma do desenho

Em **Quadros** ou **Carimbos**, escolha a **Norma de desenho** e o **Idioma do desenho** separadamente. Você pode usar, por exemplo, os ajustes de papel do Brasil (NBR 16752) com textos em inglês. Os rótulos predefinidos, como “Projetou” e “Verificou”, aparecem no idioma escolhido na prévia e no DWG. Os nomes e os textos que você digitar ficam como foram escritos.

Em um rascunho novo e vazio, o modelo inicial depende do idioma da interface. O russo seleciona SPDS, o chinês usa um modelo baseado em GB/T e os demais idiomas usam o modelo internacional ISO. Para usar os ajustes brasileiros, selecione o Brasil. Os Estados Unidos também têm ajustes próprios. Vários países compartilham o modelo ISO. Confira se o modelo atende aos requisitos do projeto.

No AutoCAD 2021 ou posterior, os cabeçalhos traduzidos das tabelas internas do AutoLISP exigem o modo Unicode (`LISPSYS` em `1` ou `2`).

## Criar a primeira folha

<img src="../images/pt/palette.png" align="right" width="270" alt="Paleta com busca de comandos">

Em **Apresentação**, abra **Quadros**. Escolha o tamanho e a orientação do papel. Para inserir somente a moldura, deixe **Inserir carimbo com o quadro** desmarcado.

Marque a opção para informar o nome da obra, a etapa e o número da folha. Na próxima folha, ative a transferência de dados e a numeração automática. Depois, basta alterar o título.

Em **Carimbos**, clique em uma célula da prévia. Edite as funções, reordene as linhas e salve grupos de responsáveis.

Digite parte do nome na busca, por exemplo **Numeração**. Se o AutoCAD estiver aguardando um ponto ou uma seleção de objetos, conclua a operação ou clique em **Cancelar comando**.

<br clear="right">

![Editor de carimbo com célula selecionada e lista de responsáveis](../images/pt/stamp.png)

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

Se o bloco estiver em um arquivo separado, abra **Nós** e escolha **Arquivo DWG**.

### Verificar o traçado

Abra **Verificar traçados**. Para dutos do CadStudio, escolha **Rede existente** e clique em **Verificar**. Para tubulações, selecione os eixos no espaço do modelo e escolha **Eixos escolhidos**. Use camadas diferentes para a ida e o retorno.

A lista mostra folgas, sobreposições e conexões em cotas diferentes. Indique a camada das paredes para verificar as travessias em planta. Selecione uma linha e clique em **Na planta** para aproximar a vista. Use **Vista anterior** para voltar.

![Folga de 12 mm selecionada nos resultados](../images/pt/check.png)

A verificação preserva a geometria. Confira as cotas e as aberturas nas paredes. Repita a verificação depois de editar o desenho.

### Medição e dimensionamento

| Área do cômodo | Ventilação de apartamentos | Traçado por eixo |
| --- | --- | --- |
| ![Dois contornos do mesmo ambiente](../images/pt/area.png) | ![Tabela de vazão por apartamento](../images/pt/air.png) | ![Parâmetros do traçado do duto](../images/pt/route.png) |

A vazão e a velocidade fornecem uma seção preliminar.

![Dimensionar duto](../images/pt/section.png)

## Visão geral das ferramentas

[Guia de comandos](./commands-pt.md) · Pesquise pelo nome traduzido, pelo nome em russo ou pelo código do comando. A faixa de opções do AutoCAD usa nomes russos. Alguns comandos pedem dados na linha de comando.

- **Anotação e apresentação**. Copie com numeração, insira cotas, alinhe textos e crie molduras, carimbos, tabelas e listas.
- **Edição e utilitários**. Edite polilinhas, substitua blocos, transforme seleções e gerencie camadas, layouts e ordem de desenho.
- **Cálculos, produtos e desenhos**. Some comprimentos e áreas, calcule armaduras e telas, organize itens e especificações, insira eixos, níveis, linhas de chamada e janelas de visualização e imprima em PDF.

## Atualizar ou desinstalar

### Central de atualizações

![CadStudio 1.8.1 → 3.0.0](../images/pt/updates.png)

1. O CadStudio consulta o GitHub uma vez por dia sem enviar dados dos desenhos. Você pode desativar **Verificar diariamente** e clicar em **Buscar atualizações** quando quiser.
2. Escolha **Folhas e carimbos**, **Ventilação**, **Áreas dos cômodos** ou **Idiomas**. Clique em **Baixar** para salvar o instalador escolhido e usá-lo sem internet. Se houver mudanças nos componentes compartilhados, use o instalador completo.
3. Salve os desenhos, feche o AutoCAD, o nanoCAD e a paleta e clique em **Instalar**. Conceda as permissões de administrador solicitadas pelo Windows e confirme a instalação.

O CadStudio verifica a assinatura RSA do manifesto e a soma de verificação SHA-256 de cada pacote. Os arquivos EXE não têm assinatura Authenticode.

### Versões anteriores, configurações e desinstalação

Ao atualizar a versão `1.1.2`, o instalador pode propor a criação de um backup da pasta anterior. Confirme a transferência para prosseguir. Se houver duas cópias, mova a excedente para fora de `ApplicationPlugins`.

As configurações e os rascunhos ficam separados. O AutoCAD usa `%LOCALAPPDATA%\SheetStudio` e a porta local 8766. O nanoCAD usa `%LOCALAPPDATA%\SheetStudio\nanoCAD` e a porta 8767. Se a porta estiver ocupada, salve o trabalho na outra instância e feche-a.

Se carregou a faixa de opções do AutoCAD manualmente, descarregue-a com `CUIUNLOAD`. Salve os desenhos e feche o AutoCAD, o nanoCAD e a paleta. Saia do CadStudio pela área de notificação e desinstale-o nas configurações do Windows.

## Ajuda

[Relatar um erro](https://github.com/bit-mp3/CadStudio/issues/new)

Informe a versão do AutoCAD ou do nanoCAD, o número da atualização e a etapa em que ocorreu o erro. Remova os desenhos de trabalho e os dados pessoais dos exemplos.
