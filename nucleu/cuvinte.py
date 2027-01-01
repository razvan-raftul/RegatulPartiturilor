"""Descrierea partiturii în cuvinte, în română, măsură cu măsură și mână cu mână.

La acorduri, fiecare lucru stă pe rândul lui; nota simplă stă toată pe un rând (cerut de Răzvan, 30 dec. 2026):
acord
sol 4
do diez 5
pătrime
(degetele 1, 4),
mi 5 optime (degetul 3),
sol 5 optime.
Doar la scrierea scurtă totul rămâne pe un rând.
Cu un singur portativ ales, nu se mai spune a cui mână e.
"""
from dataclasses import dataclass, field

from music21 import duration as m21duration
from music21 import articulations, bar, chord, clef, dynamics, expressions, key, meter, note, spanner, stream, tempo

from . import limba
from .limba import _

NUME_NOTE = {'C': 'do', 'D': 're', 'E': 'mi', 'F': 'fa', 'G': 'sol', 'A': 'la', 'B': 'si'}
if limba.LIMBA == 'fr':
    NUME_NOTE = {'C': 'do', 'D': 'ré', 'E': 'mi', 'F': 'fa', 'G': 'sol', 'A': 'la', 'B': 'si'}
CU_LITERE = limba.LIMBA in ('en', 'de')     # engleza și germana spun notele cu litere (C, D, E...)
ALTERATII = {-2: _('dublu bemol'), -1: _('bemol'), 0: '', 1: _('diez'), 2: _('dublu diez')}
ALT_SCURT = {-2: 'bb', -1: 'b', 0: '', 1: '#', 2: '##'}
DURATE = {
    'breve': _('brevis'), 'whole': _('întreagă'), 'half': _('doime'), 'quarter': _('pătrime'), 'eighth': _('optime'),
    '16th': _('șaisprezecime'), '32nd': _('treizecidoime'), '64th': _('șaizecipătrime'), '128th': _('o sută douăzeci și optime'),
}
# octavele în denumirea românească (do central = do din octava întâi)
OCTAVE_NUME = {0: _('subcontra'), 1: _('contra'), 2: _('mare'), 3: _('mică'), 4: _('întâi'), 5: _('a doua'), 6: _('a treia'),
               7: _('a patra'), 8: _('a cincea')}
TONICE = {k: v.capitalize() for k, v in NUME_NOTE.items()}
NUANTE = {'ppp': 'pianississimo', 'pp': 'pianissimo', 'p': 'piano', 'mp': 'mezzopiano', 'mf': 'mezzoforte',
          'f': 'forte', 'ff': 'fortissimo', 'fff': 'fortississimo', 'sf': 'sforzando', 'sfz': 'sforzando', 'fp': 'forte-piano'}
ARTICULATII = {
    articulations.Staccato: 'staccato', articulations.Staccatissimo: 'staccatissimo', articulations.Accent: _('accent'),
    articulations.StrongAccent: _('accent puternic'), articulations.Tenuto: 'tenuto', articulations.DetachedLegato: 'portato',
}
CHEI = {'G': _('cheia sol'), 'F': _('cheia fa'), 'C': _('cheia do')}
ACORD = _('acord')


def _germana(step, alt):
    """Numele german al notei: Cis, Es, B (si bemol), H (si), Fisis, Eses."""
    baza = 'H' if step == 'B' else step
    if alt == 0:
        return baza
    if step == 'B' and alt == -1:
        return 'B'
    if alt > 0:
        return baza + 'is' * alt
    if step in 'EA':
        return baza + 's' + 'es' * (-alt - 1)
    return baza + 'es' * (-alt)


def _baza_alteratie(step, alt):
    """Numele notei cu alterația, în limba aleasă: „fa diez”, „F sharp”, „Fis”."""
    if limba.LIMBA == 'de':
        return _germana(step, alt)
    baza = step if CU_LITERE else NUME_NOTE[step]
    return baza + (' ' + ALTERATII[alt] if ALTERATII.get(alt) else '')


