---
name: fichier-clients
description: Construit puis tient à jour « Mes clients », le fichier de tous les contacts du conseiller immobilier (Gmail, Agenda, fichiers, téléphone), avec ce qu'il faut faire pour chacun.
---

# Fichier clients

Utilise ce skill quand le conseiller veut son fichier clients : « fais mon fichier clients », « construis le fichier de tous mes contacts », « mets à jour mon fichier clients », « qui je dois relancer ? ». Il marche aussi dans une tâche planifiée (mise à jour chaque matin, étape 6) : là, personne ne répond, ne pose aucune question.

Le but : **un seul Google Sheet « Mes clients »**, avec toutes les personnes de son activité (vendeurs, acheteurs, futurs vendeurs, anciens clients, apporteurs, partenaires, proches). Pour chacune : son histoire et la prochaine chose à faire. Les données existent déjà, éparpillées dans ses outils : tu les rassembles, tu ne demandes rien au conseiller.

## 0. Création ou mise à jour ?

Cherche dans Google Drive un Google Sheet nommé « Mes clients ».
- **Il n'existe pas : création.** Tu lis tout l'historique.
- **Il existe : mise à jour.** Lis l'onglet « Mises à jour » : la dernière date est D. Lis l'onglet « Clients » en entier (A1:L) et enregistre le tableau tel quel, en-tête compris, dans `existant.json`. Ensuite, ne lis dans Gmail et l'Agenda que ce qui est arrivé depuis la veille de D : ce jour de plus évite de rater un mail, et le script enlève les doublons. Suis aussi les règles « En mise à jour » de l'étape 2.

Repère l'adresse mail et le téléphone du conseiller (sa signature dans ses mails envoyés) : il ne doit pas être dans son propre fichier. Si un skill `mon-profil` existe, lis-le d'abord : il donne ses coordonnées, sa signature et son style, à suivre dans les brouillons de relance.

## 1. Rassembler

Tu ne fais que lire : aucun mail, aucun événement, aucune modification ailleurs que dans « Mes clients ». Seuls brouillons permis : les messages de relance, s'il les demande (étape 5).

Pour chaque personne trouvée, écris une **fiche** (format à l'étape 3) avec la source. Une même personne peut avoir plusieurs fiches, une par source ou par rôle : le script les fusionne (même mail, même numéro, ou même prénom et même nom).

**a. Ses fichiers de suivi (Drive).** Les tableurs où il suit ses biens et ses acheteurs (dans la démo : « Mon fichier immobilier », onglets Biens, Acheteurs, Visites). Lis-les en entier, même en mise à jour. Source « Fichier immobilier ».
- Biens : chaque vendeur. « Vendeur » si le bien est en vente ou sous compromis, « Ancien client » s'il est vendu.
- Acheteurs : « Acheteur », avec ce qu'il cherche et son budget.
- Visites : chaque visiteur, avec le bien et la date de visite dans l'histoire, et la date de visite en dernier contact.

**b. Gmail.** Création : les 5 dernières années, une année à la fois, de la plus récente à la plus ancienne. Mise à jour : depuis la veille de D.
1. Les personnes à qui il a écrit : `in:sent after:AAAA/MM/JJ before:AAAA/MM/JJ`, vue « métadonnées », 50 par page, toutes les pages. Ce sont ses vrais contacts.
2. Les messages reçus de personnes, pas de robots : `-in:sent -category:promotions -category:social`. Laisse de côté les newsletters, factures, banques, administrations, plateformes et adresses « no-reply ».
3. Les demandes des portails : `from:(leboncoin.fr OR seloger.com OR bienici.com OR logic-immo.com OR pap.fr OR iadfrance.fr)`. Ouvre chaque fil : la personne (nom, mail, téléphone) et le bien sont dans le texte.
4. Les ventes signées : `(acte OR compromis OR notaire)`. Ouvre les fils : qui a vendu ou acheté quoi, quand, à quel prix.

Ouvre un fil en entier seulement quand l'objet et l'aperçu ne suffisent pas à savoir qui est la personne, son bien, son téléphone (souvent dans la signature) ou ce qui s'est dit en dernier. Sur une très grosse boîte, si tu ne peux pas tout lire, arrête-toi à une année complète et dis-le (l'onglet « Mises à jour » garde la période lue ; « continue » reprend les années plus anciennes).

