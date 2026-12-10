from dogear.cleanup import clean_text


def test_citation_real_export_form():
    a, n = clean_text("roadmap. \ue200filecite\ue202turn0file0\ue202L254-L284\ue201")
    assert a == "roadmap. " and n["citations"] == 1
    assert "L254" not in a


def test_citation_other_forms():
    b, n = clean_text("see fileciteturn0file1L5-L9 here")
    assert b == "see  here" and n["citations"] == 1
    c, n = clean_text("x\ue200filecite\ue202turn0file0L290-L303\ue201")
    assert c == "x" and n["citations"] == 1


def test_private_use_and_zero_width_removed_but_code_kept():
    text = "a\ue000b\u200bc\n```sql\nSELECT 1;\n```"
    out, n = clean_text(text)
    assert out == "abc\n```sql\nSELECT 1;\n```"
    assert n["private_use"] == 1 and n["zero_width"] == 1


def test_colon_wrapper_lines_removed():
    out, n = clean_text('a\n:::writing{variant="document" id="58321"}\nb\n:::\nc')
    assert out == "a\nb\nc"
    assert n["colon_lines"] == 2 and n["colon_other"] == 0


def test_colon_inside_text_left_alone():
    out, n = clean_text("a\n:::oddthing\nb")
    assert out == "a\n:::oddthing\nb" and n["colon_other"] == 1