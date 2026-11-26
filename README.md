# Custom Auth — Odoo 19 Community

Personnalisation de l'authentification par entreprise, sans dépendance à Website.
Le formulaire natif est conservé dans une interface à deux colonnes : formulaire
à gauche, photographie et slogan à droite. Sur mobile, le formulaire occupe toute
la largeur et le panneau photographique est masqué.

La hauteur suit l'écran via `100svh` : la carte n'impose pas une hauteur fixe.
L'inscription utilise des espacements plus compacts et deux paliers de hauteur
(850 et 700 px) réduisent progressivement les marges et la taille du logo.
Avec les textes par défaut, les formulaires tiennent sans défilement sur les
formats courants vérifiés dans [VALIDATION.md](VALIDATION.md). Sur un très petit
écran, avec le clavier ouvert, du zoom, des textes longs ou des erreurs,
le contenu peut défiler naturellement : aucun champ ni bouton n'est masqué.

## Installation

Copier le dossier `custom_auth_19` dans un répertoire de l'`addons_path`. Dans ce
template, le montage `./addons:/mnt/extra-addons` est déjà configuré.

```bash
# Remplacer NOM_BASE par la base cible. Ces commandes ne créent aucun utilisateur.
docker compose exec -T web odoo -d NOM_BASE -i custom_auth_19 --stop-after-init --no-http --dev=none
docker compose restart web
```

Il est également possible de redémarrer Odoo, d'actualiser la liste des applications
en mode développeur, puis d'installer **Custom Auth** depuis Applications.

Dépendances : `web`, `base_setup`, `auth_signup`, `auth_totp` (modules Community).
Le module ne dépend pas de `website`, ne configure pas l'inscription publique et
n'active pas la double authentification des utilisateurs.

## Configuration

Ouvrir **Paramètres → Paramètres généraux → Personnalisation de la connexion**
avec un administrateur disposant des droits **Administration / Paramètres**
(`base.group_system`). Sélectionner d'abord l'entreprise dans le sélecteur
multi-sociétés d'Odoo. Chaque société possède ses propres réglages.

| Réglage | Comportement si vide |
| --- | --- |
| Activer la personnalisation | Activée à l'installation ; désactivable par société |
| Logo de connexion | Logo natif de la société, sans modifier celui des documents |
| Image d'arrière-plan | Photographie de gardiennage fournie avec le module |
| Couleur principale | Vert profond `#153D37` |
| Couleur secondaire | Vert sauge `#DCE7D9` |
| Titre de bienvenue | « Heureux de vous retrouver. » en français |
| Message de bienvenue | « Connectez-vous pour accéder à votre espace de travail. » |
| Slogan | « Votre activité. / En toute sérénité. » |
| Pied de page | Année courante et nom de la société |
| Libellé du support | « Besoin d'aide ? » lorsqu'un contact est renseigné |
| E-mail et téléphone du support | Aucun contact publié si non renseigné |
| Identifiant de connexion | Identifiant numérique de la société, uniquement pour son apparence |
| Domaines de connexion | Aucun domaine réservé ; utiliser le lien de connexion calculé |

Les valeurs textuelles sont du texte simple : HTML et scripts ne sont jamais
interprétés. Le titre, le message, le slogan, le pied de page et le libellé du
support sont traduisibles. Les titres des écrans d'inscription, de réinitialisation
et de vérification restent adaptés à l'action en cours.

Formats d'image : PNG, JPEG, WebP ou GIF. Privilégier un WebP de 1600–2400 px avec
le sujet vers le centre droit ; garder le haut lisible pour le slogan. Les images
téléversées sont redimensionnées par les champs Image d'Odoo. Les couleurs utilisent
la notation `#RRGGBB`. La couleur du texte des boutons est choisie automatiquement
pour offrir le meilleur contraste noir/blanc, et les liens sont assombris si nécessaire.

## Identification avant authentification

Le résolveur commun applique cet ordre, dans la base **déjà résolue par Odoo** :

1. Correspondance exacte entre le nom d'hôte HTTP et un domaine configuré.
2. Paramètre public `auth_company` du lien de connexion (identifiant configuré ou ID).
3. Dernière société de branding mémorisée dans la session, uniquement pour le même
   nom d'hôte et la même base. Cela conserve l'apparence pendant le POST de connexion,
   l'inscription, la réinitialisation et la double authentification.
4. Société principale stable de la base (`base.main_company`).

Un identifiant inconnu revient à la société principale ; il ne réutilise pas le
branding d'une société précédemment choisie. Une société inactive est ignorée.
Sur un domaine explicitement affecté, celui-ci reste prioritaire : un paramètre
de requête ne peut pas imposer le branding d'une autre société.

Exemple de lien partagé :

```text
https://erp.example.com/web/login?db=NOM_BASE&auth_company=ma-societe
```

Les domaines sont uniques entre sociétés, normalisés en minuscules/IDNA et comparés
sans port. Les URL, chemins et jokers sont refusés. Le module lit le nom d'hôte
traité par Odoo/Werkzeug, sans interpréter lui-même `X-Forwarded-Host`. Avec un proxy,
configurer correctement le `proxy_mode` natif et le routage des noms d'hôtes.

**L'apparence ne sélectionne jamais une base, n'attribue aucun groupe, ne modifie
pas `allowed_company_ids` et n'accorde aucun accès à l'entreprise affichée.**
Les accès multi-sociétés restent entièrement gérés par Odoo. L'identifiant public
de branding n'est pas un secret ni un mécanisme d'isolation des locataires.

### Utilisation dans un SaaS

