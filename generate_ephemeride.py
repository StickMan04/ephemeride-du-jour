from __future__ import annotations
import json, os, smtplib, html
from datetime import datetime, date
from email.mime.text import MIMEText
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
import requests
from jinja2 import Template

ROOT = Path(__file__).parent
CFG = json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
TZ = ZoneInfo(CFG['timezone'])
NOW = datetime.now(TZ)
TODAY = NOW.date()
MD = TODAY.strftime('%m-%d')
MONTH, DAY = TODAY.month, TODAY.day
FR_DAYS = ['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche']
FR_MONTHS = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
HEADERS = {'User-Agent':'EphemerideCannes/1.0 (personal project)'}

def get_json(url, params=None, timeout=20):
    r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
    r.raise_for_status(); return r.json()

def sun_times():
    try:
        data = get_json('https://api.sunrise-sunset.org/json', {
            'lat': CFG['latitude'], 'lng': CFG['longitude'], 'date': TODAY.isoformat(), 'formatted': 0
        })['results']
        def local(v): return datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(TZ).strftime('%H h %M')
        return local(data['sunrise']), local(data['sunset'])
    except Exception:
        return 'indisponible', 'indisponible'

def saints():
    try:
        d = get_json('https://nominis.cef.fr/json/nominis.php')
        # Public endpoint structures may vary; preserve graceful fallback.
        for key in ('response','saints','celebrations'):
            if key in d and isinstance(d[key], list):
                vals=[]
                for x in d[key]:
                    if isinstance(x, dict): vals.append(x.get('nom') or x.get('name') or '')
                    elif isinstance(x,str): vals.append(x)
                vals=[x for x in vals if x]
                if vals: return ', '.join(vals[:6])
    except Exception: pass
    return 'Information à compléter dans la base locale'

def history_event():
    try:
        url=f'https://fr.wikipedia.org/api/rest_v1/feed/onthisday/events/{MONTH:02d}/{DAY:02d}'
        events=get_json(url).get('events',[])
        if events:
            e=events[TODAY.year % len(events)]
            return f"En {e.get('year')}, {e.get('text','').rstrip('.')}.", (e.get('pages') or [{}])[0].get('content_urls',{}).get('desktop',{}).get('page','')
    except Exception: pass
    return 'Aucun événement n’a pu être récupéré aujourd’hui.', ''

