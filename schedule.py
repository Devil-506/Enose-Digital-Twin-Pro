"""Volunteer-session helper: a randomised, balanced schedule, a printable session log, and DRAFT information sheet + consent form.

The documents are drafts for discussion. They must be reviewed and approved by the supervisor and the ethics committee
before any real volunteer is asked to sign anything.
"""
import datetime as dt
import math
import random

import pandas as pd

CLOCKS = ["08:00", "10:00", "15:00"]
LOG_COLUMNS = ["run_id", "subject", "day", "label", "hours_fasted", "coffee_h_ago", "mouthwash_h_ago", "confounder", "notes"]


def make_schedule(n_subjects=6, n_days=6, start="2026-12-07", clocks=CLOCKS, max_per_slot=2, seed=0, step_min=20):
    """One row per session. Every subject has the same number of 'normal' and 'skipped breakfast' days (+-1), the days are
    assigned at random, and at most `max_per_slot` people are in the room at the same time (later ones start step_min later)."""
    rng = random.Random(seed)
    day0 = dt.date.fromisoformat(start)
    subjects = [f"S{i + 1}" for i in range(n_subjects)]
    types = {}
    for s_ in subjects:
        n_skip = n_days // 2 + (1 if n_days % 2 and rng.random() < 0.5 else 0)
        t = ["skip breakfast"] * n_skip + ["normal"] * (n_days - n_skip)
        rng.shuffle(t)
        types[s_] = t
    rows = []
    for d in range(n_days):
        date = day0 + dt.timedelta(days=d)
        for clock in clocks:
            order = subjects[:]
            rng.shuffle(order)
            for k, s_ in enumerate(order):
                h, m = map(int, clock.split(":"))
                start_min = h * 60 + m + (k // max_per_slot) * step_min
                rows.append({"date": date.isoformat(), "time": f"{start_min // 60:02d}:{start_min % 60:02d}", "subject": s_,
                             "day type": types[s_][d], "slot": clock})
    df = pd.DataFrame(rows).sort_values(["date", "time", "subject"]).reset_index(drop=True)
    df["instructions"] = df["day type"].map(
        {"normal": "Eat breakfast as usual (about 08:30). No mouthwash, gum, coffee or smoking for 1 hour before the session.",
         "skip breakfast": "No breakfast and no coffee. Water only. No mouthwash, gum or smoking for 1 hour before the session."})
    return df


def check_schedule(df, max_per_slot=2):
    """Problems found in a schedule (empty list = fine)."""
    issues = []
    for s_, g in df.groupby("subject"):
        c = g.drop_duplicates("date")["day type"].value_counts()
        if abs(c.get("normal", 0) - c.get("skip breakfast", 0)) > 1:
            issues.append(f"{s_}: unbalanced day types {dict(c)}")
    for (date, clock), g in df.groupby(["date", "slot"]):
        if g.groupby("time").size().max() > max_per_slot:
            issues.append(f"{date} {clock}: more than {max_per_slot} people at once")
        if g["subject"].nunique() != len(g):
            issues.append(f"{date} {clock}: a subject twice")
    return issues


def session_log_csv(schedule):
    """Printable session log: one row per planned session, with empty columns for the lab notes (feeds attach_labels.py)."""
    log = pd.DataFrame({"run_id": "", "subject": schedule["subject"], "day": schedule["date"], "label": "",
                        "hours_fasted": "", "coffee_h_ago": "", "mouthwash_h_ago": "", "confounder": "",
                        "notes": schedule["time"] + " " + schedule["day type"]})
    return log[LOG_COLUMNS].to_csv(index=False)


DRAFT = {
    "en": """# DRAFT - Information sheet and consent form
**This is a draft to discuss with your supervisor. It must be reviewed and approved by the ethics committee before use.**

## What is this study?
A student project tests a low-cost sensor device that measures patterns of gases in exhaled breath. It is a **research prototype**:
it gives **no medical result** and **cannot diagnose anything**.

## What would you do?
- Breathe out gently into a tube for about one minute, three times a day (about 08:00, 10:00 and 15:00), on several days.
- On some days skip breakfast (water only) so that we can compare fasting and non-fasting breath.
- For 1 hour before each session: no mouthwash, chewing gum, coffee or smoking.

## Risks and benefits
There is no known risk beyond normal breathing. There is no direct benefit to you. You can stop at any moment without giving a reason.

## Your data
You are identified only by a code (for example S3), not by your name. The list linking codes to names, if any, is kept separately by the
researcher and destroyed at the end of the project. Breath measurements are stored on the researcher's computer and used only for this project.
You can ask for your data to be deleted until the results are analysed.

## Contact
Researcher: ____________________   Supervisor: ____________________

## Consent
I have read (or had read to me) this information. I had the chance to ask questions. I agree to take part voluntarily and I know I can withdraw at any time.

Name: ____________________   Code: ______   Signature: ____________________   Date: __________
""",
    "fr": """# BROUILLON - Fiche d'information et formulaire de consentement
**Ceci est un brouillon à discuter avec votre encadrant. Il doit être relu et approuvé par le comité d'éthique avant tout usage.**

## De quoi s'agit-il ?
Un projet d'étudiant teste un appareil à capteurs peu coûteux qui mesure des profils de gaz dans l'air expiré. C'est un **prototype de recherche** :
il ne donne **aucun résultat médical** et **ne peut rien diagnostiquer**.

## Que feriez-vous ?
- Expirer doucement dans un tube pendant environ une minute, trois fois par jour (vers 08h00, 10h00 et 15h00), pendant plusieurs jours.
- Certains jours, sauter le petit-déjeuner (eau uniquement) afin de comparer le souffle à jeun et non à jeun.
- Pendant 1 heure avant chaque séance : pas de bain de bouche, de chewing-gum, de café ni de cigarette.

## Risques et bénéfices
Il n'y a pas d'autre risque connu que la respiration normale. Il n'y a pas de bénéfice direct pour vous. Vous pouvez arrêter à tout moment sans donner de raison.

## Vos données
Vous êtes identifié uniquement par un code (par exemple S3), pas par votre nom. La liste qui relie les codes aux noms, s'il y en a une, est conservée
séparément par le chercheur et détruite à la fin du projet. Les mesures sont stockées sur l'ordinateur du chercheur et utilisées uniquement pour ce projet.
Vous pouvez demander la suppression de vos données jusqu'à l'analyse des résultats.

## Contact
Chercheur : ____________________   Encadrant : ____________________

## Consentement
J'ai lu (ou on m'a lu) ces informations. J'ai pu poser des questions. J'accepte de participer volontairement et je sais que je peux me retirer à tout moment.

Nom : ____________________   Code : ______   Signature : ____________________   Date : __________
""",
    "ar": """# مسودة - ورقة المعلومات واستمارة الموافقة
**هذه مسودة للنقاش مع المشرف. يجب أن تراجعها وتوافق عليها لجنة الأخلاقيات قبل أي استعمال.**

## ما هذه الدراسة؟
مشروع طلابي يختبر جهازًا منخفض التكلفة بمستشعرات يقيس أنماط الغازات في هواء الزفير. هو **نموذج بحثي أولي**:
لا يعطي **أي نتيجة طبية** و**لا يستطيع تشخيص أي شيء**.

## ماذا ستفعل؟
- الزفير بلطف في أنبوب لمدة دقيقة تقريبًا، ثلاث مرات في اليوم (حوالي 08:00 و10:00 و15:00)، على مدى عدة أيام.
- في بعض الأيام تتخطى الفطور (ماء فقط) لنقارن زفير الصائم وغير الصائم.
- قبل كل جلسة بساعة: لا غسول فم ولا علكة ولا قهوة ولا تدخين.

## المخاطر والفوائد
لا توجد مخاطر معروفة غير التنفس العادي. ولا فائدة مباشرة لك. يمكنك التوقف في أي وقت دون إبداء سبب.

## بياناتك
تُعرَّف برمز فقط (مثل S3) لا باسمك. القائمة التي تربط الرموز بالأسماء، إن وُجدت، يحتفظ بها الباحث بشكل منفصل وتُتلف في نهاية المشروع. تُخزَّن القياسات على حاسوب الباحث ولا تُستعمل إلا في هذا المشروع.
يمكنك طلب حذف بياناتك إلى حين تحليل النتائج.

## الاتصال
الباحث: ____________________   المشرف: ____________________

## الموافقة
قرأتُ (أو قُرئ لي) هذه المعلومات وأتيحت لي فرصة طرح الأسئلة. أوافق على المشاركة طوعًا وأعلم أن بإمكاني الانسحاب في أي وقت.

الاسم: ____________________   الرمز: ______   التوقيع: ____________________   التاريخ: __________
""",
}


def consent_documents(lang="en"):
    return DRAFT.get(lang, DRAFT["en"])