Le module convient à une base multi-sociétés ou à plusieurs bases. Pour plusieurs
bases, la sélection de base et l'isolation restent à configurer via le routage et
le `dbfilter` natifs ; chaque base possède ses sociétés et son branding. Le paramètre
`auth_company` est évalué **après** cette sélection. Pour un lien d'e-mail de
réinitialisation ouvert dans une nouvelle session, un domaine affecté est le moyen
fiable de retrouver la société ; sans domaine ni identifiant, le repli est la
société principale. Le module ne réécrit pas les e-mails natifs ni leurs jetons.

## Architecture et sécurité

- `models/res_company.py` centralise les champs, la validation, la résolution et
  la projection explicite des seules valeurs publiques utiles au rendu.
- `models/res_config_settings.py` expose des champs liés à `company_id`, sans
  paramètres globaux susceptibles de mélanger les sociétés.
- `models/branding_domain.py` porte les domaines et leur contrainte d'unicité SQL.
- `views/auth_templates.xml` hérite de `web.login_layout` par XPath. Le contenu
  du formulaire natif (`t-out="0"`) reste intact et une branche native est conservée
  lorsque la personnalisation est désactivée.
- `controllers/branding.py` sert uniquement le logo et le fond de la société
  résolue. Aucune route d'authentification n'est remplacée. Pas d'accès générique
  aux champs d'une société, pas de SVG actif, en-tête `nosniff`, cache privé.
- Les réglages portent `groups="base.group_system"` au niveau des champs, et pas
  seulement de la vue. Les domaines disposent d'ACL réservées à ce groupe.
- Les méthodes internes commencent par `_` : elles ne sont pas exposables en RPC.
- Les CSRF, captcha éventuels, mots de passe, jetons de réinitialisation, clés
  d'accès, fournisseurs OAuth déjà installés, 2FA et redirections restent natifs.
- Le `sudo()` du rendu est limité à la lecture des paramètres publics de branding.
  Il n'est jamais appliqué à l'authentification ou aux droits de l'utilisateur.
- Tous les styles sont sous `body.o_custom_auth_19`. Aucun style n'est appliqué au
  back-office, au gestionnaire de bases ou aux pages dont le branding est désactivé.
- Pas de police, image distante ou bibliothèque JavaScript externe. Les champs,
  labels natifs, parcours clavier et indicateurs de focus sont conservés ; la
  préférence de réduction des animations est respectée.

Le module ne crée aucun compte, aucun mot de passe ni clé API. Il ne modifie aucun
paramètre de sécurité ou fichier source d'Odoo.

## Tests Docker

Exécuter les tests sur une **base jetable dédiée**, pas sur la base métier :

```bash
docker compose exec -T web odoo \
  -d custom_auth_validation -i custom_auth_19 \
  --without-demo=True --test-enable --test-tags /custom_auth_19 \
  --stop-after-init --dev=none --http-port=8079 --gevent-port=8089 \
  --max-cron-threads=0 --logfile=/tmp/custom-auth-validation.log

docker compose exec -T web tail -n 60 /tmp/custom-auth-validation.log
```

Pour rejouer après une modification, remplacer `-i custom_auth_19` par `-u custom_auth_19`.
Les tests couvrent la configuration par société, les droits, les domaines, les
entrées invalides, les contrastes, les formulaires natifs, le refus CSRF, l'échec et
le succès de connexion, la validation d'inscription, le parcours de réinitialisation,
le défi TOTP avec code invalide puis valide, les images publiques et le mode désactivé.
La compilation SCSS avec le compilateur Sass d'Odoo est également vérifiée.
Les e-mails de réinitialisation sont simulés dans les tests ; aucun e-mail réel
n'est envoyé. Les comptes de test n'existent que dans les transactions de test.

Compléter par une vérification visuelle sur ordinateur et mobile (320, 390, 768
et 1440 px), avec et sans mode développeur. La disponibilité réelle des clés
d'accès et d'OAuth dépend des modules et fournisseurs configurés dans l'instance.

## Mise à jour et maintenance

```bash
docker compose exec -T web odoo -d NOM_BASE -u custom_auth_19 --stop-after-init --no-http --dev=none
docker compose restart web
```

Conserver le nom technique `custom_auth_19` lors des déploiements. Sauvegarder la base
avant les mises à jour ; les images personnalisées sont stockées dans les champs
de la société, et non sur un service externe. Aucun secret ni nom de client n'est
présent dans les sources. Le visuel livré et son origine sont documentés dans
[ASSETS.md](ASSETS.md).

Pour GitHub, versionner tout le dossier `addons/custom_auth_19`, y compris les vues,
SCSS, traductions, tests et le WebP. Ne pas versionner les `__pycache__`, bases,
exports de données, sauvegardes ni fichiers locaux de secrets.

## Désactivation et désinstallation

Pour un retour immédiat et réversible à l'interface native d'une société, décocher
**Personnaliser l'authentification** dans ses paramètres. Les données de branding
restent disponibles pour une réactivation.

Pour supprimer le module, utiliser **Applications → Custom Auth → Désinstaller**.
Odoo supprime les vues héritées, le modèle de domaines, les champs et les données
appartenant au module ; les comptes, mots de passe, sociétés et formulaires natifs
restent gérés par leurs modules d'origine. Recharger la page après désinstallation.
Le SCSS ne peut plus s'appliquer puisque la classe `o_custom_auth_19` n'est plus rendue.

La vérification de désinstallation doit être réalisée sur la base de validation :
contrôler ensuite que `/web/login`, `/web/signup` et `/web/reset_password` répondent
avec leur structure native, et que `custom_auth_19` est à l'état `uninstalled`.
Le compte rendu de la validation du module est fourni dans [VALIDATION.md](VALIDATION.md).

## Licence

LGPL-3. Le module est indépendant des informations et du logo de tout client.
