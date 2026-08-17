# Documentation des scénarios

Un fichier de référence par scénario : schéma du graphe, détail des scènes et de leurs
transitions, objets et embranchements.

> **Règle de maintenance** : chaque fichier doit être mis à jour à **chaque** modification
> de son scénario dans `scenario.py` (scène ajoutée/supprimée, transition changée,
> déclencheur d'énigme, objet, récompense/pénalité). Tout nouveau scénario reçoit son
> fichier ici dès sa création, sur le même modèle.
>
> **Depuis le jeu bilingue (2026-07-30)** : toute scène ajoutée ou refondue doit aussi
> recevoir sa **traduction anglaise** dans `translations.py` — `python3 translations.py`
> passe au rouge sinon (REGLES_JEU.md §1.14bis). Ces fiches, elles, restent en français.
>
> **Depuis le contrôle d'intégrité (2026-08-17)** : `python3 valider_scenarios.py` vérifie
> le **graphe** (cibles de transition, scènes atteignables, issues obligatoires par type,
> déclencheurs et essais limités, objets réellement obtenables, tells de finisher dans les
> deux langues, vignette et fiche présentes). À jouer après toute retouche de scénario,
> avant `python3 translations.py` : il attrape en une seconde ce qui casserait en partie.
>
> **Un scénario écrit dans un fichier (2026-08-17, REGLES_JEU.md §1.1ter) n'a pas de
> fiche ici** : le `.md` de `scenarios/` est à la fois la source et sa propre référence —
> il porte ses commentaires (`>`), ses créatures (`## enemy:`) et se contrôle d'une
> commande (`python3 scenario_md.py`). Ces fiches documentent les scénarios de
> `scenario.py`, dont le contenu n'est lisible que dans du code Python.
>
> **Depuis les tons fixes (2026-07-31)** : chaque scénario déclare un `"tone"`
> (REGLES_JEU.md §1.14ter) — `scenario.py` refuse de se charger si le ton est manquant
> ou inconnu. Le ton doit tenir **dans les textes eux-mêmes** (scènes, `intro_override`,
> personnalités du bestiaire) : la directive envoyée au LLM n'est qu'un renfort, et son
> rendu dépend du modèle.

| Scénario | Fichier | Scènes | Ennemi final |
|---|---|---|---|
| Les Cavernes Oubliées | [les_cavernes_oubliees.md](les_cavernes_oubliees.md) | 19 | Doyenne des profondeurs (boss évitable) |
| L'Antre du Golem | [lantre_du_golem.md](lantre_du_golem.md) | 10 | Dernier Archiviste (boss évitable) |
| L'Embuscade du Pont | [lembuscade_du_pont.md](lembuscade_du_pont.md) | 7 | Gardien du pont (boss évitable) |
| Les Brumes de Morteroche | [les_brumes_de_morteroche.md](les_brumes_de_morteroche.md) | 18 | Dame de la Veillée (boss évitable) |
| Le Val des Écorchés | [le_val_des_ecorches.md](le_val_des_ecorches.md) | 18 | Panseuse des morts (boss évitable) |
| La Ruse du Gobelin | [la_ruse_du_gobelin.md](la_ruse_du_gobelin.md) | 9 | Ancien de la forêt (boss évitable) |
| Le Vaisseau Fantôme | [le_vaisseau_fantome.md](le_vaisseau_fantome.md) | 7 | Conscience de l'Horizon (boss évitable) |
| Le Guichet des Âmes en Souffrance | [le_guichet_des_ames_en_souffrance.md](le_guichet_des_ames_en_souffrance.md) | 9 | la Mort de service (boss évitable) |

Les règles générales du jeu (types de scène, formules, contrats LLM) restent dans
`REGLES_JEU.md` — ces fichiers ne documentent que le **contenu** de chaque scénario.

## Issues implicites (valables dans tous les scénarios)

- **Défaite** : dès que les PV du joueur tombent à 0, quelle que soit la scène
  (pénalité narrative ou combat), le moteur applique `END_DEFEAT` — aucune scène n'a
  besoin de déclarer cette transition.
- **Fuite** : une fuite réussie dans n'importe quel combat mène à `END_FLEE`
  (la quête reste inachevée).
