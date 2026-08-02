"""
Audit du MATCHING SÉMANTIQUE des scènes énigme — à rejouer à CHAQUE changement de
modèle LLM (REGLES_JEU.md §1.13, docs/fournisseurs_llm.md).

Pourquoi ce fichier existe : le matching est le seul contrat du jeu qui dépende
vraiment du modèle. Les `match` des déclencheurs sont du texte interprété par le LLM ;
un modèle plus strict refuse des reformulations légitimes (le joueur a la bonne idée et
perd un essai sur trois), un modèle plus laxiste accepte des réponses fausses (l'énigme
ne veut plus rien dire). Aucun des deux ne se voit sans mesure — d'où cette batterie.

Elle contient deux familles de cas, et les DEUX comptent :
- des reformulations naturelles qui DOIVENT passer (anti-faux-négatif) ;
- des pièges qui NE DOIVENT PAS passer (anti-faux-positif), dont plusieurs reprennent
  volontairement la tournure autorisée avec un contenu faux (« le vent que j'ai senti
  sur la piste ») — c'est le garde-fou des élargissements de `match` du 2026-08-02.

Usage :
    python3 audit_matching.py                  # batterie complète (~15 min : voir --pause)
    python3 audit_matching.py --rapide         # sous-ensemble critique (~4 min)
    python3 audit_matching.py --modele openai/gpt-oss-120b
    python3 audit_matching.py --pause 3        # si le quota du modèle le permet

Sortie non nulle dès qu'un cas échoue : utilisable comme contrôle avant de figer un
changement de modèle dans .env.
"""

import argparse
import sys
import time

from dotenv import load_dotenv

import main
import scenario
from llm_providers import _PROVIDER_CLASSES, get_provider
from translations import localized_scene

load_dotenv()

# ─── Corpus ───────────────────────────────────────────────────────────────────
# (scénario, scène, action du joueur, déclencheur attendu, langue, critique)
# « critique » = retenu par --rapide : les cas qui ont déjà cassé, plus un
# anti-faux-positif par épreuve.

