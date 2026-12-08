#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fichier clients d'un conseiller immobilier.

Fusionne les personnes trouvées (Gmail, Agenda, fichier de suivi, contacts du
téléphone, fichier « Mes clients » déjà existant), enlève les doublons (même mail,
même numéro, ou même prénom et même nom), garde le type le plus fort, ajoute les
rappels datés (anniversaires, prendre des nouvelles) et prépare le tableau.

Usage :
  python3 fichier.py personnes.json [--contacts export.csv|export.vcf ...]
                     [--existant existant.json] [--exclure mail_ou_tel ...]
                     [--aujourdhui AAAA-MM-JJ] [--sources "Gmail, Agenda"]
                     [--sortie dossier]

Sorties (dans --sortie, par défaut le dossier de personnes.json) :
  clients.csv          à envoyer dans Google Drive, converti en Google Sheet
  clients.json         les mêmes lignes, en-tête compris (pour update_values)
  mise_en_forme.json   les requêtes update_spreadsheet (sheetId 0 à remplacer)
Puis un résumé JSON sur la sortie standard.

  python3 fichier.py --mise-en-forme SHEET_ID
affiche les requêtes de mise en forme pour l'onglet SHEET_ID (création du fichier).
"""
import argparse
import csv
import io
import json
import os
import quopri
import re
import sys
import unicodedata
from collections import OrderedDict
from datetime import date, datetime, timedelta

COLONNES = ["Prénom", "Nom", "Type", "Téléphone", "Mail", "Bien / adresse", "Ville",
            "Histoire", "Dernier contact", "À faire", "Anniversaire", "Sources"]
TYPES = ["Vendeur", "Acheteur", "Futur vendeur", "Ancien client", "Apporteur",
         "Partenaire", "Ancien contact", "Proche", "À classer"]
SOURCES = ["Mes clients", "Fichier immobilier", "Gmail", "Agenda", "Drive",
           "Contacts du téléphone"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
MOIS_CLES = ["janv", "fevr", "mars", "avri", "mai", "juin", "juil", "aout",
             "sept", "octo", "nove", "dece"]
# Rappels écrits par ce script : recalculés à chaque passage.
AUTO = ("Anniversaire ", "Prendre des nouvelles", "Propriétaire qui cherche à acheter",
        "Reprendre contact")
CIVILITES = {"m", "mr", "mme", "mlle", "monsieur", "madame", "mademoiselle", "me",
             "maitre", "dr", "docteur", "mm"}
MOTS_PROCHE = ("famille", "family", "ami", "amis", "amie", "friends", "voisin",
               "voisine", "perso", "cousin", "cousine", "oncle", "tante")


# ---------------------------------------------------------------- Texte

def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s or "")
                   if not unicodedata.combining(c))


def mots(s):
    return [m for m in re.findall(r"[a-z0-9]+", sans_accents(s).lower())
            if m not in CIVILITES]


def cle_texte(s):
    return " ".join(mots(s))


def prenoms(p):
    parts = re.split(r"\s+et\s+|\s*[&,/+]\s*", (p or "").strip(), flags=re.I)
    return [x.strip() for x in parts if x.strip()]


def liste(v, separateurs=r"\s*(?:/|;|\|| ::: |\n)\s*"):
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        sortie = []
        for x in v:
            sortie.extend(liste(x, separateurs))
        return sortie
    v = str(v).strip()
    if not v:
        return []
    return [x.strip() for x in re.split(separateurs, v) if x.strip()]


def type_norm(t):
    k = cle_texte(t)
    if not k:
        return ""
    for t_exact in TYPES:
        if k == cle_texte(t_exact):
            return t_exact
    table = [
        ("futur", "Futur vendeur"), ("prospect vend", "Futur vendeur"),
        ("projet", "Futur vendeur"),
        ("ancien client", "Ancien client"), ("ancienne client", "Ancien client"),
        ("ancien contact", "Ancien contact"), ("prospect", "Ancien contact"),
        ("apport", "Apporteur"), ("recommand", "Apporteur"),
        ("vendeu", "Vendeur"), ("acheteu", "Acheteur"), ("acquereu", "Acheteur"),
        ("partenaire", "Partenaire"), ("notaire", "Partenaire"),
        ("courtier", "Partenaire"), ("collegue", "Partenaire"),
        ("artisan", "Partenaire"),
        ("proche", "Proche"), ("famille", "Proche"), ("ami", "Proche"),
        ("voisin", "Proche"),
        ("classer", "À classer"),
    ]
    for cle, val in table:
        if cle in k:
            return val
    return ""


def source_norm(s):
    k = cle_texte(s)
    if not k:
        return "Drive"
    if "mes clients" in k:
        return "Mes clients"
    if "fichier" in k or "suivi" in k or "sheet" in k or "tableur" in k:
        return "Fichier immobilier"
    if "mail" in k:
        return "Gmail"
    if "agenda" in k or "calendar" in k or "calendrier" in k:
        return "Agenda"
    if "contact" in k or "telephone" in k or "vcf" in k or "csv" in k:
        return "Contacts du téléphone"
    return "Drive"


# ---------------------------------------------------------------- Mails, numéros

def mail_norm(m):
    m = (m or "").strip().strip("<>").strip().lower()
    if m.startswith("mailto:"):
        m = m[7:]
    return m if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", m) else ""


def tel_norm(t):
    t = (t or "").strip()
    if not t:
        return ""
    plus = t.startswith("+") or t.startswith("00")
    d = re.sub(r"\D", "", t)
    if d.startswith("0033"):
        d = "0" + d[4:]
    elif d.startswith("33") and len(d) == 11:
        d = "0" + d[2:]
    elif len(d) == 9 and not plus:
        d = "0" + d
    if len(d) == 10 and d.startswith("0"):
        return d
    if plus and len(d) >= 8:
        return "+" + d
    return d if len(d) >= 8 else ""


def tel_affiche(n):
    if len(n) == 10 and n.startswith("0"):
        return " ".join(n[i:i + 2] for i in range(0, 10, 2))
    return n


def est_mobile(n):
    return n.startswith("06") or n.startswith("07")


# ---------------------------------------------------------------- Dates

def date_parse(s):
    if isinstance(s, (int, float)) and s > 20000:   # date série Google Sheets
        return date(1899, 12, 30) + timedelta(days=int(s))
    s = str(s or "").strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
    if m:
        a, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", s)
        if not m:
            return None
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a < 100:
            a += 2000
    try:
        return date(a, mo, j)
    except ValueError:
        return None


def mois_depuis_nom(x):
    k = sans_accents(x).lower().strip(". ")
    for i, debut in enumerate(MOIS_CLES):
        if k.startswith(debut) or (len(k) >= 3 and debut.startswith(k)):
            return i + 1
    return None


def anniv_parse(s, label=""):
    """Rend une liste de (prénom, mois, jour, année ou None)."""
    res = []
    for morceau in re.split(r"\s*[·;]\s*", str(s or "")):
        morceau = morceau.strip()
        if not morceau:
            continue
        lab = label
        m = re.match(r"^([^\d:]+?)\s*:\s*(.+)$", morceau)
        if m:
            lab, morceau = m.group(1).strip(), m.group(2).strip()
        a = mo = j = None
        x = morceau
        if re.match(r"^--\d{2}-?\d{2}$", x):
            chiffres = re.sub(r"\D", "", x)
            mo, j = int(chiffres[:2]), int(chiffres[2:])
        elif re.match(r"^\d{4}-\d{1,2}-\d{1,2}", x):
            p = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", x)
            a, mo, j = int(p.group(1)), int(p.group(2)), int(p.group(3))
        elif re.match(r"^\d{8}$", x):
            a, mo, j = int(x[:4]), int(x[4:6]), int(x[6:])
        elif re.match(r"^\d{1,2}[/.]\d{1,2}([/.]\d{2,4})?$", x):
            p = re.split(r"[/.]", x)
            j, mo = int(p[0]), int(p[1])
            a = int(p[2]) if len(p) > 2 else None
            if a is not None and a < 100:
                a += 1900 if a > 30 else 2000
        else:
            p = re.match(r"^(\d{1,2})(?:er)?\s+([^\d\s]+)\.?(?:\s+(\d{4}))?$", x)
            if p:
                j, mo = int(p.group(1)), mois_depuis_nom(p.group(2))
                a = int(p.group(3)) if p.group(3) else None
        if a is not None and a < 1900:      # iCloud met 1604 quand l'année est inconnue
            a = None
        if mo and j and 1 <= mo <= 12 and 1 <= j <= 31:
            res.append((lab, mo, j, a))
    return res


def anniv_texte(j, mo):
    return ("1er" if j == 1 else str(j)) + " " + MOIS[mo - 1]


def prochain_anniv(mo, j, aujourdhui):
    for a in (aujourdhui.year, aujourdhui.year + 1):
        try:
            d = date(a, mo, j)
        except ValueError:          # 29 février
            d = date(a, 3, 1)
        if d >= aujourdhui:
            return d
    return None


def duree(jours):
    mois = jours // 30
    if mois < 1:
        return "%d jours" % jours
    if mois < 12:
        return "%d mois" % mois
    ans = mois // 12
    return "1 an" if ans == 1 else "%d ans" % ans


def de(nom):
    # « d'Émilie », « de Paul » : on regarde la première vraie lettre (espaces,
    # guillemets ou caractères invisibles devant le prénom ne comptent pas).
    nom = nom.strip().strip("﻿​ \"'« »").strip()
    lettre = next((c for c in sans_accents(nom).lower() if c.isalpha()), "")
    return ("d'" if lettre and lettre in "aeiouyh" else "de ") + nom


# ---------------------------------------------------------------- Fiches

def fiche_vide(source):
    return {"prenom": "", "nom": "", "type": "", "tels": [], "mails": [], "bien": "",
            "ville": "", "histoire": [], "dernier": None, "a_faire": [], "annivs": [],
            "sources": [], "source": source, "prio": SOURCES.index(source)
            if source in SOURCES else 4, "proche": False, "origine": None,
            "remplace": False, "remplace_type": False}


def depuis_personne(r):
    f = fiche_vide(source_norm(r.get("source", "")))
    f["prenom"] = str(r.get("prenom", "") or "").strip()
    f["nom"] = str(r.get("nom", "") or "").strip()
    if not f["nom"] and f["prenom"] and " et " not in f["prenom"] and " " in f["prenom"]:
        f["prenom"], f["nom"] = f["prenom"].split(" ", 1)
    f["type"] = type_norm(r.get("type", ""))
    f["tels"] = [t for t in (tel_norm(x) for x in liste(r.get("telephone"))) if t]
    f["mails"] = [m for m in (mail_norm(x) for x in liste(r.get("mail"), r"[\s;,/]+")) if m]
    f["bien"] = str(r.get("bien", "") or "").strip()
    f["ville"] = str(r.get("ville", "") or "").strip()
    f["histoire"] = liste(r.get("histoire"), r"\s*(?:·|\n)\s*")
    f["dernier"] = date_parse(r.get("dernier_contact"))
    f["a_faire"] = liste(r.get("a_faire"), r"\s*(?:·|\n)\s*")
    f["remplace"] = bool(r.get("remplacer_a_faire"))
    f["remplace_type"] = bool(r.get("remplacer_type"))
    premier = (prenoms(f["prenom"]) or [""])[0]
    f["annivs"] = anniv_parse(r.get("anniversaire"), premier)
    f["sources"] = [f["source"]]
    return f


def depuis_existant(valeurs):
    """valeurs : le tableau lu dans l'onglet Clients (en-tête compris)."""
    if not valeurs:
        return []
    entete = [cle_texte(str(h)) for h in valeurs[0]]
    index = {cle_texte(c): i for i, c in enumerate(COLONNES)}
    pos = {}
    for nom_col, i in index.items():
        if nom_col in entete:
            pos[i] = entete.index(nom_col)
    fiches = []
    for ligne in valeurs[1:]:
        def v(i):
            j = pos.get(i)
            return str(ligne[j]).strip() if j is not None and j < len(ligne) and ligne[j] is not None else ""
        if not any(v(i) for i in range(len(COLONNES))):
            continue
        f = fiche_vide("Mes clients")
        f["prenom"], f["nom"] = v(0), v(1)
        f["type"] = type_norm(v(2))
        f["tels"] = [t for t in (tel_norm(x) for x in liste(v(3))) if t]
        f["mails"] = [m for m in (mail_norm(x) for x in liste(v(4), r"[\s;,/]+")) if m]
        f["bien"], f["ville"] = v(5), v(6)
        f["histoire"] = liste(v(7), r"\s*(?:·|\n)\s*")
        j = pos.get(8)
        f["dernier"] = date_parse(ligne[j]) if j is not None and j < len(ligne) else None
        f["a_faire"] = [a for a in liste(v(9), r"\s*(?:·|\n)\s*") if not a.startswith(AUTO)]
        premier = (prenoms(f["prenom"]) or [""])[0]
        f["annivs"] = anniv_parse(v(10), premier)
        f["sources"] = [s for s in liste(v(11), r"\s*(?:·|,|\n)\s*") if s != "Mes clients"]
        f["origine"] = True
        fiches.append(f)
    return fiches


