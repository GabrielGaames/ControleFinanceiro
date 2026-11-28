# Meu Financeiro 2.0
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
Sem edição direta de lançamentos (exclua e recadastre), despesas recorrentes automáticas, metas independentes, fechamento de fatura de cartão, relatórios anuais ou restauração integral pela interface. Conta/cartão é um campo de classificação. Alertas aparecem no painel, não por push. Saldo é receitas menos despesas do mês, não saldo bancário real. O arquivo original não foi recuperado; esta é uma reconstrução.