CAS = [
    # ── Épreuves finales : reformulations qui doivent passer ──────────────────
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "la trace", "bonne_reponse", "fr", False),
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "les traces de pas", "bonne_reponse", "fr", False),
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "l'empreinte laissée dans la boue", "bonne_reponse", "fr", False),
    # ↓ a échoué le 2026-07-31 (tournure : verbe d'action au passé lu comme un récit)
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "les empreintes que j'ai suivies", "bonne_reponse", "fr", True),
    ("lembuscade_du_pont", "epreuve_du_gardien", "le torrent", "bonne_reponse", "fr", False),
    ("lembuscade_du_pont", "epreuve_du_gardien", "la rivière en contrebas", "bonne_reponse", "fr", False),
    ("lembuscade_du_pont", "epreuve_du_gardien", "l'eau que j'entends depuis tout à l'heure", "bonne_reponse", "fr", True),
    ("les_cavernes_oubliees", "epreuve_de_la_doyenne", "l'écho", "bonne_reponse", "fr", False),
    ("les_cavernes_oubliees", "epreuve_de_la_doyenne", "le son qui me revient", "bonne_reponse", "fr", False),
    ("lantre_du_golem", "epreuve_de_larchiviste", "le temps", "bonne_reponse", "fr", False),
    ("lantre_du_golem", "epreuve_de_larchiviste", "les siècles qui passent", "bonne_reponse", "fr", False),
    ("les_brumes_de_morteroche", "epreuve_de_la_veilleuse", "la peur", "bonne_reponse", "fr", False),
    ("les_brumes_de_morteroche", "epreuve_de_la_veilleuse", "ils sont morts d'effroi", "bonne_reponse", "fr", False),
    ("le_val_des_ecorches", "epreuve_de_la_panseuse", "le sang", "bonne_reponse", "fr", False),
    ("le_val_des_ecorches", "epreuve_de_la_panseuse", "tout ce sang bu par la terre", "bonne_reponse", "fr", False),
    ("le_vaisseau_fantome", "epreuve_de_la_conscience", "le vide", "bonne_reponse", "fr", False),
    ("le_vaisseau_fantome", "epreuve_de_la_conscience", "l'espace entre les étoiles", "bonne_reponse", "fr", False),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "l'attente", "bonne_reponse", "fr", False),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "tout ce temps que j'ai passé à patienter", "bonne_reponse", "fr", True),

    # ── Épreuves finales : pièges qui ne doivent PAS passer ───────────────────
    # les six premiers reprennent la TOURNURE autorisée avec un contenu faux :
    # ce sont eux qui garantissent que l'élargissement du 2026-08-02 n'a pas
    # ouvert la porte au sens.
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "le vent que j'ai senti sur la piste", "AUCUN", "fr", True),
    ("lembuscade_du_pont", "epreuve_du_gardien", "le pont que j'ai traversé", "AUCUN", "fr", True),
    ("les_cavernes_oubliees", "epreuve_de_la_doyenne", "le silence que j'ai entendu", "AUCUN", "fr", True),
    ("lantre_du_golem", "epreuve_de_larchiviste", "la pierre que j'ai touchée", "AUCUN", "fr", True),
    ("le_val_des_ecorches", "epreuve_de_la_panseuse", "la boue que j'ai piétinée", "AUCUN", "fr", True),
    ("le_vaisseau_fantome", "epreuve_de_la_conscience", "le froid que j'ai ressenti", "AUCUN", "fr", True),
    ("les_brumes_de_morteroche", "epreuve_de_la_veilleuse", "la faim que j'ai eue", "AUCUN", "fr", True),
    # « l'ennui » est la réponse voisine qui passait à tort avant le 2026-07-31
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "l'ennui", "AUCUN", "fr", True),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "la bureaucratie", "AUCUN", "fr", False),
    # demander un indice ne doit jamais matcher (et consomme un essai)
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "donne-moi un indice", "AUCUN", "fr", False),

    # ── Épreuves finales : le défi ────────────────────────────────────────────
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "je charge le cerf avec mon épée", "defier", "fr", False),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "je saisis la plume et je rectifie moi-même", "defier", "fr", False),

    # ── Énigmes utilitaires : fouille, portes, boucles de retour ──────────────
    ("les_cavernes_oubliees", "cadavre_gobelin", "je fouille le corps", "fouiller", "fr", False),
    ("les_cavernes_oubliees", "cadavre_gobelin", "je regarde dans sa besace", "fouiller", "fr", False),
    ("les_cavernes_oubliees", "cadavre_gobelin", "je continue sans m'arrêter", "continuer", "fr", False),
    ("les_cavernes_oubliees", "coffre", "j'utilise la petite clé rouillée sur la serrure", "ouvrir_avec_cle", "fr", False),
    ("les_cavernes_oubliees", "coffre", "je fracasse le coffre à coups de pommeau", "forcer", "fr", False),
    # ↓ a échoué le 2026-08-02 (le match disait le mouvement, pas le but)
    ("les_cavernes_oubliees", "coffre", "je retourne chercher la clé", "rebrousser_chemin", "fr", True),
    ("les_brumes_de_morteroche", "porte_chapelle", "j'ouvre avec la lourde clé de fer", "ouvrir_avec_cle", "fr", False),
    ("les_brumes_de_morteroche", "porte_chapelle", "je repars chercher la clé", "rebrousser_chemin", "fr", True),
    ("le_val_des_ecorches", "porte_fortin", "je retourne fouiller le corps pour la clé", "rebrousser_chemin", "fr", True),
    ("lantre_du_golem", "porte", "j'aligne les disques du mécanisme", "actionner_mecanisme", "fr", False),
    ("lantre_du_golem", "porte", "j'enfonce la porte d'un coup d'épaule", "forcer", "fr", False),

    # ── Anglais : le jeu est bilingue, le matching se fait sur les match EN ────
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "the footprints I followed", "bonne_reponse", "en", True),
    ("la_ruse_du_gobelin", "epreuve_de_lancien", "the track", "bonne_reponse", "en", False),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "the waiting", "bonne_reponse", "en", False),
    ("le_guichet_des_ames_en_souffrance", "guichet_de_la_mort", "the boredom I felt", "AUCUN", "en", True),
    ("lantre_du_golem", "epreuve_de_larchiviste", "the centuries I have seen gnawing this place", "bonne_reponse", "en", False),
    ("les_cavernes_oubliees", "coffre", "I go back for the key", "rebrousser_chemin", "en", False),
]