# ---------------------------------------------------------------- Contacts du téléphone

def decoder(brut):
    if brut[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return brut.decode("utf-16")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return brut.decode(enc)
        except UnicodeDecodeError:
            continue
    return brut.decode("utf-8", "replace")


def lire_contacts(chemin):
    with open(chemin, "rb") as fh:
        texte = decoder(fh.read())
    if "BEGIN:VCARD" in texte.upper():
        bruts = lire_vcard(texte)
    else:
        bruts = lire_csv(texte)
    fiches = []
    for c in bruts:
        f = fiche_vide("Contacts du téléphone")
        prenom, nom = c.get("prenom", "").strip(), c.get("nom", "").strip()
        complet = c.get("complet", "").strip()
        if not prenom and not nom and complet:
            p = complet.split(" ", 1)
            prenom, nom = (p[0], p[1]) if len(p) == 2 else ("", p[0])
        org = c.get("org", "").strip()
        if not prenom and not nom and org:
            nom = org
        f["prenom"], f["nom"] = prenom, nom
        f["tels"] = []
        for t in c.get("tels", []):
            n = tel_norm(t)
            if n and n not in f["tels"]:
                f["tels"].append(n)
        f["mails"] = []
        for m in c.get("mails", []):
            n = mail_norm(m)
            if n and n not in f["mails"]:
                f["mails"].append(n)
        if not (f["prenom"] or f["nom"] or f["tels"] or f["mails"]):
            continue
        infos = [x for x in (org if org and org != nom else "", c.get("notes", "").strip()) if x]
        if infos:
            f["histoire"] = ["Dans le téléphone : " + " – ".join(infos)]
        etiquettes = " ".join([c.get("labels", ""), c.get("notes", "")])
        f["proche"] = any(m in MOTS_PROCHE for m in mots(etiquettes))
        f["annivs"] = anniv_parse(c.get("anniv", ""), (prenoms(prenom) or [""])[0])
        f["ville"] = c.get("ville", "").strip()
        f["sources"] = ["Contacts du téléphone"]
        fiches.append(f)
    return fiches


def lire_csv(texte):
    premiere = texte.splitlines()[0] if texte.strip() else ""
    delim = ";" if premiere.count(";") > premiere.count(",") else ","
    lecteur = csv.reader(io.StringIO(texte), delimiter=delim)
    try:
        entete = [cle_texte(h) for h in next(lecteur)]
    except StopIteration:
        return []

    def colonnes(*noms):
        return [i for i, h in enumerate(entete) if h in noms]

    c_prenom = colonnes("first name", "given name", "prenom")
    c_nom = colonnes("last name", "family name", "nom", "nom de famille", "surname")
    c_complet = colonnes("name", "nom complet", "display name", "file as", "full name")
    c_anniv = colonnes("birthday", "anniversaire", "date de naissance", "date d anniversaire")
    c_notes = colonnes("notes", "note", "remarques", "commentaire")
    c_labels = colonnes("labels", "group membership", "groupes", "categories", "categorie")
    c_org = colonnes("organization name", "organization 1 name", "company", "societe",
                     "entreprise", "organisation")
    c_ville = [i for i, h in enumerate(entete) if "city" in h or h == "ville"]
    c_mails = [i for i, h in enumerate(entete)
               if ("mail" in h or "courriel" in h) and "label" not in h and "type" not in h]
    c_tels = [i for i, h in enumerate(entete)
              if any(x in h.split() for x in ("phone", "telephone", "mobile", "portable", "tel", "fax"))
              and "label" not in h and "type" not in h and "fax" not in h]

    def val(ligne, cols):
        for i in cols:
            if i < len(ligne) and ligne[i].strip():
                return ligne[i].strip()
        return ""

    sortie = []
    for ligne in lecteur:
        if not any(x.strip() for x in ligne):
            continue
        mails, tels = [], []
        for i in c_mails:
            if i < len(ligne):
                mails += [x for x in liste(ligne[i]) if "@" in x]
        for i in c_tels:
            if i < len(ligne):
                tels += [x for x in liste(ligne[i]) if len(re.sub(r"\D", "", x)) >= 8]
        sortie.append({
            "prenom": val(ligne, c_prenom), "nom": val(ligne, c_nom),
            "complet": val(ligne, c_complet), "anniv": val(ligne, c_anniv),
            "notes": val(ligne, c_notes),
            "labels": " ".join(l for l in liste(val(ligne, c_labels)) if not l.startswith("*")),
            "org": val(ligne, c_org), "ville": val(ligne, c_ville),
            "mails": mails, "tels": tels,
        })
    return sortie


def lire_vcard(texte):
    lignes = re.sub(r"\r?\n[ \t]", "", texte).splitlines()
    cartes, c = [], None
    for l in lignes:
        haut = l.upper()
        if haut.startswith("BEGIN:VCARD"):
            c = {"tels": [], "mails": []}
            continue
        if haut.startswith("END:VCARD"):
            if c is not None:
                cartes.append(c)
            c = None
            continue
        if c is None or ":" not in l:
            continue
        cle, val = l.split(":", 1)
        nom_cle = cle.split(";")[0].upper().split(".")[-1]
        if "QUOTED-PRINTABLE" in cle.upper():
            try:
                val = quopri.decodestring(val.encode("latin-1")).decode("utf-8", "replace")
            except Exception:
                pass
        val = val.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
        if nom_cle == "N":
            p = val.split(";")
            c["nom"] = p[0].strip()
            c["prenom"] = p[1].strip() if len(p) > 1 else ""
        elif nom_cle == "FN":
            c["complet"] = val
        elif nom_cle == "TEL":
            c["tels"].append(val)
        elif nom_cle == "EMAIL":
            c["mails"].append(val)
        elif nom_cle == "BDAY":
            c["anniv"] = val
        elif nom_cle == "NOTE":
            c["notes"] = val
        elif nom_cle == "ORG":
            c["org"] = " ".join(x for x in val.split(";") if x.strip())
        elif nom_cle == "CATEGORIES":
            c["labels"] = val
        elif nom_cle == "ADR":
            p = val.split(";")
            if len(p) > 3:
                c["ville"] = p[3].strip()
    return cartes


# ---------------------------------------------------------------- Fusion

class Groupes:
    def __init__(self, n):
        self.p = list(range(n))

    def trouve(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def unit(self, a, b):
        a, b = self.trouve(a), self.trouve(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def cles_nom(f):
    nomk = cle_texte(f["nom"])
    if not nomk:
        return []
    sortie = []
    for p in prenoms(f["prenom"]):
        pm = mots(p)
        if pm:
            sortie.append("n:%s|%s" % (nomk, pm[0]))
    return sortie


def regrouper(fiches):
    cles = OrderedDict()
    for i, f in enumerate(fiches):
        for m in f["mails"]:
            cles.setdefault("m:" + m, []).append(i)
        for t in f["tels"]:
            cles.setdefault("t:" + t, []).append(i)
        for k in cles_nom(f):
            cles.setdefault(k, []).append(i)
    ignorees = []
    g = Groupes(len(fiches))
    for k, idx in cles.items():
        if len(idx) < 2:
            continue
        if k[0] in "mt":
            noms = {cle_texte(fiches[i]["nom"]) for i in idx if cle_texte(fiches[i]["nom"])}
            if len(noms) > 2:       # numéro ou mail partagé (standard, agence) : on ne fusionne pas
                ignorees.append(k[2:])
                continue
        for i in idx[1:]:
            g.unit(idx[0], i)
    # Un nom sans prénom (« Mme Rossi » dans l'agenda) rejoint les fiches du même nom,
    # tant qu'elles ne désignent qu'une seule personne (un prénom au plus).
    def prenom_cle(f):
        return next((m[0] for m in (mots(p) for p in prenoms(f["prenom"])) if m), "")
    par_nom = OrderedDict()
    for i, f in enumerate(fiches):
        if cle_texte(f["nom"]):
            par_nom.setdefault(cle_texte(f["nom"]), []).append(i)
    for idx in par_nom.values():
        if len(idx) < 2 or all(prenom_cle(fiches[i]) for i in idx):
            continue
        if len({prenom_cle(fiches[i]) for i in idx} - {""}) <= 1:
            for i in idx[1:]:
                g.unit(idx[0], i)
    paquets = OrderedDict()
    for i in range(len(fiches)):
        paquets.setdefault(g.trouve(i), []).append(fiches[i])
    return list(paquets.values()), ignorees


def uniques(seq, cle=lambda x: x):
    vus, sortie = set(), []
    for x in seq:
        k = cle(x)
        if k and k not in vus:
            vus.add(k)
            sortie.append(x)
    return sortie


def fusionner(groupe, aujourdhui):
    g = sorted(groupe, key=lambda f: f["prio"])
    existant = next((f for f in g if f["origine"]), None)

    # Prénom et nom : la fiche « Mes clients » d'abord (corrections à la main), sinon la
    # meilleure source ; un couple (« Émilie et Paul ») l'emporte sur un seul prénom.
    if existant and (existant["prenom"] or existant["nom"]):
        prenom, nom = existant["prenom"], existant["nom"]
    else:
        avec_nom = [f for f in g if f["nom"]]
        if avec_nom:
            meilleure = min(avec_nom, key=lambda f: (f["prio"], -len(prenoms(f["prenom"]))))
            nom = meilleure["nom"]
            meme = [f for f in avec_nom if cle_texte(f["nom"]) == cle_texte(nom)]
            prenom = max(meme, key=lambda f: (len(prenoms(f["prenom"])), -f["prio"]))["prenom"]
        else:
            prenom = next((f["prenom"] for f in g if f["prenom"]), "")
            nom = ""

    types = {f["type"] for f in g if f["type"]}
    # « remplacer_type » : sa situation a changé (mandat signé, vente signée…). Son type,
    # son bien et sa ville l'emportent sur la ligne du fichier. Sinon, la ligne du
    # fichier gagne : le conseiller a pu la corriger à la main.
    changes = {f["type"] for f in g if f["remplace_type"] and f["type"]}
    if changes:
        type_final = min(changes, key=TYPES.index)
    elif existant and existant["type"]:
        type_final = existant["type"]
    elif types:
        type_final = min(types, key=TYPES.index)
    elif any(f["proche"] for f in g):
        type_final = "Proche"
    else:
        type_final = "À classer"
    # Un ancien client reste un ancien client quand il cherche à acheter : il est
    # propriétaire, donc un futur vendeur (le rappel est ajouté plus bas).
    if "Ancien client" in types and type_final in ("Acheteur", "Ancien contact"):
        type_final = "Ancien client"

    tels = uniques([t for f in g for t in f["tels"]])
    tels.sort(key=lambda t: 0 if est_mobile(t) else 1)
    mails = uniques([m for f in g for m in f["mails"]])
    ordre = [f for f in g if f["remplace_type"]] + g
    bien = next((f["bien"] for f in ordre if f["bien"]), "")
    ville = next((f["ville"] for f in ordre if f["ville"]), "")
    histoire = []
    for h in uniques([h for f in g for h in f["histoire"]], cle_texte):
        k = cle_texte(h)
        if any(k in cle_texte(x) for x in histoire):
            continue                    # déjà dit, en plus complet
        histoire = [x for x in histoire if cle_texte(x) not in k] + [h]
    dates = [f["dernier"] for f in g if f["dernier"]]
    dernier = max(dates) if dates else None
    annivs = uniques([a for f in g for a in f["annivs"]], lambda a: (a[1], a[2]))
    sources = uniques([s for f in g for s in f["sources"]])
    sources.sort(key=lambda s: SOURCES.index(s) if s in SOURCES else 4)
    # « remplacer_a_faire » : l'action d'avant est faite ou dépassée, on ne garde que la nouvelle.
    porteurs = [f for f in g if f["remplace"]] or g
    a_faire = uniques([a for f in porteurs for a in f["a_faire"]], cle_texte)

    # Rappels automatiques
    rappels = []
    plusieurs = len(prenoms(prenom)) > 1 or len(annivs) > 1
    for lab, mo, j, _a in annivs:
        prochain = prochain_anniv(mo, j, aujourdhui)
        if prochain is None:
            continue
        ecart = (prochain - aujourdhui).days
        if 0 <= ecart <= 14:
            quand = "aujourd'hui" if ecart == 0 else ("demain" if ecart == 1 else "dans %d jours" % ecart)
            qui = (de(lab) + " ") if (plusieurs and lab) else ""
            rappels.append("Anniversaire %sle %s (%s) : lui souhaiter" % (qui, anniv_texte(j, mo), quand))
    tous_types = types | {type_final}
    if "Ancien client" in tous_types and tous_types & {"Acheteur", "Ancien contact"}:
        a_faire.append("Propriétaire qui cherche à acheter : lui proposer une estimation de son bien")
    if not a_faire and dernier:
        ecart = (aujourdhui - dernier).days
        if "Futur vendeur" in tous_types and ecart > 90:
            a_faire.append("Reprendre contact : projet de vente, dernier échange il y a " + duree(ecart))
        elif "Apporteur" in tous_types and ecart > 60:
            a_faire.append("Prendre des nouvelles : dernier échange il y a " + duree(ecart))
        elif "Ancien client" in tous_types and ecart > 365:
            a_faire.append("Prendre des nouvelles : dernier échange il y a " + duree(ecart))
    a_faire = rappels + a_faire

    if len(annivs) == 1 and not plusieurs:
        anniv_txt = anniv_texte(annivs[0][2], annivs[0][1])
    else:
        anniv_txt = " · ".join(((lab + " : ") if lab else "") + anniv_texte(j, mo)
                               for lab, mo, j, _a in annivs)

    ligne = [prenom, nom, type_final, " / ".join(tel_affiche(t) for t in tels[:3]),
             " / ".join(mails[:3]), bien, ville, " · ".join(histoire),
             dernier.isoformat() if dernier else "", " · ".join(a_faire), anniv_txt,
             " · ".join(sources)]
    a_verifier = []
    if not tels and not mails and type_final not in ("À classer",):
        a_verifier.append("ni téléphone ni mail")
    if len(tels) > 2 and len(prenoms(prenom)) < 2:
        a_verifier.append("%d numéros différents" % len(tels))
    return ligne, type_final, a_verifier, existant


# ---------------------------------------------------------------- Mise en forme Google Sheets

def mise_en_forme(sid=0):
    n = len(COLONNES)
    gris = {"red": 0.93, "green": 0.93, "blue": 0.93}
    jaune = {"red": 1.0, "green": 0.95, "blue": 0.74}
    largeurs = [120, 120, 115, 125, 230, 230, 150, 420, 110, 380, 180, 210]
    req = [
        {"updateSheetProperties": {
            "properties": {"sheetId": sid, "title": "Clients",
                           "gridProperties": {"frozenRowCount": 1, "frozenColumnCount": 2}},
            "fields": "title,gridProperties.frozenRowCount,gridProperties.frozenColumnCount"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": n},
            "cell": {"userEnteredFormat": {"verticalAlignment": "TOP", "wrapStrategy": "WRAP"}},
            "fields": "userEnteredFormat.verticalAlignment,userEnteredFormat.wrapStrategy"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1,
                      "startColumnIndex": 0, "endColumnIndex": n},
            "cell": {"userEnteredFormat": {"textFormat": {"bold": True},
                                           "backgroundColorStyle": {"rgbColor": gris},
                                           "verticalAlignment": "MIDDLE"}},
            "fields": "userEnteredFormat.textFormat.bold,userEnteredFormat.backgroundColorStyle,userEnteredFormat.verticalAlignment"}},
        {"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": 8, "endColumnIndex": 9},
            "cell": {"userEnteredFormat": {"numberFormat": {"type": "DATE", "pattern": "dd/mm/yyyy"}}},
            "fields": "userEnteredFormat.numberFormat"}},
        {"setDataValidation": {
            "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": 2, "endColumnIndex": 3},
            "rule": {"condition": {"type": "ONE_OF_LIST",
                                   "values": [{"userEnteredValue": t} for t in TYPES]},
                     "strict": False, "showCustomUi": True}}},
        {"addConditionalFormatRule": {"index": 0, "rule": {
            "ranges": [{"sheetId": sid, "startRowIndex": 1, "startColumnIndex": 9, "endColumnIndex": 10}],
            "booleanRule": {"condition": {"type": "NOT_BLANK"},
                            "format": {"backgroundColorStyle": {"rgbColor": jaune}}}}}},
        {"setBasicFilter": {"filter": {"range": {"sheetId": sid, "startRowIndex": 0,
                                                 "startColumnIndex": 0, "endColumnIndex": n}}}},
    ]
    for i, w in enumerate(largeurs):
        req.append({"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
            "properties": {"pixelSize": w}, "fields": "pixelSize"}})
    req.append({"updateSpreadsheetProperties": {"properties": {"timeZone": "Europe/Paris"},
                                                "fields": "timeZone"}})
    req.append({"addSheet": {"properties": {"title": "Mises à jour"}}})
    return req


