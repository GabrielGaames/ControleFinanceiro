import os, csv, io, uuid, calendar, secrets, hmac
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template, flash, Response, abort
import psycopg
from psycopg.rows import dict_row
from openpyxl import load_workbook, Workbook
app=Flask(__name__)
app.secret_key=os.environ['SECRET_KEY']
PASSWORD=os.environ['APP_PASSWORD']
app.config.update(MAX_CONTENT_LENGTH=8*1024*1024, MAX_FORM_MEMORY_SIZE=8*1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('RENDER')=='true')
def db(): return psycopg.connect(os.environ['DATABASE_URL'].replace('postgres://','postgresql://',1),row_factory=dict_row)
with db() as c: c.execute(open(os.path.join(os.path.dirname(__file__),'schema.sql')).read())
@app.before_request
def guard():
    if 'csrf' not in session: session['csrf']=secrets.token_hex(32)
    if request.method=='POST' and not hmac.compare_digest(session['csrf'],request.form.get('csrf','')): abort(400)
    if request.endpoint not in ('login','static','health') and not session.get('auth'): return redirect(url_for('login'))
@app.get('/health')
def health(): return 'ok'
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        if hmac.compare_digest(request.form.get('senha','').encode(),PASSWORD.encode()):
            session.clear(); session['auth']=True; return redirect('/')
        flash('Senha incorreta.')
    return render_template('login.html')
@app.post('/logout')
def logout(): session.clear(); return redirect('/login')
def money(v):
    s=str(v).strip().replace('R$','').replace(' ','')
    if ',' in s: s=s.replace('.','').replace(',','.')
    n=Decimal(s).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    if not n.is_finite() or n<=0 or n>=Decimal('1000000000000'): raise ValueError('Valor inválido')
    return n
def day(v):
    if isinstance(v,datetime): return v.date()
    if isinstance(v,date): return v
    try: return date.fromisoformat(str(v))
    except ValueError: return datetime.strptime(str(v),'%d/%m/%Y').date()
def addmonth(d,i):
    y,m=divmod(d.year*12+d.month-1+i,12); return date(y,m+1,min(d.day,calendar.monthrange(y,m+1)[1]))
def parse(r):
    desc=str(r.get('descricao') or '').strip(); cat=str(r.get('categoria') or 'Outros').strip(); tipo=str(r.get('tipo') or 'despesa').lower().strip(); n=int(r.get('parcelas') or 1)
    if not desc or tipo not in ('receita','despesa') or not 1<=n<=120: raise ValueError('Descrição, tipo ou parcelas inválidos')
    v=money(r['valor']); d=day(r['data']); p=str(r.get('pagamento') or ''); conta=str(r.get('conta') or 'Principal')
    if v*100<n: raise ValueError('Valor insuficiente para parcelas')
    return desc,cat,tipo,v,d,n,p,conta
