CREATE TABLE IF NOT EXISTS lancamentos (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, descricao text NOT NULL, categoria text NOT NULL, tipo text NOT NULL CHECK(tipo IN ('receita','despesa')), valor numeric(14,2) NOT NULL CHECK(valor>0), data date NOT NULL, grupo text NOT NULL, parcela integer NOT NULL DEFAULT 1, total integer NOT NULL DEFAULT 1, pagamento text NOT NULL DEFAULT '', conta text NOT NULL DEFAULT 'Principal');
CREATE TABLE IF NOT EXISTS limites (categoria text PRIMARY KEY, valor numeric(14,2) NOT NULL CHECK(valor>0));

CREATE TABLE IF NOT EXISTS categorias (tipo text NOT NULL CHECK(tipo IN ('receita','despesa')), nome text NOT NULL, ativa boolean NOT NULL DEFAULT true, PRIMARY KEY(tipo,nome));
INSERT INTO categorias(tipo,nome) VALUES ('receita','Salário'),('receita','Renda extra'),('receita','Investimentos'),('receita','Reembolso'),('receita','Outros'),('despesa','Alimentação'),('despesa','Moradia'),('despesa','Transporte'),('despesa','Saúde'),('despesa','Lazer'),('despesa','Educação'),('despesa','Compras'),('despesa','Assinaturas'),('despesa','Contas'),('despesa','Outros') ON CONFLICT DO NOTHING;
INSERT INTO categorias(tipo,nome) SELECT DISTINCT tipo,categoria FROM lancamentos ON CONFLICT DO NOTHING;
INSERT INTO categorias(tipo,nome) SELECT 'despesa',categoria FROM limites ON CONFLICT DO NOTHING;