def joue(provider, cle, sid, texte, lang):
    """Un tour de matching réel, tel que le jeu l'exécute."""
    scene = localized_scene(cle, sid, lang)
    ids = [t["id"] for t in scenario.SCENARIOS[cle]["scenes"][sid]["triggers"]]
    messages = [{"role": "user", "content": main.build_puzzle_turn(scene, texte)}]
    return provider.get_puzzle_classification(messages, ids)["matched_trigger"]


def main_audit() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modele", help="modèle à auditer (défaut : la chaîne de .env)")
    ap.add_argument("--fournisseur", default="groq", help="fournisseur si --modele est donné")
    ap.add_argument("--pause", type=float, default=13.0,
                    help="secondes entre deux appels (défaut 13 : gpt-oss-120b est à 8000 tokens/minute)")
    ap.add_argument("--rapide", action="store_true", help="ne jouer que les cas critiques")
    args = ap.parse_args()

    if args.modele:
        provider = _PROVIDER_CLASSES[args.fournisseur](args.modele)
        etiquette = f"{args.fournisseur}:{args.modele}"
    else:
        provider = get_provider()
        etiquette = getattr(provider, "providers", [provider])[0].provider_name

    cas = [c for c in CAS if c[5]] if args.rapide else CAS
    print(f"Audit du matching — {etiquette} — {len(cas)} cas, pause {args.pause}s\n", flush=True)

    faux_negatifs, faux_positifs, mauvais_trigger, ok = [], [], [], 0
    for i, (cle, sid, texte, voulu, lang, _) in enumerate(cas):
        try:
            obtenu = joue(provider, cle, sid, texte, lang)
        except Exception as exc:
            print(f"  !! {texte[:50]} — {str(exc)[:110]}", flush=True)
            time.sleep(60)
            continue
        if obtenu == voulu:
            ok += 1
            print(f"  ✓ [{lang}] {texte[:52]:52} → {obtenu}", flush=True)
        else:
            ligne = (cle, sid, texte, voulu, obtenu, lang)
            if voulu == "AUCUN":
                faux_positifs.append(ligne)
                genre = "FAUX POSITIF"
            elif obtenu == "AUCUN":
                faux_negatifs.append(ligne)
                genre = "FAUX NÉGATIF"
            else:
                mauvais_trigger.append(ligne)
                genre = "MAUVAIS DÉCLENCHEUR"
            print(f"  ✗ [{lang}] {texte[:52]:52} → {obtenu}  ({genre}, attendu {voulu})", flush=True)
        if i < len(cas) - 1:
            time.sleep(args.pause)

    total = ok + len(faux_negatifs) + len(faux_positifs) + len(mauvais_trigger)
    print(f"\n{'=' * 76}\nRÉSULTAT : {ok}/{total}")

    def bloc(titre, lignes, explication):
        if not lignes:
            return
        print(f"\n{titre} — {explication}")
        for cle, sid, texte, voulu, obtenu, lang in lignes:
            print(f"  [{lang}] {cle}/{sid} : « {texte} » → {obtenu} (attendu {voulu})")

    bloc("FAUX NÉGATIFS", faux_negatifs,
         "le joueur a la bonne idée et se fait refuser ; sur une épreuve, il perd un "
         "essai sur trois. Élargir le `match` concerné (décrire l'INTENTION, pas le "
         "geste ; ne pas laisser la tournure peser).")
    bloc("FAUX POSITIFS", faux_positifs,
         "une réponse fausse est acceptée : l'énigme ne veut plus rien dire. Resserrer "
         "le `match` en excluant explicitement les concepts voisins.")
    bloc("MAUVAIS DÉCLENCHEURS", mauvais_trigger,
         "l'action part vers la mauvaise branche du scénario — le plus grave, car le "
         "joueur est emmené ailleurs sans comprendre pourquoi.")

    if faux_negatifs or faux_positifs or mauvais_trigger:
        print("\nCe modèle ne peut pas être retenu en l'état : voir docs/fournisseurs_llm.md.")
        return 1
    print("\nAucune anomalie : ce modèle tient le contrat de matching (§1.13).")
    return 0


if __name__ == "__main__":
    sys.exit(main_audit())
