# Instructions pour les agents

Langue de ce dépôt : français.

Les règles communes aux dépôts de l'auteur sont dans `rules/RULES.md` (sous-module agent-rules) : les lire d'abord.

- **L'outil écrit dans un dépôt public** : il ne publie que ce que `publication.toml` nomme, passe par une pull request, et s'arrête au moindre doute plutôt que de publier trop ou de supprimer à tort.
- **Bibliothèque standard de Python seulement** : le script tourne dans chaque cours sans installation.
- **Avant de pousser** : `python3 -m unittest discover -s tests`. Les essais montent de vrais dépôts git, avec un faux `gh` : aucun ne touche au réseau ni à un vrai dépôt.
- **Un défaut corrigé** reçoit d'abord un test vu en échec.
- La constante `VERSION` du script change dans la PR de version, avec la section du CHANGELOG.
- Aucune donnée personnelle, exemples et tests compris : les noms y sont inventés.