@dataclass
class Optiuni:
    ritm: bool = True            # spune durata fiecărei note
    octava: str = 'numere'       # 'fara', 'numere' (do 4) sau 'nume' (do din octava întâi)
    scurt: bool = False          # scriere scurtă: do4 p, mi4 o (pentru citit repede)
    digitatie: bool = True
    nuante: bool = True          # nuanțe, articulații, legato, tempo
    voci: bool = False           # True: vocile dintr-o mână se spun separat; False: puse într-una, în ordinea în care sună


DURATE_SCURT = {'breve': 'B', 'whole': 'î', 'half': 'd', 'quarter': 'p', 'eighth': 'o', '16th': 's', '32nd': 't', '64th': '64'}


def nume_nota(p, opt: Optiuni) -> str:
    """O înălțime music21 -> „fa diez 4”, „fa diez din octava întâi” sau „fa#4”."""
    alt = int(p.accidental.alter) if p.accidental is not None else 0
    if opt.scurt:
        # alterația cu cuvântul („do diez4”), nu cu semnul #, ca screen reader-ul să spună „diez” (cerut de Răzvan)
        s = (p.step.lower() if CU_LITERE else NUME_NOTE[p.step]) + (' ' + ALTERATII[alt] if ALTERATII.get(alt) else '')
        return s + (str(p.octave) if opt.octava != 'fara' and p.octave is not None else '')
    s = _baza_alteratie(p.step, alt)
    if opt.octava == 'numere' and p.octave is not None:
        s += f' {p.octave}'
    elif opt.octava == 'nume' and p.octave is not None:
        n = OCTAVE_NUME.get(p.octave)
        if n:
            s += _(' din octava ') + n
    return s


DURATE_PLURAL = {'breve': _('brevis'), 'whole': _('note întregi'), 'half': _('doimi'), 'quarter': _('pătrimi'), 'eighth': _('optimi'),
                 '16th': _('șaisprezecimi'), '32nd': _('treizecidoimi')}


def text_tempo(mm) -> list:
    """Un semn de metronom -> [„Moderato”, „138 de optimi pe minut”]. Numărul se spune pe figura scrisă
    (optimea = 138 rămâne 138 de optimi, nu 138 de pătrimi); la pătrime doar „69 pe minut”.
    Numele de tempo pe care music21 îl ghicește singur din număr (de exemplu „allegrissimo”) nu se spune."""
    t = []
    if mm.text and not getattr(mm, 'textImplicit', False):
        t.append(str(mm.text))
    if mm.number and not getattr(mm, 'numberImplicit', False):
        n = int(round(mm.number))
        ref = getattr(mm, 'referent', None)
        tip, puncte = (ref.type, ref.dots) if ref is not None else ('quarter', 0)
        if tip == 'quarter' and puncte == 0:
            t.append(_('{0} pe minut', n))
        else:
            fig = DURATE_PLURAL.get(tip, DURATE.get(tip, tip)) + (_(' cu punct') if puncte == 1 else _(' cu două puncte') if puncte == 2 else '')
            if limba.LIMBA == 'ro':
                de = ' de' if (n % 100 >= 20 or (n >= 100 and n % 100 == 0)) else ''
                t.append(f'{n}{de} {fig} pe minut')
            else:
                t.append(_('{0} {1} pe minut', n, fig))
    return t


def text_durata(d, opt: Optiuni) -> str:
    if opt.scurt:
        s = DURATE_SCURT.get(d.type, d.type) + '.' * d.dots
        return s
    s = DURATE.get(d.type, d.type)
    if d.dots == 1:
        s += _(' cu punct')
    elif d.dots == 2:
        s += _(' cu două puncte')
    for tp in d.tuplets:
        if tp.numberNotesActual == 3 and tp.numberNotesNormal == 2:
            s += _(' în triolet')
        else:
            s += _(' în grup de {0}', tp.numberNotesActual)
        break
    return s


