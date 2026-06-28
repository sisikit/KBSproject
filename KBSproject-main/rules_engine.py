"""
rules_engine.py — نظام خبير نحوي بأسلوب KBS
"""

# =====================================================================
# FACTS
# =====================================================================

FACTS = {
    "gender":  {'m': "مذكر", 'f': "مؤنث"},
    "number":  {'s': "مفرد", 'd': "مثنى", 'p': "جمع"},
    "person":  {'1': "متكلم", '2': "مخاطب", '3': "غائب"},
    "voice":   {'a': "مبني للمعلوم", 'p': "مبني للمجهول"},
    "nominal_pos": {'noun', 'adj', 'noun_prop'},
    "non_human_objects": {
        "التفاحة", "تفاحة", "الخبز", "خبز", "الدرس", "درس",
        "الماء", "ماء", "الكتاب", "كتاب"
    },
    "nasib_particles": {"لن", "أن", "كي", "حتى", "لكي", "إذن"},
    "jazim_particles": {"لم", "لما"},
    "atf_particles":   {"و", "ف", "ثم", "أو", "أم", "بل", "لكن", "لا"},
    "kana_sisters": {
        "كان", "كانت", "أصبح", "أصبحت", "صار", "صارت",
        "ظل",  "ظلت",  "بات",  "باتت",  "أمسى", "أمست",
        "ليس", "ليست", "ما زال", "ما زالت"
    },
    "inna_sisters": {
        "إن", "أن", "كأن", "لكن", "ليت", "لعل",
        "إنّ", "أنّ", "كأنّ", "لعلّ"
    },
    "intransitive_verbs": {
        "ذهب", "رجع", "عاد", "جاء", "خرج", "وصل", "انتهى", "ابتدأ",
        "جلس", "قام", "نام", "ضحك", "بكى", "مات", "حضر", "غاب", "سافر"
    },
    "clear_particles": {
        "لم", "لما", "لن", "لا", "ما", "إن", "أن", "كي", "حتى",
        "لكي", "إذن", "قد", "سوف", "هل", "أم", "بل",
        "ليت", "لعل", "كأن", "لكن", "إنّ", "أنّ", "كأنّ", "لعلّ", "ثم", "أو",
    },
}


# =====================================================================
# RULE ENGINE
# =====================================================================

_RULES: list[dict] = []


def rule(condition, salience: int = 0):
    def decorator(fn):
        _RULES.append({"salience": salience, "condition": condition, "fn": fn})
        _RULES.sort(key=lambda r: r["salience"], reverse=True)
        return fn
    return decorator


def _infer(state: dict, feat: dict):
    for r in _RULES:
        if r["condition"](state, feat):
            result = r["fn"](state, feat)
            if result is not None:
                return result
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"غير محدد ({feat['pos']})"}


# =====================================================================
# HELPERS
# =====================================================================

def _voice_str(feat: dict) -> str:
    v = FACTS["voice"].get(feat['vox'], "")
    return f" ({v})" if v else ""


def _starts_with_and_al(word: str, letter: str) -> bool:
    return (word[0] == letter
            and not word.startswith('ال')
            and word[1:].startswith('ال'))


def _looks_like_verb(feat: dict) -> bool:
    return feat.get('aspect') in ('p', 'i', 'c')


def _is_clear_particle(feat: dict) -> bool:
    return (
        feat['word'] in FACTS["clear_particles"]
        or feat['pos'] in ('prep', 'conj', 'part', 'conj_sub', 'interrog_part')
    )


def _is_likely_past_verb_by_position(state: dict, feat: dict) -> bool:
    if not state['first_word']:                    return False
    if state['has_verb'] or state['has_subject']:  return False
    if _looks_like_verb(feat):                     return False
    if _is_clear_particle(feat):                   return False
    if feat['word'].startswith('ال'):              return False
    if feat['word'] in FACTS["kana_sisters"]:      return False
    if feat['word'] in FACTS["inna_sisters"]:      return False
    if feat['cas'] == 'u':                         return False
    return True


