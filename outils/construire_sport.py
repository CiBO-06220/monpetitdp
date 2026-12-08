#!/usr/bin/env python3
# MON PETIT DP — préparation mensuelle des lieux sportifs (app Sport).
# Lancé automatiquement par GitHub (fichier .github/workflows/sport.yml), chaque nuit : il ne refait que les carrés
# de plus de 25 jours, donc chaque carré est remis à jour environ une fois par mois. S'il manque de temps, il
# enregistre ce qui est fait et reprend la nuit suivante.
# Interroge OpenStreetMap (API Overpass) carré par carré (1 degré), en réessayant si le serveur est saturé,
# puis écrit un petit fichier par carré dans le dossier « sport/ » (servi par GitHub Pages).
# Données : © les contributeurs OpenStreetMap, licence ODbL.
import json, os, sys, time, urllib.request, urllib.parse, datetime

SERVEURS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
AGENT = "MonPetitDP-sport/1.0 (contact supportmonpetitdp@gmail.com)"
SORTIE = "sport"

# Carrés de 1 degré : métropole + Corse, puis outre-mer (Guadeloupe, Martinique, Guyane, La Réunion, Mayotte)
def carres():
    c = [(la, lo) for la in range(41, 51) for lo in range(-5, 10)]
    c += [(15, -62), (16, -62), (15, -61), (16, -61), (14, -62), (14, -61)]
    c += [(la, lo) for la in range(2, 6) for lo in range(-55, -51)]
    c += [(-22, 55), (-21, 55), (-13, 45)]
    return c

REQ = """[out:json][timeout:180][bbox:{s},{w},{n},{e}];
(
nw["leisure"="fitness_centre"]["brand"~"basic|fitness park|on air",i];
nw["leisure"="fitness_centre"]["name"~"basic.?fit|fitness.?park|on.?air",i];
nw["leisure"="fitness_station"];
nw["sport"="calisthenics"];
way["leisure"="track"]["sport"~"athletics|running"];
nw["leisure"~"^(sports_centre|stadium|sports_hall)$"]["sport"~"athletics|swimming|tennis|padel|squash|badminton|pickleball"];
way["leisure"="pitch"]["sport"~"tennis|padel|squash|badminton|pickleball|athletics"];
nw["leisure"="swimming_pool"]["name"];
nw["leisure"="water_park"];
nwr["leisure"="golf_course"];
);
out center tags;"""

# Étiquettes gardées (noms courts pour des fichiers légers ; l'app les relit)
GARDE = {"name": "n", "brand": "b", "leisure": "l", "sport": "s", "fitness_station": "f",
         "indoor": "i", "covered": "c", "access": "a", "holes": "h", "opening_hours": "o",
         "addr:housenumber": "hn", "addr:street": "st", "addr:city": "ci"}

DEBUT = time.time()
BUDGET = float(os.environ.get("BUDGET_MIN", "270")) * 60   # on s'arrête avant la limite de GitHub et on enregistre ce qui est fait
FRAIS_JOURS = 25                                            # un carré plus récent que ça n'est pas refait

def reste():
    return BUDGET - (time.time() - DEBUT)

def demander(la, lo):
    q = REQ.format(s=la, w=lo, n=la + 1, e=lo + 1)
    data = urllib.parse.urlencode({"data": q}).encode()
    for essai in range(4):
        if reste() < 300:
            return None
        url = SERVEURS[essai % len(SERVEURS)]
        try:
            r = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(r, timeout=200) as rep:
                j = json.loads(rep.read().decode("utf-8"))
            if "elements" in j and not str(j.get("remark", "")).lower().startswith("runtime error"):
                return j["elements"]
            print("  remarque :", j.get("remark"), file=sys.stderr)
        except Exception as ex:
            print("  essai", essai + 1, url, ":", ex, file=sys.stderr)
        time.sleep(15 + essai * 20)  # on laisse respirer le serveur
    return None

def age_jours(nom):
    try:
        with open(os.path.join(SORTIE, nom + ".json"), encoding="utf-8") as f:
            d = json.load(f).get("date", "")
        return (datetime.date.today() - datetime.date.fromisoformat(d)).days
    except Exception:
        return 9999  # pas encore fait

def compacter(els):
    out = []
    for e in els:
        lat = e.get("lat", (e.get("center") or {}).get("lat"))
        lon = e.get("lon", (e.get("center") or {}).get("lon"))
        if lat is None or lon is None:
            continue
        t = e.get("tags") or {}
        k = {GARDE[x]: str(v)[:80] for x, v in t.items() if x in GARDE}
        out.append([round(lat, 5), round(lon, 5), k])
    return out

def main():
    os.makedirs(SORTIE, exist_ok=True)
    jour = datetime.date.today().isoformat()
    # On reprend là où on s'était arrêté : d'abord les carrés jamais faits, puis les plus anciens
    a_faire = sorted([c for c in carres() if age_jours(f"{c[0]}_{c[1]}") >= FRAIS_JOURS],
                     key=lambda c: -age_jours(f"{c[0]}_{c[1]}"))
    print(len(a_faire), "carrés à faire sur", len(carres()), flush=True)
    faits, rates = 0, []
    for (la, lo) in a_faire:
        nom = f"{la}_{lo}"
        if reste() < 300:
            print("temps écoulé : la suite se fera au prochain passage", flush=True)
            break
        print("carré", nom, flush=True)
        els = demander(la, lo)
        if els is None:
            rates.append(nom)  # on garde l'ancien fichier s'il existe ; il sera retenté au prochain passage
            continue
        with open(os.path.join(SORTIE, nom + ".json"), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "date": jour, "e": compacter(els)}, f, ensure_ascii=False, separators=(",", ":"))
        faits += 1
        time.sleep(4)
    prets = sorted(n[:-5] for n in os.listdir(SORTIE) if n.endswith(".json") and n != "index.json")
    with open(os.path.join(SORTIE, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"v": 1, "date": jour, "prets": len(prets), "total": len(carres()), "rates": rates}, f, ensure_ascii=False, separators=(",", ":"))
    print("terminé :", faits, "carrés faits ce passage,", len(prets), "/", len(carres()), "prêts,", len(rates), "ratés")

if __name__ == "__main__":
    main()