def text_digitatie(el) -> str:
    dg = [str(a.fingerNumber) for a in el.articulations if isinstance(a, articulations.Fingering) and a.fingerNumber is not None]
    if not dg:
        return ''
    return _('degetul {0}', dg[0]) if len(dg) == 1 else _('degetele {0}', ', '.join(dg))


def descrie_element(el, opt: Optiuni, durata=None, legat=None) -> str:
    """O notă, un acord sau o pauză.
    durata: lungimea totală în pătrimi când notele legate cu legato de prelungire se spun o singură dată.
    legat: „ținut” / „ținut și în măsura următoare” pentru notele legate."""
    if isinstance(el, note.Rest):
        if el.duration.type == 'complex' and el.fullMeasure not in (True, 'always') and opt.ritm:
            # o pauză care nu se scrie cu un singur semn: se spun semnele, pe rând
            return (' ' if opt.scurt else ',\n').join(
                descrie_element(note.Rest(quarterLength=c.quarterLength), opt) for c in el.duration.components)
        if el.fullMeasure in (True, 'always') or el.duration.type in ('complex', 'zero'):
            return _('pauză') if opt.scurt else _('pauză toată măsura')
        if opt.scurt:
            return _('pauză') + ' ' + text_durata(el.duration, opt)
        return _('pauză de {0}', text_durata(el.duration, opt)) if opt.ritm else _('pauză')
    parti = []
    if isinstance(el, chord.Chord):
        nn = [nume_nota(p, opt) for p in sorted(el.pitches, key=lambda x: x.ps)]
        if opt.scurt:
            parti.append('[' + ' '.join(nn) + ']')
        else:
            # „acord” pe rândul lui, apoi fiecare notă pe rândul ei (cerut de Răzvan, mai ușor de urmărit)
            parti += [ACORD] + nn
    else:
        parti.append(nume_nota(el.pitch, opt))
    d = el.duration
    if durata is not None and not d.isGrace:
        d = m21duration.Duration(durata)
    if d.isGrace:
        parti.insert(0, _('apogiatură'))
    elif opt.ritm and d.type not in ('zero', 'complex'):
        parti.append(text_durata(d, opt))
    elif opt.ritm and d.type == 'complex':
        parti.append(_('durată de {0} pătrimi', str(round(float(d.quarterLength), 2)).replace('.', ',')))
    extra = [legat] if legat else []
    if opt.nuante:
        for a in el.articulations:
            for cls, nume in ARTICULATII.items():
                if type(a) is cls:
                    extra.append(nume)
        for ex in el.expressions:
            if isinstance(ex, expressions.Fermata):
                extra.append(_('coroană'))
            elif isinstance(ex, expressions.Trill):
                extra.append(_('tril'))
            elif isinstance(ex, expressions.Mordent):
                extra.append(_('mordent'))
            elif isinstance(ex, expressions.Turn):
                extra.append(_('grupet'))
    if opt.digitatie:
        dg = text_digitatie(el)
        if dg:
            extra.append(dg)
    # acordul: fiecare lucru pe rândul lui; nota simplă: tot pe un rând, „mi 5 optime (degetul 3)” (cerut de Răzvan)
    sep = '\n' if isinstance(el, chord.Chord) and not opt.scurt else ' '
    s = sep.join(parti)
    if extra:
        s += sep + '(' + ', '.join(extra) + ')'
    silabe = [ly for ly in getattr(el, 'lyrics', []) if ly.text]
    if silabe:                      # versurile: silaba de sub notă, cu cratimă unde cuvântul continuă
        ly = silabe[0]
        t = ly.text
        if ly.syllabic in ('begin', 'middle'):
            t += '-'
        if ly.syllabic in ('middle', 'end'):
            t = '-' + t
        s += sep + '„' + t + '”'
    return s


def _inaintea(ce, text, opt: Optiuni) -> str:
    """„se ține din măsura trecută:”, „peste el”... pus înaintea notei, pe rândul lui (la scrierea scurtă, pe același rând)."""
    if not ce or opt.scurt:
        return ce + text
    return ce.rstrip() + '\n' + text


