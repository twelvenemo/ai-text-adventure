# Le Guichet des Âmes en Souffrance (`le_guichet_des_ames_en_souffrance`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Ton | **`comique`** (§1.14ter) — premier scénario du registre Terry Pratchett |
| Scènes | 9 (1 narrative, 1 énigme, 3 combats, 4 narrations) |
| Ennemis | Troll du péage (125 PV, finisher : la pause réglementaire), **la Mort de service (192 PV, boss évitable)** |
| Objets | aucun |
| Particularités | Le comique naît du **sérieux** des personnages : le troll et la Mort font leur travail avec une dignité absolue, c'est l'administration qui est absurde. **Épreuve de l'attente** (énigme à 3 essais, réponse : **l'attente**) dont l'indice est semé dans tout le décor. Le finisher du troll n'est **pas une mise à mort** : c'est une fin de service. On ne « tue » pas la Mort non plus — la victoire mécanique est narrée comme l'expiration du délai réglementaire. Aucun secret de bestiaire en récompense |

## Prémisse

Le joueur reçoit une lettre officielle l'informant de son propre décès — erreur de
saisie. Ses biens sont gelés, sa maison en réattribution. Toute contestation doit être
déposée en personne au guichet 14 du Bureau du Recensement des Vivants et Assimilés de
Fangecourt, dans un délai qui a commencé à courir le jour de l'envoi.

## Schéma du graphe

```
              ┌───────────────────┐
              │ intro (narration) │
              │  la lettre de     │
              │  votre décès      │
              └─────────┬─────────┘
                        ▼
        ┌──────────────────────────────────┐
        │ route_de_fangecourt (jugement)   │
        │  la file longue de trois lieues  │
        │      +15 endurance / −10 PV      │
        └─────┬──────────────────────┬─────┘
   REUSSITE / PARTIEL              ECHEC
              │                      │
              ▼                      ▼
  ┌───────────────────────┐ ┌──────────────────────────┐
  │    peage (combat)     │ │ peage_embuscade (combat) │
  │  Troll du péage 125   │ │   Troll du péage 125     │
  │  « PROCÉDURE 12 »     │ │   « ARTICLE 9 »          │
  └───────────┬───────────┘ └────────────┬─────────────┘
          victoire                   victoire
              │                          │
              ▼                          │
   ┌──────────────────────────┐          │
   │ couloir_des_guichets     │◄─────────┘
   │      (narration)         │
   │ ticket 4 812, les bancs, │
   │ TEMPS D'ATTENTE : 40 ANS │
   └────────────┬─────────────┘
                ▼
   ┌────────────────────────────────────────┐
   │      guichet_de_la_mort (ÉNIGME)       │
   │ « ELLE NE PORTE AUCUNE LAME…  »        │
   │         3 essais (max_attempts)        │
   │  bonne_reponse → registre rectifié     │
   │  defier        → combat                │
   │  ECHEC_FINAL   → combat                │
   └───────┬───────────────┬────────────────┘
     bonne_reponse    defier / ECHEC_FINAL
           │                │
           │                ▼
           │      ┌────────────────────────┐
           │      │  mort_combat (BOSS)    │
           │      │ la Mort de service 192 │
           │      └───────────┬────────────┘
           │               victoire
           ▼                  ▼
┌────────────────────┐ ┌───────────────────┐
│  epilogue_sagesse  │ │  epilogue_combat  │
│    (narration)     │ │    (narration)    │
└─────────┬──────────┘ └─────────┬─────────┘
          ▼                      ▼
              VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : la lettre, deux tampons et une faute au nom du joueur. Le
  délai court depuis l'envoi ; la route est encombrée « de gens qui ne bougent pas »
  (premier indice de l'énigme).
- **`route_de_fangecourt`** (narrative, `jugement`, +15 endurance / −10 PV) : « ce n'est
  pas un embouteillage, c'est une institution » — trois auberges bâties le long de la
  queue pour ceux qui font la queue, un vieillard qui tient le rang hérité de son père
  (deuxième indice). REUSSITE/PARTIEL → **`peage`** ; ECHEC → **`peage_embuscade`**.
- **`peage` / `peage_embuscade`** (combat, `troll_du_peage`) : le même préposé, abordé
  de face (tarif d'entrée : « DÉFUNT : GRATUIT, MAIS SORTIE INTERDITE ») ou surpris sur
  le sentier de chèvres que tout le monde emprunte depuis quatre siècles (« ARTICLE 9,
  CIRCONVENTION DE POSTE DE PÉAGE »). Les deux `intro_override` portent le tell du
  finisher — montre à gousset, fiche de pointage (§1.7bis).
- **`couloir_des_guichets`** (narration) : ticket n° 4 812, les bancs où des silhouettes
  tiennent encore leur ticket entre des doigts qui n'ont plus de quoi le tenir, le
  panneau TEMPS D'ATTENTE ESTIMÉ : QUARANTE ANS suivi de NOUS VOUS REMERCIONS DE VOTRE
  PATIENCE (troisième indice, le plus dense). Guichets 1 à 13 fermés ; le 14 ne l'est pas.

## L'épreuve de l'attente (`guichet_de_la_mort`)

Au guichet 14, la Mort de service constate l'erreur de saisie et propose de rectifier —
mais le règlement exige une preuve que le joueur a bien vécu aujourd'hui :

> « ELLE NE PORTE AUCUNE LAME, ET POURTANT ELLE A VIDÉ CES BANCS AVANT MOI. ELLE NE
> FIGURE SUR AUCUN REGISTRE, ET C'EST ELLE QUI LES REMPLIT. ON NE MEURT PAS D'ELLE,
> DIT-ON — ET POURTANT VOUS EN ÊTES TOUS MORTS UN PEU. VOUS VENEZ DE PASSER LA JOURNÉE
> EN SA COMPAGNIE. QU'EST-CE ? »

**Réponse : l'attente** — l'indice est dans tout le décor (la file de trois lieues, les
bancs et leurs tickets, le panneau des quarante ans, le troll qui attend sa pause depuis
mille deux cents ans) et dans l'énoncé même (« VOUS VENEZ DE PASSER LA JOURNÉE EN SA
COMPAGNIE »).

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | répondre l'attente / la file / la queue / le temps passé à patienter | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer la Mort, refuser l'épreuve, saisir le dossier ou la plume | `mort_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées (`max_attempts: 3`) | `mort_combat` |

