# Validation — Custom Auth 19.0.1.0.0

Date : 18 novembre 2026. Environnement : stack Docker du template, Odoo Community
19.0-20261015, Python 3.12 et PostgreSQL 18.

## Tests automatisés

Exécutés sur une base dédiée créée pour la validation, indépendante de la base
métier. Résultat final du journal Odoo :

```text
24 post-tests
0 failed, 0 error(s) of 24 tests
```

Les 24 méthodes sont réparties entre `tests/test_branding.py` et
`tests/test_auth_pages.py`.

- Valeurs par défaut, réglages indépendants et champs liés des paramètres.
- Domaines exacts normalisés, identifiants uniques et rejets des entrées invalides.
- Priorité du domaine sur les paramètres ; absence de transmission de branding
  entre deux noms d'hôtes dans une même session.
- Repli vers la société principale pour un identifiant invalide ou une société inactive.
- Refus de lecture/écriture des réglages et des domaines par un utilisateur ordinaire.
- Validation des couleurs et des coordonnées ; compilation réelle du SCSS.
- Présence des champs natifs, CSRF, liens d'inscription/réinitialisation et accès
  superutilisateur conditionné par le mode développeur.
- Échec de connexion, succès de connexion et refus d'un POST sans CSRF valide.
- Inscription valide ; confirmation de mot de passe non concordante refusée.
- Formulaire de réinitialisation, appel natif de demande d'e-mail simulé, puis
  réinitialisation avec un vrai jeton signé et connexion avec le nouveau mot de passe
  d'un compte jetable.
- TOTP natif : authentification incomplète avant vérification, code invalide refusé,
  code valide accepté ; branding conservé pendant le défi.
- Images publiques limitées au logo et au fond ; champs arbitraires non exposés.
- Échappement HTML des textes configurés et retour natif lorsque la personnalisation
  est désactivée.
- L'apparence d'une autre société n'ajoute aucun droit multi-sociétés au compte.
- Les résolveurs privés ne sont pas accessibles via les appels RPC.

Le module `website` était **non installé** dans la base de validation.
Les e-mails sortants sont simulés lors des tests finaux.

## Contrôles du rendu

Vérifications effectuées dans le navigateur sur l'instance Docker du template,
avec les traductions françaises, le thème MuK déjà installé, les champs natifs
et le logo récupéré dynamiquement depuis la société.

| Page et format | Résultat |
| --- | --- |
| Connexion — 1440 × 900 | Aucun défilement horizontal ou vertical |
| Connexion — 1366 × 768 | Aucun défilement horizontal ou vertical |
| Connexion — 1024 × 768 | Aucun défilement horizontal ou vertical |
| Connexion — 768 × 1024 | Aucun défilement horizontal ou vertical |
| Connexion — 390 × 844 | Aucun défilement horizontal ou vertical |
| Connexion — 375 × 667 | Aucun défilement horizontal ou vertical |
| Inscription — 1440 × 900 | Aucun défilement horizontal ou vertical |
| Inscription — 1366 × 768 | Aucun défilement horizontal ou vertical |
| Inscription — 390 × 844 | Aucun défilement horizontal ou vertical |
| Réinitialisation — 375 × 667 | Aucun défilement horizontal ou vertical |
| Connexion — 320 × 568 | Aucun débordement horizontal ; défilement vertical autorisé pour conserver tout le contenu |

Le panneau photographique est masqué sous 768 px. Les champs conservent une police
de 16 px sur mobile. Le bouton d'affichage du mot de passe a été actionné et son
retour au mode masqué contrôlé. Les boutons portent des noms accessibles en français,
y compris celui de confirmation du mot de passe. Les contrôles de la page de
connexion ne présentent pas d'erreur JavaScript dans la console lors de la vérification.

Les liens et boutons WebAuthn natifs sont conservés ; aucune clé matérielle et
aucun fournisseur OAuth externe n'ont été utilisés pendant cette validation.

## Désinstallation

Une désinstallation complète a été exécutée sur la base jetable avec la méthode
native `ir.module.module.button_immediate_uninstall()`.

Contrôles après désinstallation :

- `custom_auth_19` à l'état `uninstalled` et vues héritées retirées.
- Nombre de sociétés et nombre d'utilisateurs identiques avant et après.
- Module natif `auth_totp` toujours installé.
- `/web/login`, `/web/signup` et `/web/reset_password` répondent en HTTP 200, avec
  leurs formulaires/CSRF natifs, sans le conteneur ni la classe de personnalisation.

Les bases de validation ont ensuite été supprimées. Le module reste installé et
actif sur la base d'intégration du template. Aucun compte métier, mot de passe,
groupe utilisateur ou paramètre de sécurité de cette base n'a été modifié.