def nume_tonalitate(k) -> str:
    if isinstance(k, key.Key):
        alt = int(k.tonic.accidental.alter) if k.tonic.accidental else 0
        t = _baza_alteratie(k.tonic.step, alt)
        t = t[:1].upper() + t[1:]
        return t + ' ' + (_('major') if k.mode == 'major' else _('minor'))
    if isinstance(k, key.KeySignature):
        n = k.sharps
        if n == 0:
            return _('fără alterații la cheie')
        if abs(n) == 1:
            return _('un diez la cheie') if n > 0 else _('un bemol la cheie')
        return _('{0} diezi la cheie', n) if n > 0 else _('{0} bemoli la cheie', -n)
    return ''


def text_masura_timp(ts) -> str:
    return _('{0} pe {1}', ts.numerator, ts.denominator)


def _evenimente_masura(m, opt: Optiuni, cu_chei=True):
    """Schimbări din interiorul măsurii: tonalitate, măsură, cheie, tempo, nuanțe."""
    out = []
    for el in m.getElementsByClass([key.KeySignature, meter.TimeSignature, clef.Clef, tempo.MetronomeMark, tempo.TempoText]):
        if isinstance(el, key.KeySignature):
            out.append(_('tonalitatea: ') + nume_tonalitate(el))
        elif isinstance(el, meter.TimeSignature):
            out.append(_('măsura de ') + text_masura_timp(el))
        elif isinstance(el, clef.Clef) and opt.nuante and cu_chei:
            c = CHEI.get(getattr(el, 'sign', None))
            if c:
                out.append(c)
        elif isinstance(el, tempo.MetronomeMark) and opt.nuante:
            t = text_tempo(el)
            if t:
                out.append(_('tempo ') + ', '.join(t))
        elif isinstance(el, tempo.TempoText) and opt.nuante:
            out.append(_('tempo ') + el.text)
    return out


def chei(m) -> list:
    """Cheile care apar în măsură, cu numele lor."""
    return [CHEI[c.sign] for c in m.getElementsByClass(clef.Clef) if getattr(c, 'sign', None) in CHEI]


def _aceleasi_note(a, b) -> bool:
    try:
        return sorted(p.ps for p in a.pitches) == sorted(p.ps for p in b.pitches)
    except AttributeError:
        return False


def _legatura(el):
    """Tipul legăturii de prelungire pentru tot elementul (start / continue / stop / None).
    La un acord în care sunt legate doar unele note, music21 dă legătura primei note legate ca și cum
    s-ar ține tot acordul; aici tipul e None și notele legate se întorc separat: (tip, [(înălțime, tip)])."""
    if isinstance(el, chord.Chord):
        tipuri = [n.tie.type if n.tie is not None else None for n in el.notes]
        if tipuri and all(t is not None for t in tipuri) and len(set(tipuri)) == 1:
            return tipuri[0], []
        return None, [(n.pitch, n.tie.type) for n in el.notes if n.tie is not None]
    t = el.tie.type if getattr(el, 'tie', None) is not None else None
    return t, []


def _legate_partial(el, opt, prima: bool, ultima: bool):
    """Pentru un acord în care se țin doar unele note: (textul pus după acord, textul pus înainte)."""
    _t, part = _legatura(el)
    dupa = [nume_nota(p, opt) for p, t in part if t in ('start', 'continue')]
    inainte = [nume_nota(p, opt) for p, t in part if t in ('stop', 'continue')]
    t_dupa = None
    if dupa:
        t_dupa = (_('{0} ținut și în măsura următoare', ', '.join(dupa)) if ultima
                  else _('{0} ținut mai departe', ', '.join(dupa)))
    t_inainte = ''
    if inainte:
        t_inainte = (_('{0} se ține din măsura trecută: ', ', '.join(inainte)) if prima
                     else _('{0} se ține de dinainte: ', ', '.join(inainte)))
    return t_dupa, t_inainte


