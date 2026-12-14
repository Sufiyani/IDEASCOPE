"""The student's reference list is copied from an uploaded report by code (no LLM)."""

from app.ai.report_references import extract_references, without_past_projects

FOOTER = "Smart Tutor – Final Year Project Report"

REPORT = f"""Table of Contents
1. Introduction . . . . . . . . 3
9. References . . . . . . . . 14
{FOOTER}
Page 2
1. Introduction
The system builds on retrieval-augmented generation [1].
{FOOTER}
Page 3
9. References
[1] Lewis, P. et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS,
2020.
[2] Karpukhin, V. et al. Dense Passage Retrieval for Open-Domain Question Answering. EMNLP, 2020.
{FOOTER}
Page 14
[3] Gao, Y. et al. Retrieval-Augmented Generation for Large Language Models: A Survey.
arXiv:2312.10997, 2023.
10. Appendices
Expected FYP Supervisors
1. [Supervisor Name]
"""


def test_the_last_reference_list_is_read_with_wrapped_lines_joined():
    refs = extract_references(REPORT)
    assert [r.split(",")[0] for r in refs] == ["Lewis", "Karpukhin", "Gao"]
    assert refs[0].endswith("Knowledge-Intensive NLP Tasks. NeurIPS, 2020.")  # wrapped line
    assert refs[2].endswith("A Survey. arXiv:2312.10997, 2023.")  # after a page break
    # footers, page numbers and the appendix are left out
    assert not any("Page" in r or "Report" in r or "Supervisor" in r for r in refs)


def test_dotted_and_plain_lists():
    dotted = "Bibliography\n1. Smith, J. Mobile Health Apps in Practice. 2021.\n2) Khan, A. Urdu\nSpeech Recognition. 2022.\n"
    assert extract_references(dotted) == [
        "Smith, J. Mobile Health Apps in Practice. 2021.",
        "Khan, A. Urdu Speech Recognition. 2022.",
    ]
    plain = "References:\nSmith, J. (2021). Mobile Health Apps\nin Practice. Elsevier.\nKhan, A. (2022). Urdu Speech Recognition. IEEE.\n"
    assert extract_references(plain) == [
        "Smith, J. (2021). Mobile Health Apps in Practice. Elsevier.",
        "Khan, A. (2022). Urdu Speech Recognition. IEEE.",
    ]


def test_a_numbered_chapter_after_the_list_ends_it():
    text = "References\n[1] Lewis, P. et al. Retrieval-Augmented Generation. 2020.\n12. Future Work\nMore text here.\n"
    assert extract_references(text) == ["Lewis, P. et al. Retrieval-Augmented Generation. 2020."]


def test_no_reference_list_gives_nothing():
    assert extract_references("An idea about dental X-rays.\nIt has no references.") == []
    assert extract_references("") == []
    assert extract_references("References\n[1] x\n") == []  # too short to be a reference


def test_past_projects_already_listed_by_code_are_dropped():
    refs = [
        '"ToothScan AI," Final Year Project, Department of Software Engineering, Batch 2022F.',
        "Lewis, P. et al. Retrieval-Augmented Generation. 2020.",
    ]
    assert without_past_projects(refs, ["ToothScan AI"]) == [refs[1]]
