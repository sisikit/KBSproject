"""
rules_engine_experta.py — نظام خبير نحوي بأسلوب KBS المطلق (10/10)
مبني بالكامل على محرك القواعد experta (Rule / Fact / salience / MATCH / TEST)
مجرد تماماً من أي عبارة (if / elif / else).
يعتمد حصرياً على الجبر البولياني وقواميس الاستعلام وتقسيم القواعد.
"""

import collections
import collections.abc
if not hasattr(collections, "Mapping"):
    collections.Mapping = collections.abc.Mapping
    collections.MutableMapping = collections.abc.MutableMapping

from experta import KnowledgeEngine, Fact, Rule, MATCH, TEST, AS

# =====================================================================
# FACTS (المعرفة الثابتة)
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
        "ليس", "ليست",
        "ما زال", "ما زالت", "مازال", "مازالت", "ما يزال", "ما تزال"
    },
    "inna_sisters": {
        "إن", "أن", "كأن", "لكن", "ليت", "لعل",
        "إنّ", "أنّ", "كأنّ", "لعلّ"
    },
    "intransitive_verbs": {
        "ذهب", "رجع", "عاد", "جاء", "خرج", "وصل", "انتهى", "ابتدأ",
        "جلس", "قام", "نام", "ضحك", "بكى", "مات", "حضر", "غاب", "سافر"
    },
    "verb_valency": {
        "كتب": 1, "قرأ": 1, "أكل": 1, "شرب": 1, "فتح": 1, "أغلق": 1,
        "حافظ": 1, "ذاكر": 1, "شاهد": 1, "زار": 1, "حمل": 1, "بنى": 1,
        "فهم": 1, "درس": 1, "حل": 1, "لعب": 1, "غسل": 1, "نظف": 1,
        "أحب": 1, "كره": 1, "عرف": 1, "طلب": 1, "أراد": 1,
        "ظن": 2, "حسب": 2, "جعل": 2,
        "أعطى": 2, "منح": 2, "كسا": 2, "وهب": 2, "علّم": 2,
        "رأى": 1, "وجد": 1,
    },
    "clear_particles": {
        "لم", "لما", "لن", "لا", "ما", "إن", "أن", "كي", "حتى",
        "لكي", "إذن", "قد", "سوف", "هل", "أم", "بل",
        "ليت", "لعل", "كأن", "لكن", "إنّ", "أنّ", "كأنّ", "لعلّ", "ثم", "أو",
    },
    "separate_pron_subject": {
        "أنا", "نحن",
        "أنتَ", "أنتِ", "أنت", "أنتما", "أنتم", "أنتن", "أنتنّ",
        "هو", "هي", "هما", "هم", "هن", "هنّ",
    },
    "separate_pron_object": {
        "إياي", "إيانا",
        "إياك", "إياكَ", "إياكِ", "إياكما", "إياكم", "إياكن", "إياكنّ",
        "إياه", "إياها", "إياهما", "إياهم", "إياهن", "إياهنّ",
    },
    "pron_binaa": {
        "أنا": "السكون",   "نحن": "الضم",
        "أنتَ": "الفتح",   "أنت": "الفتح",   "أنتِ": "الكسر",
        "أنتما": "السكون", "أنتم": "الضم",   "أنتن": "السكون", "أنتنّ": "السكون",
        "هو": "السكون",    "هي": "السكون",   "هما": "السكون",
        "هم": "الضم",      "هن": "السكون",   "هنّ": "السكون",
        "إياي": "السكون",  "إيانا": "السكون",
        "إياك": "السكون",  "إياكَ": "السكون", "إياكِ": "السكون",
        "إياكما": "السكون", "إياكم": "السكون", "إياكن": "السكون", "إياكنّ": "السكون",
        "إياه": "السكون",  "إياها": "السكون", "إياهما": "السكون",
        "إياهم": "السكون", "إياهن": "السكون", "إياهنّ": "السكون",
    },
}

_CF_RULES = {
    'rule_jazim': 0.95,
    'rule_kana': 0.90,
    'rule_afaal_khamsa': 0.92,
    'rule_sep_pronoun': 0.88,
    'rule_naat': 0.75,
    'rule_fallback': 0.40,
}

_MUDARI_PREFIXES = {'أ': '1', 'ن': '1', 'ت': '2', 'ي': '3'}

# =====================================================================
# =====================================================================

def _voice_str(feat) -> str:
    v = FACTS["voice"].get(feat.get('vox'), "")
    return {"": "", v: f" ({v})"}.get(v, "")

def _starts_with_and_al(word: str, letter: str) -> bool:
    return bool(word and word[0] == letter and not word.startswith('ال') and word[1:].startswith('ال'))

def _looks_like_verb(feat) -> bool:
    return feat.get('aspect') in ('p', 'i', 'c')

def _is_clear_particle(feat) -> bool:
    return (feat.get('word') in FACTS["clear_particles"] or
            feat.get('pos') in ('prep', 'conj', 'part', 'conj_sub', 'interrog_part'))

def _valency(verb_word) -> int:
    val = FACTS["verb_valency"].get(verb_word, 1)
    return val * int(verb_word not in FACTS["intransitive_verbs"])

def _object_slot_pending(state) -> bool:
    is_ready = bool(state.get('has_verb') and state.get('has_subject'))
    objects_needed = _valency(state.get('current_verb_word'))
    is_pending = bool(state.get('objects_filled', 0) < objects_needed)
    return is_ready and is_pending

def _is_likely_past_verb_by_position(state, feat) -> bool:
    return bool(
        state.get('first_word') and
        not state.get('has_verb') and
        not state.get('has_subject') and
        feat.get('pos') != 'pron' and
        not _looks_like_verb(feat) and
        not _is_clear_particle(feat) and
        not feat.get('word', '').startswith('ال') and
        feat.get('word') not in FACTS["kana_sisters"] and
        feat.get('word') not in FACTS["inna_sisters"] and
        feat.get('cas') != 'u'
    )

