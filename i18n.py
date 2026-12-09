"""Language and colour theme for the Streamlit app.

tr(text)      English source text -> French when the language is French. Unknown text stays English.
              Texts with numbers use templates: "{}" marks a value, e.g. "Peak humidity {} %".
install(st)   wraps the Streamlit calls that show text (title, button, metric, tabs ...) so every
              label goes through tr() without editing each call.
theme_css(n)  CSS for the "light", "dark" and "beige" themes.
"""
import os
import re

from i18n_blocks import EN as _BLK_EN, FR as _BLK_FR, AR as _BLK_AR
from i18n_fr import FR
from i18n_ar import AR

FR.update({
    "Data origin": "Origine des données",
    "Model training source": "Source d’entraînement du modèle",
    "The run did not complete; check device state and try again.": "Le cycle ne s’est pas terminé ; vérifiez l’état du dispositif et réessayez.",
    "MQTT telemetry unavailable or stale; showing the virtual twin instead.": "Télémétrie MQTT absente ou périmée ; affichage du jumeau virtuel.",
    "Live telemetry is active. Hardware commands are in Hardware Link; virtual controls are disabled.": "Télémétrie active. Les commandes physiques sont dans Connexion matérielle ; les commandes virtuelles sont désactivées.",
    "No model trained on the selected hardware dataset. Predictions are disabled.": "Aucun modèle entraîné sur les données matérielles sélectionnées. Prédictions désactivées.",
})
AR.update({
    "Data origin": "مصدر البيانات",
    "Model training source": "مصدر تدريب النموذج",
    "The run did not complete; check device state and try again.": "لم تكتمل الدورة؛ تحقق من حالة الجهاز وأعد المحاولة.",
    "MQTT telemetry unavailable or stale; showing the virtual twin instead.": "بيانات MQTT غير متاحة أو قديمة؛ يتم عرض التوأم الافتراضي.",
    "Live telemetry is active. Hardware commands are in Hardware Link; virtual controls are disabled.": "القياسات الحية نشطة. أوامر الجهاز في الاتصال بالأجهزة؛ تم تعطيل التحكم الافتراضي.",
    "No model trained on the selected hardware dataset. Predictions are disabled.": "لا يوجد نموذج مدرب على بيانات الجهاز المحددة. التنبؤات معطلة.",
})
LANGS = {"en": "English", "fr": "Français", "ar": "العربية"}
DICTS = {"fr": FR, "ar": AR}
_BLOCKS = {"en": _BLK_EN, "fr": _BLK_FR, "ar": _BLK_AR}
RTL = ("ar",)
THEMES = {"light": "Light", "dark": "Dark", "beige": "Beige"}
_state = {"lang": "en"}
_templates = {}


def _compile():
    for code, d in DICTS.items():
        lst = []
        for k, v in d.items():
            if "{}" in k:
                pat = "^" + re.escape(k).replace(r"\{\}", "(.+?)") + "$"
                lst.append((re.compile(pat, re.S), v))
        lst.sort(key=lambda kv: -len(kv[0].pattern))
        _templates[code] = lst


_compile()
_LOG = os.environ.get("ENOSE_I18N_LOG")
_seen = set()


def set_lang(code):
    _state["lang"] = code if code in LANGS else "en"


def lang():
    return _state["lang"]


def _log(s):
    if _LOG and s not in _seen:
        _seen.add(s)
        with open(_LOG, "a", encoding="utf-8") as f:
            f.write(s.replace("\n", "\\n") + "\n")


def block(name):
    """Long Markdown blocks (tables, help) in the current language."""
    return _BLOCKS.get(_state["lang"], _BLK_EN)[name]


def _tr_list(g):
    """A captured value: translate it whole, or item by item when it is a comma list (a, b)."""
    if ", " in g and g not in DICTS[_state["lang"]]:
        return ", ".join(tr(x) for x in g.split(", "))
    return tr(g)


def tr(text):
    if not isinstance(text, str) or not text.strip():
        return text
    code = _state["lang"]
    if code == "en":
        return text
    d = DICTS[code]
    if text in d:
        return d[text]
    for rx, out in _templates[code]:
        m = rx.match(text)
        if m:
            parts = [_tr_list(g) for g in m.groups()]
            for p in parts:
                out = out.replace("{}", str(p), 1)
            return out
    _log(f"{code}\t{text}")        # untranslated: lets us find gaps (set ENOSE_I18N_LOG to a file)
    return text