def _could_be_naat(state: dict, feat: dict) -> bool:
    """
    هل هذه الكلمة نعت للاسم السابق؟

    القاعدة الوحيدة الموثوقة:
      pos=adj صريح من CAMeL = نعت دائماً.

    للأسماء المعرّفة بـ (ال) التي يُرجعها CAMeL pos=noun:
      نقبلها نعتاً فقط في السياق الاسمي (لا فعلية مكتملة)
      وفقط حين تطابق cas الإعراب السابق بشكل لا لبس فيه:
        - بعد فاعل:   نقبل cas=u  فقط إذا لم يكن الفعل متعدياً بعد
        - بعد مبتدأ:  نقبل cas=u  دائماً (لأن المفعول لا يكون هنا)
        - بعد مجرور:  نقبل cas=g  دائماً
        - بعد منصوب:  نقبل cas=a  دائماً

    الشرط الأساسي: noun_slot_just_filled=True (سبق اسم موصوف).
    """
    if not state.get('noun_slot_just_filled'):
        return False
    if feat['pos'] not in FACTS["nominal_pos"]:
        return False

    # pos=adj صريح = نعت بلا شروط إضافية
    if feat['pos'] == 'adj':
        return True

    # للأسماء المعرّفة بـ ال: نحتاج شروطاً إضافية
    if not feat['word'].startswith('ال'):
        return False  # نكرة pos=noun لا نقبلها نعتاً أبداً

    last = state.get('last_noun_irab', '')
    cas  = feat['cas']

    # بعد فاعل: نعت مرفوع مقبول فقط إذا الفعل لازم
    # (إذا كان متعدياً فالاسم التالي مفعول به لا نعت)
    if 'فاعل' in last:
        if cas == 'u' and state.get('current_verb_word') in FACTS["intransitive_verbs"]:
            return True
        return False

    # بعد مبتدأ: نعت مرفوع — لا يوجد مفعول به في جملة اسمية
    if 'مبتدأ' in last and cas == 'u':
        return True

    # بعد اسم كان (مرفوع): نعت مرفوع
    if 'اسم كان' in last and cas == 'u':
        return True

    # بعد اسم إنّ (منصوب): نعت منصوب
    if 'اسم إنّ' in last and cas == 'a':
        return True

    # بعد مجرور: نعت مجرور
    if ('مجرور' in last or 'مضاف' in last) and cas == 'g':
        return True

    # بعد نعت سابق: نتبع إعراب النعت
    if 'نعت مرفوع' in last and cas == 'u':
        return True
    if 'نعت منصوب' in last and cas == 'a':
        return True
    if 'نعت مجرور' in last and cas == 'g':
        return True

    return False


# =====================================================================
# RULES
# =====================================================================

# ── Salience 110 ── لم / لما ─────────────────────────────────────────
@rule(condition=lambda s, f: f['word'] in FACTS["jazim_particles"], salience=110)
def rule_jazim(state, feat):
    state['next_verb_mode'] = 'j'
    return {"word": feat['word'], "diac": feat['diac'], "irab": "حرف جزم ونفي"}


# ── Salience 109 ── لن ───────────────────────────────────────────────
@rule(condition=lambda s, f: f['word'] == 'لن', salience=109)
def rule_lan(state, feat):
    state['next_verb_mode'] = 'a'
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "حرف نصب ونفي واستقبال"}


# ── Salience 108 ── لا النافية ───────────────────────────────────────
@rule(
    condition=lambda s, f: f['word'] == 'لا' and f['pos'] in ('part', 'conj', 'neg_part'),
    salience=108
)
def rule_la_nafi(state, feat):
    return {"word": feat['word'], "diac": feat['diac'], "irab": "حرف نفي"}


# ── Salience 105 ── أدوات النصب ──────────────────────────────────────
@rule(
    condition=lambda s, f: f['word'] in FACTS["nasib_particles"] and f['word'] != 'لن',
    salience=105
)
def rule_nasib_particle(state, feat):
    state['next_verb_mode'] = 'a'
    return {"word": feat['word'], "diac": feat['diac'], "irab": "حرف نصب"}