**c. Google Agenda.** La même période, plus les 2 semaines à venir (visites, estimations et signatures prévues). Cherche les événements « Estimation », « Visite », « Signature », « Compromis », « Acte », « Rendez-vous ». Le titre donne la personne, le lieu donne l'adresse du bien, la description donne souvent le téléphone. Source « Agenda ».

**d. Les contacts du téléphone.** Un export joint à la conversation, ou un fichier .csv ou .vcf dans Drive dont le nom contient « contacts ». Copie son contenu tel quel dans un fichier, et donne-le au script avec `--contacts`. Ne recopie jamais les contacts un par un dans les fiches, même pour leur donner un type : le script les lit, les fusionne, récupère les anniversaires et reconnaît seul les proches (famille, amis, voisins). S'il n'y en a pas, dis comment l'ajouter (étape 5). En mise à jour, prends l'export seulement s'il a été modifié depuis D : sinon, les contacts que le conseiller a enlevés du fichier reviendraient.

**e. Ce que tu ne peux pas lire :** SMS, WhatsApp et l'espace iad, sauf si le conseiller colle un export. Dis-le en une ligne.

## 2. Classer et dire quoi faire

**Le type**, avec exactement ces mots :

| Type | Quand |
|---|---|
| Vendeur | mandat en cours (en vente ou sous compromis) |
| Acheteur | recherche en cours : dans son fichier acheteurs, ou échange ou visite depuis moins de 3 mois |
| Futur vendeur | estimation faite sans mandat, ou a dit qu'il vendra plus tard (note quand) |
| Ancien client | vente signée avec lui, comme vendeur ou comme acheteur |
| Apporteur | lui a déjà recommandé quelqu'un (gardien, artisan, commerçant, ancien client…) |
| Partenaire | notaire, courtier, diagnostiqueur, photographe, artisan, collègue |
| Ancien contact | demande ou visite sans suite depuis plus de 3 mois |
| Proche | famille, amis, voisins |
| À classer | contact du téléphone sans autre information (le script le met seul) |