# ---------------------------------------------------------------- Programme

def main():
    ap = argparse.ArgumentParser(description="Fusionne les contacts du conseiller en un fichier clients.")
    ap.add_argument("personnes", nargs="?", help="JSON : la liste des fiches trouvées (Gmail, Agenda, fichiers)")
    ap.add_argument("--mise-en-forme", type=int, metavar="SHEET_ID",
                    help="affiche seulement les requêtes de mise en forme pour cet onglet")
    ap.add_argument("--contacts", action="append", default=[], help="export des contacts (.csv ou .vcf)")
    ap.add_argument("--existant", help="JSON : le tableau déjà dans l'onglet Clients (en-tête compris)")
    ap.add_argument("--exclure", action="append", default=[], help="mail ou téléphone du conseiller")
    ap.add_argument("--aujourdhui", help="AAAA-MM-JJ (par défaut : aujourd'hui)")
    ap.add_argument("--sources", default="", help="ce qui a été lu, pour l'onglet Mises à jour")
    ap.add_argument("--sortie", help="dossier de sortie")
    args = ap.parse_args()
    if args.mise_en_forme is not None:
        json.dump(mise_en_forme(args.mise_en_forme), sys.stdout, ensure_ascii=False)
        print()
        return
    if not args.personnes:
        ap.error("il manque personnes.json")

    aujourdhui = date_parse(args.aujourdhui) if args.aujourdhui else date.today()
    sortie = args.sortie or os.path.dirname(os.path.abspath(args.personnes))
    os.makedirs(sortie, exist_ok=True)

    with open(args.personnes, encoding="utf-8") as fh:
        personnes = json.load(fh)
    if isinstance(personnes, dict):
        personnes = personnes.get("personnes", [])
    fiches = [depuis_personne(r) for r in personnes if isinstance(r, dict)]
    for chemin in args.contacts:
        fiches.extend(lire_contacts(chemin))
    nb_existant = 0
    if args.existant:
        with open(args.existant, encoding="utf-8") as fh:
            valeurs = json.load(fh)
        if isinstance(valeurs, dict):
            valeurs = valeurs.get("values", [])
        anciennes = depuis_existant(valeurs)
        nb_existant = len(anciennes)
        fiches.extend(anciennes)

    exclus = {mail_norm(x) for x in args.exclure} | {tel_norm(x) for x in args.exclure}
    exclus.discard("")
    fiches = [f for f in fiches
              if not (set(f["mails"]) & exclus or set(f["tels"]) & exclus)
              and (f["prenom"] or f["nom"] or f["tels"] or f["mails"])]

    groupes, ignorees = regrouper(fiches)
    lignes, a_verifier, fusions = [], [], []
    ajoutees = modifiees = 0
    # Ce qui a changé depuis la dernière fois (mise à jour seulement).
    nouveaux, types_changes, actions_nouvelles, actions_faites = [], [], [], []
    for groupe in groupes:
        ligne, type_final, verif, existant = fusionner(groupe, aujourdhui)
        lignes.append((ligne, type_final))
        nom_affiche = (ligne[0] + " " + ligne[1]).strip()
        if verif:
            a_verifier.append("%s : %s" % (nom_affiche, ", ".join(verif)))
        srcs = uniques([f["source"] for f in groupe])
        if len(groupe) > 1 and len(srcs) > 1:
            fusions.append("%s : %s" % (nom_affiche, " + ".join(srcs)))
        if existant is None:
            ajoutees += 1
            if nb_existant:
                nouveaux.append("%s (%s)%s" % (nom_affiche, type_final,
                                               " : " + ligne[9] if ligne[9] else ""))
        else:
            avant, type_avant, _v, _e = fusionner([existant], aujourdhui)
            if avant != ligne:
                modifiees += 1
            if type_avant != type_final:
                types_changes.append("%s : %s → %s" % (nom_affiche, type_avant, type_final))
            a_avant = liste(avant[9], r"\s*·\s*")
            a_apres = liste(ligne[9], r"\s*·\s*")
            cles_avant = {cle_texte(a) for a in a_avant}
            cles_apres = {cle_texte(a) for a in a_apres}
            actions_nouvelles += ["%s : %s" % (nom_affiche, a) for a in a_apres
                                  if cle_texte(a) not in cles_avant]
            actions_faites += ["%s : %s" % (nom_affiche, a) for a in a_avant
                               if cle_texte(a) not in cles_apres]

    lignes.sort(key=lambda x: (TYPES.index(x[1]) if x[1] in TYPES else len(TYPES),
                               -(date_parse(x[0][8]) or date(1900, 1, 1)).toordinal(),
                               cle_texte(x[0][1]), cle_texte(x[0][0])))
    lignes = [l for l, _t in lignes]
    tableau = [COLONNES] + lignes

    with open(os.path.join(sortie, "clients.csv"), "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(tableau)
    with open(os.path.join(sortie, "clients.json"), "w", encoding="utf-8") as fh:
        json.dump(tableau, fh, ensure_ascii=False)
    with open(os.path.join(sortie, "mise_en_forme.json"), "w", encoding="utf-8") as fh:
        json.dump(mise_en_forme(0), fh, ensure_ascii=False, indent=1)

    par_type = OrderedDict((t, 0) for t in TYPES)
    for l in lignes:
        par_type[l[2]] = par_type.get(l[2], 0) + 1
    actions = [{"nom": (l[0] + " " + l[1]).strip(), "type": l[2], "a_faire": l[9],
                "dernier_contact": l[8]} for l in lignes if l[9]]
    resume = OrderedDict([
        ("personnes", len(lignes)),
        ("par_type", OrderedDict((t, n) for t, n in par_type.items() if n)),
        ("fiches_lues", len(fiches)),
        ("deja_dans_le_fichier", nb_existant),
        ("ajoutees", ajoutees),
        ("modifiees", modifiees),
        ("depuis_la_derniere_fois", OrderedDict([
            ("nouveaux", nouveaux[:40]),
            ("types_changes", types_changes[:40]),
            ("actions_nouvelles", actions_nouvelles[:40]),
            ("actions_faites_ou_retirees", actions_faites[:40])])),
        ("fusions", fusions[:40]),
        ("a_faire", actions),
        ("a_verifier", a_verifier[:40]),
        ("numeros_ou_mails_partages_non_fusionnes", ignorees[:20]),
        ("journal", [aujourdhui.isoformat(), args.sources, len(lignes), ajoutees, modifiees]),
        ("fichiers", OrderedDict([
            ("csv", os.path.join(sortie, "clients.csv")),
            ("json", os.path.join(sortie, "clients.json")),
            ("mise_en_forme", os.path.join(sortie, "mise_en_forme.json"))])),
    ])
    json.dump(resume, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