- **`riddle_master`** : la Mort parle en petites capitales, courtoise et jamais moqueuse,
  sincèrement navrée des désagréments administratifs ; elle trouve ce formulaire aussi
  absurde que le joueur et le remplit quand même. Elle commente chaque réponse « comme
  un fonctionnaire consciencieux qui aurait aimé pouvoir la valider » (§1.13).
- **`solution_words`** (`attend`, `attent`, `queue`, `patient`, `file` ; en anglais
  `wait`, `queue`, `line`, `patien`) : garde anti-fuite indispensable ici — le
  vocabulaire de l'attente est **partout** dans ce scénario, exactement comme « la
  trace » dans *La Ruse du Gobelin*. Relance de la narration (2 max) puis repli sobre.
- Le `match` de `bonne_reponse` **exclut explicitement** les concepts voisins (ennui,
  temps en général, vieillesse, paperasse, bureaucratie) : sans cette précision,
  « l'ennui » était accepté à tort en test réel.
- `no_match_hint` : la Mort note quelque chose dans la marge et repose sa plume bien
  droite ; `failure_hint` : elle referme le dossier, met son mug hors de portée et prend
  la faux « comme on décroche un outil dont on se serait bien passé aujourd'hui ».

## Le boss et les épilogues

- **`mort_combat`** (combat, `la_mort_de_service`) : **192 PV**, endurance 60, magie 90,
  attaque 23–34, force cachée ENDURANCE, faiblesse cachée MAGIE, **sans finisher** — on
  ne trouve pas la faille de la Mort. Calibré entre la Conscience de l'Horizon (188) et
  la Panseuse (195) ; comportement vérifié par simulation comme équivalent aux boss
  existants. L'`intro_override` porte le tell d'inébranlabilité (rien à entamer sous la
  robe) et cadre la nature du combat : « PROCÉDURE CONTRADICTOIRE, PAS UNE SANCTION.
  VOUS AVEZ LE DROIT DE VOUS DÉFENDRE JUSQU'À L'EXPIRATION DU DÉLAI. »
- **`epilogue_sagesse`** : la Mort rectifie le registre, puis délivre la parole de
  sagesse du scénario — ceux des bancs, elle ne les a pas pris : « ILS SE SONT DONNÉS EN
  PETITES PARTS, UN APRÈS-MIDI À LA FOIS, EN ATTENDANT QUE LEUR VIE COMMENCE. VOUS AVEZ
  ENCORE BEAUCOUP DE JOURS. NE ME LES DONNEZ PAS PAR AVANCE. » Dehors, la file n'a pas
  avancé d'un pas ; le joueur, si. Aucun secret de bestiaire (retour utilisateur du
  2026-07-15).
- **`epilogue_combat`** : une horloge administrative sonne, le délai expire, l'affaire
  est classée sans suite. La Mort tamponne le formulaire sans rancune (« VOUS VOUS ÊTES
  BIEN DÉFENDU. C'EST NOTÉ AU DOSSIER ») — elle ne meurt pas et ne tombe pas, ce que sa
  fiche de bestiaire impose explicitement à la narration. Glissée dans le formulaire :
  une convocation, guichet 14, dans quarante ans.

## Le finisher du troll : une fin de service, pas une mise à mort

Le troll du péage applique le règlement sans la moindre méchanceté et parle sans cesse
de sa convention collective, de ses heures supplémentaires et de la pause qu'il attend
depuis mille deux cents ans (tells semés dans son intro, sa personnalité et les deux
`intro_override`). Lui faire valoir que son temps de pause est arrivé — ou lui montrer
l'heure sur sa propre montre — déclenche le finisher : il pose sa massue dans l'axe
réglementaire, tamponne sa fiche, annonce « PAUSE » et s'assoit. Le passage est libre.

Frapper la montre ou la fiche ne compte pas : la description du finisher exige
d'**invoquer le droit, pas de détruire l'objet**.
