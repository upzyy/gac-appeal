from bridge import queue, serve
import datetime as dt
import html, json, os, re, secrets, sqlite3, time
from pathlib import Path
from portal import CONTACT
from draft import draft, post

OWNER=5064633880
BOT_ID=9084397622

def allowed(update):
    callback=update.get('callback_query')
    message=(callback.get('message') if callback else update.get('message')) or {}
    chat=message.get('chat',{})
    sender=(callback or message).get('from',{})
    return chat.get('type')=='private' and chat.get('id')==OWNER and sender.get('id')==OWNER

HOME=Path(os.getenv('DATA_DIR','/data'))
today=lambda: dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date()

def date_value(s):
    date=dt.datetime.strptime(s,'%d/%m/%Y').date()
    if date>today():
        raise ValueError
    return date.strftime('%d/%m/%Y')

def username(s):
    value=s.removeprefix('@').lower()
    if not re.fullmatch(r'[a-z0-9_](?:[a-z0-9_.]{0,28}[a-z0-9_])?',value) or '..' in value:
        raise ValueError
    return value

class Desk:
    def __init__(self,api,owner,db,browser):
        self.api,self.owner,self.db,self.browser=api,owner,db,browser
        self.page=None
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS history(ref TEXT PRIMARY KEY COLLATE NOCASE, name TEXT, logged TEXT);
        CREATE TABLE IF NOT EXISTS active(id INTEGER PRIMARY KEY, data TEXT);
        """)
        row=db.execute('SELECT data FROM active WHERE id=1').fetchone()
        self.d=json.loads(row[0]) if row else {}
        self.view=''
        self.message=None

    def save(self):
        with self.db:
            self.db.execute('REPLACE INTO active VALUES(1,?)',(json.dumps(self.d),))

    def show(self,title,body,rows=(),fresh=False):
        self.save()
        tag=secrets.token_hex(4)
        keys=[[dict(text=t,url='https://gac.gov.in/') if v=='gac' else dict(text=t,callback_data=tag+':'+v) for t,v in row] for row in rows]
        args=dict(chat_id=self.owner,parse_mode='HTML',text='<b>Appeal Desk   /   '+title+'</b>\n\n'+body,
                  reply_markup={'inline_keyboard':keys})
        if self.message and not fresh:
            try:
                self.api('editMessageText',message_id=self.message,**args)
                self.view=tag
                return
            except Exception:
                pass
        self.message=self.api('sendMessage',**args)['message_id']
        self.view=tag

    def home(self):
        count=self.db.execute('SELECT count(*) FROM history').fetchone()[0]
        self.show('Instagram','Private workspace  ·  Account integrity\n\nEnter login codes only on gac.gov.in.',
            [[('Continue appeal' if self.d else '＋  New appeal','resume')],
             [(f'Submitted users  ·  {count}','list0')]]+([[('Discard draft','discard')]] if self.d else []))

    def history(self,i):
        rows=self.db.execute('SELECT name,logged,ref FROM history ORDER BY rowid DESC LIMIT 9 OFFSET ?', (i*8,)).fetchall()
        body='\n\n'.join(f"<b>@{n}</b>   ·   {date}\n<code>{ref}</code>" for n,date,ref in rows[:8])
        nav=([('‹ Previous','list'+str(i-1))] if i else [])+([('Next ›','list'+str(i+1))] if len(rows)>8 else [])
        self.show('Submitted users',('Manually confirmed  ·  Logged in IST\n\n'+body) if rows else 'No confirmed appeals yet.',
                  ([nav] if nav else [])+[[('‹ Home','home')]])

    def screen(self):
        s=self.d.get('step','login')
        back=[[('‹ Home','home')]]
        if s=='login':
            return self.show('01   Sign in to GAC',
                '<b>For Windows autofill</b>  Tap Open on my PC. Sign in inside the browser it opens. Keep that window open.\n\n'
                '<b>For manual entry</b>  Tap Open GAC below and use Appellant Login.\n\n'
                'Enter your mobile number, CAPTCHA and OTP only on gac.gov.in. When you see your dashboard, confirm below. Telegram cannot verify your login.',
                [[('Open on my PC','launch')],[('Open GAC · manual entry ↗','gac')],[('I see my dashboard →','signed')]]+back)
        if s=='date':
            return self.show('02   Complaint date','When did you file the grievance with Instagram?\n\nSend <code>DD/MM/YYYY</code>. Use the date on the complaint acknowledgement.',back)
        if s=='name':
            return self.show('03   Instagram account','Send the disabled account’s username, with or without @.\n\nThis workflow is for Account Integrity decisions.',back)
        if s=='reply':
            return self.show('04   Grievance response','<b>@'+self.d['name']+'</b>  ·  '+self.d['date']+'\n\nWhich statement does your evidence support? Only choose automated if the response explicitly says so.',
                [[('Explicitly automated reply','auto')],[('Unclear review, no specific explanation','unclear')],
                 [('No response after 30 days','none')],[('Change details','signed')]]+back)
        if s=='receipt':
            return self.show('Record submission','After GAC confirms submission, send the <b>GAC appeal number</b> shown on the receipt or dashboard for @'+self.d['name']+'. Never send an OTP or the Instagram ticket number.',[[('‹ Review','review')]]+back)
        if s=='confirm':
            return self.show('Check receipt',f"@{self.d['name']}\n<code>{self.d['ref']}</code>\n\nConfirm this reference belongs to the submitted appeal. This updates your private history.",
                         [[('Confirm submitted','record')],[('Change number','receipt')]]+back)
        body=f"<b>@{self.d['name']}</b>  ·  {self.d['date']}\nInstagram   /   INTEGRITY   /   {self.d['source']}\n"
        for label,k in [('Brief of Complaint','brief'),('Justification for Appeal','why'),('Relief Sought','relief')]:
            body+='\n<b>'+label+'</b>\n'+html.escape(self.d[k])+'\n'
        if self.d.get('status'):
            body+='\n'+self.d['status']
        self.show('05   Review',body,[[('Fill on my PC','transfer')],[('Copy for Windows helper','fill')],[('Contact details','address')],
            [('Edit inputs','signed'),('Record receipt','receipt')]]+back)

    def action(self,a):
        s=self.d.get('step','login')
        if a in ('launch','transfer'):
            if a=='launch':
                message=queue.push('open')
            elif s=='review':
                message=queue.push('fill',{k:self.d[k] for k in ('date','name','brief','why','relief')})
            else:
                return self.home()
            return self.show('My PC',message,[[('Continue →','resume')]])
        if a=='home':
            return self.home()
        if a.startswith('list'):
            return self.history(int(a[4:]))
        if a=='discard':
            return self.show('Discard draft?','This clears the local draft only. Close any unfinished form in your browser separately.',[[('Discard','clear'),('Keep','home')]])
        if a=='clear':
            queue.cancel()
            self.d={}
            return self.home()
        if a=='resume' and not self.d:
            self.d={'step':'login'}
        if a=='address':
            return self.show('Respondent contact','<code>'+CONTACT+'</code>',[[('‹ Review','review')]])
        if a=='signed':
            self.d={'step':'date'}
        if a in ('none','auto','unclear') and s=='reply':
            if a=='none' and (today()-dt.datetime.strptime(self.d['date'],'%d/%m/%Y').date()).days<30:
                return self.show('Check date','Fewer than 30 days have passed since the complaint.',[[('‹ Back','resume')]])
            self.d['reply']=a
            content,source=draft(self.d)
            self.d.update(content,step='review',source=source)
        if a=='fill' and s=='review':
            data={k:self.d[k] for k in ('name','date','brief','why','relief')}
            body='Copy the JSON block and press Enter in the waiting Fill.bat window. Review and submit on GAC.\n<pre>'+html.escape(json.dumps(data,ensure_ascii=False))+'</pre>'
            return self.show('Windows helper',body,[[('‹ Review','review'),('Record receipt','receipt')]])
        if a in ('review','receipt') and 'brief' in self.d:
            self.d['step']=a
        if a=='record' and s=='confirm':
            n=self.d['name']
            try:
                with self.db:
                    self.db.execute('INSERT INTO history VALUES(?,?,?)',(self.d['ref'],n,today().isoformat()))
                    self.db.execute('DELETE FROM active')
            except sqlite3.IntegrityError:
                return self.show('Already logged','This reference is already in history.',[[('Change reference','receipt'),('Home','home')]])
            self.d={}
            return self.show('Recorded',f'Submit done for @{n}\n\nConfirmed by you.',[[('Submitted users','list0'),('Home','home')]])
        self.screen()

    def handle(self,u):
        c=u.get('callback_query',{})
        m=c.get('message') or u.get('message',{})
        if not allowed(u):
            return
        if c:
            tag,_,a=c['data'].partition(':')
            valid=tag==self.view and m['message_id']==self.message
            self.api('answerCallbackQuery',callback_query_id=c['id'],text='' if valid else 'Use the latest panel or /start')
            if valid:
                self.action(a)
            return
        v=m.get('text','').strip()
        self.message=None
        if v=='/pc':
            return self.show('Windows helper',queue.status if queue.online() else 'Offline. Check the helper window on your PC.',[[('Open on my PC','launch')],[('Continue','resume'),('Home','home')]])
        if v=='/submitted':
            return self.history(0)
        if v.startswith('/'):
            return self.home()
        step=self.d.get('step')
        try:
            if step=='date':
                self.d.update(date=date_value(v),step='name')
            elif step=='name':
                self.d.update(name=username(v),step='reply')
            elif step=='receipt':
                if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_/-]{6,59}',v):
                    raise ValueError
                self.d.update(ref=v,step='confirm')
            else:
                return self.home()
        except ValueError:
            return self.show('Check input','Check the requested format and try again. Never send login codes.',[[('Try again','resume')]])
        self.screen()

def main():
    token=os.getenv('BOT_TOKEN','').strip()
    if not re.fullmatch(r'\d+:[\w-]+',token):
        raise SystemExit('Set BOT_TOKEN in Railway Variables.')
    def api(method,**args):
        result=post('https://api.telegram.org/bot'+token+'/'+method,args)
        if not result['ok']:
            raise RuntimeError
        return result['result']
    try:
        identity=api('getMe')
        if identity['id']!=BOT_ID:
            raise SystemExit('Wrong Telegram bot. Check BOT_TOKEN.')
        print('Connected to @'+identity['username'])
    except Exception:
        raise SystemExit('Cannot connect. Check the token and internet access.') from None
    owner=OWNER
    print('AI configured' if os.getenv('OPENAI_API_KEY') else 'Using local templates')
    HOME.mkdir(mode=0o700,exist_ok=True)
    db=sqlite3.connect(HOME/f'{owner}.sqlite')
    bot=Desk(api,owner,db,None)
    if os.getenv('PC_KEY'):
        serve(os.environ['PC_KEY'].strip(),int(os.getenv('PORT','8080')))
        print('Windows connection enabled')
    else:
        print('Set PC_KEY to enable Windows connection')
    offset=None
    print('Ready. Send /start in private chat. Ctrl+C stops the bot.')
    while True:
        try:
            updates=api('getUpdates',timeout=15,offset=offset or 0,allowed_updates=['message','callback_query'])
        except Exception:
            print('Polling failed. Check network, webhooks and other bot instances.')
            time.sleep(5)
            continue
        for u in updates:
            offset=u['update_id']+1
            if not allowed(u):
                continue
            try:
                bot.handle(u)
            except Exception as e:
                print('Action paused:',type(e).__name__,'Resume with /start.')
                try:
                    api('sendMessage',chat_id=owner,text='Action paused. Check the draft and history, then /start to resume.')
                except Exception:
                    pass

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
