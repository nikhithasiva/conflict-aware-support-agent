from pipeline.ranking import (
    Bm25,
    cap_per_group,
    reciprocal_rank_fusion,
    split_sentences,
    tokenize,
)


def test_tokenize_lowercases_and_drops_punctuation() -> None:
    assert tokenize("Re-send the 14-day PDF!") == ["re", "send", "the", "14", "day", "pdf"]


def test_bm25_prefers_the_rarer_term_and_omits_documents_sharing_none() -> None:
    bm25 = Bm25(["plan billing", "plan export", "plan billing", "nothing here"])
    assert bm25.ranking("plan export") == [1, 0, 2]
    assert bm25.ranking("zebra") == []


def test_fusion_adds_reciprocal_ranks_and_keeps_unlisted_items_last() -> None:
    assert reciprocal_rank_fusion([[0, 1, 2], [2, 1]], 4) == [2, 1, 0, 3]


def test_cap_per_group_moves_the_third_of_a_group_behind_the_rest() -> None:
    assert cap_per_group([0, 1, 2, 3, 4], ["a", "a", "a", "b", "a"], 2) == [0, 1, 3, 2, 4]


def test_sentences_split_on_punctuation_and_list_items_but_not_line_wraps() -> None:
    text = "One sentence\nwrapped here. Another.\n\n- first item\n- second item"
    assert split_sentences(text) == [
        "One sentence wrapped here.",
        "Another.",
        "- first item",
        "- second item",
    ]