Une personne qui a plusieurs rôles (un ancien client qui recommande quelqu'un) : une fiche par rôle. Le script garde le type le plus utile et réunit les histoires.

**Un couple = une seule fiche**, avec les deux prénoms dans « prenom » (« Émilie et Paul ») dès qu'un message, un acte ou un fichier les nomme ensemble.

**L'histoire** : des faits courts et datés, sans avis. Par exemple « A acheté la maison du 17 chemin du Charrel le 18/03/2021 (365 000 €) » ou « A recommandé Laure Vasseur en juin 2025 ». Rien de sensible : ni santé, ni conflit familial, ni religion.

**Le dernier contact** : la date du dernier vrai échange (mail envoyé ou reçu, rendez-vous, visite).

**À faire** : une action courte, seulement quand il y a une vraie raison, avec cette raison. Par exemple :
- un message sans réponse : « Lui répondre : [sujet] (écrit le jj/mm) » ;
- un acheteur sans nouvelles après une visite : « Relancer après la visite du jj/mm » ;
- une estimation sans suite : « Lui envoyer l'avis de valeur » ou « Relancer l'estimation du jj/mm » ;
- un futur vendeur dont la date annoncée est passée : « Relancer : voulait vendre à [date] (en retard) » ;
- un apporteur dont la recommandation a donné un mandat : « Le remercier : [personne] est devenue le mandat [bien] ».

**Croise les sources avant d'écrire** : c'est là que sont les mandats. Un ancien client qui visite un bien va sans doute vendre le sien. La recommandation d'un apporteur est peut-être devenue un mandat. Une estimation de l'agenda est restée sans réponse. Une personne recommandée n'a jamais été rappelée. Le script ajoute seul les rappels d'anniversaire (dans les 14 jours), « Propriétaire qui cherche à acheter » et « Prendre des nouvelles » (apporteur muet depuis 2 mois, ancien client depuis 1 an, futur vendeur depuis 3 mois).

**En mise à jour**, `existant.json` est le point de départ. Une personne sans nouveauté garde sa ligne telle quelle : ne lui écris pas de fiche.
- **Les nouveautés** : une fiche pour chaque personne nouvelle, ou qui a du nouveau depuis D. Dans son histoire, seulement les faits que sa ligne ne dit pas encore.
- **Les actions faites** : pour chaque ligne qui a un « À faire », regarde si c'est fait ou dépassé (il lui a écrit depuis, le rendez-vous a eu lieu, la personne a répondu). Si oui, écris sa fiche avec `"remplacer_a_faire": true` et la nouvelle action, ou rien. Par exemple, la visite de Nicolas Faure du 09/12 a eu lieu : « Relancer après la visite du 09/12 ».
- **Les changements de situation** : quand le type change pour une raison datée, écris la fiche avec le nouveau type, le bien s'il change, et `"remplacer_type": true`. Mandat signé : « Vendeur ». Vente signée : « Ancien client ». Estimation faite : « Futur vendeur ». Acheteur sans nouvelles depuis 3 mois et absent de son fichier acheteurs : « Ancien contact ». Sans ce champ, le type du fichier reste : le conseiller a pu le corriger à la main.
- Ne remets jamais une personne que le conseiller a enlevée du fichier, sauf si elle a vraiment du nouveau.

## 3. Le script

Écris toutes les fiches dans `personnes.json`, une liste :

```json
[
  {"prenom": "Émilie et Paul", "nom": "Mercier", "type": "Ancien client",
   "telephone": "06 39 98 81 07", "mail": "emilie.mercier@exemple.fr",
   "bien": "Maison 4 pièces 102 m², 17 chemin du Charrel", "ville": "13400 Aubagne",
   "histoire": "A acheté la maison du 17 chemin du Charrel le 18/03/2021 (365 000 €)",
   "dernier_contact": "2025-06-10", "a_faire": "", "anniversaire": "",
   "source": "Gmail"}
]
```

- Les dates s'écrivent AAAA-MM-JJ. Un champ inconnu reste vide.
- La source est « Fichier immobilier », « Gmail », « Agenda » ou « Drive ».
- Plusieurs faits ou actions se séparent par « · ».
- En mise à jour seulement, si besoin : `"remplacer_a_faire": true` et `"remplacer_type": true` (étape 2).

Puis lance le script `scripts/fichier.py` de ce skill :

```
python3 scripts/fichier.py personnes.json --contacts <export des contacts> --existant existant.json --exclure <mail du conseiller> --exclure "<téléphone du conseiller>" --sources "<ce que tu as lu, avec la période>" --sortie <dossier>
```

`--contacts` et `--existant` seulement s'ils existent. Le script écrit `clients.csv` et `clients.json`, puis affiche un résumé : le nombre de personnes par type, les fusions, les actions, les fiches à vérifier, et la ligne à ajouter dans l'onglet « Mises à jour » (`journal`). En mise à jour, `depuis_la_derniere_fois` liste les nouvelles personnes, les types qui ont changé, les nouvelles actions et celles qui sont faites.

## 4. Écrire dans Google Sheets

**Création**
1. Crée le fichier avec l'outil de création de fichier Google Drive : titre « Mes clients », contenu texte = tout le contenu de `clients.csv`, type de contenu `text/csv`. Range-le dans le dossier de « Mon fichier immobilier » s'il existe, sinon à la racine. Drive le convertit en Google Sheet.
2. Lis l'identifiant (`sheetId`) de son premier onglet avec l'outil qui donne les propriétés du classeur. Ce n'est presque jamais 0.
3. Lance `python3 scripts/fichier.py --mise-en-forme <sheetId>` et envoie les requêtes affichées, telles quelles, en un seul appel de mise à jour du classeur. Elles renomment l'onglet « Clients », figent l'en-tête, ajoutent le filtre et la liste des types, mettent les dates en jj/mm/aaaa, surlignent la colonne « À faire » et créent l'onglet « Mises à jour ».
4. Écris dans `'Mises à jour'!A1` l'en-tête `Date | Sources lues | Personnes | Ajoutées | Modifiées`, puis la ligne `journal` du résumé.

**Mise à jour**
1. Écris tout `clients.json` dans `Clients!A1`. S'il a moins de lignes qu'avant, vide les lignes en trop en dessous.
2. Ajoute la ligne `journal` à la fin de l'onglet « Mises à jour ».

Ne supprime jamais le fichier, ni une ligne à la main, et ne touche à aucun autre fichier.

## 5. Ta réponse

Courte, au tutoiement, lisible d'un coup d'œil.

**En création :**
- « Ton fichier clients est prêt : N personnes », avec le lien.
- Une ligne par type (par exemple « 5 vendeurs · 10 acheteurs · 4 futurs vendeurs… »), et combien de doublons tu as fusionnés.
- **À FAIRE EN PREMIER** : les 5 actions qui rapportent le plus, une ligne chacune avec la raison. Commence par les mandats possibles (futur vendeur à relancer, ancien client qui cherche à acheter, personne recommandée jamais rappelée), puis les apporteurs à remercier, les messages sans réponse, les anniversaires de la semaine.
- Ce que tu n'as pas lu, en une ligne. Sans export des contacts, ajoute comment en faire un : iPhone, sur icloud.com → Contacts → exporter en vCard ; Android, sur contacts.google.com → Exporter. Il suffit ensuite de glisser le fichier dans la conversation.
- « Vérifie la colonne Type : c'est là que je peux me tromper. »
- Propose en une ligne de le tenir à jour tout seul chaque matin, avec le récap par mail (étape 6).

**Les messages de relance**, seulement s'il les demande (« prépare les messages », « relance-les ») : un brouillon Gmail pour chacune des premières actions, jamais envoyé. Court (3 à 5 phrases), à son nom, avec le vrai motif tiré de l'histoire (« on s'était parlé en juin 2025 de la vente de votre T3… »), une question simple et une proposition d'appel. Le tu ou le vous de leurs derniers échanges, le vous sinon. Personne sans mail : écris à celui qui peut donner son contact (pour M. Ricci, à Fabien Rey). Dis en une ligne que les brouillons sont prêts à relire.

**En mise à jour :**
- « Ton fichier clients est à jour : N personnes, dont X nouvelles », avec le lien.
- **NOUVEAU** : les nouvelles personnes et les changements de situation (mandat signé, vente), une ligne chacun.
- **À FAIRE AUJOURD'HUI** : les 5 actions qui rapportent le plus, dans le même ordre qu'en création, chacune avec la raison et le téléphone.
- **ANNIVERSAIRES** de la semaine, s'il y en a.
- Combien d'actions sont faites depuis la dernière fois, en une ligne.
- Rien de neuf : dis-le en une ligne, avec quand même les 3 actions à faire en premier.

Dans une tâche planifiée qui le demande, envoie ce récap par mail à la propre adresse du conseiller (celle du compte Gmail), jamais à quelqu'un d'autre. Objet : « 📇 Mes clients – [jour et date] ». Titres en MAJUSCULES et en gras, phrases courtes, tutoiement.

## 6. La mise à jour automatique

Quand le conseiller accepte, crée une tâche planifiée si tu en as l'outil. Sinon, donne-lui ce texte à coller dans Claude, Tâches planifiées, Nouvelle tâche.
- Nom : « Mise à jour du fichier clients ». Quand : en semaine, à 7 h.
- Instructions : « Mets à jour mon fichier « Mes clients » avec le skill fichier-clients. Personne ne te répondra : ne pose aucune question, fais au mieux. Puis envoie-moi le récap par mail, à ma propre adresse. »

## Règles

- Lecture seule partout, sauf le fichier « Mes clients », les brouillons de relance qu'il demande et le récap envoyé à sa propre adresse quand une tâche planifiée le demande. Tu n'envoies rien à personne.
- Tu n'inventes rien : ce que tu ne sais pas reste vide.
- Le fichier reste dans le Drive du conseiller : ne le partage pas.
- Pas de donnée sensible (santé, conflits, religion, opinions).