# calls whose first positional argument is the visible text, plus keyword arguments that are text too
_FIRST = ("title", "header", "subheader", "caption", "markdown", "write", "info", "warning", "error", "success",
          "button", "toggle", "checkbox", "download_button", "metric", "text_input", "number_input", "slider",
          "select_slider", "selectbox", "radio", "multiselect", "date_input", "expander", "progress", "text_area")
_KW = ("label", "help", "body", "delta", "text", "placeholder", "caption")


def install(st):
    """Idempotent. Patches the DeltaGenerator class (covers st.* and st.sidebar.*)."""
    from streamlit.delta_generator import DeltaGenerator as DG
    if getattr(DG, "_enose_i18n", False):
        return
    DG._enose_i18n = True

    def wrap(fn, first):
        def inner(self, *a, **k):
            if first and a:
                a = (tr(a[0]),) + a[1:]
            if fn.__name__ == "metric" and len(a) > 2:
                a = a[:2] + (tr(a[2]),) + a[3:]
            for key in _KW:
                if isinstance(k.get(key), str):
                    k[key] = tr(k[key])
            if fn.__name__ in ("radio", "selectbox", "multiselect", "select_slider") and k.get("format_func") is None:
                k["format_func"] = str
            if "format_func" in k and k["format_func"] is not None:
                f0 = k["format_func"]
                k["format_func"] = lambda x, f0=f0: tr(str(f0(x)))
            return fn(self, *a, **k)
        inner.__name__ = fn.__name__
        inner.__doc__ = fn.__doc__
        return inner

    for name in _FIRST:
        if hasattr(DG, name):
            setattr(DG, name, wrap(getattr(DG, name), True))
    import pandas as pd

    def tr_frame(obj):
        """Translate column names (and short categorical values) of a table or chart input."""
        if _state["lang"] == "en" or not isinstance(obj, pd.DataFrame):
            return obj
        df = obj.copy()
        df.columns = [tr(c) if isinstance(c, str) else c for c in df.columns]
        if df.index.dtype == object:
            df.index = [tr(i) if isinstance(i, str) else i for i in df.index]
        for c in df.columns:
            if df[c].dtype == object and 0 < df[c].nunique() <= 12:
                df[c] = df[c].map(lambda v: tr(v) if isinstance(v, str) else v)
        return df

    for name in ("dataframe", "line_chart", "bar_chart"):
        orig = getattr(DG, name)

        def mk(orig):
            def inner(self, data=None, *a, **k):
                return orig(self, tr_frame(data), *a, **k)
            inner.__name__ = orig.__name__
            return inner
        setattr(DG, name, mk(orig))
    tabs0 = DG.tabs

    def tabs(self, labels, *a, **k):
        return tabs0(self, [tr(x) for x in labels], *a, **k)
    DG.tabs = tabs
    # module-level aliases (st.title etc.) were bound to the originals at import time
    for name in list(_FIRST) + ["tabs", "dataframe", "line_chart", "bar_chart"]:
        if hasattr(DG, name) and hasattr(st, name):
            setattr(st, name, getattr(st._main, name))
    sp0, toast0 = st.spinner, st.toast
    st.spinner = lambda text="In progress...", *a, **k: sp0(tr(text), *a, **k)
    st.toast = lambda body, *a, **k: toast0(tr(body), *a, **k)


def rtl_css():
    """Right-to-left layout for Arabic."""
    return ("<style>.stApp,[data-testid=stSidebar],[data-testid=stMarkdownContainer],[data-testid=stMetric],"
            "[data-testid=stAlert],[data-testid=stExpander]{direction:rtl;text-align:right}"
            "[data-testid=stDataFrame],.stCode,code,pre,svg,canvas{direction:ltr;text-align:left}"
            "[data-testid=stTabs] [role=tablist]{direction:rtl}</style>")


def theme_css(name):
    if name == "dark":
        return ("<style>html,body{background:#000!important}"
                ".stApp{filter:invert(1) hue-rotate(180deg)}"
                ".stApp img,.stApp video,.stApp iframe{filter:invert(1) hue-rotate(180deg)}</style>")
    if name == "beige":
        return ("<style>.stApp{background:#f3ead7;color:#3b2f1e;filter:sepia(.28) saturate(1.05)}"
                "[data-testid=stSidebar]{background:#e9dcc0}"
                "[data-testid=stHeader]{background:#f3ead7}"
                "[data-baseweb=input],[data-baseweb=select]>div,[data-baseweb=textarea]{background:#fbf5e6!important}"
                "</style>")
    return "<style>.stApp{filter:none}</style>"