def descrie_voce(elemente, opt: Optiuni, dinamici) -> str:
    """Notele una după alta, fiecare pe rândurile ei, cu virgulă după fiecare notă sau acord."""
    bucati = []
    i = 0
    while i < len(elemente):
        el = elemente[i]
        if opt.nuante:
            for off, txt in list(dinamici):
                if off <= el.offset:
                    bucati.append(txt)
                    dinamici.remove((off, txt))
        tip = _legatura(el)[0]
        if tip in ('start', 'continue'):
            # notele legate cu legato de prelungire se spun o singură dată, cu toată durata
            total = el.duration.quarterLength
            j = i + 1
            sfarsit = False
            while j < len(elemente) and _legatura(elemente[j])[0] in ('continue', 'stop') \
                    and _aceleasi_note(el, elemente[j]):
                total += elemente[j].duration.quarterLength
                sfarsit = elemente[j].tie.type == 'stop'
                j += 1
            legat = _('ținut') if sfarsit else _('ținut și în măsura următoare')
            text = descrie_element(el, opt, durata=total, legat=legat)
            if tip == 'continue' and i == 0:
                text = _inaintea(_('se ține din măsura trecută: '), text, opt)
            bucati.append(text)
            i = j
            continue
        dupa, inainte = _legate_partial(el, opt, i == 0, i == len(elemente) - 1)
        text = _inaintea(inainte, descrie_element(el, opt, legat=dupa), opt)
        if tip == 'stop' and i == 0:
            text = _inaintea(_('se ține din măsura trecută: '), text, opt)
        bucati.append(text)
        i += 1
    for _x, txt in dinamici:
        bucati.append(txt)
    return _aranjeaza(bucati, opt)


def _aranjeaza(bucati, opt: Optiuni) -> str:
    if opt.scurt:
        return ' '.join(bucati)
    return ',\n'.join(bucati)


def _lanturi(elemente, opt=None):
    """Notele unei voci, cu notele legate (legato de prelungire) strânse într-una singură.
    Întoarce (element, durată totală, „ținut...” sau None, începe în măsura trecută, text pus înainte)."""
    out = []
    i = 0
    while i < len(elemente):
        el = elemente[i]
        tip = _legatura(el)[0]
        if tip in ('start', 'continue'):
            total = el.duration.quarterLength
            j = i + 1
            sfarsit = False
            while j < len(elemente) and _legatura(elemente[j])[0] in ('continue', 'stop') \
                    and _aceleasi_note(el, elemente[j]):
                total += elemente[j].duration.quarterLength
                sfarsit = elemente[j].tie.type == 'stop'
                j += 1
            out.append((el, total, _('ținut') if sfarsit else _('ținut și în măsura următoare'), tip == 'continue' and i == 0, ''))
            i = j
            continue
        dupa, inainte = _legate_partial(el, opt or Optiuni(), i == 0, i == len(elemente) - 1)
        out.append((el, el.duration.quarterLength, dupa, tip == 'stop' and i == 0, inainte))
        i += 1
    return out