# ── Salience 100 ── تصحيح فعل الأمر ─────────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] == 'verb' and f['aspect'] == 'i'
        and f['per'] == '1' and f['word'][0] in ('ا', 'أ')
        and s.get('next_verb_mode') is None
    ),
    salience=100
)
def rule_fix_imperative(state, feat):
    feat['aspect'] = 'c'
    feat['diac']   = 'اِ' + feat['word'][1:] + 'ْ'
    return None


# ── Salience 99 ── تصحيح أول كلمة (فعل ماضٍ وُسم اسماً خطأً) ────────
@rule(condition=_is_likely_past_verb_by_position, salience=99)
def rule_fix_first_word_verb(state, feat):
    feat['pos']    = 'verb'
    feat['aspect'] = 'p'
    feat['per']    = feat.get('per', '3') if feat.get('per') in ('1','2','3') else '3'
    return None


# ── Salience 96 ── كان وأخواتها / إنّ وأخواتها ──────────────────────
@rule(condition=lambda s, f: f['word'] in FACTS["kana_sisters"], salience=96)
def rule_kana(state, feat):
    state['has_verb']          = True
    state['nawasikh_mode']     = 'kana'
    state['nawasikh_slot']     = 0
    state['nawasikh_ism_irab'] = ''
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "فعل ماضٍ ناقص مبني على الفتح من أخوات كان"}


@rule(condition=lambda s, f: f['word'] in FACTS["inna_sisters"], salience=96)
def rule_inna(state, feat):
    state['nawasikh_mode']     = 'inna'
    state['nawasikh_slot']     = 0
    state['nawasikh_ism_irab'] = ''
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "حرف نصب وتوكيد من أخوات إنّ"}


# ── Salience 94 ── اسم كان/إنّ + نعوته (بـ ال فقط) + خبرهما ─────────
#
#   slot=0 → اسم كان/إنّ  (→ slot=1)
#   slot=1 + اسم بـ ال + cas يطابق الاسم → نعت (نبقى slot=1)
#   slot=1 + أي شيء آخر  → خبر (نغلق nawasikh)
# ─────────────────────────────────────────────────────────────────────
@rule(
    condition=lambda s, f: (
        s.get('nawasikh_mode') is not None
        and f['pos'] in FACTS["nominal_pos"]
        and not s['is_majroor']
    ),
    salience=94
)
def rule_nawasikh_noun(state, feat):
    mode = state['nawasikh_mode']
    slot = state.get('nawasikh_slot', 0)

    # ── اسم كان/إنّ ──────────────────────────────────────────────────
    if slot == 0:
        state['nawasikh_slot']         = 1
        state['nawasikh_consumed']     = True
        state['noun_slot_just_filled'] = True
        if mode == 'kana':
            irab = "اسم كان مرفوع وعلامة رفعه الضمة الظاهرة"
        else:
            irab = "اسم إنّ منصوب وعلامة نصبه الفتحة الظاهرة"
        state['last_noun_irab']    = irab
        state['nawasikh_ism_irab'] = irab
        return {"word": feat['word'], "diac": feat['diac'], "irab": irab}

    # ── slot=1: نعت بـ ال فقط (النكرة = خبر مباشرة) ──────────────────
    is_al_naat = (
        feat['word'].startswith('ال')
        and _could_be_naat(state, feat)
    )
    if is_al_naat:
        state['noun_slot_just_filled'] = True
        if mode == 'kana':
            irab = "نعت مرفوع وعلامة رفعه الضمة الظاهرة"
        else:
            irab = "نعت منصوب وعلامة نصبه الفتحة الظاهرة"
        state['last_noun_irab'] = irab
        return {"word": feat['word'], "diac": feat['diac'], "irab": irab}

    # ── خبر كان/إنّ ──────────────────────────────────────────────────
    state['nawasikh_mode']         = None
    state['nawasikh_slot']         = 0
    state['noun_slot_just_filled'] = True
    state['nawasikh_just_closed']  = True
    if mode == 'kana':
        irab = "خبر كان منصوب وعلامة نصبه الفتحة الظاهرة"
    else:
        irab = "خبر إنّ مرفوع وعلامة رفعه الضمة الظاهرة"
    state['last_noun_irab'] = irab
    return {"word": feat['word'], "diac": feat['diac'], "irab": irab}


