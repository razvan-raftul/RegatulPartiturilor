"""Redarea cu expresie (cerută de Răzvan, 1 ian. 2027: „se aude prea brut, robotic, fără pedală”).

Din MIDI-ul exact al partiturii face unul cântat mai cald, fără să schimbe ce note se cântă și când:
- nuanțele scrise (piano, forte...) se aud cu adevărat, iar crescendo și diminuendo cresc și scad treptat;
- melodia (nota cea mai de sus) iese în față, mâna stângă și notele din mijloc stau mai încet;
- timpul tare din măsură e puțin mai apăsat; notele unui acord nu cad toate în aceeași miime de secundă;
- pedala: ține notele cât se potrivesc între ele și se schimbă când armonia se schimbă; la pauze se ridică.
Bătăile rămân la locul lor, deci metronomul merge la fel."""
import random

from . import redare

PEDALA = True             # din Setări: „Pedală la redare”
RAMASA_CALD = 20          # notele ținute dinaintea selecției


def curba_dinamica(scor):
    """Porțiunile de crescendo și diminuendo: [(început, sfârșit, +1 sau -1)], în pătrimi, cu repetițiile desfăcute."""
    from music21 import dynamics, expressions, stream
    out = set()
    parti = list(scor.parts) or [scor]
    semne = sorted({float(d.getOffsetInHierarchy(p)) for p in parti for d in p.recurse().getElementsByClass(dynamics.Dynamic)})
    sfarsit = max(float(p.highestTime) for p in parti)
    for p in parti:
        for el in p.recurse().notesAndRests:
            for sp in el.getSpannerSites(dynamics.DynamicWedge):
                if sp.getFirst() is not el:
                    continue
                try:
                    a = float(el.getOffsetInHierarchy(p))
                    u = sp.getLast()
                    b = float(u.getOffsetInHierarchy(p)) + float(u.duration.quarterLength)
                except Exception:
                    continue
                if b > a:
                    out.add((a, b, 1 if isinstance(sp, dynamics.Crescendo) else -1))
        for te in p.recurse().getElementsByClass(expressions.TextExpression):
            t = (te.content or '').strip().lower()
            sens = 1 if t.startswith('cresc') else -1 if t.startswith(('dim', 'decresc')) else 0
            if not sens:
                continue
            a = float(te.getOffsetInHierarchy(p))
            m = te.getContextByClass(stream.Measure)
            lung = float(m.barDuration.quarterLength) if m is not None and m.barDuration else 4.0
            # „cresc.” ține până la nuanța următoare, cel mult patru măsuri
            b = min([x for x in semne if x > a + 0.01] + [a + 4 * lung, sfarsit])
            if b > a:
                out.add((a, b, sens))
    # la repetiții, fiecare porțiune se mută pe toate locurile în care se cântă măsura ei
    scrise = [(float(m.offset), m.number) for m in parti[0].getElementsByClass('Measure')]
    cantate = redare.masuri(scor)
    if not scrise or [n for _o, n in scrise] == [n for _o, n in cantate]:
        return sorted(out)
    rez = set()
    for a, b, s in out:
        o, nr = max((x for x in scrise if x[0] <= a + 1e-6), default=scrise[0])
        for o2, nr2 in cantate:
            if nr2 == nr:
                rez.add((o2 + a - o, o2 + b - o, s))
    return sorted(rez)


def _tarie(v):
    """Tăria din partitură (music21: pp ~ 30, p ~ 45, mf ~ 70, f ~ 90, ff ~ 110) în zona în care pianul sună cald."""
    return 20 + 0.6 * v


def _se_bat(clase):
    """Adevărat dacă printre note sunt două la un semiton sau un ton distanță (pedala le-ar amesteca urât)."""
    return any((a - b) % 12 in (1, 2) for a in clase for b in clase if a != b)


