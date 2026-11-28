# Games Finance 3.0
Aplicativo pessoal Flask + PostgreSQL, sem dados pessoais pré-carregados.

## Publicar no GitHub e Render
1. Extraia o ZIP. Crie um repositório privado no GitHub e envie os arquivos da pasta, incluindo render.yaml, na raiz.
2. No Render, escolha New > Blueprint, conecte o repositório e selecione a branch. O YAML solicita um Web Service e PostgreSQL gratuitos, sujeitos à disponibilidade e às regras vigentes do Render.
3. Defina APP_PASSWORD com senha longa e exclusiva quando solicitado. SECRET_KEY é gerada pelo Render; DATABASE_URL vem do banco. Não publique senhas no GitHub.
4. Aplique o Blueprint. Abra a URL do Web Service e entre com sua senha. O esquema é criado automaticamente na inicialização. Não é necessário executar schema.sql manualmente.

## Alternativa manual
Crie um PostgreSQL e um Web Service Python no Render. Build: `pip install -r requirements.txt`. Start: `gunicorn app:app --workers 1 --threads 4`. Variáveis: DATABASE_URL (URL interna do banco), SECRET_KEY (valor aleatório longo), APP_PASSWORD (senha pessoal). Health check: /health.

## Planilhas
Baixe o modelo na interface. Cabeçalhos: descricao, categoria, tipo (receita/despesa), valor (total), data (AAAA-MM-DD ou DD/MM/AAAA), parcelas, pagamento, conta. Excel usa a primeira aba. CSV em UTF-8. Importação tem prévia e ignora possíveis duplicados; ajuste a planilha antes de confirmar. Não importe novamente um extrato já lançado sem verificar.

## Backup
Exportação Excel guarda lançamentos individuais, não preserva grupos de parcelas ou limites. Para backup integral use pg_dump e pg_restore (formato custom): `pg_dump --dbname="$DATABASE_URL" --format=custom --file=financeiro.dump` e `pg_restore --dbname="$NOVA_DATABASE_URL" --no-owner --no-privileges financeiro.dump` em banco vazio. Use URL externa e acesso autorizado ao executar fora do Render. Não envie dumps ao GitHub. Bancos gratuitos podem expirar; faça backup antes disso.

## Limitações desta versão
Sem edição direta de lançamentos (exclua e recadastre), despesas recorrentes automáticas, metas independentes, fechamento de fatura de cartão, relatórios anuais. Conta/cartão é um campo de classificação. Alertas aparecem no painel, não por push. Saldo é receitas menos despesas do mês, não saldo bancário real. O arquivo original não foi recuperado; esta é uma reconstrução.

## Atualização 3.0
Substitua os arquivos na pasta do repositório existente, preserve .git e as variáveis do Render. Não crie outro Blueprint. Menu lateral com oito abas. Em Backup e restauração, baixe o ZIP integral dos dados do aplicativo (JSON + SHA-256). Guarde em local seguro: não é criptografado. A restauração exige senha e confirmação, substitui lançamentos e limites em uma única transação, preserva grupos de parcelas e recria IDs internos. O ZIP não contém credenciais. Em banco novo, altere DATABASE_URL, aguarde a criação automática das tabelas e restaure o ZIP. Limite de upload 8 MiB e JSON descompactado 32 MiB. Não há agendamento automático. Adicione *.zip e *.dump ao gitignore (já incluso).

## Versão 4
Formulários separados por tipo, categorias reutilizadas, parcelamento opcional, busca e edição individual. Banco, Blueprint e formato de backup preservados.

## Versão 5
A aba Lançamentos reúne receitas e despesas. Categorias podem ser adicionadas ou removidas da seleção sem apagar o histórico; remover uma categoria de despesa remove também seu limite. A tabela categorias é criada automaticamente no PostgreSQL. Backups novos incluem categorias ativas e removidas; backups antigos continuam aceitos.