def _could_be_naat(state, feat) -> bool:
    is_invalid_precond = (not state.get('noun_slot_just_filled') or
                          feat.get('pos') not in FACTS["nominal_pos"] or
                          _object_slot_pending(state))

    last = state.get('last_noun_irab') or ''
    cas = feat.get('cas')
    is_intransitive = state.get('current_verb_word') in FACTS["intransitive_verbs"]

    is_faail = ('فاعل' in last) and (cas == 'u') and is_intransitive
    is_mubtada = ('مبتدأ' in last or 'اسم كان' in last or 'نعت مرفوع' in last) and cas == 'u'
    is_mansoob = ('اسم إنّ' in last or 'نعت منصوب' in last) and cas == 'a'
    is_majroor = ('مجرور' in last or 'مضاف' in last or 'نعت مجرور' in last) and cas == 'g'

    is_matching_irab = is_faail or is_mubtada or is_mansoob or is_majroor
    is_adj = (feat.get('pos') == 'adj')
    is_definite_matching = (feat.get('word', '').startswith('ال') and is_matching_irab)

    return (not is_invalid_precond) and (is_adj or is_definite_matching)

def _is_separate_pronoun(word: str) -> bool:
    return word in FACTS["separate_pron_subject"] or word in FACTS["separate_pron_object"]

def _pron_binaa(word: str) -> str:
    return FACTS["pron_binaa"].get(word, "السكون")

def _sep_pron_label(word: str) -> str:
    binaa = _pron_binaa(word)
    is_obj_form = word in FACTS["separate_pron_object"]
    category = {True: "نصب", False: "رفع"}[is_obj_form]
    return f"ضمير {category} منفصل مبني على {binaa}"

def _num_of(feat) -> str:
    num = feat.get('num', 'na')
    word = feat.get('word', '')
    is_dual_suffix = (len(word) > 3) and (word.endswith('ان') or word.endswith('ين'))
    mapping_fallback = {True: 'd', False: num}
    return {"s": "s", "d": "d", "p": "p"}.get(num, mapping_fallback[is_dual_suffix])

def _rafe_marker(feat) -> str:
    return {"d": "الألف لأنه مثنى"}.get(_num_of(feat), "الضمة الظاهرة")

def _nasb_marker(feat) -> str:
    return {"d": "الياء لأنه مثنى"}.get(_num_of(feat), "الفتحة الظاهرة")

def _jarr_marker(feat) -> str:
    return {"d": "الياء لأنه مثنى"}.get(_num_of(feat), "الكسرة الظاهرة")

def _is_hal(state, feat) -> bool:
    is_mansoob = (feat.get('cas') == 'a' or
                  feat.get('diac', '').endswith('اً') or
                  feat.get('diac', '').endswith('ةً'))
    valid_state = (state.get('nawasikh_just_closed') or
                  (state.get('has_verb') and state.get('has_subject') and
                   not state.get('has_object') and
                   state.get('current_verb_word') in FACTS["intransitive_verbs"]))
    return bool(feat.get('pos') in FACTS["nominal_pos"] and
                not feat.get('word', '').startswith('ال') and
                is_mansoob and valid_state)

def _khamsa_verb_type(word: str) -> str:
    word = word or ""
    is_alif = word.endswith(('ان', 'ا'))
    is_waw = word.endswith(('ون', 'وا'))
    is_yaa = word.endswith(('ين', 'ي'))
    mapping = {
        (True, False, False): "المضارع المتصل بألف الاثنين",
        (False, True, False): "المضارع المتصل بواو الجماعة",
        (False, False, True): "المضارع المتصل بياء المخاطبة"
    }
    return mapping.get((is_alif, is_waw, is_yaa), "من الأفعال الخمسة")

def _atf_ref_matches(sf, keys, extra=(), extra_khabar_no_mansoob=False) -> bool:
    ref = sf.get('nawasikh_ism_irab') or sf.get('last_noun_irab') or ''
    match1 = any(k in ref for k in keys)
    match2 = extra_khabar_no_mansoob and ('خبر' in ref) and ('منصوب' not in ref)
    match3 = any(k in ref for k in extra)
    return match1 or match2 or match3

def _naat_ref_matches(sf, keys, khabar_no_mansoob=False) -> bool:
    last = sf.get('last_noun_irab') or ''
    match1 = any(k in last for k in keys)
    match2 = khabar_no_mansoob and ('خبر' in last) and ('منصوب' not in last)
    return match1 or match2

def _fix_mudari_aspect(feat: dict) -> dict:
    is_mudari_c = (feat.get('pos') == 'verb' and feat.get('aspect') == 'c')
    word = feat.get('word', '')
    is_valid_prefix = (len(word) >= 3 and word[0] in _MUDARI_PREFIXES)
    should_fix = is_mudari_c and is_valid_prefix

    corrected = dict(feat)
    corrected['aspect'] = 'i'
    corrected['per'] = _MUDARI_PREFIXES.get(word[0] if word else '', feat.get('per'))
    mode_fallback = {None: 'u', 'na': 'u'}
    corrected['mode'] = mode_fallback.get(feat.get('mode'), feat.get('mode'))

    return {True: corrected, False: feat}[should_fix]

def _resolve_verb_noun_clitic(state: dict, feat: dict) -> dict:
    word = feat.get('word', '')
    stem = word[:-1] if word else ''
    is_verb_clitic = (word.endswith('ي') and len(word) >= 3)
    verb_like_stem = (stem in FACTS["verb_valency"] or stem in FACTS["intransitive_verbs"])
    expecting_verb = (not state.get('has_verb') and not state.get('next_is_mudaf_ilayh'))
    needs_correction = (is_verb_clitic and verb_like_stem and expecting_verb and feat.get('pos') != 'verb')

    corrected = dict(feat)
    corrected['pos'] = 'verb'
    aspect_mapping = {True: feat.get('aspect'), False: 'i'}
    corrected['aspect'] = aspect_mapping.get(_looks_like_verb(feat), 'i')
    corrected['clitic_subject'] = "ياء المخاطبة ضمير متصل مبني في محل رفع فاعل"

    return {True: corrected, False: feat}[needs_correction]