def insert(c,r,skip=False):
    desc,cat,tipo,v,d,n,p,conta=parse(r); cents=int(v*100); q,rem=divmod(cents,n); group=uuid.uuid4().hex
    if skip and c.execute('SELECT 1 FROM lancamentos WHERE descricao=%s AND categoria=%s AND tipo=%s AND data=%s AND valor=%s AND total=%s AND parcela=1 AND conta=%s',(desc,cat,tipo,d,Decimal(q+(rem>0))/100,n,conta)).fetchone(): return 0
    c.execute('INSERT INTO categorias(tipo,nome) VALUES (%s,%s) ON CONFLICT DO NOTHING',(tipo,cat))
    for i in range(n): c.execute('INSERT INTO lancamentos(descricao,categoria,tipo,valor,data,grupo,parcela,total,pagamento,conta) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(desc,cat,tipo,Decimal(q+(i<rem))/100,addmonth(d,i),group,i+1,n,p,conta))
    return 1
@app.get('/')
def index():
    titles={'inicio':'Início','dashboard':'Dashboard','lancamentos':'Lançamentos','importar':'Importar planilha','relatorios':'Relatórios','categorias':'Categorias e limites','backup':'Backup e restauração'}
    view=request.args.get('aba','inicio')
    kind=request.args.get('tipo','despesa')
    if view in ('receitas','despesas'):
        kind='receita' if view=='receitas' else 'despesa'; view='lancamentos'
    if kind not in ('receita','despesa'): kind='despesa'
    if view=='dashboard': view='inicio'
    if view not in titles: view='inicio'
    mes=request.args.get('mes',date.today().strftime('%Y-%m'))
    try: start=date.fromisoformat(mes+'-01')
    except ValueError: start=date.today().replace(day=1); mes=start.strftime('%Y-%m')
    end=addmonth(start,1)
    with db() as c:
        rows=c.execute('SELECT * FROM lancamentos WHERE data >= %s AND data < %s ORDER BY data DESC,id DESC',(start,end)).fetchall()
        future=c.execute("SELECT COALESCE(sum(valor),0) AS v FROM lancamentos WHERE data >= %s AND tipo='despesa' AND total>1",(end,)).fetchone()['v']
        limits=c.execute('SELECT * FROM limites ORDER BY categoria').fetchall()
        known=c.execute('SELECT DISTINCT tipo,categoria FROM lancamentos ORDER BY categoria').fetchall()
        hist=c.execute("SELECT to_char(data,'YYYY-MM') AS mes,tipo,sum(valor) AS v FROM lancamentos WHERE data >= %s AND data < %s GROUP BY 1,2 ORDER BY 1",(addmonth(start,-5),end)).fetchall()
    inc=sum((r['valor'] for r in rows if r['tipo']=='receita'),Decimal(0)); exp=sum((r['valor'] for r in rows if r['tipo']=='despesa'),Decimal(0)); cats={}
    for r in rows:
        if r['tipo']=='despesa': cats[r['categoria']]=cats.get(r['categoria'],0)+float(r['valor'])
    alerts=[(r['categoria'],cats.get(r['categoria'],0)/float(r['valor'])*100) for r in limits if cats.get(r['categoria'],0)>=float(r['valor'])*.8]
    categories={'receita':[], 'despesa':[]}
    with db() as c:
        for r in c.execute('SELECT tipo,nome FROM categorias WHERE ativa ORDER BY nome'):
            categories[r['tipo']].append(r['nome'])
    return render_template('index.html',categories=categories,kind=kind,default_date=date.today().isoformat() if start.month==date.today().month and start.year==date.today().year else start.isoformat(),view=view,page_title=titles[view],rows=rows,mes=mes,inc=inc,exp=exp,future=future,cats=cats,alerts=alerts,limits=limits,hist=[dict(mes=r['mes'],tipo=r['tipo'],v=float(r['v'])) for r in hist],today=date.today().isoformat())
@app.post('/add')
def add():
    try:
        r=request.form.to_dict()
        if r.get('tipo')=='receita': r['parcelas']=1
        elif r.get('parcelado')!='sim': r['parcelas']=1
        with db() as c: insert(c,r)
        flash('Lançamento salvo.')
    except Exception: flash('Não foi possível salvar. Confira os dados.')
    return redirect(url_for('index',aba='lancamentos',tipo=request.form.get('tipo','despesa'),mes=request.form.get('data','')[:7]))
@app.post('/edit/<int:id>')
def edit(id):
    try:
        with db() as c:
            old=c.execute('SELECT * FROM lancamentos WHERE id=%s FOR UPDATE',(id,)).fetchone()
            if not old: raise ValueError()
            r=request.form.to_dict(); r.update(tipo=old['tipo'],parcelas=1)
            desc,cat,t,v,d,n,p,co=parse(r)
            c.execute('INSERT INTO categorias(tipo,nome) VALUES (%s,%s) ON CONFLICT DO NOTHING',(t,cat))
            c.execute('UPDATE lancamentos SET descricao=%s,categoria=%s,valor=%s,data=%s,pagamento=%s,conta=%s WHERE id=%s',(desc,cat,v,d,p,co,id))
        flash('Lançamento atualizado.')
    except Exception: flash('Não foi possível editar. Confira os dados.')
    return redirect(url_for('index',aba=request.form.get('aba','inicio'),mes=request.form.get('mes','')))
@app.post('/delete/<int:id>')
def delete(id):
    with db() as c:
        if request.form.get('grupo'): c.execute('DELETE FROM lancamentos WHERE grupo=(SELECT grupo FROM lancamentos WHERE id=%s)',(id,))
        else: c.execute('DELETE FROM lancamentos WHERE id=%s',(id,))
    flash('Lançamento excluído.')
    return redirect(url_for('index',aba=request.form.get('aba','inicio'),mes=request.form.get('mes','')))
@app.template_filter('brl')
def brl(v):
    return 'R$ '+format(v,',.2f').translate(str.maketrans(',.','.,'))
@app.post('/category')
def category_add():
    t=request.form.get('tipo'); name=request.form.get('nome','').strip()
    if t not in ('receita','despesa') or not name or len(name)>120:
        flash('Categoria inválida.')
    else:
        with db() as c:
            c.execute('INSERT INTO categorias(tipo,nome,ativa) VALUES (%s,%s,true) ON CONFLICT(tipo,nome) DO UPDATE SET ativa=true',(t,name))
        flash('Categoria salva.')
    return redirect(url_for('index',aba='categorias'))
@app.post('/category/delete')
def category_delete():
    t=request.form.get('tipo'); name=request.form.get('nome','')
    with db() as c:
        c.execute('UPDATE categorias SET ativa=false WHERE tipo=%s AND nome=%s',(t,name))
        if t=='despesa': c.execute('DELETE FROM limites WHERE categoria=%s',(name,))
    flash('Categoria removida da lista. Histórico preservado.')
    return redirect(url_for('index',aba='categorias'))
@app.post('/limit')
def limit():
    try:
        with db() as c: c.execute('INSERT INTO limites VALUES (%s,%s) ON CONFLICT(categoria) DO UPDATE SET valor=EXCLUDED.valor',(request.form['categoria'].strip(),money(request.form['valor'])))
        flash('Limite salvo.')
    except Exception: flash('Limite inválido.')
    return redirect(url_for('index',aba='categorias'))
def read_upload(f):
    if f.filename.lower().endswith('.xlsx'):
        w=load_workbook(f,read_only=True,data_only=True); it=w.active.values; headers=[str(x or '').strip().lower() for x in next(it)]; rows=[dict(zip(headers,r)) for r in it if any(x is not None for x in r)]; w.close()
    elif f.filename.lower().endswith('.csv'):
        s=f.read().decode('utf-8-sig'); dialect=csv.Sniffer().sniff(s[:4096],delimiters=',;\t'); rows=list(csv.DictReader(io.StringIO(s),dialect=dialect))
    else: raise ValueError('Formato inválido')
    import unicodedata
    def norm(s): return ''.join(x for x in unicodedata.normalize('NFKD',str(s).strip().lower()) if not unicodedata.combining(x))
    if len(rows)>5000: raise ValueError('Máximo 5000 linhas')
    return [{norm(k):v for k,v in r.items() if k is not None} for r in rows]
@app.post('/import')
def upload():
    try:
        rows=read_upload(request.files['arquivo']); clean=[]
        for i,r in enumerate(rows,2):
            try:
                a,b,t,v,d,n,p,co=parse(r); clean.append(dict(descricao=a,categoria=b,tipo=t,valor=str(v),data=d.isoformat(),parcelas=n,pagamento=p,conta=co))
            except Exception: raise ValueError(f'Linha {i}: dados inválidos. Use o modelo.')
        import json
        return render_template('preview.html',rows=clean,payload=json.dumps(clean,ensure_ascii=False))
    except Exception as e: flash(str(e)); return redirect(url_for('index',aba='importar'))
@app.post('/confirm')
def confirm():
    import json
    try:
        rows=json.loads(request.form['payload']); count=0
        if len(rows)>5000: raise ValueError()
        with db() as c:
            for r in rows: count+=insert(c,r,skip=True)
        flash(f'{count} lançamentos importados; {len(rows)-count} possíveis duplicados ignorados.')
    except Exception: flash('Importação cancelada: dados inválidos.')
    return redirect(url_for('index',aba='importar'))
@app.get('/export')
def export():
    w=Workbook(); s=w.active; s.title='Lancamentos'; s.append(['descricao','categoria','tipo','valor','data','parcelas','pagamento','conta'])
    if request.args.get('modelo'): s.append(['Supermercado','Alimentação','despesa',150,date.today(),1,'Pix','Principal'])
    else:
        with db() as c:
            for r in c.execute('SELECT * FROM lancamentos ORDER BY data,id'): s.append([r['descricao'],r['categoria'],r['tipo'],float(r['valor']),r['data'],1,r['pagamento'],r['conta']]); s.cell(s.max_row,1).data_type='s'; s.cell(s.max_row,2).data_type='s'; s.cell(s.max_row,7).data_type='s'; s.cell(s.max_row,8).data_type='s'
    b=io.BytesIO(); w.save(b); return Response(b.getvalue(),mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=financeiro.xlsx'})
from backup import register_backup
register_backup(app,db)
if __name__=='__main__': app.run(port=5000)
