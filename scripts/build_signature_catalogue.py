"""Author the project's own SVG components and the shared chapter 2.1.1 schema."""
import json
from pathlib import Path
from tactical_catalogue import extend

ROOT = Path(__file__).resolve().parent.parent


def build():
    art = {
        'none':{'label':'Ohne Artzeichen','mark':''},
        'recon':{'label':'Aufklärung','mark':"<rect x='25' y='19' width='50' height='22' rx='11'/><path d='M8 52 92 8'/>"},
        'infantry':{'label':'Infanterie','mark':"<path d='M8 8 92 52M8 52 92 8'/>"},
        'armor':{'label':'Panzer','mark':"<ellipse cx='50' cy='30' rx='29' ry='16'/>"},
        'artillery':{'label':'Artillerie','mark':"<circle cx='50' cy='30' r='7' fill='currentColor'/>"},
        'engineer':{'label':'Genie','mark':"<path d='M20 46V16h60v30M20 31h60'/>"},
        'signal':{'label':'Übermittlung','mark':"<path d='m60 8-25 24h25L38 52'/>"},
        'logistics':{'label':'Logistik','mark':"<path d='M20 15v30h60V15M20 31h60'/>"},
        'medical':{'label':'Sanität','mark':"<path d='M50 10v40M30 30h40'/>"},
    }
    complements = {
        'none':{'label':'Ohne Ergänzungszeichen','mark':''},
        'triangle':{'label':'Dreieck, offen','mark':"<path d='M40 45 50 27 60 45Z'/>"},
        'solid-triangle':{'label':'Dreieck, gefüllt','mark':"<path d='M40 45 50 27 60 45Z' fill='currentColor'/>"},
        'dot':{'label':'Punkt','mark':"<circle cx='50' cy='40' r='5' fill='currentColor'/>"},
        'wheels':{'label':'Räder','mark':"<circle cx='38' cy='42' r='5'/><circle cx='62' cy='42' r='5'/>"},
        'track':{'label':'Kette','mark':"<rect x='30' y='35' width='40' height='13' rx='6'/>"},
        'chevron':{'label':'Winkel','mark':"<path d='m35 31 15 12 15-12'/>"},
        'double-chevron':{'label':'Doppelwinkel','mark':"<path d='m35 25 15 10 15-10m-30 10 15 10 15-10'/>"},
    }
    def select(label, options, slot=None):
        return {'label':label,'options':options, **({'slot':slot} if slot else {})}
    def text(label, limit, slot):
        return {'label':label,'maxLength':limit,'slot':slot}
    hierarchies = [['','Ohne'],['●','Trupp'],['●●','Gruppe'],['●●●','Zug'],['Ⅰ','Kompanie'],['Ⅱ','Bataillon'],['Ⅲ','Regiment'],['X','Brigade'],['XX','Division'],['XXX','Korps'],['XXXX','Armee']]
    fields = {
        'A':select('A · Artzeichen',[[key,item['label']] for key,item in art.items()],'A'),
        'A2':select('A · Zweites Artzeichen',[[key,item['label']] for key,item in art.items()],'A'),
        'Atext':text('A · Eigene Angabe im Artzeichen',16,'A'),
        'B':select('B · Ergänzungszeichen',[[key,item['label']] for key,item in complements.items()],'B'),
        'B2':select('B · Zweites Ergänzungszeichen',[[key,item['label']] for key,item in complements.items()],'B'),
        'Btext':text('B · Ergänzende Angabe im Zeichen',16,'B'),
        'C':select('C · Hierarchiezeichen',hierarchies,'C'),
        'Ctext':text('C · Eigenes Hierarchiezeichen (ersetzt Auswahl)',12,'C'),
        'D':text('D · Datum / Zeit',72,'D'), 'E':text('E · Ort',72,'E'),
        'F':text('F · Typisierung / Kaliber',48,'F'), 'G':text('G · Formationsnummer / -bezeichnung',72,'G'),
        'H':select('H · Vermindert / verstärkt',[['','Ohne'],['−','Vermindert'],['+','Verstärkt'],['−/+','Vermindert und verstärkt']],'H'),
        'J':text('J · Bemerkung des Stabes',100,'J'),
        'K':text('K · Ergänzende Information / Sprache',100,'K'),
        'L':text('L · Vorgesetzte Stufe',72,'L'),
        'M':select('M · Stabsindikator',[['false','Ohne'],['true','Mit Stabsindikator']],'M'),
        'affiliation':select('Zugehörigkeit',[['friend','Freund'],['hostile','Gegner'],['neutral','Neutral'],['unknown','Unbekannt']]),
        'status':select('Status',[['present','Aktiv'],['planned','Geplant'],['damaged','Beschädigt'],['destroyed','Zerstört']]),
        'fill':select('Darstellung',[['filled','Farbig gefüllt'],['outline','Farbiger Umriss'],['monochrome','Schwarzweiss']]),
        'size':{'label':'Grösse des Grundzeichens (px)','type':'number','min':40,'max':160,'step':1,'pattern':'(?:[4-9][0-9]|1[0-5][0-9]|160)'},
        'lineColor':select('Farbe',[['#2563eb','Blau'],['#dc2626','Rot'],['#171717','Schwarz'],['#16a34a','Grün'],['#ca8a04','Gelb']]),
        'lineWidth':{'label':'Linienbreite','type':'number','min':1,'max':10,'step':1,'pattern':'(?:[1-9]|10)'},
        'lineStyle':select('Linienart',[['solid','Durchgezogen'],['dashed','Gestrichelt'],['dotted','Gepunktet']]),
        'areaOpacity':select('Flächenfüllung',[['0','Keine'],['0.1','10 %'],['0.2','20 %'],['0.4','40 %'],['0.6','60 %']]),
        'arrowDirection':select('Pfeilrichtung',[['end','Zum letzten Punkt'],['both','Beidseitig']]),
    }
    keys = ['affiliation','status','fill','size','A','A2','Atext','B','B2','Btext','C','Ctext','D','E','F','G','H','J','K','L','M']
    defaults = {**{key:'' for key in ('Atext','Btext','Ctext','D','E','F','G','H','J','K','L')},
                'A':'none','A2':'none','B':'none','B2':'none','C':'●●●','M':'false','affiliation':'friend','status':'present','fill':'filled','size':'72'}
    symbols = {}
    for key,item in art.items():
        identifier = 'svg:formation' if key == 'none' else 'svg:' + key
        symbols[identifier] = {'id':identifier,'kind':'room','label':'Formation' if key == 'none' else item['label'],
            'renderer':'formation-svg','category':'formation','reference':'52.003 · Kap. 2.1.1',
            'fields':keys,'defaults':{**defaults,'A':key}}
    for key,label,kind,renderer,mark in [
        ('line','Linie','access','tactical-line',"<path d='M3 27 18 8 33 24'/>"),
        ('arrow','Richtungspfeil','access','tactical-arrow',"<path d='M3 27 30 8m-12 0h12v12'/>"),
        ('area','Fläche','area','tactical-area',"<path d='M3 27 9 7 28 11 32 26Z'/>"),
    ]:
        symbols['svg:'+key] = {'id':'svg:'+key,'label':label,'kind':kind,'category':'geometry','renderer':renderer,'mark':mark,
            'fields':['lineColor','lineWidth','lineStyle'] + (['areaOpacity'] if kind == 'area' else ['arrowDirection'] if key == 'arrow' else []),
            'defaults':{'lineColor':'#2563eb','lineWidth':'3','lineStyle':'solid','areaOpacity':'0.2','arrowDirection':'end'}}
    catalogue = {'version':2,'rendererVersion':'svg-2.1.1-v1','reference':'Reglement 52.003 · Kapitel 2.1.1',
                 'fields':fields,'symbols':symbols,'artSigns':art,'complements':complements,
                 'categories':{'formation':{'label':'Formationen · Kapitel 2.1.1'},'geometry':{'label':'Zeichenwerkzeuge'}}}
    extend(catalogue)
    dest = ROOT / 'assets/signatures'
    dest.mkdir(exist_ok=True)
    encoded = json.dumps(catalogue,ensure_ascii=False,separators=(',',':'))
    (dest / 'catalogue.json').write_text(encoded,encoding='utf-8')
    (dest / 'catalogue.js').write_text('globalThis.SIGNATURE_CATALOGUE=' + encoded + ';\n',encoding='utf-8')
    page = ROOT / '3PdF-Grundgeruest.html'
    html = page.read_text(encoding='utf-8')
    marker = '<script type="application/json" id="map-symbol-catalog">'
    start = html.index(marker)+len(marker)
    end = html.index('</script>',start)
    page.write_text(html[:start]+'\n'+json.dumps(catalogue,ensure_ascii=False,indent=2)+'\n'+html[end:],encoding='utf-8')


if __name__ == '__main__':
    build()