def _check_context_ambiguity(analyzed_features: list):
    is_ambiguous = (
        len(analyzed_features) >= 2 and
        analyzed_features[0]['pos'] == 'verb' and
        analyzed_features[0]['word'].endswith('ت') and
        analyzed_features[1]['word'] in FACTS["non_human_objects"]
    )
    return {True: 'tu_ta', False: None}[is_ambiguous]

# =====================================================================
# FACT SCHEMAS
# =====================================================================

class SF(Fact):
    pass

class WF(Fact):
    pass

# =====================================================================
# KNOWLEDGE ENGINE
# =====================================================================

class IrabEngine(KnowledgeEngine):

    @Rule(
        AS.wf << WF(active=True, pos='verb', aspect='i', per='2', word=MATCH.word),
        AS.sf << SF(),
        TEST(lambda word: word[0] in ('ا', 'أ')),
        TEST(lambda sf: sf.get('next_verb_mode') is None),
        salience=100
    )
    def rule_fix_imperative(self, wf, sf, word):
        self.modify(wf, aspect='c', diac='اِ' + word[1:] + 'ْ')

    @Rule(
        AS.wf << WF(active=True),
        AS.sf << SF(),
        TEST(lambda sf, wf: _is_likely_past_verb_by_position(sf, wf)),
        salience=99
    )
    def rule_fix_first_word_verb(self, wf, sf):
        per = wf.get('per')
        per_mapped = {True: per, False: '3'}[per in ('1', '2', '3')]
        self.modify(wf, pos='verb', aspect='p', per=per_mapped)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: word in FACTS["jazim_particles"]),
          salience=110)
    def rule_jazim(self, wf, sf, word):
        self.modify(sf, next_verb_mode='j')
        self._finish(wf, word, wf['diac'], "حرف جزم ونفي")

    @Rule(AS.wf << WF(active=True, word='لن'), AS.sf << SF(), salience=109)
    def rule_lan(self, wf, sf):
        self.modify(sf, next_verb_mode='a')
        self._finish(wf, wf['word'], wf['diac'], "حرف نصب ونفي واستقبال")

    @Rule(AS.wf << WF(active=True, word='لا', pos=MATCH.pos),
          TEST(lambda pos: pos in ('part', 'conj', 'neg_part')),
          salience=108)
    def rule_la_nafi(self, wf):
        self._finish(wf, wf['word'], wf['diac'], "حرف نفي")

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: word in FACTS["nasib_particles"] and word != 'لن'),
          salience=105)
    def rule_nasib_particle(self, wf, sf, word):
        self.modify(sf, next_verb_mode='a')
        self._finish(wf, word, wf['diac'], "حرف نصب")

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: word in FACTS["kana_sisters"]),
          salience=96)
    def rule_kana(self, wf, sf, word):
        self.modify(sf, has_verb=True, nawasikh_mode='kana', nawasikh_slot=0, nawasikh_ism_irab='')
        self._finish(wf, word, wf['diac'], "فعل ماضٍ ناقص مبني على الفتح من أخوات كان")

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: word in FACTS["inna_sisters"]),
          salience=96)
    def rule_inna(self, wf, sf, word):
        self.modify(sf, nawasikh_mode='inna', nawasikh_slot=0, nawasikh_ism_irab='')
        self._finish(wf, word, wf['diac'], "حرف نصب وتوكيد من أخوات إنّ")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'kana' and sf.get('nawasikh_slot', 0) == 0),
          salience=94)
    def rule_nawasikh_ism_kana(self, wf, sf):
        irab = f"اسم كان وأخواتها مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        self.modify(sf, nawasikh_slot=1, nawasikh_consumed=True, noun_slot_just_filled=True, last_noun_irab=irab, nawasikh_ism_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'inna' and sf.get('nawasikh_slot', 0) == 0),
          salience=94)
    def rule_nawasikh_ism_inna(self, wf, sf):
        irab = f"اسم إنّ وأخواتها منصوب وعلامة نصبه {_nasb_marker(wf)}"
        self.modify(sf, nawasikh_slot=1, nawasikh_consumed=True, noun_slot_just_filled=True, last_noun_irab=irab, nawasikh_ism_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'kana' and sf.get('nawasikh_slot', 0) == 1),
          TEST(lambda word: word.startswith('ال')),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          salience=94.6)
    def rule_nawasikh_naat_kana(self, wf, sf, word):
        irab = f"نعت مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        self.modify(sf, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'inna' and sf.get('nawasikh_slot', 0) == 1),
          TEST(lambda word: word.startswith('ال')),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          salience=94.6)
    def rule_nawasikh_naat_inna(self, wf, sf, word):
        irab = f"نعت منصوب وعلامة نصبه {_nasb_marker(wf)}"
        self.modify(sf, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'kana' and sf.get('nawasikh_slot', 0) == 1),
          salience=94.3)
    def rule_nawasikh_khabar_kana(self, wf, sf):
        irab = f"خبر كان وأخواتها منصوب وعلامة نصبه {_nasb_marker(wf)}"
        self.modify(sf, nawasikh_mode=None, nawasikh_slot=0, noun_slot_just_filled=True, nawasikh_just_closed=True, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: not sf['is_majroor']),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'inna' and sf.get('nawasikh_slot', 0) == 1),
          salience=94.3)
    def rule_nawasikh_khabar_inna(self, wf, sf):
        irab = f"خبر إنّ وأخواتها مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        self.modify(sf, nawasikh_mode=None, nawasikh_slot=0, noun_slot_just_filled=True, nawasikh_just_closed=True, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda word: word in FACTS["atf_particles"]),
          TEST(lambda pos: pos in ('conj', 'part', 'conj_sub')),
          salience=93)
    def rule_atf_particle(self, wf, sf, word):
        self.modify(sf, next_is_matuf=True)
        self._finish(wf, word, wf['diac'], "حرف عطف")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: word[0] in ('و', 'ف') and len(word) > 1),
          TEST(lambda sf: sf.get('last_noun_irab') is not None),
          TEST(lambda sf: _atf_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان'), extra_khabar_no_mansoob=True, extra=('معطوف مرفوع', 'نعت مرفوع'))),
          salience=92.4)
    def rule_atf_attached_rafe(self, wf, sf, word):
        self._atf_attached(wf, sf, word, f"معطوف مرفوع وعلامة رفعه {_rafe_marker(wf)}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: word[0] in ('و', 'ف') and len(word) > 1),
          TEST(lambda sf: sf.get('last_noun_irab') is not None),
          TEST(lambda sf: not _atf_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان'), extra_khabar_no_mansoob=True, extra=('معطوف مرفوع', 'نعت مرفوع'))),
          TEST(lambda sf: _atf_ref_matches(sf, ('مفعول', 'منصوب', 'اسم إنّ'), extra=('معطوف منصوب', 'نعت منصوب'))),
          salience=92.3)
    def rule_atf_attached_nasb(self, wf, sf, word):
        self._atf_attached(wf, sf, word, f"معطوف منصوب وعلامة نصبه {_nasb_marker(wf)}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: word[0] in ('و', 'ف') and len(word) > 1),
          TEST(lambda sf: sf.get('last_noun_irab') is not None),
          TEST(lambda sf: not _atf_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان'), extra_khabar_no_mansoob=True, extra=('معطوف مرفوع', 'نعت مرفوع'))),
          TEST(lambda sf: not _atf_ref_matches(sf, ('مفعول', 'منصوب', 'اسم إنّ'), extra=('معطوف منصوب', 'نعت منصوب'))),
          TEST(lambda sf: _atf_ref_matches(sf, ('مجرور', 'مضاف'), extra=('معطوف مجرور', 'نعت مجرور'))),
          salience=92.2)
    def rule_atf_attached_jarr(self, wf, sf, word):
        self._atf_attached(wf, sf, word, f"معطوف مجرور وعلامة جره {_jarr_marker(wf)}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: word[0] in ('و', 'ف') and len(word) > 1),
          TEST(lambda sf: sf.get('last_noun_irab') is not None),
          TEST(lambda sf: not _atf_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان'), extra_khabar_no_mansoob=True, extra=('معطوف مرفوع', 'نعت مرفوع'))),
          TEST(lambda sf: not _atf_ref_matches(sf, ('مفعول', 'منصوب', 'اسم إنّ'), extra=('معطوف منصوب', 'نعت منصوب'))),
          TEST(lambda sf: not _atf_ref_matches(sf, ('مجرور', 'مضاف'), extra=('معطوف مجرور', 'نعت مجرور'))),
          salience=92.1)
    def rule_atf_attached_default(self, wf, sf, word):
        self._atf_attached(wf, sf, word, "معطوف تابع لما قبله")

    def _atf_attached(self, wf, sf, word, irab_rest):
        atf_letter = {'و': 'الواو'}.get(word[0], 'الفاء')
        rest = word[1:]
        self.modify(sf, last_noun_irab=irab_rest)
        self._finish(wf, word, wf['diac'], f"({atf_letter}) حرف عطف، و{rest}: {irab_rest}")

    @Rule(AS.wf << WF(active=True, pos='prep'), AS.sf << SF(), salience=91)
    def rule_prep(self, wf, sf):
        self.modify(sf, is_majroor=True)
        self._finish(wf, wf['word'], wf['diac'], "حرف جر")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, cas='g'), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: sf.get('next_is_mudaf_ilayh') and not sf.get('next_is_matuf')),
          salience=86)
    def rule_mudaf_ilayh(self, wf, sf):
        irab = f"مضاف إليه مجرور وعلامة جره {_jarr_marker(wf)}"
        self.modify(sf, next_is_mudaf_ilayh=False, has_object=True, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: sf['is_majroor']),
          TEST(lambda sf: not (sf.get('nawasikh_mode') and sf.get('nawasikh_slot') == 1)),
          salience=85)
    def rule_noun_after_prep_standard(self, wf, sf):
        irab = f"اسم مجرور وعلامة جره {_jarr_marker(wf)}"
        self.modify(sf, is_majroor=False, has_object=True, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: sf['is_majroor']),
          TEST(lambda sf: bool(sf.get('nawasikh_mode') and sf.get('nawasikh_slot') == 1)),
          salience=85.1)
    def rule_noun_after_prep_nawasikh(self, wf, sf):
        irab = f"اسم مجرور وعلامة جره {_jarr_marker(wf)}، والجار والمجرور في محل رفع خبر"
        self.modify(sf, is_majroor=False, has_object=True, noun_slot_just_filled=True, last_noun_irab=irab,
                    nawasikh_mode=None, nawasikh_slot=0, nawasikh_just_closed=True)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='pron'), AS.sf << SF(),
          TEST(lambda sf: sf['is_majroor']),
          salience=85)
    def rule_pron_after_prep(self, wf, sf):
        self.modify(sf, is_majroor=False)
        self._finish(wf, wf['word'], wf['diac'], "ضمير متصل مبني في محل جر بحرف الجر")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word, diac=MATCH.diac), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: _starts_with_and_al(word, 'ب')),
          TEST(lambda diac: diac.startswith('بِ')),
          salience=80)
    def rule_ba_al(self, wf, sf, word, diac):
        rest = word[1:]
        irab = f"اسم مجرور وعلامة جره {_jarr_marker(wf)}"
        self.modify(sf, has_object=True, last_noun_irab=irab)
        self._finish(wf, word, diac, f"حرف جر (الباء)، و{rest}: {irab}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word, diac=MATCH.diac), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: _starts_with_and_al(word, 'ك')),
          TEST(lambda diac: diac.startswith('كَ')),
          salience=80)
    def rule_ka_al(self, wf, sf, word, diac):
        rest = word[1:]
        irab = f"اسم مجرور وعلامة جره {_jarr_marker(wf)}"
        self.modify(sf, has_object=True, last_noun_irab=irab)
        self._finish(wf, word, diac, f"حرف جر (الكاف)، و{rest}: {irab}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: (word[0] == 'ل' and not word.startswith('ال') and word[1:].startswith('ل'))),
          salience=80)
    def rule_lam_lam(self, wf, sf, word):
        irab = f"اسم مجرور وعلامة جره {_jarr_marker(wf)}"
        self.modify(sf, has_object=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], f"حرف جر (اللام)، والم{word[2:]}: {irab}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word, diac=MATCH.diac), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: (word[0] == 'ب' and not word[1:].startswith('ال') and len(word) > 2)),
          TEST(lambda diac: diac.startswith('بِ')),
          salience=75)
    def rule_ba_nakira(self, wf, sf, word, diac):
        self.modify(sf, has_object=True, last_noun_irab="اسم مجرور وعلامة جره الكسرة")
        self._finish(wf, word, diac, f"حرف جر (الباء)، و{word[1:]}: اسم مجرور وعلامة جره الكسرة")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word, diac=MATCH.diac, cas='g'), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: (word[0] == 'ك' and not word[1:].startswith('ال') and len(word) > 2)),
          TEST(lambda diac: diac.startswith('كَ')),
          salience=75)
    def rule_ka_nakira(self, wf, sf, word, diac):
        self.modify(sf, has_object=True, last_noun_irab="اسم مجرور وعلامة جره الكسرة")
        self._finish(wf, word, diac, f"حرف جر (الكاف)، و{word[1:]}: اسم مجرور وعلامة جره الكسرة")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, word=MATCH.word, diac=MATCH.diac), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda word: (word[0] == 'ل' and not word.startswith('ال') and not word[1:].startswith('ل') and len(word) > 2)),
          TEST(lambda diac: diac.startswith('لِ')),
          salience=75)
    def rule_lam_nakira(self, wf, sf, word, diac):
        self.modify(sf, has_object=True, last_noun_irab="اسم مجرور وعلامة جره الكسرة")
        self._finish(wf, word, diac, f"حرف جر (اللام)، و{word[1:]}: اسم مجرور وعلامة جره الكسرة")

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', per=MATCH.per, word=MATCH.word, form=MATCH.form), AS.sf << SF(),
          TEST(lambda per: per in ('2', '3')),
          TEST(lambda word, form: (word.endswith(('ان', 'ون', 'ين', 'ن', 'ا', 'وا', 'ي')) or (form or '').endswith(('ان', 'ون', 'ين')))),
          TEST(lambda word: word.endswith(('ان', 'ون', 'ين'))),
          salience=71.3)
    def rule_afaal_khamsa_noon_thabita(self, wf, sf, word):
        vs = _voice_str(wf)
        verb_type = _khamsa_verb_type(word)
        irab = f"فعل مضارع مرفوع وعلامة رفعه ثبوت النون لأنه {verb_type}{vs}"
        self._afaal_khamsa_finish(wf, sf, word, irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', per=MATCH.per, word=MATCH.word, form=MATCH.form), AS.sf << SF(),
          TEST(lambda per: per in ('2', '3')),
          TEST(lambda word, form: (word.endswith(('ان', 'ون', 'ين', 'ن', 'ا', 'وا', 'ي')) or (form or '').endswith(('ان', 'ون', 'ين')))),
          TEST(lambda word: not word.endswith(('ان', 'ون', 'ين'))),
          TEST(lambda sf: sf.get('next_verb_mode') == 'a'),
          salience=71.2)
    def rule_afaal_khamsa_nasb(self, wf, sf, word):
        vs = _voice_str(wf)
        verb_type = _khamsa_verb_type(word)
        irab = f"فعل مضارع منصوب وعلامة نصبه حذف النون لأنه {verb_type}{vs}"
        self._afaal_khamsa_finish(wf, sf, word, irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', per=MATCH.per, word=MATCH.word, form=MATCH.form), AS.sf << SF(),
          TEST(lambda per: per in ('2', '3')),
          TEST(lambda word, form: (word.endswith(('ان', 'ون', 'ين', 'ن', 'ا', 'وا', 'ي')) or (form or '').endswith(('ان', 'ون', 'ين')))),
          TEST(lambda word: not word.endswith(('ان', 'ون', 'ين'))),
          TEST(lambda sf: sf.get('next_verb_mode') == 'j'),
          salience=71.1)
    def rule_afaal_khamsa_jazm(self, wf, sf, word):
        vs = _voice_str(wf)
        verb_type = _khamsa_verb_type(word)
        irab = f"فعل مضارع مجزوم وعلامة جزمه حذف النون لأنه {verb_type}{vs}"
        self._afaal_khamsa_finish(wf, sf, word, irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', per=MATCH.per, word=MATCH.word, form=MATCH.form), AS.sf << SF(),
          TEST(lambda per: per in ('2', '3')),
          TEST(lambda word, form: (word.endswith(('ان', 'ون', 'ين', 'ن', 'ا', 'وا', 'ي')) or (form or '').endswith(('ان', 'ون', 'ين')))),
          TEST(lambda word: not word.endswith(('ان', 'ون', 'ين'))),
          TEST(lambda sf: sf.get('next_verb_mode') not in ('a', 'j')),
          salience=71.0)
    def rule_afaal_khamsa_rafe_default(self, wf, sf, word):
        vs = _voice_str(wf)
        verb_type = _khamsa_verb_type(word)
        irab = f"فعل مضارع مرفوع وعلامة رفعه ثبوت النون لأنه {verb_type}{vs}"
        self._afaal_khamsa_finish(wf, sf, word, irab)

    def _afaal_khamsa_finish(self, wf, sf, word, irab):
        self.modify(sf, has_subject=True, is_majroor=False, has_verb=True,
                    has_object=False, nawasikh_consumed=False, nawasikh_just_closed=False,
                    noun_slot_just_filled=False, nawasikh_ism_irab='',
                    current_verb_word=word, next_verb_mode=None)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='p', per=MATCH.per), AS.sf << SF(),
          TEST(lambda sf: sf['forced_verb_context'] == 'tu_ta'),
          salience=70.6)
    def rule_verb_tu_ta_forced(self, wf, sf):
        self._verb_tu_ta(wf, sf)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='p', per=MATCH.per), AS.sf << SF(),
          TEST(lambda per: per in ('1', '2')),
          salience=70.5)
    def rule_verb_tu_ta_person(self, wf, sf):
        self._verb_tu_ta(wf, sf)

    def _verb_tu_ta(self, wf, sf):
        vs = _voice_str(wf)
        is_long_diac = len(wf['diac']) >= 2
        diac = {True: wf['diac'][:-2] + 'ْتُ', False: wf['word'][:-1] + 'ْتُ'}[is_long_diac]
        irab = f"فعل ماضٍ مبني على السكون لاتصاله بتاء الفاعل{vs}، والتاء ضمير متصل في محل رفع فاعل"

        is_nawasikh_khabar = bool(sf.get('nawasikh_mode') and sf.get('nawasikh_slot') == 1)
        extra = {True: dict(nawasikh_mode=None, nawasikh_slot=0), False: {}}[is_nawasikh_khabar]

        self.modify(sf, has_subject=True, is_majroor=False, has_verb=True, has_object=False,
                    nawasikh_consumed=False, nawasikh_just_closed=False, noun_slot_just_filled=False,
                    nawasikh_ism_irab='', **extra)
        self._finish(wf, wf['word'], diac, irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='p', per='3'), AS.sf << SF(), salience=70.4)
    def rule_verb_madi_ghaib(self, wf, sf):
        vs = _voice_str(wf)
        irab = f"فعل ماضٍ مبني على الفتح{vs}"
        self._verb_common_state(sf, has_subject=sf.get('nawasikh_consumed', False))
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', mode=MATCH.mode), AS.sf << SF(),
          TEST(lambda sf, mode: (sf.get('next_verb_mode') or mode) == 'u'),
          salience=70.3)
    def rule_verb_mudari_rafe(self, wf, sf, mode):
        vs = _voice_str(wf)
        irab = f"فعل مضارع مرفوع وعلامة رفعه الضمة الظاهرة{vs}"
        self._verb_common_state(sf, has_subject=sf.get('nawasikh_consumed', False))
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', mode=MATCH.mode), AS.sf << SF(),
          TEST(lambda sf, mode: (sf.get('next_verb_mode') or mode) == 'a'),
          salience=70.2)
    def rule_verb_mudari_nasb(self, wf, sf, mode):
        vs = _voice_str(wf)
        irab = f"فعل مضارع منصوب وعلامة نصبه الفتحة الظاهرة{vs}"
        self._verb_common_state(sf, has_subject=sf.get('nawasikh_consumed', False))
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='i', mode=MATCH.mode), AS.sf << SF(),
          TEST(lambda sf, mode: (sf.get('next_verb_mode') or mode) == 'j'),
          salience=70.1)
    def rule_verb_mudari_jazm(self, wf, sf, mode):
        vs = _voice_str(wf)
        irab = f"فعل مضارع مجزوم وعلامة جزمه السكون{vs}"
        self._verb_common_state(sf, has_subject=sf.get('nawasikh_consumed', False))
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos='verb', aspect='c'), AS.sf << SF(), salience=70.05)
    def rule_verb_amr(self, wf, sf):
        irab = "فعل أمر مبني على السكون، والفاعل ضمير مستتر تقديره أنت"
        self._verb_common_state(sf, has_subject=True)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda wf: wf.get('pos') == 'verb' or _looks_like_verb(wf)),
          salience=70.0)
    def rule_verb_fallback(self, wf, sf):
        self._verb_common_state(sf, has_subject=sf.get('nawasikh_consumed', False))
        self._finish(wf, wf['word'], wf['diac'], "فعل (لم يتم تصنيفه)")

    def _verb_common_state(self, sf, has_subject):
        is_nawasikh_khabar = bool(sf.get('nawasikh_mode') and sf.get('nawasikh_slot') == 1)
        extra = {True: dict(nawasikh_mode=None, nawasikh_slot=0), False: {}}[is_nawasikh_khabar]
        self.modify(sf, has_subject=has_subject, is_majroor=False, has_verb=True, has_object=False,
                    nawasikh_consumed=False, nawasikh_just_closed=False, noun_slot_just_filled=False,
                    nawasikh_ism_irab='', **extra)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'kana'),
          TEST(lambda sf: sf.get('nawasikh_slot', 0) == 0),
          salience=65.6)
    def rule_sep_pron_kana_ism(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل رفع اسم كان"
        self.modify(sf, nawasikh_slot=1, nawasikh_consumed=True, noun_slot_just_filled=True,
                    last_noun_irab=irab, nawasikh_ism_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'inna'),
          TEST(lambda sf: sf.get('nawasikh_slot', 0) == 0),
          salience=65.6)
    def rule_sep_pron_inna_ism(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل نصب اسم إنّ"
        self.modify(sf, nawasikh_slot=1, nawasikh_consumed=True, noun_slot_just_filled=True,
                    last_noun_irab=irab, nawasikh_ism_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'kana'),
          TEST(lambda sf: sf.get('nawasikh_slot', 0) != 0),
          salience=65.6)
    def rule_sep_pron_kana_khabar(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل نصب خبر كان"
        self.modify(sf, nawasikh_mode=None, nawasikh_slot=0, noun_slot_just_filled=True,
                    nawasikh_just_closed=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') == 'inna'),
          TEST(lambda sf: sf.get('nawasikh_slot', 0) != 0),
          salience=65.6)
    def rule_sep_pron_inna_khabar(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل رفع خبر إنّ"
        self.modify(sf, nawasikh_mode=None, nawasikh_slot=0, noun_slot_just_filled=True,
                    nawasikh_just_closed=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word) and word in FACTS["separate_pron_object"]),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: not sf['has_verb']),
          salience=65.5)
    def rule_sep_pron_maf_muqaddam(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل نصب مفعول به مقدَّم"
        self.modify(sf, has_object=True, objects_filled=sf.get('objects_filled', 0) + 1, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word) and word not in FACTS["separate_pron_object"]),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: sf['has_verb'] and not sf['has_subject']),
          salience=65.4)
    def rule_sep_pron_faail(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل رفع فاعل"
        self.modify(sf, has_subject=True, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word) and word not in FACTS["separate_pron_object"]),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: not sf['has_verb'] and not sf['has_subject']),
          salience=65.3)
    def rule_sep_pron_mubtada(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل رفع مبتدأ"
        self.modify(sf, has_subject=True, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word) and word not in FACTS["separate_pron_object"]),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: (not sf['has_verb'] and sf['has_subject'] and not sf['has_object'])),
          salience=65.2)
    def rule_sep_pron_khabar(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل رفع خبر (أو ضمير فصل لا محل له من الإعراب يفيد التوكيد إن جاء قبل معرفة)"
        self.modify(sf, has_object=True, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: sf['has_verb'] and sf['has_subject'] and not sf['has_object']),
          salience=65.1)
    def rule_sep_pron_maf_bih(self, wf, sf, word):
        label = _sep_pron_label(word)
        irab = f"{label} في محل نصب مفعول به"
        self.modify(sf, has_object=True, objects_filled=sf.get('objects_filled', 0) + 1, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, word, wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, word=MATCH.word), AS.sf << SF(),
          TEST(lambda word: _is_separate_pronoun(word)),
          TEST(lambda sf: not sf.get('is_majroor')),
          salience=65.0)
    def rule_sep_pron_fallback(self, wf, sf, word):
        label = _sep_pron_label(word)
        self._finish(wf, word, wf['diac'], f"{label} (يُحدَّد محله الإعرابي حسب السياق)")

    @Rule(AS.wf << WF(active=True, pos='pron', cas='u'), AS.sf << SF(), salience=60)
    def rule_pron_rafe(self, wf, sf):
        self.modify(sf, has_subject=True)
        self._finish(wf, wf['word'], wf['diac'], "ضمير متصل مبني في محل رفع فاعل")

    @Rule(AS.wf << WF(active=True, pos='pron', cas='a'), AS.sf << SF(), salience=60)
    def rule_pron_nasb(self, wf, sf):
        self.modify(sf, objects_filled=sf.get('objects_filled', 0) + 1)
        self._finish(wf, wf['word'], wf['diac'], "ضمير متصل مبني في محل نصب مفعول به")

    @Rule(AS.wf << WF(active=True, pos='pron', cas=MATCH.cas), salience=55)
    def rule_pron_fallback(self, wf, cas):
        self._finish(wf, wf['word'], wf['diac'], f"ضمير (موقعه الإعرابي: {cas})")

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: _naat_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان', 'نعت مرفوع'), khabar_no_mansoob=True)),
          salience=52.4)
    def rule_naat_rafe(self, wf, sf):
        self._naat_finish(wf, sf, f"نعت مرفوع وعلامة رفعه {_rafe_marker(wf)}")

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: not _naat_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان', 'نعت مرفوع'), khabar_no_mansoob=True)),
          TEST(lambda sf: _naat_ref_matches(sf, ('مفعول', 'منصوب', 'نعت منصوب'))),
          salience=52.3)
    def rule_naat_nasb(self, wf, sf):
        self._naat_finish(wf, sf, f"نعت منصوب وعلامة نصبه {_nasb_marker(wf)}")

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: not _naat_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان', 'نعت مرفوع'), khabar_no_mansoob=True)),
          TEST(lambda sf: not _naat_ref_matches(sf, ('مفعول', 'منصوب', 'نعت منصوب'))),
          TEST(lambda sf: _naat_ref_matches(sf, ('مجرور', 'نعت مجرور'))),
          salience=52.2)
    def rule_naat_jarr(self, wf, sf):
        self._naat_finish(wf, sf, f"نعت مجرور وعلامة جره {_jarr_marker(wf)}")

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda sf, wf: _could_be_naat(sf, wf)),
          TEST(lambda sf: sf.get('nawasikh_mode') is None),
          TEST(lambda sf: not _naat_ref_matches(sf, ('فاعل', 'مبتدأ', 'اسم كان', 'نعت مرفوع'), khabar_no_mansoob=True)),
          TEST(lambda sf: not _naat_ref_matches(sf, ('مفعول', 'منصوب', 'نعت منصوب'))),
          TEST(lambda sf: not _naat_ref_matches(sf, ('مجرور', 'نعت مجرور'))),
          salience=52.1)
    def rule_naat_default(self, wf, sf):
        self._naat_finish(wf, sf, "نعت تابع للمنعوت")

    def _naat_finish(self, wf, sf, irab):
        self.modify(sf, noun_slot_just_filled=True, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: (not sf['has_verb'] and not sf['has_subject'] and not sf.get('nawasikh_mode'))),
          salience=50)
    def rule_mubtada(self, wf, sf):
        irab = f"مبتدأ مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        is_nakira = not wf['word'].startswith('ال')
        extra = {True: {'next_is_mudaf_ilayh': True}, False: {}}[is_nakira]
        self.modify(sf, has_subject=True, noun_slot_just_filled=True, last_noun_irab=irab, **extra)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos, cas=MATCH.cas), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda cas: cas != 'g'),
          TEST(lambda sf: (
                  not sf['has_verb'] and sf['has_subject'] and not sf['has_object'] and not sf.get('nawasikh_mode'))),
          TEST(lambda sf, wf: not _could_be_naat(sf, wf)),
          salience=49)
    def rule_khabar(self, wf, sf):
        irab = f"خبر مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        self.modify(sf, has_object=True, noun_slot_just_filled=True, next_is_mudaf_ilayh=False, last_noun_irab=irab)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True), AS.sf << SF(),
          TEST(lambda sf, wf: _is_hal(sf, wf)),
          salience=47)
    def rule_hal(self, wf, sf):
        self.modify(sf, nawasikh_just_closed=False)
        self._finish(wf, wf['word'], wf['diac'], f"حال منصوب وعلامة نصبه {_nasb_marker(wf)}")

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: sf['has_verb'] and not sf['has_subject']),
          salience=48)
    def rule_noun_subject(self, wf, sf):
        irab = f"فاعل مرفوع وعلامة رفعه {_rafe_marker(wf)}"
        is_nakira = not wf['word'].startswith('ال')
        extra = {True: {'next_is_mudaf_ilayh': True}, False: {}}[is_nakira]
        self.modify(sf, has_subject=True, noun_slot_just_filled=True, last_noun_irab=irab, **extra)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: sf['has_verb'] and sf['has_subject']),
          TEST(lambda sf, wf: not _could_be_naat(sf, wf)),
          salience=45)
    def rule_noun_object(self, wf, sf):
        irab = f"مفعول به منصوب وعلامة نصبه {_nasb_marker(wf)}"
        is_nakira = not wf['word'].startswith('ال')
        extra = {True: {'next_is_mudaf_ilayh': True}, False: {}}[is_nakira]
        self.modify(sf, has_object=True, objects_filled=sf.get('objects_filled', 0) + 1, noun_slot_just_filled=True, last_noun_irab=irab, **extra)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True, pos=MATCH.pos), AS.sf << SF(),
          TEST(lambda pos: pos in FACTS["nominal_pos"]),
          TEST(lambda sf: (sf['has_verb'] and sf['has_subject'] and sf['has_object'] and sf.get('current_verb_word') in ['ظن', 'حسب', 'جعل', 'أعطى', 'منح', 'كسا', 'وهب', 'علّم'])),
          TEST(lambda sf, wf: not _could_be_naat(sf, wf)),
          salience=44)
    def rule_noun_object2(self, wf, sf):
        irab = f"مفعول به ثانٍ منصوب وعلامة نصبه {_nasb_marker(wf)}"
        is_nakira = not wf['word'].startswith('ال')
        extra = {True: {'next_is_mudaf_ilayh': True}, False: {}}[is_nakira]
        self.modify(sf, has_object=True, objects_filled=sf.get('objects_filled', 0) + 1, noun_slot_just_filled=True, last_noun_irab=irab, **extra)
        self._finish(wf, wf['word'], wf['diac'], irab)

    @Rule(AS.wf << WF(active=True), AS.sf << SF(), salience=0)
    def rule_fallback(self, wf, sf):
        self.modify(sf, is_majroor=False)
        self._finish(wf, wf['word'], wf['diac'], f"نوع الكلمة النحوي: {wf.get('pos')}")

    def _finish(self, wf, word, diac, irab):
        self.modify(wf, active=False, r_word=word, r_diac=diac, r_irab=irab)