def descrie_o_voce(m, opt: Optiuni, dinamici) -> str:
    """Toate vocile unei mâini puse într-una singură, în ordinea în care sună notele (cerut de Răzvan:
    nu știe să citească pe două voci), ca pași, în ordinea în care se cântă:
    apeși deodată:
    mi 5 pătrime cu punct (ținut),
    si bemol 5 optime cu punct,
    menții mi 5:
    la 5 șaisprezecime,
    la 5 optime,
    ridici mi 5,
    pauză de optime
    Pauza se spune doar când nu sună nimic."""
    voci = list(m.voices) or [m]
    evenimente = []   # (offset, element, durată, legat, din măsura trecută)
    for v in voci:
        el = [x for x in v.notesAndRests if not isinstance(x, note.Rest)]
        el.sort(key=lambda x: x.getOffsetInHierarchy(m))
        for (x, total, legat, trecut, inainte) in _lanturi(el, opt):
            evenimente.append((float(x.getOffsetInHierarchy(m)), x, total, legat, trecut, inainte))
    if not evenimente:
        lungime = m.duration.quarterLength or m.barDuration.quarterLength
        return descrie_element(note.Rest(quarterLength=lungime), opt) if lungime else _('gol')
    evenimente.sort(key=lambda e: (e[0], min(p.ps for p in e[1].pitches)))
    bucati = []
    sfarsit = 0.0
    sep = ' ' if opt.scurt else '\n'
    flux = 0.0              # până unde s-a ajuns cu notele care nu rămân ținute
    cantate = []            # tot ce s-a spus până acum, ca să știm ce e încă apăsat
    anuntate = []           # ce s-a spus ultima dată la „menții ...”

    def capat(e):
        return e[0] + float(e[2])

    def nume(ev):
        nn = [nume_nota(p, opt) for p in sorted((p for e in ev for p in e[1].pitches), key=lambda x: x.ps)]
        nn = list(dict.fromkeys(nn))
        return nn[0] if len(nn) == 1 else ', '.join(nn[:-1]) + _(' și ') + nn[-1]

    def tinute(off):
        """Spune ce e încă apăsat la momentul off, doar când s-a schimbat; întoarce titlul pus înaintea notei."""
        nonlocal anuntate
        acum = [e for e in cantate if capat(e) > off + 1e-6]
        if [id(e) for e in acum] == [id(e) for e in anuntate]:
            return ''
        vechi, anuntate = anuntate, acum
        if acum:
            return _('menții {0}:', nume(acum)) + sep
        bucati.append(_('ridici {0}', nume(vechi)))
        return ''

    def asteapta(pana):
        """Pauzele dintre note, și cele de cât ții alte note: „menții re 4: pauză de pătrime, fa 4”."""
        nonlocal flux
        praguri = sorted({round(capat(e), 6) for e in cantate if flux + 1e-6 < capat(e) < pana - 1e-6})
        for p in praguri + [pana]:
            if p > flux + 1e-6:
                titlu = tinute(flux)
                bucati.append(titlu + descrie_element(note.Rest(quarterLength=p - flux), opt))
                flux = p

    def spune(grup, off, urmatorul):
        """Notele care încep împreună. Cele care rămân apăsate și când vine nota următoare se spun primele."""
        nonlocal flux
        titlu = tinute(off)
        ramane = [e for e in grup if urmatorul is not None and capat(e) > urmatorul + 1e-6]
        grup = ramane + [e for e in grup if not any(e is x for x in ramane)]

        def text_e(e):
            legat = e[3] or (_('ținut') if any(e is x for x in ramane) else None)
            return _inaintea(e[5], descrie_element(e[1], opt, durata=e[2], legat=legat), opt)
        if len(grup) == 1:
            text = text_e(grup[0])
        elif len({(e[2], e[3]) for e in grup}) == 1:
            # toate încep și se termină împreună: acord
            # aceeași notă scrisă în amândouă vocile se spune o singură dată
            inaltimi = list({p.nameWithOctave: p for e in grup for p in e[1].pitches}.values())
            ac = (chord.Chord(inaltimi) if len(inaltimi) > 1 else note.Note(inaltimi[0]))
            ac.duration = m21duration.Duration(grup[0][1].duration.quarterLength)
            # degetele tuturor notelor, de jos în sus; accentul, coroana etc. o singură dată
            for camp in ('articulations', 'expressions'):
                adunate = []
                for x in (x for e in grup for x in getattr(e[1], camp)):
                    if isinstance(x, articulations.Fingering) and len(inaltimi) > 1 or not any(type(y) is type(x) for y in adunate):
                        adunate.append(x)
                setattr(ac, camp, adunate)
            text = _inaintea(''.join(e[5] for e in grup),
                             descrie_element(ac, opt, durata=grup[0][2], legat=grup[0][3] or (_('ținut') if ramane else None)), opt)
        else:
            # încep împreună, dar țin diferit: fiecare cu durata lui
            text = _('apeși deodată:') + sep + (', ' if opt.scurt else ',\n').join(text_e(e) for e in grup)
        if grup[0][4]:
            text = _inaintea(_('se ține din măsura trecută: '), text, opt)
        bucati.append(titlu + text)
        if not all(e[1].duration.isGrace for e in grup):
            cantate.extend(grup)
            flux = max([off] + [capat(e) for e in grup if not any(e is x for x in ramane)])

    k = 0
    while k < len(evenimente):
        off = evenimente[k][0]
        grup = [e for e in evenimente[k:] if abs(e[0] - off) < 1e-6]
        k += len(grup)
        urmatorul = evenimente[k][0] if k < len(evenimente) else None
        asteapta(off)
        if opt.nuante:
            for o, txt in list(dinamici):
                if o <= off + 1e-6:
                    bucati.append(txt)
                    dinamici.remove((o, txt))
        # întâi ce vine ținut din măsura trecută, apoi apogiaturile, apoi notele care se apasă acum
        trecute = [e for e in grup if e[4]]
        apogiaturi = [e for e in grup if not e[4] and e[1].duration.isGrace]
        noi = [e for e in grup if not e[4] and not e[1].duration.isGrace]
        if trecute:
            spune(trecute, off, off if noi else urmatorul)
        for e in apogiaturi:
            spune([e], off, None)
        if noi:
            spune(noi, off, urmatorul)
        sfarsit = max(sfarsit, max(capat(e) for e in grup))
    lungime = float(m.barDuration.quarterLength) if m.barDuration else sfarsit
    if lungime > sfarsit + 1e-6 and evenimente[-1][3] in (None, _('ținut')):
        asteapta(lungime)
    for _x, txt in dinamici:
        bucati.append(txt)
    return _aranjeaza(bucati, opt)