# ── Salience 93 ── حروف العطف المنفصلة ──────────────────────────────
@rule(
    condition=lambda s, f: (
        f['word'] in FACTS["atf_particles"]
        and f['pos'] in ('conj', 'part', 'conj_sub')
    ),
    salience=93
)
def rule_atf_particle(state, feat):
    state['next_is_matuf'] = True
    return {"word": feat['word'], "diac": feat['diac'], "irab": "حرف عطف"}


# ── Salience 92 ── الواو/الفاء المتصلة بالاسم ───────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and f['word'][0] in ('و', 'ف')
        and len(f['word']) > 1
        and s.get('last_noun_irab') is not None
    ),
    salience=92
)
def rule_atf_attached(state, feat):
    atf_letter = 'الواو' if feat['word'][0] == 'و' else 'الفاء'
    rest = feat['word'][1:]
    # نُفضّل إعراب اسم كان/إنّ على آخر إعراب (قد يكون مجروراً)
    ref = state.get('nawasikh_ism_irab') or state.get('last_noun_irab', '')

    if ('فاعل'  in ref or 'مبتدأ' in ref
            or 'اسم كان' in ref
            or ('خبر' in ref and 'منصوب' not in ref)
            or 'معطوف مرفوع' in ref or 'نعت مرفوع' in ref):
        irab_rest = "معطوف مرفوع وعلامة رفعه الضمة الظاهرة"
    elif ('مفعول' in ref or 'منصوب' in ref
            or 'اسم إنّ' in ref
            or 'معطوف منصوب' in ref or 'نعت منصوب' in ref):
        irab_rest = "معطوف منصوب وعلامة نصبه الفتحة الظاهرة"
    elif ('مجرور' in ref or 'مضاف' in ref
            or 'معطوف مجرور' in ref or 'نعت مجرور' in ref):
        irab_rest = "معطوف مجرور وعلامة جره الكسرة الظاهرة"
    else:
        irab_rest = "معطوف تابع لما قبله"

    state['last_noun_irab'] = irab_rest
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"({atf_letter}) حرف عطف، و{rest}: {irab_rest}"}


# ── Salience 91 ── حروف الجر المنفصلة ───────────────────────────────
@rule(condition=lambda s, f: f['pos'] == 'prep', salience=91)
def rule_prep(state, feat):
    state['is_majroor'] = True
    return {"word": feat['word'], "diac": feat['diac'], "irab": "حرف جر"}


# ── Salience 86 ── المضاف إليه ───────────────────────────────────────
@rule(
    condition=lambda s, f: (
        s.get('next_is_mudaf_ilayh')
        and f['pos'] in FACTS["nominal_pos"]
        and not s.get('next_is_matuf')
        and f['cas'] == 'g'
    ),
    salience=86
)
def rule_mudaf_ilayh(state, feat):
    state['next_is_mudaf_ilayh']   = False
    state['has_object']            = True
    state['noun_slot_just_filled'] = True
    state['last_noun_irab']        = "مضاف إليه مجرور وعلامة جره الكسرة الظاهرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "مضاف إليه مجرور وعلامة جره الكسرة الظاهرة"}


# ── Salience 85 ── الاسم/الضمير بعد حرف جر ──────────────────────────
@rule(
    condition=lambda s, f: s['is_majroor'] and f['pos'] in FACTS["nominal_pos"],
    salience=85
)
def rule_noun_after_prep(state, feat):
    state['is_majroor']            = False
    state['has_object']            = True
    state['noun_slot_just_filled'] = True
    irab = "اسم مجرور وعلامة جره الكسرة الظاهرة"
    if state.get('nawasikh_mode') and state.get('nawasikh_slot') == 1:
        state['nawasikh_mode'] = None
        state['nawasikh_slot'] = 0
        irab = "اسم مجرور وعلامة جره الكسرة الظاهرة، والجار والمجرور في محل رفع خبر"
        state['nawasikh_just_closed'] = True
    state['last_noun_irab'] = irab
    return {"word": feat['word'], "diac": feat['diac'], "irab": irab}


