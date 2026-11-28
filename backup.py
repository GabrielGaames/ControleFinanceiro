"""Versioned backup of application data, not PostgreSQL credentials or SQL dumps."""
import io, json, hashlib, hmac, os, zipfile
from datetime import date, datetime, timezone
from decimal import Decimal
from flask import request, Response, flash, redirect, url_for

FIELDS=('descricao','categoria','tipo','valor','data','grupo','parcela','total','pagamento','conta')
MAX_BYTES=32*1024*1024

def encode(rows,limits,categories=None):
    def default(v):
        if isinstance(v,(date,datetime)): return v.isoformat()
        if isinstance(v,Decimal): return str(v)
        raise TypeError()
    payload=json.dumps({'app':'meu-financeiro','versao':1,'criado_em':datetime.now(timezone.utc).isoformat(),'lancamentos':rows,'limites':limits,'categorias':categories},default=default,ensure_ascii=False).encode('utf-8')
    if len(payload)>MAX_BYTES: raise ValueError('Backup excede o limite de tamanho.')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('dados.json',payload)
        z.writestr('sha256.txt',hashlib.sha256(payload).hexdigest())
    return out.getvalue()

def decode(f):
    with zipfile.ZipFile(f) as z:
        if sorted(z.namelist())!=['dados.json','sha256.txt']: raise ValueError('Estrutura do ZIP inválida.')
        if z.getinfo('dados.json').file_size>MAX_BYTES or z.getinfo('sha256.txt').file_size!=64: raise ValueError('Tamanho inválido.')
        payload=z.read('dados.json')
        if not hmac.compare_digest(hashlib.sha256(payload).hexdigest().encode(),z.read('sha256.txt')): raise ValueError('Falha na verificação de integridade.')
    d=json.loads(payload)
    if d.get('app')!='meu-financeiro' or d.get('versao')!=1: raise ValueError('Backup incompatível.')
    def amount(v):
        n=Decimal(v)
        if not n.is_finite() or n<=0 or n>=Decimal('1000000000000') or n!=n.quantize(Decimal('.01')): raise ValueError('Valor inválido.')
        return n
    def string(v):
        if not isinstance(v,str) or '\x00' in v: raise ValueError('Texto inválido.')
        return v
    rows=[]; limits=[]; seen=set(); groups=set()
    for r in d['lancamentos']:
        desc,cat,t,v,day,g,p,n,pay,co=(r[k] for k in FIELDS)
        if t not in ('receita','despesa') or type(p) is not int or type(n) is not int or not 1<=p<=n<=120: raise ValueError('Parcela inválida.')
        key=(g,p)
        if key in groups: raise ValueError('Parcela duplicada no backup.')
        groups.add(key)
        rows.append((string(desc),string(cat),t,amount(v),date.fromisoformat(day),string(g),p,n,string(pay),string(co)))
    for r in d['limites']:
        cat=string(r['categoria'])
        if cat in seen: raise ValueError('Limite duplicado.')
        seen.add(cat); limits.append((cat,amount(r['valor'])))
    categories=d.get('categorias')
    if categories is not None:
        seen=set(); clean=[]
        for r in categories:
            t=r['tipo']; n=string(r['nome']); a=r['ativa']
            if t not in ('receita','despesa') or type(a) is not bool or (t,n) in seen: raise ValueError('Categoria inválida.')
            seen.add((t,n)); clean.append((t,n,a))
        categories=clean
    return rows,limits,categories

def register_backup(app,db):
    @app.get('/backup/download')
    def backup_download():
        try:
            with db() as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                rows=c.execute('SELECT '+','.join(FIELDS)+' FROM lancamentos ORDER BY id').fetchall()
                limits=c.execute('SELECT categoria,valor FROM limites ORDER BY categoria').fetchall()
                categories=c.execute("SELECT tipo,nome,ativa FROM categorias ORDER BY tipo,nome").fetchall()
            data=encode(rows,limits,categories)
            if len(data)>app.config['MAX_CONTENT_LENGTH']-65536: raise ValueError('Backup excede o limite de restauração.')
            return Response(data,mimetype='application/zip',headers={'Content-Disposition':f'attachment; filename=games-finance-backup-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip','Cache-Control':'no-store'})
        except Exception:
            app.logger.exception('Falha ao gerar backup'); flash('Não foi possível gerar o backup.'); return redirect(url_for('index',aba='backup'))
    @app.post('/backup/restore')
    def backup_restore():
        if request.form.get('confirmar')!='sim' or not hmac.compare_digest(request.form.get('senha','').encode(),os.environ['APP_PASSWORD'].encode()):
            flash('Confirmação ou senha inválida. Nenhum dado alterado.'); return redirect(url_for('index',aba='backup'))
        try:
            rows,limits,categories=decode(request.files['arquivo'].stream)
            with db() as c:
                c.execute('LOCK TABLE lancamentos, limites, categorias IN ACCESS EXCLUSIVE MODE')
                c.execute('DELETE FROM lancamentos'); c.execute('DELETE FROM limites')
                with c.cursor() as cur:
                    cur.executemany('INSERT INTO lancamentos ('+','.join(FIELDS)+') VALUES ('+','.join(['%s']*len(FIELDS))+')',rows)
                    cur.executemany('INSERT INTO limites (categoria,valor) VALUES (%s,%s)',limits)
                if categories is not None:
                    c.execute('DELETE FROM categorias')
                    with c.cursor() as cur: cur.executemany('INSERT INTO categorias(tipo,nome,ativa) VALUES (%s,%s,%s)',categories)
                else:
                    c.execute('INSERT INTO categorias(tipo,nome) SELECT DISTINCT tipo,categoria FROM lancamentos ON CONFLICT DO NOTHING')
                    c.execute("INSERT INTO categorias(tipo,nome) SELECT 'despesa',categoria FROM limites ON CONFLICT DO NOTHING")
            flash(f'Backup restaurado: {len(rows)} lançamentos e {len(limits)} limites.')
        except Exception:
            app.logger.exception('Falha ao restaurar backup'); flash('Restauração cancelada. Arquivo inválido ou falha no banco; nenhum dado foi substituído.')
        return redirect(url_for('index',aba='backup'))