def furculite(m) -> list:
    """Semnele de crescendo și diminuendo desenate (furculițe) care încep în măsura aceasta: [(offset, text)]."""
    out, vazute = [], set()
    for el in m.recurse().notesAndRests:
        for sp in el.getSpannerSites(dynamics.DynamicWedge):
            if id(sp) in vazute or sp.getFirst() is not el:
                continue
            vazute.add(id(sp))
            nume = 'crescendo' if isinstance(sp, dynamics.Crescendo) else 'diminuendo'
            ult = sp.getLast()
            mu = ult.getContextByClass(stream.Measure) if ult is not None else None
            if mu is not None and mu.number != m.number:
                nume = _('{0} până în măsura {1}', nume, mu.number)
            out.append((float(el.getOffsetInHierarchy(m)), nume))
    return out


def descrie_masura_portativ(m, opt: Optiuni) -> str:
    """Conținutul unei măsuri dintr-un portativ (o mână), cu voci dacă sunt."""
    dinamici = []
    if opt.nuante:
        for d in m.recurse().getElementsByClass(dynamics.Dynamic):
            dinamici.append((d.getOffsetInHierarchy(m), NUANTE.get(d.value, d.value)))
        dinamici.extend(furculite(m))
        for te in m.recurse().getElementsByClass(expressions.TextExpression):
            if te.content and te.content.strip():
                dinamici.append((te.getOffsetInHierarchy(m), te.content.strip()))
        dinamici.sort(key=lambda x: x[0])
    voci = list(m.voices)
    if voci and opt.voci and len([v for v in voci if v.notes]) > 1:
        parti = []
        i = 0
        for v in voci:
            el = list(v.notesAndRests)
            if not el or all(isinstance(x, note.Rest) and getattr(x.style, 'hideObjectOnPrint', False) for x in el):
                continue
            i += 1
            parti.append((i, descrie_voce(el, opt, dinamici if i == 1 else [])))
        # fiecare voce pe rândul ei; la două voci: vocea de sus și vocea de jos
        nume = {1: _('vocea de sus'), 2: _('vocea de jos')} if len(parti) == 2 else {}
        sep = ' ' if opt.scurt else '\n'
        return ';\n'.join(f'{nume.get(k, _("vocea {0}", k))}:{sep}{t}' for k, t in parti)
    if voci and len([v for v in voci if v.notes]) > 1:
        return descrie_o_voce(m, opt, dinamici)
    el = list(m.recurse().notesAndRests)
    el.sort(key=lambda x: x.getOffsetInHierarchy(m))
    if not el:
        return _('gol')
    # un gol în fișier (pauza nu e scrisă): se spune ca pauză, altfel nota următoare pare că vine imediat
    plin, sfarsit = [], 0.0
    for x in el:
        off = float(x.getOffsetInHierarchy(m))
        if off > sfarsit + 1e-6:
            p = note.Rest(quarterLength=off - sfarsit)
            p.offset = sfarsit
            plin.append(p)
        plin.append(x)
        sfarsit = max(sfarsit, off + float(x.duration.quarterLength))
    return descrie_voce(plin, opt, dinamici)