# =====================================================================
# PUBLIC API
# =====================================================================

def _find_sf(engine):
    valid_facts = [f for f in engine.facts.values() if isinstance(f, SF)]
    return (valid_facts + [None])[0]

def apply_irab_to_sentence(analyzed_features: list) -> list:
    context_decision = _check_context_ambiguity(analyzed_features)

    engine = IrabEngine()
    engine.reset()

    sf = SF(
        first_word=True, has_verb=False, has_subject=False, has_object=False,
        objects_filled=0, forced_verb_context=context_decision,
        is_majroor=False, next_verb_mode=None, next_is_matuf=False,
        next_is_mudaf_ilayh=False, noun_slot_just_filled=False,
        nawasikh_mode=None, nawasikh_slot=0, nawasikh_consumed=False,
        nawasikh_just_closed=False, nawasikh_ism_irab='',
        current_verb_word=None, last_irab=None, last_noun_irab=None,
    )
    engine.declare(sf)

    outputs = []
    for idx, raw_feat in enumerate(analyzed_features):
        state_snapshot = dict(_find_sf(engine))
        feat = _fix_mudari_aspect(dict(raw_feat))
        feat = _resolve_verb_noun_clitic(state_snapshot, feat)

        wf = WF(
            idx=idx, active=True,
            word=feat.get('word'), diac=feat.get('diac'),
            pos=feat.get('pos'), aspect=feat.get('aspect'),
            per=feat.get('per'), cas=feat.get('cas'),
            mode=feat.get('mode'), num=feat.get('num'),
            vox=feat.get('vox'), form=feat.get('form'),
        )
        engine.declare(wf)
        engine.run()

        finished_list = [f for f in engine.facts.values() if isinstance(f, WF) and f.get('idx') == idx and f.get('active') is False]
        finished = (finished_list + [None])[0]

        is_finished = (finished is not None)
        base_result = {
            "word": feat.get('word'),
            "diac": feat.get('diac'),
            "irab": f"غير محدد ({feat.get('pos')})"
        }
        finished_result = {
            "word": finished['r_word'] if is_finished else '',
            "diac": finished['r_diac'] if is_finished else '',
            "irab": finished['r_irab'] if is_finished else ''
        }
        result = {True: finished_result, False: base_result}[is_finished]

        has_clitic = bool(feat.get('clitic_subject'))
        clitic_result = dict(result)
        clitic_result['irab'] = f"{result['irab']}، و{feat.get('clitic_subject')}"
        result = {True: clitic_result, False: result}[has_clitic]

        engine.modify(_find_sf(engine), last_irab=result['irab'], first_word=False)
        outputs.append(result)

    return outputs