@rule(
    condition=lambda s, f: s['is_majroor'] and f['pos'] == 'pron',
    salience=85
)
def rule_pron_after_prep(state, feat):
    state['is_majroor'] = False
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "ضمير متصل مبني في محل جر بحرف الجر"}


# ── Salience 80-75 ── حروف الجر المتصلة ─────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and _starts_with_and_al(f['word'], 'ب')
        and f['diac'].startswith('بِ')
    ), salience=80
)
def rule_ba_al(state, feat):
    rest = feat['word'][1:]
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة الظاهرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"حرف جر (الباء)، و{rest}: اسم مجرور وعلامة جره الكسرة الظاهرة"}


@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and _starts_with_and_al(f['word'], 'ك')
        and f['diac'].startswith('كَ')
    ), salience=80
)
def rule_ka_al(state, feat):
    rest = feat['word'][1:]
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة الظاهرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"حرف جر (الكاف)، و{rest}: اسم مجرور وعلامة جره الكسرة الظاهرة"}


@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and f['word'][0] == 'ل'
        and not f['word'].startswith('ال')
        and f['word'][1:].startswith('ل')
    ), salience=80
)
def rule_lam_lam(state, feat):
    w = feat['word']
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة الظاهرة"
    return {"word": w, "diac": feat['diac'],
            "irab": f"حرف جر (اللام)، والم{w[2:]}: اسم مجرور وعلامة جره الكسرة الظاهرة"}


@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and f['word'][0] == 'ب'
        and not f['word'][1:].startswith('ال')
        and len(f['word']) > 2
        and f['diac'].startswith('بِ')
    ), salience=75
)
def rule_ba_nakira(state, feat):
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"حرف جر (الباء)، و{feat['word'][1:]}: اسم مجرور وعلامة جره الكسرة"}


@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and f['word'][0] == 'ك'
        and not f['word'][1:].startswith('ال')
        and len(f['word']) > 2
        and f['diac'].startswith('كَ')
        and f['cas'] == 'g'
    ), salience=75
)
def rule_ka_nakira(state, feat):
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"حرف جر (الكاف)، و{feat['word'][1:]}: اسم مجرور وعلامة جره الكسرة"}


@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and f['word'][0] == 'ل'
        and not f['word'].startswith('ال')
        and not f['word'][1:].startswith('ل')
        and len(f['word']) > 2
        and f['diac'].startswith('لِ')
    ), salience=75
)
def rule_lam_nakira(state, feat):
    state['has_object'] = True
    state['last_noun_irab'] = "اسم مجرور وعلامة جره الكسرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"حرف جر (اللام)، و{feat['word'][1:]}: اسم مجرور وعلامة جره الكسرة"}


# ── Salience 70 ── الأفعال ───────────────────────────────────────────
@rule(
    condition=lambda s, f: f['pos'] == 'verb' or _looks_like_verb(f),
    salience=70
)
def rule_verb(state, feat):
    vs     = _voice_str(feat)
    forced = state['forced_verb_context']
    asp    = feat['aspect']
    per    = feat['per']
    mod    = state.pop('next_verb_mode', None) or feat['mode']

    if state.get('nawasikh_mode') and state.get('nawasikh_slot') == 1:
        state['nawasikh_mode'] = None
        state['nawasikh_slot'] = 0

    had_nawasikh_subject = state.get('nawasikh_consumed', False)

    if forced == 'tu_ta' or (asp == 'p' and per in ('1', '2')):
        irab = (f"فعل ماضٍ مبني على السكون لاتصاله بتاء الفاعل{vs}،"
                " والتاء ضمير متصل في محل رفع فاعل")
        diac = (feat['diac'][:-2] + 'ْتُ' if len(feat['diac']) >= 2
                else feat['word'][:-1] + 'ْتُ')
        state['has_subject'] = True
    elif asp == 'p' and per == '3':
        irab = f"فعل ماضٍ مبني على الفتح{vs}"
        diac = feat['diac']
        state['has_subject'] = had_nawasikh_subject
    elif asp == 'i' and mod == 'u':
        irab = f"فعل مضارع مرفوع وعلامة رفعه الضمة الظاهرة{vs}"
        diac = feat['diac']
        state['has_subject'] = had_nawasikh_subject
    elif asp == 'i' and mod == 'a':
        irab = f"فعل مضارع منصوب وعلامة نصبه الفتحة الظاهرة{vs}"
        diac = feat['diac']
        state['has_subject'] = had_nawasikh_subject
    elif asp == 'i' and mod == 'j':
        irab = f"فعل مضارع مجزوم وعلامة جزمه السكون{vs}"
        diac = feat['diac']
        state['has_subject'] = had_nawasikh_subject
    elif asp == 'c':
        irab = "فعل أمر مبني على السكون، والفاعل ضمير مستتر تقديره أنت"
        diac = feat['diac']
        state['has_subject'] = True
    else:
        irab = "فعل (لم يتم تصنيفه)"
        diac = feat['diac']
        state['has_subject'] = had_nawasikh_subject

    state['is_majroor']            = False
    state['has_verb']              = True
    state['has_object']            = False
    state['nawasikh_consumed']     = False
    state['nawasikh_just_closed']  = False
    state['noun_slot_just_filled'] = False
    state['nawasikh_ism_irab']     = ''
    state['current_verb_word']     = feat['word']
    return {"word": feat['word'], "diac": diac, "irab": irab}