def aplica(date: bytes, scor=None, batai=None, rol=None, pedala=None) -> bytes:
    """date: MIDI-ul exact (cu tăriile din partitură). batai: [(poziția în pătrimi, e prima din măsură)].
    rol: None = se hotărăște după portative; 'melodie' sau 'acompaniament' când se cântă o singură mână
    care se amestecă apoi cu cealaltă (Playerul)."""
    fmt, div, piste = redare._citeste(date)
    pedala = PEDALA if pedala is None else pedala
    rnd = random.Random(7)                   # mereu la fel, ca aceeași măsură să sune la fel de fiecare dată
    note = []                                # [început, sfârșit, înălțime, tărie, pistă, canal]
    alte = [[] for _ in piste]
    claviatura = {}
    for k, ev in enumerate(piste):
        deschise, goale = {}, set()             # goale: opriri venite înaintea pornirii (apogiaturi fără lungime)
        for t, e in redare._fara_sfarsit(ev):
            tip = e[0] & 0xF0
            if e[0] >= 0xF0 or tip not in (0x80, 0x90):
                if tip == 0xC0 and e[0] < 0xF0:
                    claviatura[e[0] & 15] = e[1] < 8
                if not (tip == 0xB0 and e[0] < 0xF0 and len(e) == 3 and e[1] in (7, 11, 64, 91, 93)):
                    alte[k].append((t, e))
                continue
            c = e[0] & 15
            if tip == 0x90 and e[2] > 0:
                n = [t, None, e[1], e[2], k, c]
                note.append(n)
                if (t, c, e[1]) in goale:
                    goale.discard((t, c, e[1]))
                    n[1] = t
                else:
                    deschise.setdefault((c, e[1]), []).append(n)
            elif deschise.get((c, e[1])):
                deschise[(c, e[1])].pop(0)[1] = t
            else:
                goale.add((t, c, e[1]))
    for n in note:
        if n[1] is None or n[1] <= n[0]:         # apogiaturile: music21 le dă fără lungime
            n[1] = n[0] + max(1, int(div * 0.12))
    # aceeași notă scrisă în două voci: o singură lovitură, cu lungimea cea mai mare
    unice = {}
    for n in note:
        v = unice.setdefault((n[4], n[5], n[0], n[2]), n)
        v[1], v[3] = max(v[1], n[1]), max(v[3], n[3])
    note = list(unice.values())
    if not note:
        return date
    capat = max(n[1] for n in note)
    piste_cu_note = sorted({n[4] for n in note})
    prima = piste_cu_note[0]
    doua = len(piste_cu_note) > 1
    try:
        curbe = [(a * div, b * div, s) for a, b, s in (curba_dinamica(scor) if scor is not None else [])]
    except Exception:
        curbe = []
    tari = {round(p * div) for p, unu in (batai or []) if unu}
    timpi = {round(p * div) for p, _u in (batai or [])}

    def crestere(t):
        x = 0.0
        for a, b, s in curbe:
            if a <= t < b:
                x = max(x, (t - a) / (b - a)) if s > 0 else min(x, -(t - a) / (b - a))
        return 20 * x

    grupuri = {}
    for n in note:
        grupuri.setdefault((n[4], n[0]), []).append(n)
    medie = {k: sum(n[2] for n in note if n[4] == k) / sum(1 for n in note if n[4] == k) for k in piste_cu_note}
    pas = div * 0.012                          # ~10 ms la tempo mijlociu
    for (k, t0), g in grupuri.items():
        g.sort(key=lambda n: n[2])
        melodie = (k == prima) if rol is None else rol == 'melodie'
        singura = not doua and rol is None
        for i, n in enumerate(g):
            if n[3] == redare.TARIE_RAMASA:
                n[3] = RAMASA_CALD
                continue
            v = _tarie(n[3])
            sus = i == len(g) - 1
            if melodie or singura:
                v += 7 if sus else -7
                v += max(-5, min(5, (n[2] - medie[k]) * 0.35)) if sus else 0     # linia urcă: puțin mai tare
            else:
                v -= 9 if sus or i else 6                                        # basul (nota de jos) ceva mai prezent
            v += 4 if t0 in tari else 0 if t0 in timpi else -3
            v += crestere(t0) + rnd.uniform(-2, 2)
            n[3] = int(max(18, min(118, round(v))))
            if t0 > 0:
                # nota de sus cade prima, celelalte cu câteva miimi de secundă după ea
                n[0] = int(t0 + (0 if sus and melodie else rnd.uniform(0.2, 1.0) * pas))
    # nota repetată: se ridică puțin înainte, ca să se audă lovită din nou
    pe_clapa = {}
    for n in sorted(note, key=lambda n: n[0]):
        v = pe_clapa.get((n[4], n[5], n[2]))
        if v is not None and v[1] >= n[0] - 1 and v[0] < n[0]:
            v[1] = max(v[0] + 1, n[0] - max(1, int(div * 0.03)))
        pe_clapa[(n[4], n[5], n[2])] = n

    pedale = _pedale(note, div, capat) if pedala else []
    noi = []
    for k in range(len(piste)):
        ev = [(t, 1, e) for t, e in alte[k]]
        canale = sorted({n[5] for n in note if n[4] == k})
        for c in canale:
            ev += [(0, 0, bytes([0xB0 | c, 7, 110])), (0, 0, bytes([0xB0 | c, 11, 127])),
                   (0, 0, bytes([0xB0 | c, 91, 48])), (0, 0, bytes([0xB0 | c, 93, 0]))]
            if claviatura.get(c, True) and c != 9:
                ev += [(t, 2 if v else 0, bytes([0xB0 | c, 64, v])) for t, v in pedale]
        for a, b, p, v, kk, c in note:
            if kk == k:
                ev.append((a, 3, bytes([0x90 | c, p, v])))
                ev.append((max(a + 1, b), 1, bytes([0x80 | c, p, 0])))
        ev.sort(key=lambda x: (x[0], x[1]))
        noi.append([(t, e) for t, _o, e in ev])
    return redare._scrie(fmt, div, noi)


