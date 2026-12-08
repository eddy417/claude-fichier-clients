# Installation du Fichier clients

Ce fichier s'adresse à Claude. L'utilisateur t'a demandé d'installer le Fichier clients depuis ce dépôt. Suis les étapes dans l'ordre.

L'utilisateur est un conseiller immobilier, souvent débutant avec l'informatique. Parle-lui en français, avec des phrases courtes et sans jargon. Pose **une seule question à la fois** et attends sa réponse avant de passer à la suite.

À la fin, il aura le skill `fichier-clients` dans son Claude, et un Google Sheet « Mes clients » : toutes les personnes de son activité (vendeurs, acheteurs, anciens clients, apporteurs, proches), leur histoire et ce qu'il faut faire pour chacune. Claude le construit à partir de ses mails, de son agenda, de ses fichiers et des contacts de son téléphone.

Fichier à télécharger : https://github.com/eddy417/claude-fichier-clients/raw/main/fichier-clients.zip

---

## Étape 1 : vérifier les connexions

Dis-lui en une phrase ce qui va se passer : « J'installe votre fichier clients, puis je le construis à partir de vos mails, de votre agenda et de vos contacts. L'installation prend 5 minutes, la construction 10 à 20 minutes. »

Vérifie que tu as accès à **Gmail**, **Google Agenda** et **Google Drive**. S'il en manque un, explique comment le brancher : dans l'app Claude, **Paramètres → Connecteurs**, puis **Connecter**, avec son compte Google professionnel. Attends qu'il te dise que c'est fait, puis vérifie de nouveau.

Si un skill `fichier-clients` existe déjà dans ses skills, dis-le-lui et passe directement à l'étape 4.

## Étape 2 : préparer le skill

1. Télécharge l'archive (adresse plus haut) et ouvre-la. Elle contient le dossier `fichier-clients/` avec `SKILL.md` et `scripts/fichier.py`.
2. Ne modifie rien : le script range et fusionne les contacts toujours de la même façon, c'est ce qui rend le fichier fiable.
3. Si tu ne peux pas télécharger l'archive, dis-lui de cliquer sur le lien ci-dessus dans Chrome : le fichier se télécharge, et il l'importera lui-même (étape 3).

## Étape 3 : l'enregistrer

1. Présente-lui le skill et explique comment l'enregistrer :
   - s'il voit un bouton **« Enregistrer le skill »** ou **« Copier dans vos skills »**, il clique dessus ;
   - sinon, il télécharge le fichier `fichier-clients.zip`, puis va dans **Paramètres → Capacités → Skills** (ou **Personnaliser → Skills**), clique sur **+**, puis sur **Importer un skill**, et choisit le fichier.
2. Attends qu'il te confirme que c'est fait.

## Étape 4 : les contacts du téléphone (facultatif)

Demande-lui : « Voulez-vous que j'ajoute les contacts de votre téléphone ? C'est là que sont vos proches, vos anciens clients et leurs anniversaires. »

- **Oui, avec un iPhone :** sur un ordinateur, aller sur **icloud.com**, ouvrir **Contacts**, tout sélectionner, puis **Exporter la vCard**.
- **Oui, avec un Android :** aller sur **contacts.google.com**, puis **Exporter** (format CSV Google).
- Ensuite, il glisse le fichier dans cette conversation.
- **Non :** on continue sans, il pourra l'ajouter plus tard.

## Étape 5 : construire le fichier

Lance le skill `fichier-clients` en création, avec ce qu'il t'a donné. Préviens-le avant : « Je lis vos mails des dernières années. Ça prend 10 à 20 minutes : vous pouvez faire autre chose, je vous dis quand c'est prêt. »

Quand c'est fini, suis l'étape 5 du skill pour ta réponse : qui relancer en premier, et pourquoi. Propose de préparer en brouillon le message de relance pour les 3 premiers.

## Étape 6 : le tenir à jour chaque matin

Propose la mise à jour automatique (étape 6 du skill) : chaque matin en semaine, à 7 h, Claude ajoute les nouvelles personnes, retire ce qui est fait et lui envoie un récap par mail, à sa propre adresse. Crée la tâche planifiée seulement s'il dit oui.

## Étape 7 : conclure

Termine par un message court :
- son fichier « Mes clients » est dans son Drive, avec son lien ;
- pour le mettre à jour à la main : « Mets à jour mon fichier clients » ;
- pour savoir qui appeler : « Qui je dois relancer cette semaine ? ».

## Règles

- Tu ne fais que lire ses mails, son agenda et ses fichiers. Tu n'envoies aucun mail : les relances restent en brouillon.
- Le fichier reste dans son Drive. Tu ne le partages pas.
- Si une étape échoue (connecteur, téléchargement, enregistrement), explique simplement ce qui bloque et ce qu'il doit faire.