# ── Salience 60/55 ── الضمائر ────────────────────────────────────────
@rule(condition=lambda s, f: f['pos'] == 'pron' and f['cas'] == 'u', salience=60)
def rule_pron_rafe(state, feat):
    state['has_subject'] = True
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "ضمير متصل مبني في محل رفع فاعل"}


@rule(condition=lambda s, f: f['pos'] == 'pron' and f['cas'] == 'a', salience=60)
def rule_pron_nasb(state, feat):
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "ضمير متصل مبني في محل نصب مفعول به"}


@rule(condition=lambda s, f: f['pos'] == 'pron', salience=55)
def rule_pron_fallback(state, feat):
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"ضمير (موقعه الإعرابي: {feat['cas']})"}


# ── Salience 52 ── النعت (خارج سياق النواسخ) ─────────────────────────
@rule(
    condition=lambda s, f: (
        _could_be_naat(s, f)
        and s.get('nawasikh_mode') is None
    ),
    salience=52
)
def rule_naat(state, feat):
    last = state.get('last_noun_irab', '')
    if ('فاعل'  in last or 'مبتدأ' in last
            or ('خبر' in last and 'منصوب' not in last)
            or 'اسم كان' in last or 'نعت مرفوع' in last):
        irab = "نعت مرفوع وعلامة رفعه الضمة الظاهرة"
    elif ('مفعول' in last or 'منصوب' in last or 'نعت منصوب' in last):
        irab = "نعت منصوب وعلامة نصبه الفتحة الظاهرة"
    elif ('مجرور' in last or 'نعت مجرور' in last):
        irab = "نعت مجرور وعلامة جره الكسرة الظاهرة"
    else:
        irab = "نعت تابع للمنعوت"
    state['noun_slot_just_filled'] = True
    state['last_noun_irab']        = irab
    return {"word": feat['word'], "diac": feat['diac'], "irab": irab}


# ── Salience 50 ── المبتدأ ───────────────────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and not s['has_verb']
        and not s['has_subject']
        and not s.get('nawasikh_mode')
    ),
    salience=50
)
def rule_mubtada(state, feat):
    state['has_subject']           = True
    state['noun_slot_just_filled'] = True
    state['last_noun_irab']        = "مبتدأ مرفوع وعلامة رفعه الضمة الظاهرة"
    if not feat['word'].startswith('ال'):
        state['next_is_mudaf_ilayh'] = True
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": state['last_noun_irab']}


# ── Salience 49 ── الخبر (جملة اسمية) ───────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and not s['has_verb']
        and s['has_subject']
        and not s['has_object']
        and f['cas'] != 'g'
        and not s.get('nawasikh_mode')
        and not _could_be_naat(s, f)
    ),
    salience=49
)
def rule_khabar(state, feat):
    state['has_object']            = True
    state['noun_slot_just_filled'] = True
    state['next_is_mudaf_ilayh']   = False
    state['last_noun_irab']        = "خبر مرفوع وعلامة رفعه الضمة الظاهرة"
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": state['last_noun_irab']}


