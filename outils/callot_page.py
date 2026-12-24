"""Génère callot.html : page « Horaires de passage vers l'île Callot » (pensée pour Google).

La page contient TOUTE l'année (toutes les dates de CALLOT_RAW, dans index.html) en HTML statique,
et c'est le navigateur du visiteur qui masque les jours passés, met en avant aujourd'hui et affiche
le statut en direct (route praticable / submergée, prochain passage, compte à rebours).
=> À relancer seulement quand CALLOT_RAW change (horaires de l'année suivante, correction).

Source des horaires : Mairie de Carantec (calendrier annuel en PDF, d'après le Shom).

Usage (depuis la racine du dépôt) : python3 outils/callot_page.py
"""
import datetime, html, json, os, re, sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOIS = ["", "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
SOURCE = ("Mairie de Carantec", "")
PHOTOS = [("route_promeneurs", "Promeneurs sur la route de Callot"), ("chapelle_couchant", "La chapelle de Callot au couchant"),
          ("route_soleil", "La route de Callot au soleil"), ("chapelle_ciel", "La chapelle Notre-Dame de Callot"),
          ("cabine_callot", "Cabine de plage face à Callot"), ("route_couple", "Balade sur la route de Callot")]


def lire_horaires():
    src = open(os.path.join(RACINE, "index.html"), encoding="utf-8").read()
    m = re.search(r"const CALLOT_RAW = `(.*?)`", src, re.S)
    if not m: sys.exit("CALLOT_RAW introuvable dans index.html")
    jours = {}
    for l in m.group(1).strip().splitlines():
        p = l.split()
        if len(p) < 2: continue
        slots = [] if p[1] == "AUCUN" else [s.split("-") for s in p[1].split(",")]
        jours[p[0]] = (slots, p[2] if len(p) > 2 else "")
    return jours


def intervalles(jours):
    """Créneaux en heure locale absolue, les passages de minuit fusionnés : [["2026-11-22T20:18", "2026-11-23T00:38"], …]."""
    out = []
    for d in sorted(jours):
        for a, b in jours[d][0]:
            j = datetime.date.fromisoformat(d)
            ha, ma = map(int, a.split("h")); hb, mb = map(int, b.split("h"))
            deb = datetime.datetime(j.year, j.month, j.day) + datetime.timedelta(hours=ha, minutes=ma)
            fin = datetime.datetime(j.year, j.month, j.day) + datetime.timedelta(hours=hb, minutes=mb)
            if out and abs((datetime.datetime.fromisoformat(out[-1][1]) - deb).total_seconds()) <= 60:
                out[-1][1] = fin.isoformat(timespec="minutes")
            else:
                out.append([deb.isoformat(timespec="minutes"), fin.isoformat(timespec="minutes")])
    return out


def jour1(d):
    return "1er" if d.day == 1 else str(d.day)


def h(t):
    t = t.replace("24h00", "minuit").replace("00h00", "minuit")
    return t[1:] if t[:1] == "0" else t


def coefs_par_creneau(slots, coef):
    """Un coefficient par marée (comme dans les stories) : les créneaux qui commencent à minuit prolongent la veille."""
    cs = coef.split(",") if coef else []
    rangs, nc = [], 0
    for a, _b in slots:
        if a == "00h00": rangs.append(None)
        else: rangs.append(nc); nc += 1
    return [None if r is None else (cs[r] if len(cs) == nc else (cs[0] if len(cs) == 1 else None)) for r in rangs]


def minutes(t):
    hh, mm = t.split("h"); return int(hh) * 60 + int(mm)


def ligne_jour(k, slots, coef, jours=None):
    d = datetime.date.fromisoformat(k)
    date = f"{JOURS[d.weekday()].capitalize()} {jour1(d)} {MOIS[d.month]}"
    lendemain = jours.get((d + datetime.timedelta(days=1)).isoformat()) if jours else None
    cfs = coefs_par_creneau(slots, coef)
    cmax = max([int(c) for c in coef.replace(",", " ").split() if c.isdigit()] or [0])
    if not slots:
        pills = '<span class="non">Pas de passage<small>coefficient trop faible</small></span>'
        barre = ""
    else:
        pills = ""
        for (a, b), cf in zip(slots, cfs):
            fin, suite = h(b), ""
            if b == "24h00" and lendemain and lendemain[0] and lendemain[0][0][0] == "00h00":
                fin, suite = h(lendemain[0][0][1]), " <i>(nuit suivante)</i>"
            nuit = a == "00h00" or int(a[:2]) < 6 or int(a[:2]) >= 21
            if a == "00h00":
                pills += f'<span class="cr suite"><b>minuit → {h(b)}</b><small>suite de la veille</small></span>'; continue
            co = f'<small>coef. {cf}</small>' if cf else ""
            pills += f'<span class="cr{" nuit" if nuit else ""}"><b>{h(a)} → {fin}</b>{suite}{co}</span>'
        seg = "".join(f'<i style="left:{minutes(a)/14.4:.2f}%;width:{(minutes(b)-minutes(a))/14.4:.2f}%"></i>' for a, b in slots)
        barre = f'<div class="bar" aria-hidden="true">{seg}<em>0h</em><em style="left:25%">6h</em><em style="left:50%">12h</em><em style="left:75%">18h</em><em style="left:100%">24h</em></div>'
    gm = f'<span class="gm">🌊 Grande marée · coef. {cmax}</span>' if cmax >= 90 else ""
    return (f'<article class="jour" data-d="{k}"><h3>{date}<span class="auj">aujourd\'hui</span></h3>{gm}'
            f'<div class="creneaux">{pills}</div>{barre}</article>')


def page(jours):
    dates = sorted(jours)
    if not dates: sys.exit("CALLOT_RAW est vide")
    debut, fin = datetime.date.fromisoformat(dates[0]), datetime.date.fromisoformat(dates[-1])
    annees = sorted({debut.year, fin.year})
    an = " – ".join(str(a) for a in annees)
    blocs, mois_cour = [], None
    for k in dates:
        d = datetime.date.fromisoformat(k)
        if (d.year, d.month) != mois_cour:
            if mois_cour: blocs.append("</div></section>")
            mois_cour = (d.year, d.month)
            blocs.append(f'<section class="mois" data-m="{d.year}-{d.month:02d}"><h2>{MOIS[d.month].capitalize()} {d.year}</h2>'
                         '<div class="grille">')
        blocs.append(ligne_jour(k, *jours[k], jours=jours))
    blocs.append("</div></section>")
    photos = "".join(f'<figure><img src="/img/callot/{n}.jpg" alt="{html.escape(t)}" loading="lazy" width="600" height="800"></figure>'
                     for n, t in PHOTOS if os.path.exists(os.path.join(RACINE, "img", "callot", n + ".jpg")))
    data = json.dumps(intervalles(jours), separators=(",", ":"))
    src_nom, src_url = SOURCE
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Horaires de passage vers l'île Callot (Carantec) – {an}</title>
<meta name="description" content="Quand peut-on aller à l'île Callot par la route submersible ? Horaires de passage jour par jour {an}, statut en direct et coefficients de marée, à Carantec.">
<link rel="canonical" href="https://quefaireacarantec.fr/callot.html">
<meta property="og:title" content="Horaires de passage vers l'île Callot – en direct">
<meta property="og:description" content="La route de Callot est-elle praticable maintenant ? Les créneaux jour par jour.">
<meta property="og:image" content="https://quefaireacarantec.fr/img/callot.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Lora:wght@700&family=Poppins:wght@400;600&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#f3eee6;color:#23223C;font-family:Poppins,system-ui,sans-serif;font-size:15px;line-height:1.45}}
.wrap{{max-width:760px;margin:0 auto;padding:18px 16px 40px}}
a{{color:#2f8a7d}}
.marque{{display:inline-flex;align-items:center;gap:8px;background:#fff;border-radius:18px;padding:8px 16px;font-weight:700;font-size:20px;color:#C8287A;text-decoration:none;box-shadow:0 4px 14px rgba(35,34,60,.10)}}
.marque i{{font-style:normal;color:#F2C230;font-size:24px;line-height:1}}
h1{{font-size:30px;line-height:1.12;margin:16px 0 4px;font-weight:800;text-wrap:balance}}
h1 span{{display:block;font-size:15px;font-weight:600;color:#4a4a62;margin-top:6px}}
h2{{font-size:24px;font-weight:800;margin:30px 0 10px;text-transform:capitalize}}
.panneau{{background:#fff;border-radius:28px;padding:20px 20px 22px;margin:18px 0;box-shadow:0 10px 30px rgba(35,34,60,.14)}}
.panneau .date{{display:inline-block;background:#23223C;color:#fff;font-weight:700;font-size:20px;border-radius:12px;padding:4px 14px;margin-bottom:14px}}
.etat{{display:inline-block;color:#fff;font-weight:800;font-size:22px;line-height:1.2;border-radius:999px;padding:9px 20px;background:#23223C}}
.panneau.ok .etat{{background:#2F9E5B}} .panneau.ko .etat{{background:#D1495B}} .panneau.bientot .etat{{background:#d9822b}}
.panneau p{{margin:12px 0 0;color:#4a4a62}}
.frise{{position:relative;height:16px;border-radius:8px;background:#f0dee2;margin:34px 2px 30px}}
.frise i{{position:absolute;top:0;bottom:0;background:#2F9E5B;border-radius:8px}}
.frise em{{position:absolute;top:22px;transform:translateX(-50%);font-style:normal;font-size:12px;color:#7c7c8e}}
.frise .now{{position:absolute;top:-9px;width:34px;height:34px;margin-left:-17px;border-radius:50%;background:#fff;border:3px solid #23223C;display:none;text-align:center;font-size:15px;line-height:28px}}
.frise .nowl{{position:absolute;top:-38px;transform:translateX(-50%);background:#23223C;color:#fff;font-weight:700;font-size:13px;border-radius:12px;padding:1px 9px;display:none;white-space:nowrap}}
.consignes{{display:flex;flex-direction:column;gap:8px;align-items:flex-start;margin:18px 0}}
.consignes span{{border-radius:12px;padding:6px 14px;font-weight:600;background:#fff;box-shadow:0 3px 10px rgba(35,34,60,.08)}}
.consignes .r{{background:#B2341E;color:#fff;font-weight:800}}
.source{{font-size:13px;color:#4a4a62}}
button.lien{{background:none;border:0;color:#2f8a7d;text-decoration:underline;font:inherit;cursor:pointer;padding:0}}
.grille{{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:12px}}
.jour{{background:#fff;border-radius:20px;padding:14px 16px 16px;box-shadow:0 4px 14px rgba(35,34,60,.08)}}
.jour h3{{margin:0 0 8px;font-size:18px;font-weight:700}}
.auj{{display:none;margin-left:8px;background:#F2C230;color:#23223C;font-size:12px;font-weight:700;border-radius:999px;padding:1px 10px;text-transform:none;vertical-align:middle}}
.jour.auj{{outline:3px solid #2F9E5B}} .jour.auj .auj{{display:inline-block}}
.gm{{display:inline-block;background:#007884;color:#fff;font-weight:700;font-size:13px;border-radius:10px;padding:2px 10px;margin:0 0 8px}}
.creneaux{{display:flex;flex-wrap:wrap;gap:8px}}
.cr{{display:inline-flex;flex-direction:column;background:#2F9E5B;color:#fff;border-radius:14px;padding:6px 14px}}
.cr b{{font-size:19px;font-weight:800;line-height:1.2;white-space:nowrap}}
.cr small{{font-size:12px;opacity:.9;font-weight:600}} .cr i{{font-size:12px;opacity:.9}}
.cr.nuit{{background:#23223C;color:#FFC93C}}
.cr.suite{{background:#e6e3ee;color:#4a4a62}} .cr.suite b{{font-size:15px}}
.non{{display:inline-flex;flex-direction:column;background:#23223C;color:#fff;border-radius:14px;padding:6px 14px;font-weight:800;font-size:17px}}
.non small{{font-weight:600;font-size:12px;opacity:.85}}
.bar{{position:relative;height:8px;border-radius:5px;background:#f0dee2;margin:14px 2px 20px}}
.bar i{{position:absolute;top:0;bottom:0;background:#2F9E5B;border-radius:5px}}
.bar em{{position:absolute;top:12px;transform:translateX(-50%);font-style:normal;font-size:10.5px;color:#9a9aae}}
.bar .pt{{position:absolute;top:-5px;width:6px;height:18px;margin-left:-3px;background:#C8287A;border-radius:3px}}
.passe{{display:none}} body.tout .passe{{display:revert}} body.tout .grille .passe{{display:block}}
.galerie{{display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;padding:4px 0 10px}}
.galerie figure{{margin:0;flex:0 0 46%;max-width:240px;scroll-snap-align:start}}
.galerie img{{width:100%;height:auto;aspect-ratio:3/4;object-fit:cover;border-radius:16px;display:block}}
.appel{{background:#fff;border-radius:18px;padding:14px 16px;border:2px dashed #C8287A}}
.cta{{display:inline-block;background:#F2C230;color:#23223C;font-weight:800;border-radius:999px;padding:8px 20px;text-decoration:none}}
footer{{margin-top:30px;color:#7c7c8e;font-size:12.5px}}
</style>
</head>
<body><div class="wrap">
<a class="marque" href="/">Que faire à Carantec <i>?</i></a>
<h1>Passage vers l'île Callot par la route<span>Horaires jour par jour · {an}</span></h1>
<div class="panneau" id="statut" aria-live="polite"><span class="etat">Horaires de passage {an}</span><p>Activez JavaScript pour voir le statut en direct.</p></div>
<div class="consignes"><span class="r">⚠️ Route submersible</span><span>⏱️ Soyez sur la route 30 min avant la fin du créneau</span><span>🌊 Ne vous engagez pas si l'eau arrive sur la route</span></div>
<p>L'île Callot, à Carantec, est reliée au continent par une route submersible, praticable seulement à marée basse.
Les créneaux ci-dessous sont indiqués <b>jour par jour</b>, avec le coefficient de chaque marée (en bleu nuit et jaune : créneaux de nuit).
Horaires indicatifs : le vent, la houle et la pression peuvent les modifier.</p>
<p class="source">Source : calendrier des horaires de passage de la {src_nom}, établi d'après les données du Shom. Coefficients de marée : Météo Consult (marine.meteoconsult.fr).</p>
<p><button class="lien" id="toggle" type="button">Afficher aussi les jours passés</button></p>
{"".join(blocs)}
<h2>Callot en images</h2>
<div class="galerie">{photos}</div>
<div class="appel">📸 <b>Vos plus belles photos de Callot !</b> Envoyez-les à
<a href="mailto:quefaireacarantec@gmail.com?subject=Ma%20photo%20de%20Callot">quefaireacarantec@gmail.com</a>
avec votre prénom, ou identifiez <b>@quefaireacarantec</b> sur Instagram. Les plus belles seront publiées ici et sur nos réseaux,
avec votre nom. En nous les envoyant, vous acceptez cette publication.</div>
<p>Chaque jour, les horaires de Callot sont aussi publiés en story et en vidéo sur Facebook et Instagram : <b>@quefaireacarantec</b>.</p>
<footer>Page indépendante et bénévole, non officielle. Horaires du {jour1(debut)} {MOIS[debut.month]} {debut.year} au {jour1(fin)} {MOIS[fin.month]} {fin.year}.
· <a href="/">Agenda</a> · <a href="/carte.html">Carte du jour</a> · <a href="/mentions-legales.html">Mentions légales</a></footer>
</div>
<script>
const CR={data};
const pad=n=>String(n).padStart(2,"0");
const iso=d=>d.getFullYear()+"-"+pad(d.getMonth()+1)+"-"+pad(d.getDate());
const hh=d=>d.getHours()===0&&d.getMinutes()===0?"minuit":d.getHours()+"h"+pad(d.getMinutes());
const duree=ms=>{{const m=Math.round(ms/60000),h=Math.floor(m/60);return (h?h+" h ":"")+(h?pad(m%60):m%60)+" min";}};
const JOURS=["dimanche","lundi","mardi","mercredi","jeudi","vendredi","samedi"];
function quand(d,now){{const a=new Date(now);a.setHours(0,0,0,0);const b=new Date(d);b.setHours(0,0,0,0);
  const n=Math.round((b-a)/864e5);return n===0?"aujourd'hui":n===1?"demain":JOURS[d.getDay()]+" "+d.getDate();}}
function frise(now,iv){{
  const ds=new Date(now);ds.setHours(0,0,0,0);const de=new Date(ds.getTime()+864e5);let seg="";
  iv.forEach(([a,b])=>{{if(b>ds&&a<de){{const l=(Math.max(a,ds)-ds)/864e5*100,w=(Math.min(b,de)-Math.max(a,ds))/864e5*100;seg+=`<i style="left:${{l}}%;width:${{w}}%"></i>`;}}}});
  const x=(now-ds)/864e5*100;
  return `<div class="frise">${{seg}}<span class="nowl" style="display:block;left:${{Math.min(Math.max(x,8),92)}}%">${{hh(now)}}</span><span class="now" style="display:block;left:${{x}}%">🌊</span><em style="left:0">0h</em><em style="left:25%">6h</em><em style="left:50%">12h</em><em style="left:75%">18h</em><em style="left:100%">24h</em></div>`;
}}
function majStatut(){{
  const now=new Date(), el=document.getElementById("statut");
  const iv=CR.map(([a,b])=>[new Date(a),new Date(b)]);
  const en=iv.find(([a,b])=>now>=a&&now<b), suiv=iv.find(([a])=>a>now);
  const dt=`<span class="date">${{JOURS[now.getDay()]}} ${{now.getDate()}} ${{MOIS[now.getMonth()]}}</span><br>`, fr=frise(now,iv);
  if(en){{const reste=en[1]-now;
    if(reste<=30*60000){{el.className="panneau bientot";el.innerHTML=`${{dt}}${{fr}}<span class="etat">🟠 Fin du créneau à ${{hh(en[1])}} : ne vous engagez plus</span><p>Plus que ${{duree(reste)}}.${{suiv?` Prochain passage ${{quand(suiv[0],now)}} à ${{hh(suiv[0])}}.`:""}}</p>`;}}
    else{{el.className="panneau ok";el.innerHTML=`${{dt}}${{fr}}<span class="etat">✅ Route praticable</span><p>Retour avant ${{hh(en[1])}} (encore ${{duree(reste)}}).</p>`;}}
  }} else if(suiv){{el.className="panneau ko";el.innerHTML=`${{dt}}${{fr}}<span class="etat">🌊 Route submergée</span><p>Prochain passage ${{quand(suiv[0],now)}} de ${{hh(suiv[0])}} à ${{hh(suiv[1])}} (dans ${{duree(suiv[0]-now)}}).</p>`;}}
  else{{el.className="panneau ko";el.innerHTML=`<span class="etat">Horaires à venir</span><p>Les horaires de l'année suivante seront publiés dès leur parution.</p>`;}}
}}
const MOIS=["janvier","février","mars","avril","mai","juin","juillet","août","septembre","octobre","novembre","décembre"];
const today=iso(new Date());
document.querySelectorAll("[data-d]").forEach(tr=>{{if(tr.dataset.d<today)tr.classList.add("passe");if(tr.dataset.d===today)tr.classList.add("auj");}});
document.querySelectorAll("section.mois").forEach(s=>{{if(!s.querySelector(".jour:not(.passe)"))s.classList.add("passe");}});
{{const j=document.querySelector(".jour.auj .bar");if(j){{const n=new Date(),x=(n.getHours()*60+n.getMinutes())/14.4;j.insertAdjacentHTML("beforeend",`<span class="pt" style="left:${{x}}%"></span>`);}}}}
document.getElementById("toggle").onclick=e=>{{const t=document.body.classList.toggle("tout");e.target.textContent=t?"Masquer les jours passés":"Afficher aussi les jours passés";}};
majStatut(); setInterval(majStatut,30000);
</script>
<script data-goatcounter="https://quefaireacarantec.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>
"""


if __name__ == "__main__":
    out = os.path.join(RACINE, "callot.html")
    open(out, "w", encoding="utf-8").write(page(lire_horaires()))
    print("callot.html écrit")
