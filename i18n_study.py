"""Translations of the Study tools tab: English -> (French, Arabic). "{}" marks a value."""
STUDY = {
    "Study tools": ("Outils d'étude", "أدوات الدراسة"),
    "Tools for the real study: do the results meet the targets of the specification, which sensors are needed, how far to trust the hours band, what drift does, how to tune the simulator to real runs, and the volunteer sessions. On emulated data these are rehearsals; on real runs the same buttons give real numbers.":
        ("Outils pour l'étude réelle : les résultats atteignent-ils les objectifs du cahier des charges, quels capteurs sont nécessaires, jusqu'où se fier à la bande d'heures, ce que fait la dérive, comment régler le simulateur sur des essais réels, et les séances de volontaires. Sur des données émulées ce sont des répétitions ; sur des essais réels, les mêmes boutons donnent de vrais chiffres.",
         "أدوات للدراسة الحقيقية: هل تحقق النتائج أهداف المواصفات، وما المستشعرات الضرورية، وإلى أي حد نثق بنطاق الساعات، وماذا يفعل الانجراف، وكيف نضبط المحاكي على قياسات حقيقية، وجلسات المتطوعين. على البيانات المحاكاة هذه بروفات؛ وعلى قياسات حقيقية تعطي الأزرار نفسها أرقامًا حقيقية."),
    "Success criteria (specification)": ("Critères de réussite (cahier des charges)", "معايير النجاح (المواصفات)"),
    "Repeatability under 10% and at least 75% balanced accuracy for fed vs fasted breath, on people the model has not seen.":
        ("Répétabilité inférieure à 10 % et au moins 75 % de précision équilibrée pour souffle à jeun ou non, sur des personnes que le modèle n'a pas vues.",
         "قابلية التكرار أقل من 10٪ ودقة متوازنة لا تقل عن 75٪ للتمييز بين زفير الصائم وغير الصائم، على أشخاص لم يرهم النموذج."),
    "Repeats of the same sample": ("Répétitions du même échantillon", "عدد تكرارات العيّنة نفسها"),
    "Run the repeatability test (about 10 s)": ("Lancer le test de répétabilité (environ 10 s)", "شغّل اختبار قابلية التكرار (حوالي 10 ثوانٍ)"),
    "Collect data first. Campaign tab.": ("Collectez d'abord des données. Onglet Campagne.", "اجمع بيانات أولًا. تبويب الحملة."),
    "Spread of each sensor over the repeats (percent):": ("Dispersion de chaque capteur sur les répétitions (pourcent) :", "تشتت كل مستشعر عبر التكرارات (بالمئة):"),
    "spread (%)": ("dispersion (%)", "التشتت (٪)"),
    "Green on emulated data proves only that the pipeline works. The same table filled with real runs is the result of the project.":
        ("Du vert sur des données émulées prouve seulement que la chaîne fonctionne. Le même tableau rempli avec des essais réels est le résultat du projet.",
         "الأخضر على بيانات محاكاة لا يثبت إلا أن السلسلة تعمل. الجدول نفسه معبّأً بقياسات حقيقية هو نتيجة المشروع."),
    "criterion": ("critère", "المعيار"), "target": ("objectif", "الهدف"), "measured": ("mesuré", "المقاس"), "status": ("statut", "الحالة"),
    "pass": ("réussi", "ناجح"), "fail": ("échec", "فاشل"), "not measured": ("non mesuré", "لم يُقَس"),
    "Repeatability": ("Répétabilité", "قابلية التكرار"),
    "Fed vs fasted breath, balanced accuracy": ("Souffle à jeun ou non, précision équilibrée", "زفير صائم أو غير صائم، الدقة المتوازنة"),
    "under {}": ("moins de {}", "أقل من {}"), "at least {}": ("au moins {}", "على الأقل {}"),
    "{} (worst sensor)": ("{} (pire capteur)", "{} (أسوأ مستشعر)"),
    "Run the repeatability test below (needs the same sample many times).":
        ("Lancez le test de répétabilité ci-dessous (même échantillon plusieurs fois).", "شغّل اختبار قابلية التكرار أدناه (العيّنة نفسها مرات كثيرة)."),
    "{} repeats of {}.": ("{} répétitions de {}.", "{} تكرارًا لـ {}."),
    "Needs 16+ breath_fed / breath_fasted runs from 3+ people.": ("Nécessite 16+ essais breath_fed / breath_fasted de 3+ personnes.", "يلزم 16 قياسًا أو أكثر من breath_fed / breath_fasted من 3 أشخاص أو أكثر."),
    "{} runs, {} people, validated by subject, runs with mouthwash left out.":
        ("{} essais, {} personnes, validé par sujet, essais avec bain de bouche exclus.", "{} قياسًا، {} أشخاص، التحقق حسب الشخص، مع استبعاد قياسات غسول الفم."),
    "Worst spread over {} repeats: {}% (target under {}%).": ("Pire dispersion sur {} répétitions : {} % (objectif : moins de {} %).", "أسوأ تشتت عبر {} تكرارًا: {}٪ (الهدف أقل من {}٪)."),
    "The target is met.": ("L'objectif est atteint.", "تحقق الهدف."),
    "The target is not met: check the pump timing, the tubing and the sensor warm-up.":
        ("L'objectif n'est pas atteint : vérifiez le minutage de la pompe, les tuyaux et le préchauffage des capteurs.", "لم يتحقق الهدف: تحقق من توقيت المضخة والأنابيب وتسخين المستشعرات."),
    "The emulator has only electronic noise, so real sensors will be worse: this is the best case.":
        ("L'émulateur n'a que du bruit électronique : les vrais capteurs seront moins bons, c'est le meilleur cas.", "المحاكي فيه ضجيج إلكتروني فقط، فالمستشعرات الحقيقية ستكون أسوأ: هذه أفضل حالة."),
    # ablation
    "What does each sensor add?": ("Qu'apporte chaque capteur ?", "ماذا يضيف كل مستشعر؟"),
    "Accuracy with one sensor removed, and with each sensor alone. Useful for the budget: is the MQ-138 or another part really needed?":
        ("Précision avec un capteur retiré, et avec chaque capteur seul. Utile pour le budget : le MQ-138 ou une autre pièce est-il vraiment nécessaire ?",
         "الدقة عند إزالة مستشعر واحد، ولكل مستشعر وحده. مفيد للميزانية: هل MQ-138 أو قطعة أخرى ضروري فعلًا؟"),
    "Test the sensors one by one": ("Tester les capteurs un par un", "اختبر المستشعرات واحدًا واحدًا"),
    "all four sensors": ("les quatre capteurs", "المستشعرات الأربعة كلها"), "without {}": ("sans {}", "بدون {}"), "{} only": ("{} seul", "{} وحده"),
    "sensors used": ("capteurs utilisés", "المستشعرات المستعملة"), "n_features": ("nb de caractéristiques", "عدد الخصائص"),
    "gas identification": ("identification des gaz", "تحديد الغاز"), "fed vs fasted": ("à jeun ou non", "صائم أو غير صائم"),
    "balanced accuracy": ("précision équilibrée", "الدقة المتوازنة"), "task": ("tâche", "المهمة"),
    "For {}, {} costs {}: that sensor adds almost nothing here.": ("Pour {}, {} coûte {} : ce capteur n'apporte presque rien ici.", "بالنسبة لـ {}، {} يكلّف {}: هذا المستشعر لا يضيف شيئًا تقريبًا هنا."),
    "For {}, {} costs {}: the most useful sensor.": ("Pour {}, {} coûte {} : c'est le capteur le plus utile.", "بالنسبة لـ {}، {} يكلّف {}: هو أنفع مستشعر."),
    "This is on emulated data: the emulator decides which sensors matter, so repeat it on real data before dropping any part.":
        ("Ceci est sur des données émulées : l'émulateur décide quels capteurs comptent ; refaites-le sur des données réelles avant de retirer une pièce.",
         "هذا على بيانات محاكاة: المحاكي هو من يقرر أي المستشعرات مهمة، فأعد الاختبار على بيانات حقيقية قبل الاستغناء عن أي قطعة."),
    "need gas runs (Campaign, stage A) or breath_fed / breath_fasted runs (stage B)":
        ("il faut des essais de gaz (Campagne, étape A) ou breath_fed / breath_fasted (étape B)", "يلزم قياسات غازات (الحملة، المرحلة A) أو breath_fed / breath_fasted (المرحلة B)"),
    # interval
    "How far to trust the hours band": ("Jusqu'où se fier à la bande d'heures", "إلى أي حد نثق بنطاق الساعات"),
    "The band around the fasting-hours estimate is built so that it holds the truth 9 times in 10. This checks it on people the model has not seen.":
        ("La bande autour de l'estimation des heures de jeûne est construite pour contenir la vérité 9 fois sur 10. On le vérifie sur des personnes que le modèle n'a pas vues.",
         "نطاق تقدير ساعات الصيام مبني ليحتوي الحقيقة 9 مرات من 10. هنا نتحقق منه على أشخاص لم يرهم النموذج."),
    "Check the hours band": ("Vérifier la bande d'heures", "تحقق من نطاق الساعات"),
    "Covered": ("Couvert", "المغطّى"), "Promised": ("Promis", "الموعود"), "Band width": ("Largeur de la bande", "عرض النطاق"),
    "share of new people whose true hours fell inside the band": ("part des nouvelles personnes dont les vraies heures sont dans la bande", "نسبة الأشخاص الجدد الذين وقعت ساعاتهم الحقيقية داخل النطاق"),
    "The interval was built to cover {} of cases; on new people it covered {} (mean width {} h).":
        ("L'intervalle est construit pour couvrir {} des cas ; sur de nouvelles personnes il en a couvert {} (largeur moyenne {} h).", "بُني النطاق ليغطي {} من الحالات؛ وعلى أشخاص جدد غطّى {} (متوسط العرض {} ساعة)."),
    "That is honest: you can read the band as 'about 9 times in 10'.": ("C'est honnête : lisez la bande comme « environ 9 fois sur 10 ».", "هذا صادق: اقرأ النطاق على أنه «حوالي 9 مرات من 10»."),
    "It covers fewer than promised: read the band as optimistic.": ("Elle couvre moins que promis : considérez la bande comme optimiste.", "يغطي أقل من الموعود: اعتبر النطاق متفائلًا."),
    "It covers more than promised: the band is wider than it needs to be.": ("Elle couvre plus que promis : la bande est plus large que nécessaire.", "يغطي أكثر من الموعود: النطاق أعرض مما يلزم."),
    "need 30+ breath runs with hours_fasted from 4+ people (Campaign: multi-day timelines)":
        ("il faut 30+ essais de souffle avec hours_fasted de 4+ personnes (Campagne : chronologies multi-jours)", "يلزم 30 قياس زفير أو أكثر مع hours_fasted من 4 أشخاص أو أكثر (الحملة: جداول زمنية متعددة الأيام)"),
    # drift
    "Drift: is today like the first day?": ("Dérive : aujourd'hui ressemble-t-il au premier jour ?", "الانجراف: هل اليوم مثل اليوم الأول؟"),
    "Compares the clean-air runs of each day with the first day, and tests whether retraining during the study would help.":
        ("Compare les essais d'air propre de chaque jour avec le premier jour, et teste si réentraîner pendant l'étude aiderait.", "يقارن قياسات الهواء النظيف لكل يوم باليوم الأول، ويختبر هل تفيد إعادة التدريب أثناء الدراسة."),
    "Check drift and retraining": ("Vérifier la dérive et le réentraînement", "تحقق من الانجراف وإعادة التدريب"),
    "worst z": ("pire z", "أسوأ z"), "flag": ("alerte", "تنبيه"), "runs": ("essais", "القياسات"),
    "never retrained": ("jamais réentraîné", "بدون إعادة تدريب"), "retrained daily": ("réentraîné chaque jour", "إعادة تدريب يومية"),
    "accuracy on that day": ("précision ce jour-là", "الدقة في ذلك اليوم"),
    "No day looks different from the first day in the clean-air runs.": ("Aucun jour ne diffère du premier jour dans les essais d'air propre.", "لا يوجد يوم يختلف عن اليوم الأول في قياسات الهواء النظيف."),
    "{} day(s) look different from the first day ({}): measure clean air first on those days and consider retraining.":
        ("{} jour(s) diffèrent du premier jour ({}) : mesurez d'abord l'air propre ces jours-là et envisagez de réentraîner.", "{} يوم/أيام تختلف عن اليوم الأول ({}): قس الهواء النظيف أولًا في تلك الأيام وفكّر في إعادة التدريب."),
    "Never retrained: {} on later days; retrained daily: {}.": ("Jamais réentraîné : {} les jours suivants ; réentraîné chaque jour : {}.", "بدون إعادة تدريب: {} في الأيام اللاحقة؛ مع إعادة تدريب يومية: {}."),
    "Retraining pays off: schedule it.": ("Réentraîner est rentable : planifiez-le.", "إعادة التدريب مجدية: خطّط لها."),
    "Retraining changes little here, so drift is not a problem in this data.": ("Réentraîner change peu ici : la dérive n'est pas un problème dans ces données.", "إعادة التدريب لا تغيّر كثيرًا هنا، فالانجراف ليس مشكلة في هذه البيانات."),
    "need clean-air runs from 2+ days (Campaign, stage A)": ("il faut des essais d'air propre de 2+ jours (Campagne, étape A)", "يلزم قياسات هواء نظيف من يومين أو أكثر (الحملة، المرحلة A)"),
    "need runs from more days than the warm-up period": ("il faut des essais de plus de jours que la période de préchauffage", "يلزم قياسات من أيام أكثر من فترة التسخين"),
    "not enough runs per day to test": ("pas assez d'essais par jour pour tester", "عدد القياسات في اليوم غير كافٍ للاختبار"),
    # tuning
    "Tune the simulator to real runs": ("Régler le simulateur sur des essais réels", "ضبط المحاكي على قياسات حقيقية"),
    "Put the first real runs in the database (sidebar). The tool adjusts the simulated sensitivity of each sensor until the simulated peaks match the real ones. Noise, timing and drift are not tuned: compare the curves by eye afterwards.":
        ("Mettez les premiers essais réels dans la base (barre latérale). L'outil ajuste la sensibilité simulée de chaque capteur jusqu'à ce que les pics simulés correspondent aux réels. Bruit, minutage et dérive ne sont pas réglés : comparez ensuite les courbes à l'œil.",
         "ضع أولى القياسات الحقيقية في قاعدة البيانات (الشريط الجانبي). تضبط الأداة الحساسية المحاكاة لكل مستشعر حتى تطابق الذرى المحاكاة الذرى الحقيقية. الضجيج والتوقيت والانجراف لا تُضبط: قارن المنحنيات بالعين بعد ذلك."),
    "Tune to the runs in this database": ("Régler d'après les essais de cette base", "اضبط حسب قياسات قاعدة البيانات هذه"),
    "Tuning...": ("Réglage...", "جارٍ الضبط..."),
    "sensor": ("capteur", "المستشعر"), "sensitivity scale": ("échelle de sensibilité", "معامل الحساسية"), "label": ("étiquette", "الوسم"),
    "real peak": ("pic réel", "الذروة الحقيقية"), "emulator before": ("émulateur avant", "المحاكي قبل"), "emulator after": ("émulateur après", "المحاكي بعد"),
    "Real and simulated peaks, before and after": ("Pics réels et simulés, avant et après", "الذرى الحقيقية والمحاكاة، قبل وبعد"),
    "Apply to the bench": ("Appliquer à la paillasse", "طبّق على المنصة"), "Remove the tuning": ("Retirer le réglage", "أزل الضبط"),
    "The bench currently uses tuned sensitivities:": ("La paillasse utilise actuellement les sensibilités réglées :", "تستعمل المنصة حاليًا الحساسيات المضبوطة:"),
    "The average mismatch between real and simulated peaks went from {} to {} (in log terms).":
        ("L'écart moyen entre pics réels et simulés est passé de {} à {} (en termes logarithmiques).", "انخفض متوسط الفرق بين الذرى الحقيقية والمحاكاة من {} إلى {} (بالمقياس اللوغاريتمي)."),
    "Use the scales in the sidebar sliders; noise, timing and drift are not tuned, so compare the curves by eye as well.":
        ("Utilisez les échelles dans les curseurs de la barre latérale ; bruit, minutage et dérive ne sont pas réglés, comparez aussi les courbes à l'œil.",
         "استعمل المعاملات في مزلاجات الشريط الجانبي؛ الضجيج والتوقيت والانجراف لا تُضبط، فقارن المنحنيات بالعين أيضًا."),
    "need 3+ real runs of at least one label": ("il faut 3+ essais réels d'au moins une étiquette", "يلزم 3 قياسات حقيقية أو أكثر لوسم واحد على الأقل"),
    "virtual device never became READY": ("l'appareil virtuel n'est jamais devenu PRÊT", "لم يصبح الجهاز الافتراضي جاهزًا أبدًا"),
    "virtual device never finished the run": ("l'appareil virtuel n'a jamais terminé l'essai", "لم يُنهِ الجهاز الافتراضي القياس أبدًا"),
    # sessions
    "Volunteer sessions": ("Séances de volontaires", "جلسات المتطوعين"),
    "A randomised, balanced schedule (each person has as many normal days as skipped-breakfast days), a printable session log for the lab notes, and DRAFT information sheet and consent form. The drafts must be approved by the supervisor and the ethics committee before any use.":
        ("Un planning aléatoire et équilibré (chaque personne a autant de jours normaux que de jours sans petit-déjeuner), un journal de séance imprimable pour les notes de laboratoire, et un BROUILLON de fiche d'information et de consentement. Les brouillons doivent être approuvés par l'encadrant et le comité d'éthique avant tout usage.",
         "جدول عشوائي متوازن (لكل شخص عدد أيام عادية مساوٍ لأيام تخطي الفطور)، وسجل جلسات قابل للطباعة لملاحظات المخبر، ومسودة لورقة المعلومات واستمارة الموافقة. يجب أن يوافق المشرف ولجنة الأخلاقيات على المسودات قبل أي استعمال."),
    "Volunteers": ("Volontaires", "المتطوعون"), "Days": ("Jours", "الأيام"), "First day": ("Premier jour", "اليوم الأول"),
    "Max people in the room at once": ("Max. de personnes dans la salle en même temps", "أقصى عدد من الأشخاص في الغرفة معًا"),
    "Download the schedule (CSV)": ("Télécharger le planning (CSV)", "تنزيل الجدول (CSV)"),
    "Download the printable session log (CSV)": ("Télécharger le journal de séance imprimable (CSV)", "تنزيل سجل الجلسات القابل للطباعة (CSV)"),
    "Language of the draft documents": ("Langue des documents brouillons", "لغة المستندات المسودة"),
    "Download the DRAFT information sheet and consent form": ("Télécharger le BROUILLON de fiche d'information et de consentement", "تنزيل مسودة ورقة المعلومات واستمارة الموافقة"),
    "Preview of the draft": ("Aperçu du brouillon", "معاينة المسودة"),
    "Schedule checked: balanced days, nobody twice, room not over-full.": ("Planning vérifié : jours équilibrés, personne en double, salle non surchargée.", "تم فحص الجدول: أيام متوازنة، لا أحد مرتين، الغرفة غير مزدحمة."),
    "date": ("date", "التاريخ"), "time": ("heure", "الوقت"), "subject": ("sujet", "الشخص"), "day type": ("type de jour", "نوع اليوم"),
    "slot": ("créneau", "الفترة"), "instructions": ("consignes", "التعليمات"),
    "normal": ("normal", "عادي"), "skip breakfast": ("sans petit-déjeuner", "تخطي الفطور"),
    "Eat breakfast as usual (about 08:30). No mouthwash, gum, coffee or smoking for 1 hour before the session.":
        ("Petit-déjeuner comme d'habitude (vers 08h30). Pas de bain de bouche, chewing-gum, café ni cigarette pendant 1 heure avant la séance.", "تناول الفطور كالمعتاد (حوالي 08:30). لا غسول فم ولا علكة ولا قهوة ولا تدخين قبل الجلسة بساعة."),
    "No breakfast and no coffee. Water only. No mouthwash, gum or smoking for 1 hour before the session.":
        ("Pas de petit-déjeuner ni de café. Eau uniquement. Pas de bain de bouche, chewing-gum ni cigarette pendant 1 heure avant la séance.", "لا فطور ولا قهوة. ماء فقط. لا غسول فم ولا علكة ولا تدخين قبل الجلسة بساعة."),
    "+10 s": ("+10 s", "+10 ث"), "+60 s": ("+60 s", "+60 ث"),
}
