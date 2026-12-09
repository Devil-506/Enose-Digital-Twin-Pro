"""French translations. Key = the English text exactly as shown; "{}" marks a value (see i18n.tr)."""
FR = {
    # --- controls, sensors, scenarios
    "Language / Langue": "Langue / Language", "Theme": "Thème", "Light": "Clair", "Dark": "Sombre", "Beige": "Beige",
    "Air quality / ammonia": "Qualité de l'air / ammoniac", "Alcohol": "Alcool", "Hydrogen": "Hydrogène",
    "Acetone / VOC": "Acétone / COV",
    "Danger scenarios (test the alerts)": "Scénarios de danger (tester les alertes)",
    "One click sets up a hazard or a fault. Watch the alert banner on the Bench tab. Press Live or +60 s to let time pass.":
        "Un clic met en place un danger ou une panne. Observez le bandeau d'alerte de l'onglet Banc. Appuyez sur En direct ou +60 s pour faire passer le temps.",
    "Normal": "Normal", "Alcohol spill": "Renversement d'alcool", "Hydrogen leak": "Fuite d'hydrogène",
    "Ammonia in the room": "Ammoniac dans la pièce", "Sensor wire cut": "Fil de capteur coupé",
    "Frozen sensor": "Capteur figé", "Noisy power supply": "Alimentation bruitée",
    "Drifting sensors": "Capteurs en dérive", "Wet chamber": "Chambre humide",
    "What the device sniffs": "Ce que l'appareil renifle", "Sample source": "Source de l'échantillon",
    "clean = room air; ethanol/acetone/ammonia = bottle headspace; breath_* = a person":
        "clean = air ambiant ; ethanol/acetone/ammonia = vapeurs d'un flacon ; breath_* = une personne",
    "Concentration / strength": "Concentration / intensité", "Breath confounder": "Perturbateur du souffle",
    "ethanol = mouthwash or sanitizer on the breath; acetone = nail-polish fumes":
        "ethanol = bain de bouche ou gel hydroalcoolique dans le souffle ; acetone = vapeurs de vernis à ongles",
    "Person's breath gain": "Intensité du souffle de la personne",
    "person-to-person variation of breath responses": "variation des réponses du souffle d'une personne à l'autre",
    "Gas leaking into the chamber": "Gaz qui fuit dans la chambre",
    "gas of the chosen source seeping in while the pumps are off (a leak or contaminated room air)":
        "gaz de la source choisie qui s'infiltre quand les pompes sont arrêtées (fuite ou air ambiant contaminé)",
    "Room humidity (%)": "Humidité de la pièce (%)", "Room temperature (C)": "Température de la pièce (°C)",
    "Hours since last meal": "Heures depuis le dernier repas", "Confounder level": "Niveau du perturbateur",
    "the acetone-like response of the breath grows with fasting time":
        "la réponse de type acétone du souffle augmente avec la durée du jeûne",
    "Labels for the run": "Étiquettes de l'essai", "Subject code": "Code du sujet", "Day": "Jour", "Label": "Étiquette",
    "same as source": "comme la source", "custom": "personnalisée", "Custom label": "Étiquette personnalisée",
    "Break things (fault injection)": "Provoquer des pannes (injection de défauts)",
    "Sensor noise x": "Bruit des capteurs ×", "Baseline drift (% per hour)": "Dérive de la ligne de base (% par heure)",
    "Dead (stuck) sensor": "Capteur mort (bloqué)", "none": "aucun", "Stuck resistance (kOhm)": "Résistance bloquée (kΩ)",
    "a very high value (100000) behaves like a cut wire": "une valeur très élevée (100000) se comporte comme un fil coupé",
    "Breath pump strength": "Puissance de la pompe de souffle", "below 1 = weak or blocked pump": "inférieur à 1 = pompe faible ou bouchée",
    "Purge pump strength": "Puissance de la pompe de purge", "Real 5 V rail (V)": "Vrai rail 5 V (V)",
    "Real load resistor of each MQ module (firmware assumes the value in config.h):":
        "Vraie résistance de charge de chaque module MQ (le microprogramme suppose la valeur de config.h) :",
    "RL {} (kOhm)": "RL {} (kΩ)", "Response of {} at full chamber": "Réponse de {} à chambre pleine",
    "Storage": "Stockage", "Database file": "Fichier de base de données", "Save every run to the database": "Enregistrer chaque essai dans la base",
    "Reset the virtual device": "Réinitialiser l'appareil virtuel",
    # --- tabs
    "Demo": "Démo", "Bench": "Banc", "Alerts": "Alertes", "Campaign": "Campagne", "Data and explore": "Données et exploration",
    "Subjects": "Sujets", "Models": "Modèles", "Pathways": "Voies métaboliques", "Device link": "Liaison appareil", "Help": "Aide",
    # --- bench
    "Electronic nose: virtual bench": "Nez électronique : banc virtuel",
    "Research prototype emulator. Not a medical device, no diagnosis.": "Émulateur d'un prototype de recherche. Pas un dispositif médical, aucun diagnostic.",
    "All clear: no anomaly or danger detected.": "Tout va bien : aucune anomalie ni danger détecté.",
    "Everything active is muted.": "Toutes les alertes actives sont en sourdine.",
    "{} more alerts: see the Alerts tab.": "{} autres alertes : voir l'onglet Alertes.",
    "Live": "En direct", "advance the clock automatically": "fait avancer l'horloge automatiquement", "Speed": "Vitesse",
    "Start run": "Lancer un essai", "Abort": "Annuler", "Purge": "Purger", "Full run now": "Essai complet",
    "Skip warm-up": "Sauter la chauffe", "what the OLED shows": "ce qu'affiche l'écran OLED",
    "Breath pump P1": "Pompe de souffle P1", "Purge pump P2": "Pompe de purge P2", "Simulated time": "Temps simulé",
    "Runs this session": "Essais de cette session", "Sensor health": "État des capteurs", "Sensor": "Capteur", "Chip": "Puce",
    "Status": "État", "danger": "danger", "check": "à vérifier", "note": "note", "Gas reading": "Niveau de gaz",
    "relative response 1 - Rs/R0, not ppm": "réponse relative 1 - Rs/R0, pas des ppm",
    "ammonia, CO2-like gases, benzene vapours (broad, not specific)": "ammoniac, gaz de type CO2, vapeurs de benzène (large, non spécifique)",
    "ethanol vapour (also reacts a little to other organics)": "vapeur d'éthanol (réagit un peu aux autres composés organiques)",
    "hydrogen gas (gut fermentation marker; reacts to alcohol too)": "hydrogène (marqueur de fermentation intestinale ; réagit aussi à l'alcool)",
    "acetone, aldehydes and other volatile organics (ketone marker)": "acétone, aldéhydes et autres composés organiques volatils (marqueur de cétones)",
    "Chart window (s)": "Fenêtre du graphique (s)", "Press +10 s, Live, or Full run now to see data.": "Appuyez sur +10 s, En direct ou Essai complet pour voir des données.",
    "Serial log": "Journal série", "Humidity %": "Humidité %",
    "Sensor resistance relative to the clean-air value at the last READY (below 1 = gas detected).":
        "Résistance du capteur par rapport à la valeur en air propre au dernier état PRÊT (sous 1 = gaz détecté).",
    "Last run: {}  (label {})": "Dernier essai : {}  (étiquette {})",
    "Breath detected (humidity jump at least {}%): **{}**": "Souffle détecté (saut d'humidité d'au moins {} %) : **{}**",
    "yes": "oui", "no": "non", "Response = 1 - Rs/R0 (higher = stronger reaction).": "Réponse = 1 - Rs/R0 (plus haut = réaction plus forte).",
    "The 24 features of this run": "Les 24 caractéristiques de cet essai", "seconds": "secondes",
    # --- prediction card
    "Predicted sample": "Échantillon prédit", "{} sure": "{} de certitude", "Hours since last meal": "Heures depuis le dernier repas",
    "likely {} to {} h": "probablement {} à {} h", "n/a": "n/d",
    "needs breath runs with known fasting time": "nécessite des essais de souffle avec durée de jeûne connue",
    "Alcohol/acetone on breath": "Alcool/acétone dans le souffle", "chance of contamination": "risque de contamination",
    "needs breath runs with and without mouthwash": "nécessite des essais de souffle avec et sans bain de bouche",
    "Reliability": "Fiabilité", "no concerns": "aucun souci", "high": "élevé", "medium": "moyen", "low": "faible",
    "Why this answer:": "Pourquoi cette réponse :", "is": "→",
    "Sensor patterns only, not health information. A research prototype, not a diagnosis.":
        "Uniquement des profils de capteurs, pas une information de santé. Un prototype de recherche, pas un diagnostic.",
    "No predictor trained yet. Collect data (Campaign tab), then train in the Models tab. Or train a small one right now:":
        "Aucun prédicteur entraîné. Collectez des données (onglet Campagne), puis entraînez dans l'onglet Modèles. Ou entraînez-en un petit tout de suite :",
    "Train a quick predictor now (about 10 s)": "Entraîner un prédicteur rapide maintenant (environ 10 s)",
    "Alerts for this run": "Alertes pour cet essai", "No problems found with this run.": "Aucun problème trouvé pour cet essai.",
    "no breath was detected in this run": "aucun souffle détecté dans cet essai",
    "the model is torn between classes": "le modèle hésite entre plusieurs classes",
    "this run looks unlike the training data": "cet essai ne ressemble pas aux données d'entraînement",
    "signs of alcohol or acetone traces on the breath": "signes de traces d'alcool ou d'acétone dans le souffle",
    "the fasting estimate is imprecise": "l'estimation du jeûne est imprécise",
    "{}: peak response": "{} : pic de réponse", "{}: total response": "{} : réponse totale",
    "{}: rise speed (first 5 s)": "{} : vitesse de montée (5 premières s)", "{}: time to peak": "{} : temps jusqu'au pic",
    "{}: recovery time": "{} : temps de récupération", "Temperature": "Température", "Baseline humidity": "Humidité de base",
    "Peak humidity": "Humidité maximale", "Humidity rise": "Hausse d'humidité",
    # --- alerts tab
    "Alerts: anomalies and dangers": "Alertes : anomalies et dangers",
    "Advisory only. MQ sensors are uncalibrated and react to many gases, so levels are relative responses, not ppm. This is a lab prototype, not a gas-safety device.":
        "À titre indicatif seulement. Les capteurs MQ ne sont pas étalonnés et réagissent à de nombreux gaz : les niveaux sont des réponses relatives, pas des ppm. C'est un prototype de laboratoire, pas un dispositif de sécurité gaz.",
    "Active now": "Actives maintenant", "Dangers raised (this session)": "Dangers déclenchés (cette session)",
    "Warnings raised (this session)": "Avertissements déclenchés (cette session)", "Acknowledge and mute": "Acquitter et mettre en sourdine",
    "Mute selected": "Mettre en sourdine la sélection", "Unmute all ({})": "Réactiver tout ({})", "Event log": "Journal des événements",
    "Nothing yet. Try a scenario in the sidebar (Danger scenarios), then press Live.":
        "Rien pour l'instant. Essayez un scénario dans la barre latérale (Scénarios de danger), puis appuyez sur En direct.",
    "time (s)": "temps (s)", "event": "événement", "level": "niveau", "title": "titre", "detail": "détail",
    "raised": "déclenchée", "cleared": "résolue", "warning": "avertissement", "info": "info",
    "Download the event log (CSV)": "Télécharger le journal des événements (CSV)",
    "Run alerts (per finished measurement)": "Alertes d'essai (par mesure terminée)",
    "Thresholds (what counts as a problem)": "Seuils (ce qui compte comme un problème)",
    "Gas warning at response": "Avertissement gaz à la réponse", "1 - Rs/R0 while the chamber should be in clean air": "1 - Rs/R0 alors que la chambre devrait être en air propre",
    "Gas danger at response": "Danger gaz à la réponse", "Noise limit (relative)": "Limite de bruit (relative)",
    "Drift limit (% per hour)": "Limite de dérive (% par heure)", "Humidity limit (%)": "Limite d'humidité (%)",
    "Sudden rise within 10 s": "Hausse soudaine en 10 s",
    "Real sensors need real thresholds: after the burn-in, set them from your own noise and drift numbers.":
        "De vrais capteurs demandent de vrais seuils : après le rodage, fixez-les d'après vos propres mesures de bruit et de dérive.",
    "What the platform watches for": "Ce que la plateforme surveille",
    "How good are the alerts?": "Les alertes sont-elles fiables ?",
    "Measured on the emulator: does clean air stay quiet, and is every hazard caught, and how fast?":
        "Mesuré sur l'émulateur : l'air propre reste-t-il silencieux, chaque danger est-il détecté, et à quelle vitesse ?",
    "Run the alert performance test (about 20 s)": "Lancer le test de performance des alertes (environ 20 s)",
    "Simulating hours of clean air and every scenario...": "Simulation d'heures d'air propre et de chaque scénario...",
    "False alarms in clean air": "Fausses alarmes en air propre", "{} in {} simulated hours": "{} en {} heures simulées",
    "scenario": "scénario", "detected": "détecté", "median delay (s)": "délai médian (s)",
    "Delay = simulated seconds from the start of the problem to the first alert. Drift is slow by nature: it needs about 10 minutes of quiet idle time to be measured.":
        "Délai = secondes simulées entre le début du problème et la première alerte. La dérive est lente par nature : il faut environ 10 minutes de repos calme pour la mesurer.",
    "Check stored runs": "Vérifier les essais enregistrés",
    "Applies the run checks (and the predictor, if trained) to every run in the database.":
        "Applique les contrôles d'essai (et le prédicteur, s'il est entraîné) à chaque essai de la base.",
    "Scan the database for problem runs": "Analyser la base pour trouver les essais problématiques",
    "Scanned {} runs, **{}** with alerts.": "{} essais analysés, **{}** avec des alertes.",
    "Runs with a 'no breath' or 'sensor' alert should be excluded before training.":
        "Les essais avec une alerte « aucun souffle » ou « capteur » devraient être exclus avant l'entraînement.",
    "run": "essai", "subject": "sujet", "day": "jour", "label": "étiquette", "worst": "pire niveau", "alerts": "alertes",
    "No active alerts.": "Aucune alerte active.",
    # --- campaign
    "Automated data collection": "Collecte de données automatisée",
    "Runs many measurements through the virtual device (purge, baseline, dose, measure), with different subjects, days, humidity and sensor drift, and saves them to the database.":
        "Fait passer de nombreuses mesures par l'appareil virtuel (purge, ligne de base, dose, mesure), avec différents sujets, jours, humidités et dérives de capteurs, et les enregistre dans la base.",
    "Preset": "Préréglage", "Stage A: gases": "Étape A : gaz", "Stage B: breath": "Étape B : souffle",
    "Patient profiles": "Profils de patients", "Both": "Les deux",
    "Pathway study: breath at 0-16 h fasting": "Étude des voies : souffle après 0 à 16 h de jeûne",
    "Confounder study: breath with mouthwash": "Étude des perturbateurs : souffle avec bain de bouche", "Custom": "Personnalisé",
    "{}: runs": "{} : essais", "Subjects ": "Sujets ", "Days": "Jours", "Days ": "Jours ", "Random seed": "Graine aléatoire", "Seed ": "Graine ",
    "Share of breath runs with a confounder (%)": "Part des essais de souffle avec perturbateur (%)",
    "traces of mouthwash or similar on the breath": "traces de bain de bouche ou équivalent dans le souffle",
    "Confounder type": "Type de perturbateur", "Run the campaign": "Lancer la campagne", "Set at least one run.": "Prévoyez au moins un essai.",
    "{} runs saved to {}. See the Data and explore and Models tabs.": "{} essais enregistrés dans {}. Voir les onglets Données et exploration et Modèles.",
    "Multi-day timelines": "Chronologies sur plusieurs jours",
    "Each subject is measured three times a day (08:00, 10:00, 15:00) for several days, with meals, skipped breakfasts, coffee and mouthwash. Feeds the Subjects tab.":
        "Chaque sujet est mesuré trois fois par jour (08:00, 10:00, 15:00) pendant plusieurs jours, avec repas, petits-déjeuners sautés, café et bain de bouche. Alimente l'onglet Sujets.",
    "Run the timeline study": "Lancer l'étude chronologique",
    "{} runs saved to {}. Open the Subjects tab.": "{} essais enregistrés dans {}. Ouvrez l'onglet Sujets.",
    "Patient profiles are hypothetical signatures (healthy, ketosis-like, fermentation-like, infection-like) chosen to overlap realistically. They are modelling assumptions, not physiology.":
        "Les profils de patients sont des signatures hypothétiques (sain, type cétose, type fermentation, type infection) choisies pour se chevaucher de façon réaliste. Ce sont des hypothèses de modélisation, pas de la physiologie.",
    # --- data
    "Stored runs": "Essais enregistrés", "No runs yet. Use Full run now on the Bench tab, or run a Campaign.":
        "Aucun essai pour l'instant. Utilisez Essai complet sur l'onglet Banc, ou lancez une Campagne.",
    "Runs": "Essais", "Download features as CSV": "Télécharger les caractéristiques en CSV",
    "Explore before you trust any model": "Explorez avant de faire confiance à un modèle", "Classes to show": "Classes à afficher",
    "Smell signature of each class: mean peak response of each sensor. Classes with similar rows will be hard to separate.":
        "Signature olfactive de chaque classe : réponse maximale moyenne de chaque capteur. Les classes aux lignes semblables seront difficiles à séparer.",
    "Colour the points by": "Colorer les points selon",
    "PCA of the 24 features (PC1 {}, PC2 {} of the variance). Colour by day or subject: if those separate the points as much as the label does, drift or person-to-person differences will break your models.":
        "ACP des 24 caractéristiques (CP1 {}, CP2 {} de la variance). Colorez par jour ou par sujet : si cela sépare les points autant que l'étiquette, la dérive ou les différences entre personnes mettront vos modèles en échec.",
    "Inspect one run": "Examiner un essai", "Run": "Essai", "Danger zone": "Zone dangereuse",
    "I want to delete every run in this database": "Je veux supprimer tous les essais de cette base", "Delete all runs": "Supprimer tous les essais",
    # --- subjects
    "Subject dashboard": "Tableau de bord du sujet",
    "One person over time: what the model predicts for each measurement, compared with what was true. Create data with Campaign, 'Multi-day timelines'.":
        "Une personne dans le temps : ce que le modèle prédit pour chaque mesure, comparé à la vérité. Créez des données avec Campagne, « Chronologies sur plusieurs jours ».",
    "No breath runs yet.": "Aucun essai de souffle pour l'instant.",
    "Train the models first (Models tab) so the dashboard can show predictions.": "Entraînez d'abord les modèles (onglet Modèles) pour que le tableau de bord affiche des prédictions.",
    "Subject": "Sujet", "Measurements": "Mesures", "Average predicted fast": "Jeûne prédit moyen", "Average error": "Erreur moyenne",
    "Runs with alerts": "Essais avec alertes", "Hours since last meal: true vs predicted": "Heures depuis le dernier repas : réel et prédit",
    "Morning ketone score by day": "Score de cétones du matin par jour",
    "Predicted fasting hours at 08:00 each day. It rises after skipped breakfasts. A trend, not a diagnosis. A constant gap to the true hours is this person's own offset: models trained on many people read some individuals high or low, which is why a personal baseline matters.":
        "Heures de jeûne prédites à 08:00 chaque jour. Elles augmentent après un petit-déjeuner sauté. Une tendance, pas un diagnostic. Un écart constant avec les heures réelles est le décalage propre à cette personne : les modèles entraînés sur beaucoup de gens lisent certains individus trop haut ou trop bas, d'où l'importance d'une référence personnelle.",
    "Fermentation and nitrogen indices by day (unvalidated)": "Indices de fermentation et d'azote par jour (non validés)",
    "All measurements": "Toutes les mesures", "Download printable summary (HTML)": "Télécharger le résumé imprimable (HTML)",
    "true hours": "heures réelles", "predicted hours": "heures prédites", "when": "quand", "predicted type": "type prédit",
    "contamination": "contamination", "reliability": "fiabilité", "events": "événements",
    # --- demo
    "Guided demo": "Démo guidée",
    "Six steps, about five minutes. Each button sets up a situation and runs it on the virtual device. Results appear below each step. Everything here is emulated.":
        "Six étapes, environ cinq minutes. Chaque bouton met en place une situation et l'exécute sur l'appareil virtuel. Les résultats apparaissent sous chaque étape. Tout est émulé ici.",
    "The demo needs a trained predictor.": "La démo a besoin d'un prédicteur entraîné.",
    "Prepare the demo model (about 10 s)": "Préparer le modèle de démo (environ 10 s)",
    "Collecting training data and training...": "Collecte des données d'entraînement et entraînement...",
    "Run this step": "Lancer cette étape", "Start the demo over": "Recommencer la démo",
    "1. Healthy person, just ate": "1. Personne en bonne santé, vient de manger",
    "A breath sample one hour after a meal. Look at the predicted sample type, the low hours-since-meal estimate and the HIGH reliability.":
        "Un échantillon de souffle une heure après un repas. Regardez le type d'échantillon prédit, la faible estimation des heures depuis le repas et la fiabilité ÉLEVÉE.",
    "2. Same person after a 14-hour fast": "2. Même personne après 14 heures de jeûne",
    "The Acetone / VOC sensor rises. The predictor now estimates a long fast. This is the metabolic signal (ketones) the project is built around.":
        "Le capteur Acétone / COV monte. Le prédicteur estime maintenant un long jeûne. C'est le signal métabolique (cétones) autour duquel le projet est construit.",
    "3. Mouthwash on the breath": "3. Bain de bouche dans le souffle",
    "Alcohol vapour from mouthwash fools simple models. Watch the contamination score and the alert: the run is flagged so you can repeat it later.":
        "La vapeur d'alcool du bain de bouche trompe les modèles simples. Regardez le score de contamination et l'alerte : l'essai est signalé pour pouvoir le refaire plus tard.",
    "4. Hydrogen leak in the room": "4. Fuite d'hydrogène dans la pièce",
    "Gas appears while the chamber should be idle. The Hydrogen sensor goes to danger within seconds, with safety advice.":
        "Du gaz apparaît alors que la chambre devrait être au repos. Le capteur d'hydrogène passe en danger en quelques secondes, avec des conseils de sécurité.",
    "5. A sensor wire comes loose": "5. Un fil de capteur se détache",
    "The Alcohol sensor loses its signal. The platform names the sensor and the likely cause.":
        "Le capteur d'alcool perd son signal. La plateforme nomme le capteur et la cause probable.",
    "6. Back to normal": "6. Retour à la normale",
    "The device is purged and the alerts clear by themselves (the log keeps the history).":
        "L'appareil est purgé et les alertes disparaissent d'elles-mêmes (le journal garde l'historique).",
    # --- models
    "Train, compare and stress-test models": "Entraîner, comparer et tester la robustesse des modèles",
    "Collect data first (Campaign tab).": "Collectez d'abord des données (onglet Campagne).",
    "Classes to separate": "Classes à séparer", "Cross-validation folds": "Nombre de blocs de validation croisée", "Train": "Entraîner",
    "Stress tests": "Tests de robustesse",
    "Three questions an examiner will ask: does it survive new people, new days, and mouthwash on the breath?":
        "Trois questions qu'un examinateur posera : cela tient-il avec de nouvelles personnes, de nouveaux jours, et du bain de bouche dans le souffle ?",
    "Run stress tests": "Lancer les tests de robustesse",
    "Saved to models/emulator.joblib and models/predictor.joblib. The Bench tab now predicts the sample type, hours since the last meal, alcohol contamination and run reliability.":
        "Enregistré dans models/emulator.joblib et models/predictor.joblib. L'onglet Banc prédit maintenant le type d'échantillon, les heures depuis le dernier repas, la contamination par l'alcool et la fiabilité de l'essai.",
    "Best: **{}**. Confusion matrix (rows = true, columns = predicted):": "Meilleur : **{}**. Matrice de confusion (lignes = réel, colonnes = prédit) :",
    "{} runs, {} subjects, {}-fold cross-validation grouped by subject.": "{} essais, {} sujets, validation croisée à {} blocs regroupés par sujet.",
    "model": "modèle", "balanced accuracy": "exactitude équilibrée",
    "**Predictor** trained on {} runs. ": "**Prédicteur** entraîné sur {} essais. ",
    "Hours-since-meal model: error about {} h. ": "Modèle des heures depuis le repas : erreur d'environ {} h. ",
    "No hours-since-meal model (needs breath runs with known fasting time: Campaign, pathway preset). ":
        "Pas de modèle des heures depuis le repas (nécessite des essais de souffle avec durée de jeûne connue : Campagne, préréglage voies). ",
    "Contamination model trained.": "Modèle de contamination entraîné.",
    "No contamination model (needs breath runs with and without mouthwash).": "Pas de modèle de contamination (nécessite des essais de souffle avec et sans bain de bouche).",
    "Which sensors drive each class?": "Quels capteurs déterminent chaque classe ?",
    "Standardised weights of the predictor: the features pulling towards or away from each class.":
        "Poids standardisés du prédicteur : les caractéristiques qui tirent vers ou loin de chaque classe.",
    "class": "classe", "feature": "caractéristique", "pushes": "effet", "weight": "poids", "towards": "vers", "away from": "loin de",
    "Download full report (printable HTML)": "Télécharger le rapport complet (HTML imprimable)",
    "Download full report (Markdown)": "Télécharger le rapport complet (Markdown)",
    "**New people**": "**Nouvelles personnes**", "Split by subject": "Découpage par sujet", "{} vs random split": "{} par rapport au découpage aléatoire",
    "A random split lets the same person appear in training and test. A big gap means the model memorises people.":
        "Un découpage aléatoire laisse la même personne apparaître dans l'entraînement et le test. Un grand écart signifie que le modèle mémorise les personnes.",
    "**New days**": "**Nouveaux jours**", "Trained on early days, tested on later": "Entraîné sur les premiers jours, testé sur les suivants",
    "Train {}; test {}. A drop means sensor drift breaks the model: use a daily clean-air reference.":
        "Entraînement {} ; test {}. Une baisse signifie que la dérive des capteurs met le modèle en échec : utilisez une référence d'air propre quotidienne.",
    "**Confounders**": "**Perturbateurs**", "On {} runs with {}": "Sur {} essais avec {}",
    "Trained without confounders. A drop means mouthwash or alcohol fools the model: log them and exclude those runs, or ask volunteers to avoid them.":
        "Entraîné sans perturbateurs. Une baisse signifie que le bain de bouche ou l'alcool trompe le modèle : notez-les et excluez ces essais, ou demandez aux volontaires de les éviter.",
    "the later days contain classes not seen in the early days": "les derniers jours contiennent des classes absentes des premiers jours",
    "need runs from at least 2 different days": "il faut des essais d'au moins 2 jours différents",
    "need at least 2 runs per class and 2 subjects": "il faut au moins 2 essais par classe et 2 sujets",
    "no runs marked with a confounder (set a share in the Campaign tab)": "aucun essai marqué avec un perturbateur (définissez une part dans l'onglet Campagne)",
    "too few clean runs of the confounded classes to train on": "trop peu d'essais propres des classes concernées pour entraîner",
    # --- pathways
    "Pathway scores": "Scores des voies métaboliques",
    "The specification links breath to metabolism. Here the ketone score (acetone, ketone-body pathway) is learned as **hours fasted** from the breath of people with known fasting time.":
        "Le cahier des charges relie le souffle au métabolisme. Ici, le score de cétones (acétone, voie des corps cétoniques) est appris sous forme d'**heures de jeûne** à partir du souffle de personnes dont la durée de jeûne est connue.",
    "Compute pathway scores": "Calculer les scores des voies", "R2 (by subject)": "R² (par sujet)", "Mean error": "Erreur moyenne",
    "Each point is one run, predicted by a model that never saw that subject. The score uses log sensor ratios, which cancel how hard the person exhaled. On emulated data this is optimistic: the emulator's link between fasting and sensors is exact.":
        "Chaque point est un essai, prédit par un modèle qui n'a jamais vu ce sujet. Le score utilise des rapports logarithmiques de capteurs, qui annulent la force de l'expiration. Sur des données émulées, c'est optimiste : le lien entre jeûne et capteurs est exact dans l'émulateur.",
    "Fermentation and nitrogen indices (unvalidated)": "Indices de fermentation et d'azote (non validés)",
    "Z-scores of MQ-8 plus MQ-3 (gut fermentation) and MQ-135 (protein turnover). No ground truth exists for these in this project (it would need e.g. a breath hydrogen test), so they are hypotheses to look at, not results.":
        "Scores Z de MQ-8 plus MQ-3 (fermentation intestinale) et de MQ-135 (renouvellement des protéines). Aucune vérité terrain n'existe pour ces indices dans ce projet (il faudrait par exemple un test d'hydrogène respiratoire) : ce sont des hypothèses à examiner, pas des résultats.",
    # --- device link
    "Real device link": "Liaison avec l'appareil réel",
    "Connect to the real ESP32, or to `python -m emulator.mqtt_device`, through your MQTT broker. Start labelled runs from here and save every incoming run. Labels come from the sidebar.":
        "Connectez-vous à l'ESP32 réel, ou à `python -m emulator.mqtt_device`, via votre courtier MQTT. Lancez des essais étiquetés d'ici et enregistrez chaque essai reçu. Les étiquettes viennent de la barre latérale.",
    "Broker host": "Hôte du courtier", "Port": "Port", "Device id": "Identifiant de l'appareil", "Save incoming runs to": "Enregistrer les essais reçus dans",
    "Connect": "Se connecter", "Disconnect": "Se déconnecter", "Not connected.": "Non connecté.",
    "No anomaly detected in the live readings.": "Aucune anomalie détectée dans les mesures en direct.",
    "Waiting for live readings (the device sends them once per second).": "En attente des mesures en direct (l'appareil les envoie une fois par seconde).",
    "Sensor health (live)": "État des capteurs (en direct)", "Last received run": "Dernier essai reçu",
    "Start run on the device": "Lancer un essai sur l'appareil", "Broker": "Courtier", "Device state": "État de l'appareil",
    "Last heard": "Dernier signal", "Runs received": "Essais reçus", "connected": "connecté", "waiting": "en attente",
    "no message yet": "aucun message", "never": "jamais",
    # --- help
    "What each sensor measures": "Ce que mesure chaque capteur", "Name in the app": "Nom dans l'application", "Reacts to": "Réagit à",
    "The chips are cross-sensitive: every one reacts a little to every gas. That is why the model looks at the pattern of all four, not at one sensor.":
        "Les puces sont à sensibilité croisée : chacune réagit un peu à tous les gaz. C'est pourquoi le modèle regarde le profil des quatre capteurs, et non un seul.",
    "How this maps to the real hardware": "Correspondance avec le vrai matériel",
    # --- alert titles and details (templates)
    "Sensors are warming up": "Les capteurs chauffent",
    "Readings are not reliable until the heaters have settled (about 5 minutes on real hardware).":
        "Les mesures ne sont pas fiables tant que les résistances chauffantes ne sont pas stabilisées (environ 5 minutes sur le vrai matériel).",
    "{} sensor: no valid signal": "Capteur {} : aucun signal valide",
    "Its voltage is {} V, at the limit of the converter. Check the wire, the load resistor and the divider, or the sensor may be dead.":
        "Sa tension est de {} V, à la limite du convertisseur. Vérifiez le fil, la résistance de charge et le diviseur, ou le capteur est peut-être mort.",
    "{} sensor: flat line": "Capteur {} : ligne plate",
    "The reading has not changed for {} s while other sensors move. It may be stuck or disconnected.":
        "La mesure n'a pas changé depuis {} s alors que les autres capteurs bougent. Il est peut-être bloqué ou débranché.",
    "{} sensor: noisy signal": "Capteur {} : signal bruité",
    "Noise is {} (normal is about 0.3%). Check the wiring, the power supply and nearby motors.":
        "Le bruit est de {} (la normale est d'environ 0,3 %). Vérifiez le câblage, l'alimentation et les moteurs proches.",
    "{}: high level in the chamber": "{} : niveau élevé dans la chambre",
    "Relative response {} while idle (leak or contaminated air). {}": "Réponse relative {} au repos (fuite ou air contaminé). {}",
    "{}: detected while idle": "{} : détecté au repos",
    "Relative response {}. The chamber should be in clean air: look for a leak, solvent or contaminated air.":
        "Réponse relative {}. La chambre devrait être en air propre : cherchez une fuite, un solvant ou de l'air contaminé.",
    "{}: rising fast": "{} : hausse rapide",
    "Response up by {} in 10 s. Sudden release near the device. {}": "Réponse en hausse de {} en 10 s. Dégagement soudain près de l'appareil. {}",
    "{} sensor: saturated": "Capteur {} : saturé",
    "The reading is at its limit, so it is no longer proportional to the gas. Use a weaker sample.":
        "La mesure est à sa limite : elle n'est plus proportionnelle au gaz. Utilisez un échantillon plus faible.",
    "Peak response {}. Use a weaker sample or a shorter dose.": "Réponse maximale {}. Utilisez un échantillon plus faible ou une dose plus courte.",
    "{}: clean-air reference moved {}": "{} : la référence d'air propre a bougé de {}",
    "Compared with the first reference. Contaminated room air, a wet sensor or strong drift. Re-run the purge in clean air.":
        "Par rapport à la première référence. Air ambiant contaminé, capteur humide ou forte dérive. Relancez la purge en air propre.",
    "{} sensor: baseline drifting": "Capteur {} : dérive de la ligne de base",
    "About {} % per hour. Models trained on earlier days will degrade. Use a daily clean-air reference.":
        "Environ {} % par heure. Les modèles entraînés les jours précédents se dégraderont. Utilisez une référence d'air propre quotidienne.",
    "Chamber is very humid": "La chambre est très humide",
    "{} % relative humidity while idle. Condensation lowers sensor sensitivity. Purge longer or dry the tubing.":
        "{} % d'humidité relative au repos. La condensation réduit la sensibilité des capteurs. Purgez plus longtemps ou séchez les tuyaux.",
    "Temperature out of range": "Température hors plage",
    "{} C. MQ sensors are specified for roughly -10 to 50 C and their response shifts with temperature.":
        "{} °C. Les capteurs MQ sont prévus pour environ -10 à 50 °C et leur réponse varie avec la température.",
    "Chamber did not settle after purging": "La chambre ne s'est pas stabilisée après la purge",
    "The purge ran to its time limit. Check the purge pump, tubing, a leak, or a drifting sensor.":
        "La purge est allée jusqu'à sa durée maximale. Vérifiez la pompe de purge, les tuyaux, une fuite ou un capteur en dérive.",
    "No breath detected in this run": "Aucun souffle détecté dans cet essai",
    "Humidity rose only {} % (breath normally gives 8 % or more). The person may not have exhaled into the tube, or the pump or tube is blocked. Do not use this run for training.":
        "L'humidité n'a augmenté que de {} % (le souffle donne normalement 8 % ou plus). La personne n'a peut-être pas expiré dans le tube, ou la pompe ou le tube est bouché. N'utilisez pas cet essai pour l'entraînement.",
    "{} sensor: flat during the run": "Capteur {} : plat pendant l'essai",
    "The curve never moved. Dead, stuck or disconnected sensor.": "La courbe n'a jamais bougé. Capteur mort, bloqué ou débranché.",
    "{}: baseline moved before the dose": "{} : la ligne de base a bougé avant la dose",
    "First sample is {} of the clean-air value (expected 1.00). Gas or drift between the reference and the dose.":
        "Le premier échantillon vaut {} de la valeur en air propre (attendu 1,00). Gaz ou dérive entre la référence et la dose.",
    "No sensor reacted at all": "Aucun capteur n'a réagi",
    "Blocked tube, empty bottle, weak pump or all sensors unplugged.": "Tube bouché, flacon vide, pompe faible ou tous les capteurs débranchés.",
    "The 'clean' reference reacted": "La référence « propre » a réagi",
    "{} peaked at {}. The room air or chamber is contaminated, so this reference is not clean.":
        "{} a atteint {}. L'air de la pièce ou la chambre est contaminé : cette référence n'est pas propre.",
    "{}: slow recovery": "{} : récupération lente",
    "The sensor had not returned to baseline by the end of the run. Increase the purge time between runs.":
        "Le capteur n'était pas revenu à sa ligne de base à la fin de l'essai. Augmentez la durée de purge entre les essais.",
    "Humid baseline": "Ligne de base humide", "Baseline humidity was {} %. The response will be reduced.": "L'humidité de base était de {} %. La réponse sera réduite.",
    "Unusual run: unlike the training data": "Essai inhabituel : différent des données d'entraînement",
    "Odd features: {}. Check the sensors, the sample and the settings before trusting it.":
        "Caractéristiques inhabituelles : {}. Vérifiez les capteurs, l'échantillon et les réglages avant de lui faire confiance.",
    "Possible alcohol or acetone on the breath": "Alcool ou acétone possible dans le souffle",
    "Contamination score {} (mouthwash, sanitizer, nail polish). Wait 30 minutes and repeat the measurement.":
        "Score de contamination {} (bain de bouche, gel hydroalcoolique, vernis à ongles). Attendez 30 minutes et refaites la mesure.",
    "The model is not sure": "Le modèle n'est pas sûr", "Best guess '{}' at only {}.": "Meilleure hypothèse « {} » avec seulement {}.",
    "Ammonia / air-quality gases": "Ammoniac / gaz de qualité de l'air", "Alcohol vapour": "Vapeur d'alcool",
    "Acetone / solvent vapour": "Vapeur d'acétone / de solvant",
    "irritating at high levels. Ventilate the room.": "irritant à forte dose. Aérez la pièce.",
    "flammable. Keep flames and sparks away and ventilate.": "inflammable. Éloignez flammes et étincelles et aérez.",
    "flammable gas. No flames or sparks, ventilate, find the source.": "gaz inflammable. Pas de flammes ni d'étincelles, aérez, trouvez la source.",
    "flammable and irritating. Ventilate and check for open solvents.": "inflammable et irritant. Aérez et vérifiez s'il y a des solvants ouverts.",
    "Detects": "Détecte", "value": "valeur", "fermentation_index": "indice_fermentation", "nitrogen_index": "indice_azote",
    "run_id": "id_essai", "rh_jump": "hausse_humidité", "hours_fasted": "heures_jeûne", "confounder": "perturbateur",
}


from i18n_new import NEW as _NEW  # noqa: E402

for _k, _v in _NEW.items():
    FR.setdefault(_k, _v[0])

from i18n_study import STUDY as _STUDY  # noqa: E402

for _k, _v in _STUDY.items():
    FR.setdefault(_k, _v[0])