def text_barline(m) -> list:
    out = []
    lb, rb = m.leftBarline, m.rightBarline
    if isinstance(lb, bar.Repeat) and lb.direction == 'start':
        out.append(_('începe repetiția'))
    if isinstance(rb, bar.Repeat) and rb.direction == 'end':
        out.append(_('se repetă de la semnul de repetiție') if not (rb.times and rb.times > 2) else _('se repetă de {0} ori', rb.times))
    elif rb is not None and getattr(rb, 'type', None) == 'final':
        out.append(_('bară finală'))
    elif rb is not None and getattr(rb, 'type', None) in ('light-light', 'double'):
        out.append(_('bară dublă'))
    for sp in m.getSpannerSites():
        if isinstance(sp, spanner.RepeatBracket) and sp.isFirst(m):
            out.insert(0, _('volta {0}', sp.number))
    return out


def note_pe_rand(randuri, k, P, opt: Optiuni) -> list:
    """Ce note (numere MIDI) sunt scrise pe rândul k din textul în cuvinte: o notă, sau tot acordul pe rândul „acord”.
    Rândurile „menții”, „ridici”, duratele și celelalte nu sună. Numele se caută printre notele măsurii și mâinii
    de deasupra, deci merge în orice limbă și și fără octave."""
    if opt.scurt or not 0 <= k < len(randuri):
        return []
    rand = randuri[k].strip()
    if not rand:
        return []
    nr = portativ = None
    for j in range(k, -1, -1):                     # măsura și mâna de care ține rândul
        r = randuri[j].strip()
        if portativ is None:
            portativ = next((p for p in P.portative if r.startswith(p.nume + ':')), None)
        nr = next((n for n in P.numere if r.startswith(_('Anacruza.') if n == 0 else _('Măsura {0}.', n))), None)
        if nr is not None:
            break
    if nr is None:
        return []
    nume = {}
    for p in ([portativ] if portativ is not None else P.portative):
        m = p.parte.measure(nr)
        for el in (m.recurse().notes if m is not None else ()):
            for h in el.pitches:
                nume.setdefault(nume_nota(h, opt), h.midi)
    if portativ is not None and rand.startswith(portativ.nume + ':'):
        rand = rand[len(portativ.nume) + 1:].strip()          # „Mâna dreaptă: do 5 întreagă.”

    def nota(r):
        gasite = [n for n in nume if r.startswith(n) and (len(r) == len(n) or r[len(n)] in ' ,.;')]
        return nume[max(gasite, key=len)] if gasite else None
    apogiatura = _('apogiatură')
    if rand == apogiatura:
        return []
    if rand.rstrip(',. ') == ACORD:
        out = []
        for r in randuri[k + 1:]:
            n = nota(r.strip())
            if n is None:
                break
            out.append(n)
        return out
    if rand.startswith(apogiatura + ' '):
        rand = rand[len(apogiatura) + 1:]
    n = nota(rand)
    return [n] if n is not None else []
