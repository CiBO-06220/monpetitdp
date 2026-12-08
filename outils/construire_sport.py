#!/usr/bin/env python3
# MON PETIT DP — préparation des lieux sportifs de l'app Sport.
# Lancé par GitHub (fichier .github/workflows/sport.yml) une fois par mois, ou à la main (onglet Actions).
#
# Méthode : GitHub télécharge le fichier complet d'OpenStreetMap de la France (et des outre-mer) publié chaque
# jour par Geofabrik, en garde seulement les lieux sportifs avec l'outil « osmium », puis ce programme écrit
# un petit fichier par carré de 1 degré dans le dossier « sport/ » (servi par GitHub Pages et lu par l'app).
# Aucun serveur de recherche à interroger : rapide (quelques minutes) et sans saturation.
# Données : © les contributeurs OpenStreetMap, licence ODbL.
import json, os, re, sys, glob, datetime

ENTREE = sys.argv[1] if len(sys.argv) > 1 else "lieux.geojsonseq"   # produit par osmium (voir sport.yml)
SORTIE = "sport"

# Carrés de 1 degré toujours écrits (même vides) : métropole + Corse, puis outre-mer
def carres():
    c = [(la, lo) for la in range(41, 51) for lo in range(-5, 10)]
    c += [(15, -62), (16, -62), (15, -61), (16, -61), (14, -62), (14, -61)]
    c += [(la, lo) for la in range(2, 6) for lo in range(-55, -51)]
    c += [(-22, 55), (-21, 55), (-13, 45)]
    return c

# Étiquettes gardées (noms courts pour des fichiers légers ; l'app les relit)
GARDE = {"name": "n", "brand": "b", "leisure": "l", "sport": "s", "fitness_station": "f",
         "indoor": "i", "covered": "c", "access": "a", "holes": "h", "opening_hours": "o",
         "addr:housenumber": "hn", "addr:street": "st", "addr:city": "ci"}

MARQUES = re.compile(r"basic.?fit|fitness.?park|\bon.?air\b", re.I)
RAQUETTE = re.compile(r"tennis|padel|squash|badminton|pickleball")
PRIVE = {"private", "no"}

def utile(t):
    """Même tri que dans l'app : on ne garde que ce que l'app affiche."""
    l, s = t.get("leisure", ""), t.get("sport", "").lower().replace("table_tennis", "")
    if t.get("access", "") in PRIVE and l != "fitness_centre":
        return False
    if l == "fitness_centre":
        return bool(MARQUES.search(t.get("brand", "") + " " + t.get("name", "")))
    if l == "fitness_station" or "calisthenics" in s:
        return True
    if l in ("track", "sports_centre", "stadium", "pitch", "sports_hall") and re.search(r"athletics|running", s):
        return True
    if l in ("pitch", "sports_centre", "sports_hall") and RAQUETTE.search(s):
        return True
    if l == "sports_centre" and "swimming" in s:
        return True
    if l == "swimming_pool" and t.get("name"):
        return True
    if l in ("water_park", "golf_course"):
        return True
    return False

def centre(g):
    """Centre approximatif d'une géométrie GeoJSON (moyenne des points)."""
    pts = []
    def parcourir(c):
        if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
            pts.append(c)
        elif isinstance(c, (list, tuple)):
            for x in c:
                parcourir(x)
    parcourir(g.get("coordinates"))
    if not pts:
        return None
    return sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts)

def main():
    jour = datetime.date.today().isoformat()
    tuiles = {f"{la}_{lo}": [] for (la, lo) in carres()}
    vus, gardes = 0, 0
    for chemin in ENTREE.split(","):
        if not os.path.exists(chemin):
            print("absent :", chemin, file=sys.stderr)
            continue
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip().lstrip("\x1e")
                if not ligne:
                    continue
                try:
                    ft = json.loads(ligne)
                except Exception:
                    continue
                vus += 1
                t = ft.get("properties") or {}
                if not utile(t):
                    continue
                c = centre(ft.get("geometry") or {})
                if not c:
                    continue
                la, lo = c
                nom = f"{int(la // 1)}_{int(lo // 1)}"
                k = {GARDE[x]: str(v)[:80] for x, v in t.items() if x in GARDE}
                tuiles.setdefault(nom, []).append([round(la, 5), round(lo, 5), k])
                gardes += 1
    if gardes == 0:
        print("aucun lieu trouvé : on garde les anciens fichiers", file=sys.stderr)
        sys.exit(1)
    os.makedirs(SORTIE, exist_ok=True)
    for vieux in glob.glob(os.path.join(SORTIE, "*.json")):
        os.remove(vieux)
    for nom, e in tuiles.items():
        with open(os.path.join(SORTIE, nom + ".json"), "w", encoding="utf-8") as f:
            json.dump({"v": 1, "date": jour, "e": e}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(SORTIE, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"v": 1, "date": jour, "lieux": gardes, "carres": len(tuiles)}, f, separators=(",", ":"))
    print(f"terminé : {vus} objets lus, {gardes} lieux gardés, {len(tuiles)} carrés écrits")

if __name__ == "__main__":
    main()