# ── Salience 47 ── الحال ─────────────────────────────────────────────
def _is_hal(state, feat):
    if feat['pos'] not in FACTS["nominal_pos"]: return False
    if feat['word'].startswith('ال'):           return False
    is_mansoob = (feat['cas'] == 'a'
                  or feat['diac'].endswith('اً')
                  or feat['diac'].endswith('ةً'))
    if not is_mansoob: return False
    return (
        state.get('nawasikh_just_closed')
        or (state['has_verb'] and state['has_subject']
            and not state['has_object']
            and state.get('current_verb_word') in FACTS["intransitive_verbs"])
    )

@rule(condition=_is_hal, salience=47)
def rule_hal(state, feat):
    state['nawasikh_just_closed'] = False
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": "حال منصوب وعلامة نصبه الفتحة الظاهرة"}


# ── Salience 48 ── الفاعل ────────────────────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and s['has_verb'] and not s['has_subject']
    ),
    salience=48
)
def rule_noun_subject(state, feat):
    state['has_subject']           = True
    state['noun_slot_just_filled'] = True
    state['last_noun_irab']        = "فاعل مرفوع وعلامة رفعه الضمة الظاهرة"
    if not feat['word'].startswith('ال'):
        state['next_is_mudaf_ilayh'] = True
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": state['last_noun_irab']}


# ── Salience 45 ── المفعول به ─────────────────────────────────────────
@rule(
    condition=lambda s, f: (
        f['pos'] in FACTS["nominal_pos"]
        and s['has_verb'] and s['has_subject']
        and not _could_be_naat(s, f)
    ),
    salience=45
)
def rule_noun_object(state, feat):
    state['has_object']            = True
    state['noun_slot_just_filled'] = True
    state['last_noun_irab']        = "مفعول به منصوب وعلامة نصبه الفتحة الظاهرة"
    if not feat['word'].startswith('ال'):
        state['next_is_mudaf_ilayh'] = True
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": state['last_noun_irab']}


# ── Salience 0 ── Fallback ───────────────────────────────────────────
@rule(condition=lambda s, f: True, salience=0)
def rule_fallback(state, feat):
    state['is_majroor'] = False
    return {"word": feat['word'], "diac": feat['diac'],
            "irab": f"نوع الكلمة النحوي: {feat['pos']}"}


# =====================================================================
# CONTEXT CHECK
# =====================================================================

def _check_context_ambiguity(analyzed_features: list) -> str | None:
    if len(analyzed_features) < 2:
        return None
    w1, w2 = analyzed_features[0], analyzed_features[1]
    if (w1['pos'] == 'verb'
            and w1['word'].endswith('ت')
            and w2['word'] in FACTS["non_human_objects"]):
        return 'tu_ta'
    return None


# =====================================================================
# PUBLIC API
# =====================================================================

def apply_irab_to_sentence(analyzed_features: list) -> list:
    context_decision = _check_context_ambiguity(analyzed_features)

    state = {
        'first_word':            True,
        'has_verb':              False,
        'has_subject':           False,
        'has_object':            False,
        'forced_verb_context':   context_decision,
        'is_majroor':            False,
        'next_verb_mode':        None,
        'next_is_matuf':         False,
        'next_is_mudaf_ilayh':   False,
        'noun_slot_just_filled': False,
        'nawasikh_mode':         None,
        'nawasikh_slot':         0,
        'nawasikh_consumed':     False,
        'nawasikh_just_closed':  False,
        'nawasikh_ism_irab':     '',
        'current_verb_word':     None,
        'last_irab':             None,
        'last_noun_irab':        None,
        'outputs':               [],
    }

    def process(feat):
        result = _infer(state, feat)
        state['last_irab']  = result['irab']
        state['first_word'] = False
        state['outputs'].append(result)

    [process(feat) for feat in analyzed_features]
    return state['outputs']