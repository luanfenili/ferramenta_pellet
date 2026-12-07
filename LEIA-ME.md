# Ferramenta de projeção do preço FOB do pellet (TCC)

Aplicação web em Python com interface em Streamlit. Roda no seu computador e abre no navegador.

## Arquivos

| Arquivo | Função |
|---|---|
| `app.py` | Módulo de interface: telas, campos e gráficos. Não faz cálculos estatísticos. |
| `modelo.py` | Módulo de modelo: leitura da planilha, preparação das variáveis, regressões, Equação 19 e validação. |
| `conferencia.py` | Confere, sem a interface, se o módulo de modelo reproduz os valores do TCC. |
| `Base_dados_TCC_pellet.xlsx` | Base histórica (aba **Dados**). Precisa ficar na mesma pasta e com este nome. |
| `requirements.txt` | Bibliotecas necessárias. |
| `.streamlit/config.toml` | Cor principal e configurações do Streamlit (pasta oculta). |

## Instalação (uma única vez)

1. Instale o **Python 3.10 ou mais recente** em https://www.python.org/downloads/.
   No Windows, marque a opção **“Add python.exe to PATH”** na primeira tela do instalador.
2. Descompacte a pasta `ferramenta_pellet` em um local fixo (por exemplo, Documentos).
3. Abra um terminal **dentro da pasta**:
   - Windows: abra a pasta no Explorador de Arquivos, clique na barra de endereço, digite `cmd` e pressione Enter.
   - macOS/Linux: abra o Terminal e use `cd caminho/da/pasta`.
4. (Recomendado) Crie um ambiente virtual, para não misturar bibliotecas com outros projetos:
   ```
   python -m venv .venv
   ```
   Ative-o:
   - Windows: `.venv\Scripts\activate`
   - macOS/Linux: `source .venv/bin/activate`
5. Instale as bibliotecas:
   ```
   pip install -r requirements.txt
   ```

## Atualizar uma instalação existente para a nova interface

1. Substitua o `app.py` da pasta pelo novo.
2. Substitua o arquivo `config.toml` que fica dentro da pasta oculta `.streamlit` (cores, fonte e cantos da interface).
   No Windows, ative em **View → Show → Hidden items** para ver a pasta.
3. Atualize as bibliotecas: `pip install -U -r requirements.txt`.

O `modelo.py` não mudou: os cálculos continuam os mesmos.

## Conferir os cálculos

```
python conferencia.py
```
A última linha deve ser **“44 de 44 valores conferem com o TCC.”**

## Abrir a ferramenta

```
streamlit run app.py
```
O navegador abre em `http://localhost:8501`. Para encerrar, volte ao terminal e pressione **Ctrl + C**.

Nas próximas vezes, basta abrir o terminal na pasta, ativar o ambiente virtual (se criou um) e rodar `streamlit run app.py`.

## Atualizar a base com novos meses

1. Feche a planilha no Excel depois de incluir os meses na aba **Dados**, sem mudar a ordem das colunas.
2. Mantenha o preenchimento **laranja-claro** nas células de HDD que forem estimativas (Equação 10).
   Quando o HDD observado for publicado, digite o valor e retire o preenchimento.
3. Para mudar o período do modelo, altere as células **C2** (início) e **F2** (fim) da aba Dados.
4. Na ferramenta, abra **Dados → Base histórica** e clique em **Recarregar**.

## Problemas comuns

- **“python não é reconhecido”**: o Python não foi adicionado ao PATH. Reinstale marcando a opção indicada no passo 1, ou use `py` no lugar de `python`.
- **“Planilha não encontrada”**: o arquivo precisa se chamar exatamente `Base_dados_TCC_pellet.xlsx` e estar na mesma pasta do `app.py`.
- **“Estrutura da planilha alterada”**: alguma coluna da aba Dados mudou de lugar ou de título.
- **Porta ocupada**: rode `streamlit run app.py --server.port 8502`.
