"""Own tactical templates, regulation 52.003 chapters 3.1–3.4 (pages 27–37)."""


def extend(catalogue):
    fields, symbols = catalogue['fields'], catalogue['symbols']
    def text(label, limit=50):
        return {'label':label,'maxLength':limit}
    def number(label, minimum, maximum, default=None):
        return {'label':label,'type':'number','min':minimum,'max':maximum,'step':1,'pattern':'[0-9]{1,6}'}
    fields.update({
        'designation':text('Bezeichnung im Zeichen'), 'number':text('Nummer',16),
        'permanence':{'label':'Führungspunkt','options':[['permanent','Permanent'],['temporary','Temporär']]},
        'classes':text('Versorgungsklassen (z. B. I / V / IX)',30),
        'unitLeft':text('Verband auf der linken Seite',20),'unitRight':text('Verband auf der rechten Seite',20),
        'side':{'label':'Seite der Zusatzzeichen','options':[['left','Links'],['right','Rechts']]},
        'labelPosition':number('Position des Zeichens je Abschnitt (%)',5,95),
        'spacing':number('Abstand der Zusatzzeichen (px)',18,120),
        'direction':number('Ausrichtung / Richtung (Grad)',0,359),
        'radius':number('Radius (m)',1,999999),'width':number('Breite (m)',1,999999),
        'opening':number('Öffnungswinkel (Grad)',1,359),
        'objective1':text('Erstes Zwischenziel (leer = ausblenden)',30),
        'objective2':text('Zweites Zwischenziel (leer = ausblenden)',30),
        'objectiveFinal':text('Angriffsziel',30),
        'objective1At':number('Position erstes Zwischenziel (%)',1,99),
        'objective2At':number('Position zweites Zwischenziel (%)',1,99),
        'objectiveRadius':number('Zielradius (m)',1,10000),
        'hazard':{'label':'Art des Ereignisses','options':[['N','Nuklear'],['R','Radiologisch'],['B','Biologisch'],['C','Chemisch']]},
        'responsible':{'label':'Verantwortliche Formation','options':[['none','Ohne'],['svg:formation','Allgemein'],['svg:recon','Aufklärung'],['svg:infantry','Infanterie'],['svg:armor','Panzer'],['svg:medical','Sanität']]},
        'responsibleNumber':text('Nummer der verantwortlichen Formation',20),
    })
    base={'lineColor':'#171717','lineWidth':'2','status':'present','designation':'','number':'','spacing':'36','side':'left','direction':'0','areaOpacity':'0','size':'72',
          'C':'●●●','unitLeft':'','unitRight':'','labelPosition':'50','radius':'250','width':'300','opening':'60',
          'objective1':'ZZ 1','objective2':'ZZ 2','objectiveFinal':'AZ','objective1At':'35','objective2At':'65','objectiveRadius':'100',
          'hazard':'N','responsible':'none','responsibleNumber':''}
    style=['lineColor','lineWidth','status']
    def add(key,label,chapter,page,draw,mode,extra=(),defaults=None):
        kind='room' if draw=='point' else 'access' if draw=='line' else 'area'
        minimum={'point':1,'line':2,'polygon':3,'circle':2,'sector':3,'corridor':2,'rectangle':2}[draw]
        identifier='svg:tactical:'+key
        symbols[identifier]={'id':identifier,'label':label,'kind':kind,'category':chapter,'renderer':'chapter3-svg',
            'reference':f'52.003 · Kap. {chapter} · S. {page}','draw':draw,'minimum':minimum,'mode':mode,
            'fields':list(dict.fromkeys(style+['designation']+list(extra))), 'defaults':{**base,**(defaults or {})}}
    boundary=['C','unitLeft','unitRight','labelPosition']
    add('boundary','Abschnittsgrenze','3.1',27,'line','boundary',boundary)
    add('assigned-area','Zugewiesener Raum','3.1',27,'polygon','assigned',['C','responsible','responsibleNumber'],{'status':'planned'})
    points=[('command','Führungspunkt','command',28,['permanence'],{'permanence':'permanent'}),
        ('junction','Anschlusspunkt','junction',28,[],{}),('checkpoint','Checkpoint','checkpoint',28,['number'],{'number':'8'}),
        ('fixed','Fixpunkt','pin',29,['number'],{'number':'11'}),('end','Endpunkt (EP)','pin',29,[],{'designation':'EP'}),
        ('start','Anfangspunkt (AP)','pin',29,[],{'designation':'AP'}),('unloading','Entladepunkt (ENP)','pin',29,[],{'designation':'ENP'}),
        ('loading','Aufnahmepunkt (ANP)','pin',29,[],{'designation':'ANP'}),('column-start','Einkolonnierungspunkt (EKP)','pin',29,[],{'designation':'EKP'}),
        ('column-end','Auskolonnierungspunkt (AKP)','pin',29,[],{'designation':'AKP'}),('logistics-point','Logistikpunkt','logistics-point',29,['classes'],{}),
        ('patients','Patientensammelpunkt','patients',29,[],{})]
    for key,label,mode,page,extra,defaults in points:
        add(key,label,'3.2',page,'point',mode,['size','direction',*extra],defaults)
    add('control','Führungslinie','3.3',30,'line','boundary',boundary)
    for key,label,mode in [('own-front','Vordere Linie eigener Truppen','front-own'),('enemy-front','Vordere Linie gegnerischer Truppen','front-enemy')]:
        add(key,label,'3.3',30,'line',mode,['side','spacing'])
    for key,label,abbr,mode in [('phase','Phasenlinie','PhL','label'),('departure','Ablauflinie','AL','label'),('fire-coordination','Feuerkoordinationslinie','FKL','label'),('patient-line','Patientensammellinie','Pat SaL','patient-line')]:
        add(key,label,'3.3',30,'line',mode,['labelPosition'],{'designation':abbr})
    add('attack-axis','Angriffsachse mit Zwischen- und Angriffszielen','3.3',30,'line','axis',
        ['objective1','objective1At','objective2','objective2At','objectiveFinal','objectiveRadius','C'])
    transport=[('march','Verschiebung / Transport / Marsch','march',30),('motorized','Motorisierte Verschiebung','motorized',30),
        ('mechanized','Mechanisierte Verschiebung','mechanized',30),('fixed-wing','Lufttransport · Starrflügel','fixed-wing',31),
        ('rotary-wing','Lufttransport · Rotationsflügel','rotary-wing',31),('rail','Bahntransport','rail',31),('foot','Verschiebung zu Fuss','foot',31),
        ('animals','Transport mit Tieren','animals',31),('ferry','Transport mit Schiff / Fähre','ferry',31)]
    for key,label,mode,page in transport:
        add(key,label,'3.3',page,'line',mode,['side'])
    for key,label,mode,page in [
        ('main-attack','Hauptangriff','main-attack',31),('secondary-attack','Nebenangriff','secondary-attack',31),
        ('feint','Scheinangriff','feint',31),('aborted','Abgebrochener Angriff','aborted',31),('in-position','Abgebrochener Angriff · in Stellung','in-position',31),
        ('air-attack','Luftangriff','air-attack',32),('air-assault','Luftlandeaktion','air-assault',32),
        ('intervene','Intervenieren','intervene',32),('open','Öffnen / Räumen','open',32),('keep-open','Offenhalten','keep-open',32),
        ('canalise','Kanalisieren','canalise',32),('attrit','Bekämpfen / abnützen','attrit',32),('fire-direction','Schussrichtung','fire-direction',32),
        ('clear','Säubern','clear',32),('search','Durchsuchen','search',32),('delay','Verzögern','delay',33),
        ('withdraw','Rückzug','withdraw',33),('evacuate','Evakuieren','evacuate',33),('reconnoiter','Aufklären / erkunden','reconnoiter',33),
        ('electronic','Elektronische Kriegführung','electronic',33),('sensors','Elektronische Kriegführung · Sensoren','sensors',33),
        ('effectors','Elektronische Kriegführung · Effektoren','effectors',33),('infiltrate','Infiltrieren / exfiltrieren','infiltrate',33),
        ('monitor','Überwachen','monitor',33),('obstacle','Hindernis härten / absperren','obstacle',33),
        ('blocking','Sperre / Flankenschutz / Brückenkopf','blocking',33),('fix','Binden','fix',33),('fortified','Befestigte Linie','fortified',33)]:
        add(key,label,'3.3',page,'line',mode,['side','spacing','width'] if mode in ('main-attack','secondary-attack','feint','aborted','in-position','air-attack','air-assault','open','keep-open','canalise') else ['side','spacing'])
    for key,label in [('assembly','Bereitschaftsraum'),('staging','Bereitstellungsraum'),('forming-up','Angriffsgrundstellung'),('intermediate-objective','Zwischenziel'),('attack-objective','Angriffsziel')]:
        add(key,label,'3.4',34,'polygon','plain',['areaOpacity'])
    add('attack-sector','Angriffsstreifen','3.4',34,'corridor','attack-sector',['width','C','responsible','responsibleNumber'])
    add('air-corridor','Luftraumkorridor','3.4',34,'corridor','air-corridor',['width'])
    for key,label,mode,page,extra,defaults in [
        ('key-terrain','Schlüsselgelände','key-terrain',34,[],{}),('fire-completed','Geschossenes Bogenfeuer','fire-area',34,[],{}),
        ('fire-planned','Geplantes Bogenfeuer','fire-area',34,[],{'status':'planned'}),('isolate','Isolieren','isolate',34,[],{}),
        ('guard','Bewachen','guard',35,[],{}),('secure','Sichern eines Raums','secure',35,[],{}),('hold','Stützpunkt / halten','hold',35,[],{}),
        ('contaminated','Verstrahltes / kontaminiertes Gebiet','contaminated',35,['hazard'],{}),
        ('devastated','Zerstörte unpassierbare Zone','devastated',36,[],{}),('damage','Schadengebiet','damage',36,[],{'lineColor':'#dc2626','areaOpacity':'0.4'}),
        ('fire-zone','Brandzone / Flächenbrand','fire-zone',36,[],{'lineColor':'#dc2626'}),('rubble','Trümmerbereich','rubble',36,[],{'lineColor':'#dc2626'}),
        ('flooded','Überschwemmtes / überflutetes Gebiet','flooded',36,['direction'],{'lineColor':'#dc2626','areaOpacity':'0.4'}),
        ('landslide','Rutschgebiet','landslide',36,['direction'],{'lineColor':'#dc2626'}),
        ('mined','Vermintes Gebiet','mined',37,[],{}),('mined-personnel','Vermintes Gebiet · Antipersonenminen','mined-personnel',37,[],{}),
        ('mined-tank','Vermintes Gebiet · Panzerminen','mined-tank',37,[],{}),('explosive-ordnance','Kampfmittelbelastetes Gebiet','explosive-ordnance',37,[],{})]:
        add(key,label,'3.4',page,'polygon',mode,['areaOpacity','spacing',*extra],defaults)
    for key,label,mode in [('primary','Wirkungsraum primär','sector-primary'),('secondary','Wirkungsraum sekundär','sector-secondary'),('observation','Beobachtungssektor','sector-observation')]:
        add(key,label,'3.4',35,'sector',mode,['radius','opening','areaOpacity'])
    add('safe-zones','ABC-Sicherheitsdistanzzonen','3.4',35,'circle','safe-zones',['radius','hazard'])
    for key,label,mode,defaults in [('minefield','Minenfeld','minefield',{}),('personnel-minefield','Personenminenfeld','minefield-personnel',{}),('tank-minefield','Panzerminenfeld','minefield-tank',{})]:
        add(key,label,'3.4',37,'rectangle',mode,['direction'],defaults)
    for key,label,mode,page,extra,defaults in [
        ('nuclear','Nuklearexplosion','nuclear',35,[],{}),('release','Freisetzungsereignis (R / B / C)','release',35,['hazard'],{'hazard':'R'}),
        ('demolition-planned','Geplante Zerstörung eines Objekts','demolition-planned',36,[],{}),('demolition-blown','Objekt zerstört / gesprengt','demolition-blown',36,[],{}),
        ('cratering','Trichtersprengladung','cratering',37,[],{}),('charge-light','Richtladung leicht','charge-light',37,[],{}),('charge-heavy','Richtladung schwer','charge-heavy',37,[],{})]:
        add(key,label,'3.4',page,'point',mode,['size','direction',*extra],defaults)
    catalogue['categories'].update({chapter:{'label':label} for chapter,label in [('3.1','3.1 · Abschnittsgrenzen'),('3.2','3.2 · Punktzeichen'),('3.3','3.3 · Linienzeichen'),('3.4','3.4 · Flächen und Ereignisse')]})
    catalogue.update(version=3,rendererVersion='svg-chapters-2-3-v1')