def zodiac(d: date):
    m,day=d.month,d.day
    signs=[((1,20),(2,18),'♒','Verseau'),((2,19),(3,20),'♓','Poissons'),((3,21),(4,19),'♈','Bélier'),((4,20),(5,20),'♉','Taureau'),((5,21),(6,20),'♊','Gémeaux'),((6,21),(7,22),'♋','Cancer'),((7,23),(8,22),'♌','Lion'),((8,23),(9,22),'♍','Vierge'),((9,23),(10,22),'♎','Balance'),((10,23),(11,21),'♏','Scorpion'),((11,22),(12,21),'♐','Sagittaire'),((12,22),(1,19),'♑','Capricorne')]
    year=2000
    current=date(year,m,day)
    for start,end,emoji,name in signs:
        sy=year; ey=year
        if start[0]==12 and end[0]==1: ey=year+1; current=date(year if m==12 else year+1,m,day)
        s=date(sy,*start); e=date(ey,*end)
        if s<=current<=e:
            span=(e-s).days+1; pos=(current-s).days
            decan=min(3, (pos*3)//span+1)
            return emoji,name,decan
    return '♑','Capricorne',1

dictons=json.loads((ROOT/'data/dictons.json').read_text(encoding='utf-8'))
celebs=json.loads((ROOT/'data/celebrations.json').read_text(encoding='utf-8'))
sunrise,sunset=sun_times(); event,event_url=history_event(); emoji,sign,decan=zodiac(TODAY)
day_of_year=TODAY.timetuple().tm_yday
remaining=(date(TODAY.year,12,31)-TODAY).days
full_date=f"{FR_DAYS[TODAY.weekday()]} {TODAY.day} {FR_MONTHS[TODAY.month-1]} {TODAY.year}"
ctx={
 'title':CFG['site_title'],'full_date':full_date.capitalize(),'week':TODAY.isocalendar().week,
 'day_of_year':day_of_year,'remaining':remaining,'saints':saints(),'dicton':dictons.get(MD,dictons['default']),
 'sunrise':sunrise,'sunset':sunset,'event':event,'event_url':event_url,
 'celebrations':celebs.get(MD,['Aucune journée internationale majeure recensée dans la base locale.']),
 'emoji':emoji,'sign':sign,'decan':decan,'city':CFG['ville'],'generated':NOW.strftime('%d/%m/%Y à %H:%M'),
 'site_url':CFG['site_url']
}
TEMPLATE=Template(r'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }}</title><style>
:root{color-scheme:light dark;--bg:#f4efe6;--card:#fffaf2;--text:#2c261f;--accent:#99723e;--muted:#6d6255}*{box-sizing:border-box}body{margin:0;font:17px/1.55 system-ui,sans-serif;background:linear-gradient(145deg,#eee4d3,#f8f4ec);color:var(--text)}main{max-width:760px;margin:auto;padding:20px}.hero{text-align:center;padding:24px 12px}.hero h1{font-family:Georgia,serif;margin:.2rem;font-size:clamp(2rem,7vw,3.8rem)}.date{color:var(--accent);font-weight:700}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}.card{background:var(--card);border:1px solid #d9c8ac;border-radius:18px;padding:18px;box-shadow:0 6px 20px #5c452016}.card h2{margin:0 0 8px;font-size:1.13rem}.big{font-size:1.35rem;font-weight:700}.source{font-size:.78rem;color:var(--muted)}footer{text-align:center;color:var(--muted);padding:24px}a{color:var(--accent)}@media(prefers-color-scheme:dark){:root{--bg:#17130f;--card:#241e18;--text:#f2e8d8;--accent:#e0b878;--muted:#b6a995}body{background:#17130f}.card{border-color:#554735}}
</style></head><body><main><header class="hero"><div>ÉPHÉMÉRIDE DU JOUR</div><h1>{{ full_date }}</h1><p class="date">Semaine {{ week }} · {{ day_of_year }}ᵉ jour de l’année</p></header><section class="grid">
<article class="card"><h2>⌛ Compte à rebours</h2><div class="big">{{ remaining }} jour{% if remaining != 1 %}s{% endif %}</div><p>avant la fin de l’année</p></article>
<article class="card"><h2>🎉 Fêtes et saints</h2><p>{{ saints }}</p></article>
<article class="card"><h2>💬 Dicton du jour</h2><p>« {{ dicton }} »</p></article>
<article class="card"><h2>🌅 Soleil à {{ city }}</h2><p>Lever : <b>{{ sunrise }}</b><br>Coucher : <b>{{ sunset }}</b></p></article>
<article class="card"><h2>📜 Ce jour dans l’Histoire</h2><p>{{ event }}</p>{% if event_url %}<a href="{{ event_url }}">En savoir plus</a>{% endif %}</article>
<article class="card"><h2>🥳 Que célèbre-t-on ?</h2><ul>{% for c in celebrations %}<li>{{ c }}</li>{% endfor %}</ul></article>
<article class="card"><h2>{{ emoji }} Signe astrologique</h2><p class="big">{{ sign }}</p><p>{{ decan }}{% if decan == 1 %}er{% else %}e{% endif %} décan</p></article>
</section><footer>Généré le {{ generated }} · Sources externes : Sunrise-Sunset et Wikipédia</footer></main></body></html>''')
out=TEMPLATE.render(**ctx)
docs=ROOT/'docs'; (docs/'archives').mkdir(parents=True,exist_ok=True)
(docs/'index.html').write_text(out,encoding='utf-8')
(docs/'archives'/f'{TODAY.isoformat()}.html').write_text(out,encoding='utf-8')

summary=(f"🌞 *L’éphéméride du jour*\n\n📅 {ctx['full_date']}\nSemaine {ctx['week']} · {day_of_year}ᵉ jour\n"
 f"⌛ {remaining} jour(s) avant la fin de l’année\n🎉 {ctx['saints']}\n💬 « {ctx['dicton']} »\n"
 f"🌅 Cannes : {sunrise} / {sunset}\n📜 {event}\n🥳 {'; '.join(ctx['celebrations'])}\n"
 f"{emoji} {sign} · {decan}{'er' if decan==1 else 'e'} décan\n\n🔗 {CFG['site_url']}")

# Telegram notification
telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

if telegram_token and telegram_chat_id:
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{telegram_token}/sendMessage",
            data={
                "chat_id": telegram_chat_id,
                "text": summary,
                "disable_web_page_preview": True
            },
            timeout=30
        )
        response.raise_for_status()
        print("Telegram: sent")
    except Exception as exc:
        print(f"Telegram: failed: {exc}")
else:
    print("Telegram: secrets not configured")

# WhatsApp: failure never blocks site generation or backup email.
phone=os.getenv('CALLMEBOT_PHONE','').strip(); key=os.getenv('CALLMEBOT_APIKEY','').strip()
if phone and key:
    try:
        r=requests.get('https://api.callmebot.com/whatsapp.php',params={'phone':phone,'text':summary,'apikey':key},timeout=30)
        r.raise_for_status(); print('WhatsApp: sent')
    except Exception as exc: print(f'WhatsApp: failed: {exc}')
else: print('WhatsApp: secrets not configured')

smtp_host=os.getenv('SMTP_HOST','').strip(); smtp_user=os.getenv('SMTP_USER','').strip(); smtp_password=os.getenv('SMTP_PASSWORD','').strip(); email_to=os.getenv('EMAIL_TO','').strip()
if smtp_host and smtp_user and smtp_password and email_to:
    try:
        msg=MIMEText(summary,'plain','utf-8'); msg['Subject']=f"Éphéméride - {ctx['full_date']}"; msg['From']=smtp_user; msg['To']=email_to
        with smtplib.SMTP(smtp_host,int(os.getenv('SMTP_PORT','587')),timeout=30) as s:
            s.starttls(); s.login(smtp_user,smtp_password); s.send_message(msg)
        print('Email: sent')
    except Exception as exc: print(f'Email: failed: {exc}')
else: print('Email: secrets not configured')
