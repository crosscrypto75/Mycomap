# Forest Glass — MycoMap Design System v1

Une identité originale de terrain : vert forêt, surfaces ivoire et commandes flottantes légèrement translucides. Inspirée par les principes généraux d'ergonomie mobile discutés dans [Apple Design](https://github.com/SudewaJay/apple-design-skill) et [Liquid Glass](https://github.com/xenitV1/liquid-glass-skill) (licences MIT vérifiées le 27 décembre 2026). Aucun code, police ou ressource graphique de ces projets n'est intégré.

## Contrat de présentation

- La carte garde la priorité sur les petits écrans : panneau initialement replié, commandes GPS/zoom distinctes, sept destinations accessibles, attribution conservée.
- Les fiches, menus textuels longs et formulaires sont opaques ; le verre est réservé aux commandes compactes. Le mode terrain est une préférence de session qui désactive le flou, et non une promesse mesurée d'autonomie.
- Utiliser des cibles tactiles d'au moins 44 px pour les commandes, du texte de formulaire de 16 px, des états de focus perceptibles et des marges adaptées aux zones sûres iPhone.
- Les règles CSS et le petit script de présentation sont intégrés dans index.html : aucun nouvel appel réseau, stockage, fichier CSS externe ou dépendance. Le script métier d'origine, le service worker et les formats de données restent inchangés.
- Ne pas modifier le moteur cartographique, les indices écologiques, les couleurs des légendes, l'identification locale, les informations de toxicité, la confidentialité des observations ou les flux d'export/import dans une refonte.
- Préférer un vrai thème sombre audité à une inversion globale des images et couleurs de sécurité (non implémenté dans cette V1).

## Test de cette refonte

Depuis la racine du dépôt, disposer de Python, Playwright, Pillow et de Leaflet **1.9.4** en local (dist/).
Installer le navigateur de test avec Playwright si nécessaire.
Exemple :

```sh
python -m pip install playwright pillow
python -m playwright install chromium
python tests/design/test_ui.py --leaflet-dir /chemin/vers/leaflet/dist --baseline-ref main
```

Le test intercepte toutes les requêtes. Les tuiles et les images sont des motifs fictifs : elles ne représentent ni une carte réelle ni une espèce. Les coordonnées et la note du test sont fictives et ne sortent pas du contexte de navigateur. Les captures optionnelles ne doivent pas être présentées comme des données cartographiques ou des photographies réelles.

Le script vérifie la conservation à l'identique du JavaScript métier, des identifiants DOM existants et des URLs ; les sept onglets, l'affichage aux tailles 320×667, 390×844, 1280×900, le mode terrain, l'enregistrement local par coordonnées, l'annulation, la persistance après rechargement, la recherche d'espèce, l'avertissement de reconnaissance, le retour carte et l'absence d'exception JavaScript. Pour tester une autre base, fournir --baseline-ref ou --baseline-file.

Tests restant nécessaires avant fusion : Safari iOS/PWA installée, Android réel, conditions de plein soleil, GPS réel, couches cartographiques réelles, performances et fonctionnement hors ligne avec service worker. Ne pas fusionner sans validation visuelle et fonctionnelle.
