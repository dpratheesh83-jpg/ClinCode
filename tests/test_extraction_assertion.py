"""Extraction + assertion tests: offsets are exact slices, and only
'present' mentions are codeable (negated / family / historical /
possible mentions must never become suggestions)."""

from clincode_ml.assertion.context import build_input, sentence_spans
from clincode_ml.ner.extractor import DictionaryExtractor
from clincode_ml.sections import detect_sections


def extract(text, snapshot, note_id="n1"):
    return DictionaryExtractor(snapshot.records).extract(
        text, note_id, detect_sections(text)
    )


def test_every_span_surface_is_an_exact_slice(note_texts, snapshot):
    for text in note_texts.values():
        for mention in extract(text, snapshot):
            span = mention.span
            assert text[span.start_offset : span.end_offset] == span.surface_text


def test_sections_detected_with_offsets(note_texts):
    sections = detect_sections(note_texts["demo_pneumonia"])
    names = [s.name for s in sections]
    assert "chief_complaint" in names
    assert "discharge_dx" in names
    for s in sections:
        assert note_texts["demo_pneumonia"][s.start_offset : s.end_offset].strip()


def test_negated_mention_is_absent_and_not_codeable(note_texts, snapshot):
    mentions = extract(note_texts["demo_diabetes_ckd"], snapshot)
    fever = [m for m in mentions if m.span.surface_text.lower() == "fever"]
    assert fever and fever[0].span.assertion == "absent"
    assert not fever[0].span.is_codeable


def test_family_history_mention_is_not_the_patients(note_texts, snapshot):
    mentions = extract(note_texts["demo_diabetes_ckd"], snapshot)
    family = [m for m in mentions if m.span.section == "family_history"]
    assert family and all(m.span.assertion == "family" for m in family)
    assert all(not m.span.is_codeable for m in family)


def test_past_medical_history_is_historical(note_texts, snapshot):
    mentions = extract(note_texts["demo_pneumonia"], snapshot)
    pmh = [m for m in mentions if m.span.section == "past_medical"]
    assert pmh and all(m.span.assertion == "historical" for m in pmh)


def test_cannot_rule_out_is_possible_not_present(note_texts, snapshot):
    mentions = extract(note_texts["demo_sepsis"], snapshot)
    pneumonia = [m for m in mentions if m.span.surface_text.lower() == "pneumonia"]
    assert pneumonia and pneumonia[0].span.assertion == "possible"


def test_left_fracture_denial_is_absent(note_texts, snapshot):
    mentions = extract(note_texts["demo_fracture"], snapshot)
    left = [m for m in mentions if m.span.surface_text.lower() == "left femur fracture"]
    assert left and left[0].span.assertion == "absent"


def test_medications_extracted_without_icd_code(note_texts, snapshot):
    mentions = extract(note_texts["demo_diabetes_ckd"], snapshot)
    meds = [m for m in mentions if m.span.concept_type == "medication"]
    assert meds and all(m.code is None for m in meds)


def test_longest_match_wins_for_compound_mentions(note_texts, snapshot):
    mentions = extract(note_texts["demo_diabetes_ckd"], snapshot)
    codes = {m.code for m in mentions if m.span.is_codeable}
    assert "E11.22" in codes  # not the nested E11.9 / E11 header
    assert "E11.9" not in codes


def test_assertion_context_builder_marks_entity():
    text = "HISTORY\nPatient has fever today. No cough."
    start = text.index("fever")
    built = build_input(text, start, start + 5, section="hpi")
    assert "[hpi]" in built and "[E] fever [/E]" in built


def test_sentence_spans_cover_text():
    text = "One sentence. Two sentence!\nThree"
    spans = sentence_spans(text)
    assert spans and all(text[s:e].strip() for s, e in spans)