def _tinute(note, div):
    """[(început, sfârșit)]: porțiunile în care o mână ține o notă și cântă altele („menții ..., ridici ...” în text)."""
    out = []
    for k in {n[4] for n in note}:
        ale = [n for n in note if n[4] == k]
        porniri = sorted({n[0] for n in ale})
        for n in ale:
            if any(n[0] + div * 0.06 < p < n[1] - div * 0.06 for p in porniri):
                out.append((n[0], n[1]))
    return out


def _pedale(note, div, capat):
    """[(moment, 127 sau 0)]: pedala legată, ca la pian. Se schimbă (sus, apoi jos imediat după atac) când notele noi
    s-ar bate cu cele ținute; se ridică odată cu ultima notă când urmează o pauză."""
    momente = []
    for n in sorted(note, key=lambda n: n[0]):
        if momente and n[0] - momente[-1][0] <= div * 0.06:
            momente[-1][1].append(n)
        else:
            momente.append((n[0], [n]))
    tinute = _tinute(note, div)
    out, clase, jos = [], set(), False
    for i, (t, g) in enumerate(momente):
        if any(a - div * 0.06 <= t < b - div * 0.06 for a, b in tinute):
            # cât menții o notă cu degetul, fără pedală: rămâne doar ea, iar când o ridici se oprește (cerut de Răzvan)
            if jos:
                out.append((t, 0))
            clase, jos = set(), False
            continue
        noi = {n[2] % 12 for n in g}
        suna = {n[2] % 12 for n in note if n[0] < t and n[1] > t + div * 0.05}        # ținute cu degetul oricum
        if not jos or _se_bat(clase | noi) and not (clase | noi) <= (suna | noi):
            if jos:
                out.append((t, 0))
            urm = momente[i + 1][0] if i + 1 < len(momente) else capat
            cob = t + int(min(div * 0.12, max(1, (urm - t) * 0.4)))
            out.append((cob, 127))
            clase, jos = noi | suna, True
        else:
            clase |= noi
        # liniște după notele acestea? atunci pedala se ridică odată cu ele
        gata = max(n[1] for n in note if n[0] <= t + div * 0.05)
        urm = momente[i + 1][0] if i + 1 < len(momente) else None
        if urm is None or urm - gata > div * 0.2:
            if jos:
                out.append((max(gata, out[-1][0] + 1), 0))
            clase, jos = set(), False
    return out
